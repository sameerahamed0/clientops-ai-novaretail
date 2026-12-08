# Requirements Specification — ClientOps AI (NovaRetail)

## 1. Functional Requirements
- **FR-1 Authentication & Multi-Tenancy:** Registration, login, JWT access/refresh rotation, logout revocation (`revoked_tokens`), 5 RBAC roles (`super_admin`, `org_admin`, `manager`, `support_agent`, `viewer`), and strict `organization_id` isolation.
- **FR-2 Enterprise Knowledge Ingestion:** Upload `.pdf`, `.docx`, `.txt`, `.md` files with configurable `chunk_size` and `chunk_overlap`; extract, normalize, chunk, embed, and index vectors in `document_chunks`; support chunk inspection, reprocessing, and deletion.
- **FR-3 Grounded RAG Assistant:** Hybrid vector + keyword retrieval over `completed` org documents only, prompt-injection sanitization, citation validation (`[S1]`, `[S2]`), insufficient-evidence refusal, conversation history, SSE streaming, and user feedback.
- **FR-4 Customer Support AI:** Ticket CRUD across 7 categories, automated classification/priority/sentiment/entity extraction, policy retrieval, NovaRetail order lookup, draft response generation, and human-in-the-loop Approve / Edit & Approve / Reject workflow.
- **FR-5 LangGraph Support Agent:** Controlled `StateGraph` agent (`Enterprise Support Agent`) with Pydantic-validated, RBAC-checked tools, step/timeout bounds, and mandatory pause (`awaiting_approval`) before consequential actions.
- **FR-6 Analytics & Integrations:** SQL + Pandas analytics dashboard with Recharts visualizations, CSV export, NovaRetail demo commerce adapter (60 customers, 36 products, 120 orders seeded), reusable HTTP connector framework, and HMAC-SHA256 idempotent webhooks.
- **FR-7 Monitoring & Audit:** Health/readiness probes, Prometheus `/metrics`, operational latency/failure dashboard, truthful token-usage reporting, and immutable `audit_logs`.

## 2. Non-Functional Requirements
- **Security:** `bcrypt` password hashing, JWT `jti` revocation, upload extension/size validation, rate limiting, secret redaction in JSON logs.
- **Reliability:** Retryable document ingestion worker (`worker/worker.py`) and HTTP connector exponential backoff.
- **Portability:** Containerized via Docker Compose; cloud-provider-agnostic environment configuration.

## 3. User Stories & Acceptance Criteria
- *As an Org Admin*, I can upload `NovaRetail_Refund_Policy.md` and inspect its chunks so that I can verify indexing succeeded before agents query it. **AC:** Status transitions `pending` -> `processing` -> `completed`; chunks visible via `/api/v1/documents/{id}/chunks`.
- *As a Support Agent*, I can ask about unshipped order refunds and receive a cited answer grounded in NovaRetail policies. **AC:** Response returns `evidence_status=grounded` and non-empty verified `citations`.
- *As a Support Agent*, I can review, edit, and approve an AI-drafted ticket reply before delivery. **AC:** Ticket status updates only after human review; decision logged in `audit_logs`.
- *As a Manager*, I can view ticket volume, resolution time, and AI approval rate on the Analytics dashboard. **AC:** Metrics match live PostgreSQL/SQLite query counts and export cleanly to CSV.
