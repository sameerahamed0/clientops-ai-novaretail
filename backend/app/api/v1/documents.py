"""Enterprise Knowledge Management routes: upload, list, chunks inspection, reprocess, delete."""

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.ingestion.pipeline import process_document
from app.models.auth import User
from app.models.knowledge import Document, DocumentChunk
from app.monitoring.telemetry import record_audit_log
from app.schemas.domain import DocumentChunkOut, DocumentOut
from app.security.rbac import require_permission, resolve_organization_id
from app.security.sanitization import sanitize_filename, validate_upload_file

router = APIRouter(prefix="/documents", tags=["Knowledge Base"])


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    category: str = Form(default="General"),
    chunk_size: int | None = Form(default=None),
    chunk_overlap: int | None = Form(default=None),
    process_immediately: bool = Form(default=True),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:write")),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Upload an enterprise document (PDF, DOCX, TXT, MD) and trigger ingestion."""
    settings = get_settings()
    raw_bytes = await file.read()
    orig_name = sanitize_filename(file.filename or "document.txt")
    validate_upload_file(orig_name, len(raw_bytes), settings.max_upload_size_bytes)

    org_dir = Path(settings.upload_dir) / org_id
    org_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4()}_{orig_name}"
    storage_path = str(org_dir / stored_name)
    with open(storage_path, "wb") as f:
        f.write(raw_bytes)

    doc = Document(
        organization_id=org_id,
        uploaded_by=current_user.id,
        filename=stored_name,
        original_filename=orig_name,
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(raw_bytes),
        storage_path=storage_path,
        category=category.strip() or "General",
        chunk_size=chunk_size or settings.default_chunk_size,
        chunk_overlap=chunk_overlap if chunk_overlap is not None else settings.default_chunk_overlap,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="document.uploaded",
        resource_type="document",
        resource_id=doc.id,
        details={"filename": orig_name, "size_bytes": len(raw_bytes)},
    )

    if process_immediately:
        doc = process_document(db, doc.id)

    return DocumentOut.model_validate(doc)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    status_filter: str | None = Query(default=None, alias="status"),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    """List documents belonging strictly to the active organization."""
    q = db.query(Document).filter(Document.organization_id == org_id)
    if status_filter:
        q = q.filter(Document.status == status_filter)
    docs = q.order_by(Document.created_at.desc()).all()
    return [DocumentOut.model_validate(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Get document metadata."""
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == org_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentOut.model_validate(doc)


@router.get("/{document_id}/chunks", response_model=list[DocumentChunkOut])
def inspect_document_chunks(
    document_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:inspect_chunks")),
    db: Session = Depends(get_db),
) -> list[DocumentChunkOut]:
    """Inspect extracted chunks and metadata for an authorized user."""
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == org_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id, DocumentChunk.organization_id == org_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    return [DocumentChunkOut.model_validate(c) for c in chunks]


@router.post("/{document_id}/reprocess", response_model=DocumentOut)
def reprocess_document(
    document_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:write")),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Re-run extraction, chunking, and embedding for a document."""
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == org_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    updated = process_document(db, doc.id)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="document.reprocessed",
        resource_type="document",
        resource_id=doc.id,
        details={"status": updated.status, "chunk_count": updated.chunk_count},
    )
    return DocumentOut.model_validate(updated)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("documents:delete")),
    db: Session = Depends(get_db),
) -> None:
    """Delete document, vector chunks, and stored file."""
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == org_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    storage_path = doc.storage_path
    orig_name = doc.original_filename
    db.delete(doc)
    db.commit()
    if storage_path and os.path.exists(storage_path):
        try:
            os.remove(storage_path)
        except OSError:
            pass
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="document.deleted",
        resource_type="document",
        resource_id=document_id,
        details={"filename": orig_name},
    )
