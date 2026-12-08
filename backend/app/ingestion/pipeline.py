"""Reliable multi-format document ingestion pipeline with chunking and embedding."""

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.ai.providers.embeddings import get_embedding_provider
from app.core.logging import get_logger
from app.models.knowledge import Document, DocumentChunk, DocumentStatus
from app.monitoring.telemetry import (
    INGESTION_EVENTS_TOTAL,
    record_operational_metric,
)

logger = get_logger(__name__)


def normalize_text(text: str) -> str:
    """Normalize line endings, null bytes, and excessive whitespace."""
    cleaned = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_text_segments(file_path: str) -> list[tuple[int | None, str]]:
    """Extract (page_number, text) segments from PDF, DOCX, TXT, or Markdown files."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(file_path)
        segments: list[tuple[int | None, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = normalize_text(page.extract_text() or "")
            if txt:
                segments.append((idx, txt))
        return segments

    if ext == ".docx":
        doc = DocxDocument(file_path)
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        joined = normalize_text("\n\n".join(parts))
        return [(None, joined)] if joined else []

    if ext in {".txt", ".md"}:
        with open(file_path, "rb") as f:
            raw = f.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")
        cleaned = normalize_text(text)
        return [(None, cleaned)] if cleaned else []

    raise ValueError(f"Unsupported file extension for extraction: {ext}")


def chunk_segments(
    segments: list[tuple[int | None, str]],
    filename: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[dict[str, Any]]:
    """Split extracted text segments into overlapping chunks with source metadata."""
    if chunk_size < 100:
        chunk_size = 100
    if chunk_overlap >= chunk_size:
        chunk_overlap = max(0, chunk_size // 4)

    chunks: list[dict[str, Any]] = []
    chunk_index = 0

    for page_num, text in segments:
        start = 0
        length = len(text)
        while start < length:
            end = min(start + chunk_size, length)
            if end < length:
                # Prefer breaking at paragraph, sentence, or space boundary
                window = text[start:end]
                for sep in ("\n\n", ". ", "\n", " "):
                    pos = window.rfind(sep)
                    if pos > int(chunk_size * 0.5):
                        end = start + pos + len(sep)
                        break

            piece = text[start:end].strip()
            if piece:
                loc = (
                    f"{filename}#page={page_num},chunk={chunk_index}"
                    if page_num is not None
                    else f"{filename}#chunk={chunk_index}"
                )
                chunks.append(
                    {
                        "chunk_index": chunk_index,
                        "page_number": page_num,
                        "source_location": loc,
                        "content": piece,
                        "token_count": len(piece.split()),
                    }
                )
                chunk_index += 1

            if end >= length:
                break
            next_start = end - chunk_overlap
            start = next_start if next_start > start else end

    return chunks


def process_document(db: Session, document_id: str) -> Document:
    """Execute full ingestion pipeline for a Document record."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise ValueError(f"Document {document_id} not found")

    t0 = time.perf_counter()
    doc.status = DocumentStatus.PROCESSING.value
    doc.error_message = None
    db.commit()

    try:
        if not os.path.exists(doc.storage_path):
            raise FileNotFoundError(f"Stored file missing at {doc.storage_path}")

        segments = extract_text_segments(doc.storage_path)
        if not segments:
            raise ValueError("No readable text content could be extracted from document")

        chunk_dicts = chunk_segments(
            segments=segments,
            filename=doc.original_filename,
            chunk_size=doc.chunk_size,
            chunk_overlap=doc.chunk_overlap,
        )
        if not chunk_dicts:
            raise ValueError("Chunking produced zero chunks")

        # Clear prior chunks when reprocessing
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        db.flush()

        embedder = get_embedding_provider()
        texts = [c["content"] for c in chunk_dicts]
        try:
            vectors = embedder.embed_texts(texts)
        except Exception as emb_exc:
            record_operational_metric(
                db,
                organization_id=doc.organization_id,
                metric_type="embedding",
                success=False,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                error_code=type(emb_exc).__name__,
            )
            raise

        record_operational_metric(
            db,
            organization_id=doc.organization_id,
            metric_type="embedding",
            success=True,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            provider_mode=type(embedder).__name__,
            commit=False,
        )

        for c, vec in zip(chunk_dicts, vectors):
            db.add(
                DocumentChunk(
                    organization_id=doc.organization_id,
                    document_id=doc.id,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    source_location=c["source_location"],
                    content=c["content"],
                    token_count=c["token_count"],
                    embedding=vec,
                    metadata_json=json.dumps(
                        {
                            "filename": doc.original_filename,
                            "category": doc.category,
                            "page_number": c["page_number"],
                        }
                    ),
                )
            )

        doc.chunk_count = len(chunk_dicts)
        doc.status = DocumentStatus.COMPLETED.value
        doc.error_message = None
        doc.processed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(doc)

        INGESTION_EVENTS_TOTAL.labels(status="completed").inc()
        record_operational_metric(
            db,
            organization_id=doc.organization_id,
            metric_type="ingestion",
            success=True,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
        logger.info(
            "Document ingestion completed",
            extra={
                "extra_fields": {
                    "document_id": doc.id,
                    "organization_id": doc.organization_id,
                    "chunks": doc.chunk_count,
                }
            },
        )
        return doc

    except Exception as exc:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = DocumentStatus.FAILED.value
            doc.retry_count += 1
            doc.error_message = str(exc)[:1000]
            db.commit()
            db.refresh(doc)
        INGESTION_EVENTS_TOTAL.labels(status="failed").inc()
        record_operational_metric(
            db,
            organization_id=doc.organization_id if doc else None,
            metric_type="ingestion",
            success=False,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            error_code=type(exc).__name__,
        )
        logger.error("Document ingestion failed for %s: %s", document_id, exc)
        return doc
