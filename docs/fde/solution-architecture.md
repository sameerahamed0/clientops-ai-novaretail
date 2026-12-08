# Solution Architecture — ClientOps AI

## 1. Component Responsibilities
- **Frontend (`frontend/`):** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Recharts. Handles JWT session management, automatic token refresh, SSE streaming chat, ticket HITL review, LangGraph trace inspection, and BI charts.
- **Backend API (`backend/app/api/v1/`):** FastAPI REST + SSE endpoints, Pydantic v2 validation, correlation ID & rate-limit middleware, RBAC & tenant resolution dependencies.
- **Security Layer (`backend/app/security/`):** `bcrypt` hashing, `PyJWT` access/refresh tokens + `revoked_tokens` table, RBAC permission matrix, upload validation, and prompt-injection filtering.
- **Ingestion & Worker (`backend/app/ingestion/`, `worker/worker.py`):** Multi-format extraction (`pypdf`, `python-docx`), overlap chunking, embedding generation, and status/retry tracking.
- **AI & RAG Engine (`backend/app/ai/`):** Configurable LLM & embedding provider abstractions (`demo` / `demo_hash` / `openai_compatible`), hybrid pgvector + keyword retrieval, reranking, citation validation, LangGraph `Enterprise Support Agent`, and reproducible evaluation suite.
- **Integrations (`backend/app/integrations/`):** `BaseCommerceAdapter` (`NovaRetailDemoCommerceAdapter`), `HttpExternalConnector` (with retries/timeouts), and HMAC-SHA256 idempotent webhook processor.
- **Database (`backend/app/models/`, `backend/migrations/`):** PostgreSQL 16 + `pgvector` (`Vector(384)` + `ivfflat` cosine index via Alembic `0001_initial_schema`), with seamless `EmbeddingVector` TypeDecorator fallback to JSON for SQLite unit testing.

## 2. Data Flow Diagrams
### Document Ingestion & RAG Flow
1. Admin uploads file -> `POST /api/v1/documents/upload` -> sanitized & stored -> `process_document()` extracts text, chunks, embeds, and writes `document_chunks` -> marks `status = completed`.
2. Agent queries `POST /api/v1/rag/query/stream` -> embeds query -> pgvector cosine distance + keyword overlap filtered by `organization_id` and `status = completed` -> prompt-injection sanitizer -> grounded synthesis + citation validation -> SSE stream to UI.

### Support Ticket & Agent HITL Flow
1. Ticket arrives (`POST /api/v1/tickets`) -> AI classifies category/priority/sentiment, extracts order number (`NR-xxxxxx`), retrieves policy chunks, looks up order via Commerce Adapter, drafts response -> ticket enters `pending_approval`.
2. Agent reviews suggestion (`POST /api/v1/tickets/{id}/suggestions/{sid}/review`) -> approves, edits & approves, or rejects -> updates ticket & records `AuditLog`.
3. `Enterprise Support Agent` (`POST /api/v1/agents/support-agent/run`) executes LangGraph nodes -> pauses at `awaiting_approval` for mutating actions -> executes only after `POST /api/v1/agents/executions/{id}/decision`.
