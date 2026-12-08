# Deployment Runbook — ClientOps AI

## 1. Local Docker Compose Deployment
1. Copy environment template:
   ```bash
   cp .env.example .env
   ```
2. Generate a secure `JWT_SECRET_KEY` (at least 32 characters):
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Build and start PostgreSQL (pgvector), Backend API, Ingestion Worker, and Frontend:
   ```bash
   docker compose up -d --build
   ```
4. Verify service health:
   - `GET http://localhost:8000/health` -> `{"status": "healthy"}`
   - `GET http://localhost:8000/ready` -> `{"status": "ready", "database": "connected"}`
   - Frontend UI -> `http://localhost:3000`
   - OpenAPI Docs -> `http://localhost:8000/docs`

## 2. Database Initialization & Migrations
The backend container automatically executes:
```bash
alembic upgrade head
python /app/scripts/seed_novaretail.py
```
To run migrations manually:
```bash
docker compose exec backend alembic upgrade head
```

## 3. Enabling Live OpenAI-Compatible Inference
Update `.env` without modifying application code:
```env
AI_PROVIDER_MODE=openai_compatible
LLM_API_KEY=<your-api-key>
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini

EMBEDDING_PROVIDER_MODE=openai_compatible
EMBEDDING_API_KEY=<your-api-key>
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=384
```
Note: If changing embedding models or dimensions on an existing database, reprocess existing documents (`POST /api/v1/documents/{id}/reprocess`) so vector spaces remain consistent.

## 4. Cloud Deployment (Provider-Independent)
ClientOps AI requires only standard container runtime + managed PostgreSQL 16 with `pgvector`:
- **Free/Low-Cost Evaluation Options:** Render / Railway / Fly.io container services + Neon or Supabase free-tier PostgreSQL with `pgvector` enabled (`CREATE EXTENSION IF NOT EXISTS vector;`).
- **Enterprise Cloud (AWS/GCP/Azure):** Deploy `backend` and `worker` images to ECS/Cloud Run/AKS, `frontend` static bundle to CDN/S3/CloudFront, and PostgreSQL to RDS/Cloud SQL with `pgvector`.

## 5. Rollback Strategy
1. Roll back container image tag to previous verified release digest.
2. If schema migration must be reverted:
   ```bash
   alembic downgrade -1
   ```
3. Restore PostgreSQL volume snapshot if destructive data changes occurred.
