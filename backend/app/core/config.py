"""Centralized application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated via Pydantic v2."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ClientOps AI"
    app_env: str = "development"
    app_debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000,http://localhost:3001"

    # Security & JWT
    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-in-production-min-32-chars",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    rate_limit_requests_per_minute: int = 120
    webhook_default_secret: str = "dev-webhook-hmac-secret-change-me"

    # Database
    database_url: str = (
        "postgresql+psycopg://clientops:clientops_dev_password@postgres:5432/clientops_ai"
    )

    # AI / LLM Providers
    ai_provider_mode: str = "demo"  # "demo" | "openai_compatible"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.1
    llm_timeout_seconds: int = 30

    # Embeddings
    embedding_provider_mode: str = "demo_hash"  # "demo_hash" | "openai_compatible"
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 384

    # Ingestion & RAG
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 20
    default_chunk_size: int = 800
    default_chunk_overlap: int = 120
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.20
    worker_poll_interval_seconds: int = 3
    worker_max_retries: int = 3

    # External Integrations
    commerce_adapter_mode: str = "novaretail_demo"
    external_api_timeout_seconds: int = 10
    external_api_max_retries: int = 3

    # Observability
    enable_metrics: bool = True
    enable_otel: bool = False
    otel_service_name: str = "clientops-ai-backend"

    @field_validator("cors_origins")
    @classmethod
    def validate_cors(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
