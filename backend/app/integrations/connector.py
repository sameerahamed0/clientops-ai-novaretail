"""Reusable External API Connector framework with retries, timeouts, and normalization."""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.monitoring.telemetry import INTEGRATION_CALLS_TOTAL

logger = get_logger(__name__)


@dataclass
class ConnectorConfig:
    name: str
    base_url: str
    auth_type: str = "none"  # none | bearer | api_key_header
    auth_header_name: str = "Authorization"
    credential: str = ""
    timeout_seconds: int = 10
    max_retries: int = 3


class BaseExternalConnector(ABC):
    """Abstract base for external CRM / Helpdesk / Commerce API connectors."""

    @abstractmethod
    def health_check(self) -> dict[str, Any]:
        """Verify connector reachability and return normalized status."""

    @abstractmethod
    def normalize_response(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Normalize external payload into ClientOps canonical shape."""


class HttpExternalConnector(BaseExternalConnector):
    """HTTP connector with request validation, timeout handling, and exponential backoff."""

    def __init__(self, config: ConnectorConfig) -> None:
        if config.base_url and not config.base_url.startswith(("http://", "https://")):
            raise ValueError("Connector base_url must start with http:// or https://")
        self.config = config

    def _build_headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "ClientOpsAI/1.0"}
        if self.config.auth_type == "bearer" and self.config.credential:
            headers[self.config.auth_header_name] = f"Bearer {self.config.credential}"
        elif self.config.auth_type == "api_key_header" and self.config.credential:
            headers[self.config.auth_header_name] = self.config.credential
        return headers

    def request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        settings = get_settings()
        timeout = self.config.timeout_seconds or settings.external_api_timeout_seconds
        retries = max(1, self.config.max_retries or settings.external_api_max_retries)
        url = f"{self.config.base_url.rstrip('/')}/{path.lstrip('/')}"
        last_exc: Exception | None = None

        for attempt in range(1, retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.request(
                        method=method.upper(),
                        url=url,
                        headers=self._build_headers(),
                        params=params,
                        json=json_body,
                    )
                    resp.raise_for_status()
                    INTEGRATION_CALLS_TOTAL.labels(adapter=self.config.name, status="success").inc()
                    data = resp.json()
                    return self.normalize_response(data if isinstance(data, dict) else {"data": data})
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "External connector request failed (attempt %d/%d) for %s: %s",
                    attempt,
                    retries,
                    self.config.name,
                    type(exc).__name__,
                )
                if attempt < retries:
                    time.sleep(min(2.0, 0.25 * (2 ** (attempt - 1))))

        INTEGRATION_CALLS_TOTAL.labels(adapter=self.config.name, status="failed").inc()
        raise RuntimeError(f"Connector '{self.config.name}' failed after {retries} attempts: {last_exc}")

    def health_check(self) -> dict[str, Any]:
        if not self.config.base_url:
            return {"status": "unconfigured", "adapter": self.config.name}
        try:
            res = self.request_json("GET", "/health")
            return {"status": "healthy", "adapter": self.config.name, "details": res}
        except Exception as exc:
            return {"status": "degraded", "adapter": self.config.name, "error": str(exc)}

    def normalize_response(self, raw: dict[str, Any]) -> dict[str, Any]:
        return {"source": self.config.name, "payload": raw}
