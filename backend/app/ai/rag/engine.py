"""Hybrid vector + keyword retrieval, reranking, citation validation, and grounded RAG."""

import re
import time
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.ai.prompts import get_prompt
from app.ai.providers.embeddings import get_embedding_provider
from app.ai.providers.llm import get_llm_provider
from app.core.config import get_settings
from app.models.knowledge import Document, DocumentChunk, DocumentStatus
from app.monitoring.telemetry import (
    AI_LATENCY_SECONDS,
    AI_REQUESTS_TOTAL,
    record_operational_metric,
)
from app.security.sanitization import sanitize_retrieved_context

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "when", "where", "how",
    "who", "why", "are", "was", "were", "can", "could", "would", "should", "our",
    "your", "from", "into", "about", "have", "has", "not", "but", "they", "their",
    "does", "did", "long", "much", "many", "take", "takes", "tell", "give",
}


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 3 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s"):
        return word[:-1]
    return word


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    category: str
    page_number: int | None
    chunk_index: int
    source_location: str
    content: str
    score: float
    vector_score: float
    keyword_score: float
    injection_filtered: bool = False


@dataclass
class RAGResponse:
    answer: str
    evidence_status: str  # grounded | partial | insufficient
    confidence_score: float
    citations: list[dict[str, Any]]
    retrieved_chunks: list[dict[str, Any]]
    provider_mode: str
    model_name: str
    latency_ms: float
    token_usage: dict[str, Any] | None
    prompt_version: str


def _preprocess_query(query: str) -> tuple[str, set[str]]:
    cleaned = re.sub(r"\s+", " ", query.strip())
    terms = {_stem(w) for w in _WORD_RE.findall(cleaned.lower()) if w not in _STOPWORDS}
    if not terms:
        terms = {_stem(w) for w in _WORD_RE.findall(cleaned.lower())}
    return cleaned, terms


def _cosine_sim(a: list[float], b: list[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.dot(va, vb) / denom)


def _keyword_overlap_score(query_terms: set[str], content: str) -> float:
    if not query_terms:
        return 0.0
    doc_terms = {_stem(w) for w in _WORD_RE.findall(content.lower())}
    if not doc_terms:
        return 0.0
    hits = len(query_terms & doc_terms)
    return hits / len(query_terms)


def retrieve_chunks(
    db: Session,
    *,
    organization_id: str,
    query: str,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
    category: str | None = None,
    document_id: str | None = None,
) -> list[RetrievedChunk]:
    """Perform tenant-isolated hybrid retrieval + reranking over COMPLETED documents."""
    settings = get_settings()
    limit = top_k or settings.rag_top_k
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.rag_similarity_threshold
    )
    cleaned_query, query_terms = _preprocess_query(query)
    if not cleaned_query:
        return []

    t0 = time.perf_counter()
    embedder = get_embedding_provider()
    query_vec = embedder.embed_query(cleaned_query)

    base_q = (
        db.query(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(
            DocumentChunk.organization_id == organization_id,
            Document.organization_id == organization_id,
            Document.status == DocumentStatus.COMPLETED.value,
        )
    )
    if category:
        base_q = base_q.filter(Document.category == category)
    if document_id:
        base_q = base_q.filter(Document.id == document_id)

    dialect_name = db.bind.dialect.name if db.bind else "sqlite"

    candidates: list[tuple[DocumentChunk, Document, float]] = []
    if dialect_name == "postgresql":
        # Native pgvector cosine distance search for top vector candidates
        distance_expr = DocumentChunk.embedding.cosine_distance(query_vec)
        vec_rows = (
            base_q.add_columns((1.0 - distance_expr).label("vec_score"))
            .order_by(distance_expr.asc())
            .limit(max(limit * 4, 20))
            .all()
        )
        seen_ids: set[str] = set()
        for chunk, doc, vec_score in vec_rows:
            seen_ids.add(chunk.id)
            candidates.append((chunk, doc, float(vec_score or 0.0)))

        # Supplement with keyword matches for hybrid recall
        if query_terms:
            all_rows = base_q.limit(200).all()
            for chunk, doc in all_rows:
                if chunk.id not in seen_ids and _keyword_overlap_score(query_terms, chunk.content) > 0.25:
                    v_score = _cosine_sim(query_vec, chunk.embedding) if chunk.embedding else 0.0
                    candidates.append((chunk, doc, v_score))
                    seen_ids.add(chunk.id)
    else:
        rows = base_q.all()
        for chunk, doc in rows:
            v_score = _cosine_sim(query_vec, chunk.embedding) if chunk.embedding else 0.0
            candidates.append((chunk, doc, v_score))

    reranked: list[RetrievedChunk] = []
    for chunk, doc, v_score in candidates:
        k_score = _keyword_overlap_score(query_terms, chunk.content)
        v_norm = max(0.0, min(1.0, v_score))
        combined = round(0.65 * v_norm + 0.35 * k_score, 4)
        if combined < threshold and k_score < 0.30:
            continue
        sanitized_text, flagged = sanitize_retrieved_context(chunk.content)
        reranked.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=doc.id,
                filename=doc.original_filename,
                category=doc.category,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                source_location=chunk.source_location,
                content=sanitized_text,
                score=combined,
                vector_score=round(v_norm, 4),
                keyword_score=round(k_score, 4),
                injection_filtered=flagged,
            )
        )

    reranked.sort(key=lambda c: c.score, reverse=True)
    results = reranked[:limit]

    latency_ms = (time.perf_counter() - t0) * 1000.0
    record_operational_metric(
        db,
        organization_id=organization_id,
        metric_type="retrieval",
        success=True,
        latency_ms=latency_ms,
        commit=False,
    )
    return results


def _build_demo_grounded_answer(question: str, chunks: list[RetrievedChunk]) -> str:
    """Synthesize a structured, strictly grounded response without external LLM calls."""
    fact_lines: list[str] = []
    for idx, ch in enumerate(chunks[:4], start=1):
        snippet = ch.content.replace("\n", " ").strip()
        if len(snippet) > 360:
            snippet = snippet[:357].rsplit(" ", 1)[0] + "..."
        page_info = f", page {ch.page_number}" if ch.page_number is not None else ""
        fact_lines.append(
            f"- **[S{idx}] {ch.filename}** (chunk {ch.chunk_index}{page_info}, relevance {ch.score:.2f}): {snippet}"
        )

    top_chunk = chunks[0]
    interpretation = (
        f"Based on the highest-scoring enterprise passage [S1] from `{top_chunk.filename}`, "
        f"the documented guidance directly addresses your question regarding: \"{question}\". "
        "Please verify edge cases against the full cited sections before taking customer-facing action."
    )
    return (
        "### Retrieved Facts\n"
        + "\n".join(fact_lines)
        + "\n\n### Interpretation (Demo AI Adapter)\n"
        + interpretation
    )


def _validate_citations(answer: str, chunks: list[RetrievedChunk]) -> list[dict[str, Any]]:
    """Verify citation markers [S1], [S2]... against retrieved chunks; never invent citations."""
    cited_nums = [int(m) for m in re.findall(r"\[S(\d+)\]", answer)]
    valid_indices: list[int] = []
    for n in cited_nums:
        if 1 <= n <= len(chunks) and n not in valid_indices:
            valid_indices.append(n)
    if not valid_indices and chunks:
        # Fallback only to the actually retrieved chunks when model omitted explicit tags
        valid_indices = list(range(1, min(len(chunks), 3) + 1))

    citations: list[dict[str, Any]] = []
    for idx in valid_indices:
        ch = chunks[idx - 1]
        citations.append(
            {
                "marker": f"S{idx}",
                "document_id": ch.document_id,
                "chunk_id": ch.chunk_id,
                "filename": ch.filename,
                "page_number": ch.page_number,
                "chunk_index": ch.chunk_index,
                "source_location": ch.source_location,
                "score": ch.score,
                "excerpt": ch.content[:240],
            }
        )
    return citations


def answer_question(
    db: Session,
    *,
    organization_id: str,
    question: str,
    conversation_history: list[dict[str, str]] | None = None,
    top_k: int | None = None,
    category: str | None = None,
) -> RAGResponse:
    """Execute full enterprise RAG pipeline with citation validation and insufficient-evidence guard."""
    t0 = time.perf_counter()
    prompt_tpl = get_prompt("rag_qa")
    chunks = retrieve_chunks(
        db,
        organization_id=organization_id,
        query=question,
        top_k=top_k,
        category=category,
    )

    if not chunks:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        AI_REQUESTS_TOTAL.labels(operation="rag", provider_mode="retrieval", status="insufficient").inc()
        record_operational_metric(
            db,
            organization_id=organization_id,
            metric_type="ai_request",
            success=True,
            latency_ms=latency_ms,
            provider_mode="retrieval_guard",
        )
        return RAGResponse(
            answer=(
                "Insufficient evidence in your organization's knowledge base to answer this question. "
                "Please upload relevant policy or operational documents and wait for ingestion to complete."
            ),
            evidence_status="insufficient",
            confidence_score=0.0,
            citations=[],
            retrieved_chunks=[],
            provider_mode="retrieval_guard",
            model_name="none",
            latency_ms=round(latency_ms, 2),
            token_usage=None,
            prompt_version=prompt_tpl.version,
        )

    llm = get_llm_provider()
    context_blocks = []
    for i, ch in enumerate(chunks, start=1):
        page_tag = f" page={ch.page_number}" if ch.page_number is not None else ""
        context_blocks.append(
            f"[S{i}] (file={ch.filename}{page_tag} chunk={ch.chunk_index})\n{ch.content}"
        )
    context_str = "\n\n---\n\n".join(context_blocks)

    history_str = ""
    if conversation_history:
        recent = conversation_history[-4:]
        history_str = "\nRecent conversation:\n" + "\n".join(
            f"{m['role']}: {m['content'][:300]}" for m in recent
        )

    settings = get_settings()
    if settings.ai_provider_mode == "openai_compatible" and settings.llm_api_key.strip():
        user_prompt = (
            f"Question: {question}\n{history_str}\n\n"
            f"Retrieved Context:\n{context_str}\n\n"
            "Provide 'Retrieved Facts' with [S#] citations, followed by 'Interpretation'."
        )
        llm_res = llm.generate(prompt_tpl.system_prompt, user_prompt)
        answer_text = llm_res.content
        provider_mode = llm_res.provider_mode
        model_name = llm_res.model_name
        token_usage = (
            {
                "prompt_tokens": llm_res.prompt_tokens,
                "completion_tokens": llm_res.completion_tokens,
            }
            if llm_res.prompt_tokens is not None
            else None
        )
    else:
        answer_text = _build_demo_grounded_answer(question, chunks)
        provider_mode = "demo"
        model_name = "clientops-demo-rag-v1"
        token_usage = None

    citations = _validate_citations(answer_text, chunks)
    avg_top_score = sum(c.score for c in chunks[:3]) / min(len(chunks), 3)
    confidence = round(min(0.98, max(0.25, avg_top_score)), 3)
    evidence_status = "grounded" if chunks[0].score >= 0.35 else "partial"

    latency_ms = (time.perf_counter() - t0) * 1000.0
    AI_REQUESTS_TOTAL.labels(operation="rag", provider_mode=provider_mode, status="success").inc()
    AI_LATENCY_SECONDS.labels(operation="rag").observe(latency_ms / 1000.0)
    record_operational_metric(
        db,
        organization_id=organization_id,
        metric_type="ai_request",
        success=True,
        latency_ms=latency_ms,
        tokens_prompt=token_usage["prompt_tokens"] if token_usage else None,
        tokens_completion=token_usage["completion_tokens"] if token_usage else None,
        provider_mode=provider_mode,
    )

    return RAGResponse(
        answer=answer_text,
        evidence_status=evidence_status,
        confidence_score=confidence,
        citations=citations,
        retrieved_chunks=[asdict(c) for c in chunks],
        provider_mode=provider_mode,
        model_name=model_name,
        latency_ms=round(latency_ms, 2),
        token_usage=token_usage,
        prompt_version=prompt_tpl.version,
    )
