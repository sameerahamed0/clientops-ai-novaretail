# ClientOps AI — Enterprise AI Implementation & Operations Platform

ClientOps AI is a multi-tenant enterprise AI platform built for **NovaRetail** (demonstration tenant) to centralize enterprise knowledge, deliver grounded Retrieval-Augmented Generation (RAG) with source citations, automate support ticket classification and response drafting under strict human-in-the-loop approval, execute controlled LangGraph agent workflows, and surface real-time business analytics and operational monitoring.

---

## Architecture & Repository Structure

```text
clientops-ai/
├── frontend/                   # React 18 + TypeScript + Vite + Tailwind + Recharts + TanStack Query
├── backend/
│   ├── app/
│   │   ├── api/v1/             # FastAPI REST & SSE endpoints
│   │   ├── core/               # Settings, structured JSON logging, SQLAlchemy/pgvector engine
│   │   ├── models/             # Multi-tenant ORM schema
│   │   ├── schemas/            # Pydantic v2 validation schemas
│   │   ├── services/           # Support ticket & AI triage workflows
│   │   ├── ai/
│   │   │   ├── providers/      # OpenAI-compatible & Demo LLM/Embedding abstractions
│   │   │   ├── rag/            # Hybrid retrieval, reranking, citation validation
│   │   │   ├── agents/         # LangGraph Enterprise Support Agent
│   │   │   ├── evaluation/     # Reproducible RAG & classification evaluation suite
│   │   │   └── prompts/        # Versioned prompt registry
│   │   ├── integrations/       # NovaRetail Demo Commerce Adapter, HTTP connector, HMAC webhooks
│   │   ├── ingestion/          # PDF, DOCX, TXT, MD extraction, chunking, embedding pipeline
│   │   ├── analytics/          # SQL + Pandas operational analytics & CSV export
│   │   ├── security/           # bcrypt, JWT + token revocation, RBAC, prompt-injection defense
│   │   └── monitoring/         # Prometheus metrics, OTel hook, audit logging, telemetry
│   ├── migrations/             # Alembic migrations (PostgreSQL + pgvector)
│   └── tests/                  # Pytest unit, integration, tenant-isolation, and E2E tests
├── worker/                     # Background document ingestion worker
├── data/sample/                # NovaRetail policy & KB documents
├── scripts/                    # Idempotent NovaRetail demo data seeder
├── docs/fde/                   # Complete Forward Deployed Engineer documentation & ADRs
├── infra/                      # Nginx & Prometheus configuration
├── .github/workflows/ci.yml    # Automated backend & frontend CI
├── docker-compose.yml          # Full stack: Postgres(pgvector) + Backend + Worker + Frontend
├── .env.example                # Documented environment variables
├── SECURITY.md                 # Security model, controls, and hardening checklist
└── DELIVERY_REPORT.md          # Engineering & verification delivery report
```

---

## Quick Start (Docker Compose — Recommended)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL (`pgvector`), Backend API, Ingestion Worker, and Frontend:
   ```bash
   docker compose up -d --build
   ```
   The backend entrypoint automatically executes `alembic upgrade head`, seeds NovaRetail demo data (`scripts/seed_novaretail.py`), and starts Uvicorn on port `8000`.
3. Access the platform:
   - **Frontend UI:** http://localhost:3000
   - **Backend OpenAPI Docs:** http://localhost:8000/docs
   - **Health / Readiness:** http://localhost:8000/health and http://localhost:8000/ready
   - **Prometheus Metrics:** http://localhost:8000/api/v1/monitoring/metrics

---

## Local Development (Without Docker)

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
set PYTHONPATH=%CD%;%CD%\..
alembic upgrade head
python ../scripts/seed_novaretail.py
uvicorn app.main:app --reload --port 8000
```

### Background Worker
```bash
cd worker
python worker.py
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## NovaRetail Demo Accounts

| Role | Email | Password |
| :--- | :--- | :--- |
| Super Admin | `superadmin@clientops.ai` | `ClientOps!2026` |
| Organization Admin | `admin@novaretail.example` | `NovaAdmin!2026` |
| Manager | `manager@novaretail.example` | `NovaManager!2026` |
| Support Agent | `agent@novaretail.example` | `NovaAgent!2026` |
| Viewer | `viewer@novaretail.example` | `NovaViewer!2026` |
| Secondary Org (Isolation Demo) | `admin@acme.example` | `AcmeAdmin!2026` |

---

## Testing

```bash
# Backend unit, integration, tenant-isolation, and NovaRetail E2E tests
cd backend
pytest tests -v

# Frontend tests & production build
cd frontend
npm test
npm run build
```

---

## Switching to Live OpenAI-Compatible AI Providers
By default, `.env.example` configures `AI_PROVIDER_MODE=demo` and `EMBEDDING_PROVIDER_MODE=demo_hash` so the platform runs offline with zero fabricated token metrics. To enable live inference, set `AI_PROVIDER_MODE=openai_compatible`, `EMBEDDING_PROVIDER_MODE=openai_compatible`, `LLM_API_KEY`, and `LLM_MODEL` in `.env` and restart the backend and worker.
