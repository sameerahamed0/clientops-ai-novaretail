# Troubleshooting Guide — ClientOps AI

## 1. Document Stuck in `pending` or `failed`
- **Root Cause:** Ingestion worker (`worker/worker.py`) is not running, file is corrupted/encrypted PDF, or embedding API key is invalid.
- **Investigation:** Check `GET /api/v1/documents/{id}` (`error_message` and `retry_count`) and worker logs (`docker compose logs worker`).
- **Recovery:** Fix underlying file/provider issue and call `POST /api/v1/documents/{id}/reprocess`.

## 2. RAG Returns "Insufficient evidence in your organization's knowledge base"
- **Root Cause:** No documents in the organization have `status = completed`, query belongs to another tenant, or similarity falls below `RAG_SIMILARITY_THRESHOLD` (`0.20`).
- **Investigation:** Inspect `GET /api/v1/documents` and chunk contents via `GET /api/v1/documents/{id}/chunks`.
- **Recovery:** Upload and complete ingestion of relevant policy documents, or verify you are logged into the right organization.

## 3. 401 Unauthorized or Token Revoked
- **Root Cause:** Access token expired (default 30 min) or invalidated via `/auth/logout`.
- **Recovery:** Frontend automatically calls `/auth/refresh`; if refresh token also expired/revoked, sign in again.

## 4. 403 Cross-Tenant Access Denied
- **Root Cause:** Non-Super-Admin user sent an `X-Organization-ID` header belonging to another tenant, or lacked required RBAC permission.
- **Recovery:** Remove mismatched header or request appropriate role from Organization Admin.

## 5. Webhook Rejected with 401 Invalid Signature
- **Root Cause:** Sender's `X-ClientOps-Signature` HMAC-SHA256 digest does not match raw request bytes + `WebhookSubscription.signing_secret`.
- **Recovery:** Compute HMAC over exact raw UTF-8 payload bytes using `sha256=<hex_digest>`.
