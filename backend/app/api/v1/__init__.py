"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1 import (
    agents,
    analytics,
    auth,
    documents,
    integrations,
    monitoring,
    organizations,
    rag,
    storefront,
    tickets,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(organizations.router)
api_v1_router.include_router(documents.router)
api_v1_router.include_router(rag.router)
api_v1_router.include_router(tickets.router)
api_v1_router.include_router(agents.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(integrations.router)
api_v1_router.include_router(monitoring.router)
api_v1_router.include_router(storefront.router)
