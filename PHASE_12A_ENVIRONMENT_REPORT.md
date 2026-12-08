# Phase 12A — Local Environment Readiness Report

**Project Root:** `C:\Users\samee\.gemini\antigravity\scratch\clientops-ai`  
**Audit Date:** 2026-12-09  
**Scope:** Configuration audit, offline AI provider check, local `.env` provisioning, port audit, and Docker image build verification (stack intentionally NOT started).

---

## 1. Host Tooling & Execution Findings

| Component | Status | Observed Details |
| :--- | :--- | :--- |
| **Python** | **PASS** | `Python 3.11.3` + `backend\.venv` operational |
| **Node.js** | **PASS** | `v24.23.0` (`C:\Program Files\nodejs\node.exe`) |
| **npm** | **PASS (with note)** | `11.21.3` via `npm.cmd`; PowerShell `npm.ps1` is blocked by default Windows ExecutionPolicy (`RemoteSigned` not yet set) |
| **Docker & Compose** | **PASS** | `Docker 29.10.1`, `Docker Compose v5.8.1` (`C:\Users\samee\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe`) |
| **Git** | **PASS** | `git version 2.56.1.windows.2` |

---

## 2. Required vs. Optional Environment Variables (Runtime Defaults)

Verified against `backend/app/core/config.py` (`Settings`), `docker-compose.yml`, `.env.example`, `frontend/src/api/client.ts`, and `novaretail-storefront/src/api/client.ts`.

### Required for Production / Strongly Recommended Locally
| Variable | `.env.example` / Compose Default | Runtime Default (`config.py`) | Notes |
| :--- | :--- | :--- | :--- |
| `JWT_SECRET_KEY` | Placeholder in `.env.example`; compose fallback `local-compose-dev-secret-change-in-production-32chars` | `dev-only-insecure-secret-change-in-production-min-32-chars` (`min_length=32`) | Local `.env` generated with a 48-byte random URL-safe secret |
| `POSTGRES_USER` | `clientops` | N/A (inside `DATABASE_URL`) | Used by `postgres`, `backend`, `worker` |
| `POSTGRES_PASSWORD` | `clientops_dev_password` | N/A (inside `DATABASE_URL`) | Local `.env` generated with a random 20-byte password |
| `POSTGRES_DB` | `clientops_ai` | N/A (inside `DATABASE_URL`) | Target PostgreSQL database |
| `DATABASE_URL` | `postgresql+psycopg://...@postgres:5432/clientops_ai` | Same | Overridden in Compose for `backend` and `worker` using `.env` interpolation |
| `WEBHOOK_DEFAULT_SECRET` | Placeholder in `.env.example` | `dev-webhook-hmac-secret-change-me` | Local `.env` generated with a 32-byte random URL-safe secret |

### Optional / Configurable Runtime Variables
| Variable | Runtime Default | Purpose |
| :--- | :--- | :--- |
| `APP_NAME` / `APP_ENV` / `APP_DEBUG` / `LOG_LEVEL` | `ClientOps AI` / `development` / `false` / `INFO` | Core logging & runtime mode |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:5174,http://localhost:3000,http://localhost:3001` | Compose `backend.environment` also includes `http://localhost` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | `30` / `7` | JWT lifetimes |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `120` | Per-IP sliding-window limit |
| `AI_PROVIDER_MODE` / `LLM_API_KEY` / `LLM_MODEL` | `demo` / `""` / `gpt-4o-mini` | `demo` works offline without API keys |
| `EMBEDDING_PROVIDER_MODE` / `EMBEDDING_DIMENSIONS` | `demo_hash` / `384` | `demo_hash` works offline without API keys |
| `UPLOAD_DIR` / `MAX_UPLOAD_SIZE_MB` | `./uploads` (`/app/uploads` in Compose) / `20` | Shared `uploads_data` Docker volume between `backend` and `worker` |
| `DEFAULT_CHUNK_SIZE` / `DEFAULT_CHUNK_OVERLAP` | `800` / `120` | Document ingestion chunking |
| `RAG_TOP_K` / `RAG_SIMILARITY_THRESHOLD` | `5` / `0.20` | Hybrid RAG retrieval controls |
| `WORKER_POLL_INTERVAL_SECONDS` / `WORKER_MAX_RETRIES` | `3` / `3` | Background ingestion worker loop |
| `VITE_API_BASE_URL` | `http://localhost:8000/api/v1` | Build-time `ARG`/`ENV` for `frontend` & `storefront` |
| `ENABLE_METRICS` / `ENABLE_OTEL` | `true` / `false` | Prometheus `/api/v1/monitoring/metrics` and optional OpenTelemetry |

---

## 3. Offline AI Provider Readiness

- **Verification Result:** **PASS**
- Executed `get_settings()`, `get_llm_provider()`, and `get_embedding_provider()` against the newly generated `.env`:
  - `AI_PROVIDER_MODE=demo` resolved to `DemoLLMProvider` (`is_demo=True`), generating structured JSON triage output with zero external network calls or API keys (`LLM_KEY_SET=False`).
  - `EMBEDDING_PROVIDER_MODE=demo_hash` resolved to `DemoHashEmbeddingProvider`, producing normalized 384-dimensional vectors matching `DocumentChunk.embedding` (`Vector(384)`).

---

## 4. Security Configuration Findings

1. **Local `.env` Creation:** `.env` did not exist and was created from `.env.example` (gitignored via `.gitignore`) with freshly generated random development secrets for `JWT_SECRET_KEY`, `WEBHOOK_DEFAULT_SECRET`, and `POSTGRES_PASSWORD`. Existing `.env` files are never overwritten; zero secret values were printed.
2. **Compose Fallback Guard:** `docker-compose.yml` includes development fallback defaults (`${JWT_SECRET_KEY:-local-compose-dev-secret-change-in-production-32chars}`) so `docker compose config` stays valid, which are overridden whenever `.env` is present.
3. **CORS & API URLs:** `CORS_ORIGINS` covers Vite dev ports (`5173`, `5174`) and Nginx Compose ports (`3000`, `3001`, `http://localhost`). Both `frontend` and `storefront` Dockerfiles default `VITE_API_BASE_URL=http://localhost:8000/api/v1`, matching the exposed backend port `8000`.
4. **Upload Storage:** `backend` and `worker` both mount `uploads_data:/app/uploads` with `UPLOAD_DIR=/app/uploads`, ensuring files uploaded via the API are readable by the background worker container.
5. **Minor Context Hygiene Observation:** No `.dockerignore` file currently exists at the repo root, causing `backend` and `worker` build contexts to transfer ~252 MB (including `backend/.venv`) during `docker compose build`. Adding `.dockerignore` in a later phase is recommended to speed up builds and avoid copying local `.venv`/`.env` into `COPY backend /app/backend`.

---

## 5. Docker Build Readiness & Compose Topology

- **`docker compose config --quiet`:** **PASS** (`COMPOSE_CONFIG=VALID`)
- **`docker compose build`:** **PASS** (all 4 buildable images succeeded after adding missing `src/vite-env.d.ts` type declarations to resolve `TS2339: Property 'env' does not exist on type 'ImportMeta'` during `tsc -b && vite build`):
  - `clientops-ai-backend` (`backend/Dockerfile`): **Built**
  - `clientops-ai-worker` (`worker/Dockerfile`): **Built**
  - `clientops-ai-frontend` (`frontend/Dockerfile`, port `3000:80`): **Built**
  - `novaretail-storefront` (`novaretail-storefront/Dockerfile`, port `3001:80`): **Built**
  - `postgres` (`pgvector/pgvector:pg16`, port `5432:5432`): Prebuilt registry image; pull/start deferred until `docker compose up`.
- **Health Checks, Dependencies & Volumes:**
  - `postgres` healthcheck (`pg_isready`) gates `backend` (`condition: service_healthy`).
  - `backend` healthcheck (`curl -sf http://localhost:8000/ready`) gates `worker`, `frontend`, and `storefront` (`condition: service_healthy`).
  - Persistent named volumes: `postgres_data` and `uploads_data`.
- **Runtime Launch (`docker compose up`):** **NOT TESTED** (intentionally omitted per Phase 12A restrictions).

---

## 6. Port Availability Audit

Checked via `Get-NetTCPConnection -State Listen`:
- Port `3000` (`frontend`): **AVAILABLE**
- Port `3001` (`storefront`): **AVAILABLE**
- Port `5432` (`postgres`): **AVAILABLE**
- Port `8000` (`backend`): **AVAILABLE**

---

## 7. Recommended Startup Command (For Next Phase)

```powershell
cd C:\Users\samee\.gemini\antigravity\scratch\clientops-ai
docker compose up -d
```

*(If running `npm` scripts directly in Windows PowerShell outside Docker, either invoke `npm.cmd` or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.)*
