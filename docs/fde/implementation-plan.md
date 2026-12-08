# Implementation Plan — ClientOps AI

## Delivery Phases
1. **Phase 1 — Discovery & Architecture:** Environment audit, schema design, module boundaries, `.env.example`.
2. **Phase 2 — Foundation:** FastAPI core, SQLAlchemy + Alembic migrations with pgvector, JWT auth/refresh/revocation, RBAC, and tenant isolation tests.
3. **Phase 3 — Data & Knowledge:** Multi-format ingestion pipeline, `worker/worker.py`, `DemoHashEmbeddingProvider` + `OpenAICompatibleEmbeddingProvider`, hybrid retrieval, reranking, citation validation, prompt-injection defense.
4. **Phase 4 — Business Operations:** Support ticket CRUD, AI triage/drafting, HITL review, `NovaRetailDemoCommerceAdapter`, `HttpExternalConnector`, HMAC webhooks, Pandas analytics.
5. **Phase 5 — Agent Engineering:** LangGraph `Enterprise Support Agent` with Pydantic-validated tools, step/timeout bounds, and approval gating.
6. **Phase 6 — Frontend:** 10-view React + TypeScript + Tailwind + Recharts + TanStack Query SaaS interface with light/dark theme.
7. **Phase 7 — Production Engineering:** Prometheus `/metrics`, JSON logging with secret redaction, OpenTelemetry hook, `SECURITY.md`, GitHub Actions CI.
8. **Phase 8 — Deployment & Seeding:** Dockerfiles, `docker-compose.yml`, `scripts/seed_novaretail.py` (60 customers, 36 products, 120 orders, 55 tickets, 6 docs).
9. **Phase 9 — Customer Handover:** FDE documentation, ADRs, demo script, troubleshooting guide, and `DELIVERY_REPORT.md`.

## Technical Risks & Mitigations
- **LLM API Key Unavailability:** Mitigated via explicit `AI_PROVIDER_MODE=demo` and `EMBEDDING_PROVIDER_MODE=demo_hash` adapters that never fabricate token usage or real model claims.
- **Cross-Tenant Leakage:** Mitigated via mandatory `organization_id` filtering at every repository/API query and `resolve_organization_id` dependency tests.
- **Prompt Injection in Uploaded Docs:** Mitigated via `sanitize_retrieved_context()` and strict citation validation.
