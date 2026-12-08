"""Pydantic schemas for Knowledge, RAG, Tickets, Agents, Analytics, Integrations, and Monitoring."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Knowledge & RAG ---
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    status: str
    error_message: Optional[str] = None
    retry_count: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    category: str
    created_at: datetime
    processed_at: Optional[datetime] = None


class DocumentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    page_number: Optional[int] = None
    source_location: str
    content: str
    token_count: int
    created_at: datetime


class RAGQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    conversation_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=12)
    category: Optional[str] = None


class RAGFeedbackRequest(BaseModel):
    feedback: Literal["helpful", "not_helpful"]


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=200)


# --- Support Tickets ---
class TicketCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=150)
    customer_email: EmailStr
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5, max_length=5000)
    category: Optional[str] = None
    priority: Optional[str] = None
    order_reference: Optional[str] = Field(default=None, max_length=64)
    auto_triage: bool = True


class TicketUpdateRequest(BaseModel):
    priority: Optional[Literal["low", "medium", "high", "urgent"]] = None
    status: Optional[Literal["open", "pending_approval", "in_progress", "resolved", "closed"]] = None
    assigned_agent_id: Optional[str] = None
    category: Optional[str] = None
    resolution_notes: Optional[str] = None


class SuggestionReviewRequest(BaseModel):
    decision: Literal["approve", "edit_and_approve", "reject"]
    edited_response: Optional[str] = None
    rejection_reason: Optional[str] = None
    new_status: Optional[Literal["in_progress", "resolved", "closed"]] = None
    resolution_notes: Optional[str] = None


# --- AI Agents ---
class AgentRunRequest(BaseModel):
    user_request: str = Field(..., min_length=3, max_length=2000)
    ticket_id: Optional[str] = None


class AgentDecisionRequest(BaseModel):
    approve: bool
    notes: Optional[str] = Field(default=None, max_length=1000)


# --- Integrations & Webhooks ---
class ConnectorCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    connector_type: Literal["ecommerce", "crm", "helpdesk", "webhook", "custom_api"]
    adapter_key: str = Field(..., min_length=2, max_length=64)
    base_url: str = Field(default="", max_length=500)
    auth_type: Literal["none", "bearer", "api_key_header"] = "none"
    is_demo_adapter: bool = True


class WebhookSubscriptionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    endpoint_url: str = Field(..., min_length=5, max_length=500)
    event_types: list[str] = Field(default_factory=lambda: ["*"])
    signing_secret: Optional[str] = Field(default=None, min_length=12, max_length=128)


class IncomingWebhookPayload(BaseModel):
    event_type: str = Field(..., min_length=2, max_length=80)
    idempotency_key: str = Field(..., min_length=4, max_length=128)
    data: dict[str, Any] = Field(default_factory=dict)
