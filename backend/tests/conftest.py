"""Shared pytest fixtures for ClientOps AI backend tests."""

import os
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

# Configure deterministic test environment before importing app modules
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-minimum-32-characters-long"
os.environ["AI_PROVIDER_MODE"] = "demo"
os.environ["EMBEDDING_PROVIDER_MODE"] = "demo_hash"
os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "0"

from app.core.config import get_settings
from app.core.database import Base, get_engine, reset_engine
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide an isolated FastAPI TestClient backed by a fresh SQLite DB and upload dir."""
    db_file = tmp_path / "test_clientops.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    get_settings.cache_clear()

    reset_engine(os.environ["DATABASE_URL"])
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    with TestClient(app) as tc:
        yield tc

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register_org_user(
    client: TestClient,
    *,
    email: str,
    password: str = "StrongPass!123",
    full_name: str = "Org Admin",
    org_name: str,
    org_slug: str,
) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "organization_name": org_name,
            "organization_slug": org_slug,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
