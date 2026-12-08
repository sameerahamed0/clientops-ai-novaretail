# Storefront Deployment Guide

## Docker Compose (Full Stack)
`docker-compose.yml` runs 5 services together:
1. `postgres` (`pgvector/pgvector:pg16`)
2. `backend` (FastAPI + Alembic `upgrade head` + `seed_novaretail.py`, port `8000`)
3. `worker` (Document ingestion background worker)
4. `frontend` (ClientOps AI Admin Dashboard, port `3000`)
5. `storefront` (NovaRetail Liquid Commerce Storefront, port `3001`)

Start all services:
```bash
cp .env.example .env
docker compose up -d --build
```

- **NovaRetail Storefront:** http://localhost:3001
- **ClientOps AI Admin Dashboard:** http://localhost:3000
- **Backend API:** http://localhost:8000/docs

## Standalone Local Development
```bash
# Terminal 1 (Backend)
cd backend && uvicorn app.main:app --reload --port 8000

# Terminal 2 (Storefront)
cd novaretail-storefront && npm install && npm run dev
```
