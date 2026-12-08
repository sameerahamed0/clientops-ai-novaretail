"""Embedding provider abstraction supporting semantic hash demo and OpenAI-compatible APIs."""

import hashlib
import math
import re
from abc import ABC, abstractmethod

from openai import OpenAI

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class BaseEmbeddingProvider(ABC):
    """Abstract interface for text embedding generation."""

    dimensions: int

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized embedding vectors for a batch of texts."""

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


class DemoHashEmbeddingProvider(BaseEmbeddingProvider):
    """Deterministic local feature-hashing embedder (384-d) for offline/demo operation."""

    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            vec[0] = 1.0
            return vec

        # Unigrams + bigrams + character 4-grams for resilient lexical-semantic similarity
        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"u:{tok}", 1.5))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i:i+4]}", 0.5))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.2))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            vec[0] = 1.0
            return vec
        return [round(v / norm, 6) for v in vec]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class OpenAICompatibleEmbeddingProvider(BaseEmbeddingProvider):
    """Calls an OpenAI-compatible /v1/embeddings endpoint."""

    def __init__(self, api_key: str, base_url: str, model: str, dimensions: int = 384) -> None:
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=30)
        self.model = model
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self.client.embeddings.create(
            model=self.model,
            input=texts,
            dimensions=self.dimensions,
        )
        return [item.embedding for item in resp.data]


def get_embedding_provider() -> BaseEmbeddingProvider:
    """Factory returning configured embedding provider with safe fallback."""
    settings = get_settings()
    api_key = settings.embedding_api_key.strip() or settings.llm_api_key.strip()
    if settings.embedding_provider_mode == "openai_compatible" and api_key:
        return OpenAICompatibleEmbeddingProvider(
            api_key=api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
        )
    if settings.embedding_provider_mode == "openai_compatible" and not api_key:
        logger.warning(
            "EMBEDDING_PROVIDER_MODE=openai_compatible without API key; using DemoHashEmbeddingProvider"
        )
    return DemoHashEmbeddingProvider(dimensions=settings.embedding_dimensions)
