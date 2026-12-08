"""RAG Query, Streaming, Conversations, and Message Feedback routes."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.rag.engine import answer_question
from app.core.database import get_db
from app.models.auth import User
from app.models.knowledge import AIConversation, AIMessage
from app.schemas.domain import ConversationCreateRequest, RAGFeedbackRequest, RAGQueryRequest
from app.security.rbac import require_permission, resolve_organization_id

router = APIRouter(prefix="/rag", tags=["RAG Assistant"])


def _serialize_message(msg: AIMessage) -> dict:
    return {
        "id": msg.id,
        "conversation_id": msg.conversation_id,
        "role": msg.role,
        "content": msg.content,
        "citations": json.loads(msg.citations_json or "[]"),
        "evidence_status": msg.evidence_status,
        "confidence_score": msg.confidence_score,
        "latency_ms": msg.latency_ms,
        "token_usage": json.loads(msg.token_usage_json) if msg.token_usage_json else None,
        "provider_mode": msg.provider_mode,
        "model_name": msg.model_name,
        "feedback": msg.feedback,
        "created_at": msg.created_at.isoformat(),
    }


@router.get("/conversations")
def list_conversations(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List user's AI conversations within the active organization."""
    convs = (
        db.query(AIConversation)
        .filter(
            AIConversation.organization_id == org_id,
            AIConversation.user_id == current_user.id,
        )
        .order_by(AIConversation.updated_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in convs
    ]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
) -> dict:
    conv = AIConversation(
        organization_id=org_id,
        user_id=current_user.id,
        title=payload.title.strip(),
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "title": conv.title, "created_at": conv.created_at.isoformat()}


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
) -> dict:
    conv = (
        db.query(AIConversation)
        .filter(
            AIConversation.id == conversation_id,
            AIConversation.organization_id == org_id,
            AIConversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = (
        db.query(AIMessage)
        .filter(AIMessage.conversation_id == conv.id, AIMessage.organization_id == org_id)
        .order_by(AIMessage.created_at.asc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "messages": [_serialize_message(m) for m in msgs],
    }


def _execute_and_persist_rag(
    db: Session, org_id: str, user_id: str, payload: RAGQueryRequest
) -> tuple[AIConversation, AIMessage, dict]:
    conv: AIConversation | None = None
    if payload.conversation_id:
        conv = (
            db.query(AIConversation)
            .filter(
                AIConversation.id == payload.conversation_id,
                AIConversation.organization_id == org_id,
                AIConversation.user_id == user_id,
            )
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        title = payload.question.strip()[:60]
        conv = AIConversation(organization_id=org_id, user_id=user_id, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    history_rows = (
        db.query(AIMessage)
        .filter(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in history_rows]

    user_msg = AIMessage(
        conversation_id=conv.id,
        organization_id=org_id,
        role="user",
        content=payload.question.strip(),
    )
    db.add(user_msg)
    db.commit()

    rag_res = answer_question(
        db,
        organization_id=org_id,
        question=payload.question.strip(),
        conversation_history=history,
        top_k=payload.top_k,
        category=payload.category,
    )

    assistant_msg = AIMessage(
        conversation_id=conv.id,
        organization_id=org_id,
        role="assistant",
        content=rag_res.answer,
        citations_json=json.dumps(rag_res.citations),
        evidence_status=rag_res.evidence_status,
        confidence_score=rag_res.confidence_score,
        latency_ms=rag_res.latency_ms,
        token_usage_json=json.dumps(rag_res.token_usage) if rag_res.token_usage else None,
        provider_mode=rag_res.provider_mode,
        model_name=rag_res.model_name,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return conv, assistant_msg, {
        "conversation_id": conv.id,
        "message": _serialize_message(assistant_msg),
        "retrieved_chunks": rag_res.retrieved_chunks,
        "prompt_version": rag_res.prompt_version,
    }


@router.post("/query")
def query_knowledge_base(
    payload: RAGQueryRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
) -> dict:
    """Query enterprise knowledge base with hybrid retrieval and grounded citations."""
    _, _, response_data = _execute_and_persist_rag(db, org_id, current_user.id, payload)
    return response_data


@router.post("/query/stream")
def stream_knowledge_base(
    payload: RAGQueryRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
):
    """Server-Sent Events streaming endpoint for real-time assistant rendering."""
    _, assistant_msg, response_data = _execute_and_persist_rag(
        db, org_id, current_user.id, payload
    )

    def event_stream():
        text = assistant_msg.content
        chunk_sz = 48
        for i in range(0, len(text), chunk_sz):
            token_piece = text[i : i + chunk_sz]
            yield f"data: {json.dumps({'type': 'token', 'content': token_piece})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'payload': response_data})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/messages/{message_id}/feedback")
def submit_message_feedback(
    message_id: str,
    payload: RAGFeedbackRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("rag:query")),
    db: Session = Depends(get_db),
) -> dict:
    msg = (
        db.query(AIMessage)
        .filter(AIMessage.id == message_id, AIMessage.organization_id == org_id)
        .first()
    )
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.feedback = payload.feedback
    db.commit()
    return {"id": msg.id, "feedback": msg.feedback}
