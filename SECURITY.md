# Security Model & Hardening Guide — ClientOps AI

## 1. Authentication & Token Lifecycle
- **Password Hashing:** `bcrypt` with per-password salt (`rounds=12`) via `backend/app/security/passwords.py`.
- **JWT Access & Refresh Tokens:** Signed with `HS256` (configurable via `JWT_SECRET_KEY`), carrying `sub`, `org_id`, `role`, `type`, `jti`, `iat`, and `exp`.
- **Token Revocation:** Logout and refresh token rotation persist `jti` records into `revoked_tokens` (`backend/app/security/jwt_handler.py`), immediately invalidating logged-out or rotated tokens.

## 2. Authorization & Multi-Tenant Isolation
- **Role-Based Access Control (RBAC):** Five roles (`super_admin`, `org_admin`, `manager`, `support_agent`, `viewer`) enforced via `require_permission(...)` and `require_roles(...)` FastAPI dependencies.
- **Database & API Tenant Isolation:** Every tenant-owned table (`documents`, `document_chunks`, `support_tickets`, `ticket_ai_suggestions`, `agent_executions`, `commerce_*`, `audit_logs`, `webhook_events`) includes an indexed `organization_id` foreign key. `resolve_organization_id` rejects cross-tenant `X-Organization-ID` spoofing with HTTP `403`.
- **RAG Retrieval Isolation:** Vector and lexical queries strictly filter `DocumentChunk.organization_id == organization_id` and `Document.status == "completed"`.

## 3. Input, Upload, and AI Safety Controls
- **File Uploads:** Restricted to `.pdf`, `.docx`, `.txt`, `.md` with filename path-traversal sanitization (`sanitize_filename`) and configurable size limit (`MAX_UPLOAD_SIZE_MB=20`).
- **Prompt-Injection Defense:** Retrieved chunks pass through `sanitize_retrieved_context()` before prompt assembly to neutralize instruction-hijacking directives.
- **Agent Tool Boundaries:** `Enterprise Support Agent` tools validate inputs via Pydantic schemas, check RBAC permissions per tool, enforce a `MAX_AGENT_STEPS = 10` loop guard and execution timeout, and pause consequential actions for mandatory human approval.
- **Human-in-the-Loop:** Customer-facing ticket responses are never sent externally without explicit human approval.
- **Webhook Security:** Inbound webhooks require valid HMAC-SHA256 signatures (`X-ClientOps-Signature`) verified with constant-time `hmac.compare_digest` BEFORE idempotency persistence, preventing unauthenticated idempotency-key exhaustion.
- **Logging Redaction:** Structured JSON logs mask Bearer tokens, passwords, secrets, and API keys (`redact_sensitive`).

## 4. Known Limitations & Production Hardening Checklist
1. **Rate Limiter Storage:** Current `SlidingWindowRateLimiter` is in-memory per process; replace with Redis-backed distributed rate limiting for multi-replica deployments.
2. **Secret Management:** Store `JWT_SECRET_KEY`, `LLM_API_KEY`, and webhook secrets in a cloud secret manager (AWS Secrets Manager, GCP Secret Manager, Vault) rather than `.env` files.
3. **TLS Termination:** Terminate HTTPS at an ingress controller / reverse proxy (Nginx, Envoy, ALB) and restrict `CORS_ORIGINS` to exact production domains.
4. **Object Storage:** Store uploaded documents in encrypted S3/GCS buckets with server-side KMS encryption rather than container volumes in multi-node clusters.
5. **PostgreSQL Row-Level Security (RLS):** Add PostgreSQL RLS policies as defense-in-depth alongside application-level `organization_id` filtering.
