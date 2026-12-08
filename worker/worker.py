"""Background document ingestion worker polling PostgreSQL for pending documents."""

import signal
import sys
import time
from pathlib import Path

# Allow running from /app or repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging, get_logger
from app.ingestion.pipeline import process_document
from app.models.knowledge import Document, DocumentStatus

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger("clientops.worker")

_RUNNING = True


def _handle_signal(signum, _frame):
    global _RUNNING
    logger.info("Worker received signal %s, shutting down gracefully", signum)
    _RUNNING = False


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def run_once() -> int:
    """Process pending or retryable failed documents once; return processed count."""
    SessionLocal = get_session_factory()
    processed = 0
    with SessionLocal() as db:
        docs = (
            db.query(Document)
            .filter(
                (Document.status == DocumentStatus.PENDING.value)
                | (
                    (Document.status == DocumentStatus.FAILED.value)
                    & (Document.retry_count < settings.worker_max_retries)
                )
            )
            .order_by(Document.created_at.asc())
            .limit(10)
            .all()
        )
        for doc in docs:
            process_document(db, doc.id)
            processed += 1
    return processed


def main() -> None:
    logger.info(
        "ClientOps AI Ingestion Worker started (poll_interval=%ss, max_retries=%s)",
        settings.worker_poll_interval_seconds,
        settings.worker_max_retries,
    )
    while _RUNNING:
        try:
            count = run_once()
            if count > 0:
                logger.info("Worker processed %d document(s)", count)
        except Exception as exc:
            logger.error("Worker polling error: %s", exc)
        time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    main()
