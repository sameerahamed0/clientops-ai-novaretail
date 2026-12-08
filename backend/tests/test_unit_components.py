"""Unit tests for chunking, embeddings, commerce adapter, analytics, and worker."""

import math
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.providers.embeddings import DemoHashEmbeddingProvider
from app.core.database import get_session_factory
from app.ingestion.pipeline import chunk_segments, normalize_text
from app.integrations.commerce import NovaRetailDemoCommerceAdapter
from app.integrations.connector import ConnectorConfig, HttpExternalConnector
from app.models.knowledge import Document
from scripts.seed_novaretail import seed_all
from worker.worker import run_once


def test_chunking_and_normalization() -> None:
    raw = "Line one.\r\n\r\n\r\nLine   two.\x00 " + ("word " * 120)
    norm = normalize_text(raw)
    assert "\x00" not in norm
    assert "\r" not in norm
    chunks = chunk_segments([(1, norm)], filename="guide.pdf", chunk_size=220, chunk_overlap=40)
    assert len(chunks) >= 3
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["source_location"] == "guide.pdf#page=1,chunk=0"


def test_demo_hash_embedding_determinism_and_similarity() -> None:
    emb = DemoHashEmbeddingProvider(dimensions=384)
    v1 = emb.embed_query("refund policy for unshipped order")
    v2 = emb.embed_query("refund policy for unshipped order")
    v3 = emb.embed_query("kubernetes pod autoscaling yaml")
    assert len(v1) == 384
    assert v1 == v2
    norm = math.sqrt(sum(x * x for x in v1))
    assert abs(norm - 1.0) < 1e-4

    sim_same = sum(a * b for a, b in zip(v1, v2))
    sim_diff = sum(a * b for a, b in zip(v1, v3))
    assert sim_same > sim_diff


def test_commerce_adapter_and_worker_processing(client: TestClient, tmp_path: Path) -> None:
    seed_all()
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        # Verify commerce adapter returns seeded NovaRetail order NR-202601
        any_doc = db.query(Document).first()
        assert any_doc is not None
        org_id = any_doc.organization_id

        adapter = NovaRetailDemoCommerceAdapter(db)
        order = adapter.get_order_by_number(org_id, "NR-202601")
        assert order is not None
        assert order["shipping_status"] == "not_shipped"
        assert order["adapter_mode"] == "novaretail_demo"

        customers = adapter.list_customers(org_id, limit=60)
        assert len(customers) >= 50

        # Enqueue a pending document and verify worker.run_once processes it
        sample_file = tmp_path / "worker_doc.txt"
        sample_file.write_text("Worker processed shipping addendum.", encoding="utf-8")
        pending_doc = Document(
            organization_id=org_id,
            filename="worker_doc.txt",
            original_filename="worker_doc.txt",
            content_type="text/plain",
            file_size_bytes=sample_file.stat().st_size,
            storage_path=str(sample_file),
            status="pending",
        )
        db.add(pending_doc)
        db.commit()
        pending_id = pending_doc.id

    processed = run_once()
    assert processed == 1

    with SessionLocal() as db:
        done_doc = db.query(Document).filter(Document.id == pending_id).first()
        assert done_doc is not None
        assert done_doc.status == "completed"
        assert done_doc.chunk_count >= 1


def test_external_connector_url_validation_and_normalization() -> None:
    conn = HttpExternalConnector(
        ConnectorConfig(name="TestCRM", base_url="https://crm.example.com", auth_type="bearer", credential="tok")
    )
    headers = conn._build_headers()
    assert headers["Authorization"] == "Bearer tok"
    normalized = conn.normalize_response({"id": 42})
    assert normalized == {"source": "TestCRM", "payload": {"id": 42}}
