# Customer Handover Guide — NovaRetail

## 1. Customer Onboarding Checklist
- Verify Organization Admin login (`admin@novaretail.example` — change default demo passwords before any production rollout).
- Upload authoritative company policy documents (`.pdf`, `.docx`, `.txt`, `.md`) and confirm `status = completed`.
- Configure RBAC accounts for Managers, Support Agents, and Viewers under **Settings**.
- Configure `AI_PROVIDER_MODE=openai_compatible` and `LLM_API_KEY` if transitioning from Demo Mode to live LLM inference.

## 2. User Role Training Summary
- **Organization Admin:** Manages users, uploads/deletes knowledge documents, configures integrations and webhooks, views audit logs.
- **Manager:** Reviews analytics & AI approval rates, approves/rejects support ticket drafts and LangGraph agent actions, inspects monitoring.
- **Support Agent:** Queries AI Assistant, creates/updates tickets, edits & approves AI-drafted customer replies, runs Support Agent workflows.
- **Viewer:** Read-only access to Overview, AI Assistant, Knowledge Base list, Tickets list, and Analytics.

## 3. Operational Handover
- Monitor `/health` and `/ready` probes and scrape `/api/v1/monitoring/metrics` via Prometheus (`infra/prometheus/prometheus.yml`).
- Review `audit_logs` regularly for human-in-the-loop approval compliance.

## 4. Known Limitations
1. **Demo AI & Commerce Adapters:** When `AI_PROVIDER_MODE=demo`, responses and classifications are produced by deterministic grounded synthesis and clearly marked `demo`; token usage reports as `Unavailable`. NovaRetail commerce data comes from local seeded tables unless a live ERP adapter is connected.
2. **In-Memory Rate Limiter:** Default sliding-window rate limiter operates per backend instance; deploy Redis-backed rate limiting for multi-instance horizontal scaling.
3. **Human Delivery Boundary:** Approving a ticket response records the approved `final_response` and marks the ticket resolved in ClientOps AI; outbound email/SMTP delivery requires connecting an external helpdesk or email connector.
