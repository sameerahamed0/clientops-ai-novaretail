"""LLM provider abstraction supporting Demo mode and OpenAI-compatible APIs."""

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LLMResult:
    content: str
    provider_mode: str
    model_name: str
    latency_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    is_demo: bool = False


class BaseLLMProvider(ABC):
    """Abstract interface for chat/completion providers."""

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        """Generate a completion from system and user prompts."""


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    """Calls any OpenAI-compatible /v1/chat/completions endpoint."""

    def __init__(self, api_key: str, base_url: str, model: str, timeout: int = 30) -> None:
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        self.model = model

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        settings = get_settings()
        t0 = time.perf_counter()
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature if temperature is not None else settings.llm_temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self.client.chat.completions.create(**kwargs)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        content = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        return LLMResult(
            content=content,
            provider_mode="openai_compatible",
            model_name=self.model,
            latency_ms=latency_ms,
            prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
            completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
            is_demo=False,
        )


class DemoLLMProvider(BaseLLMProvider):
    """Deterministic offline demo adapter; never masquerades as real model inference."""

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        t0 = time.perf_counter()
        if json_mode:
            payload = self._structured_demo_response(user_prompt)
            content = json.dumps(payload)
        else:
            content = (
                "[Demo AI Adapter — no live LLM API key configured]\n\n"
                + self._extract_grounded_summary(user_prompt)
            )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return LLMResult(
            content=content,
            provider_mode="demo",
            model_name="clientops-demo-adapter-v1",
            latency_ms=latency_ms,
            prompt_tokens=None,
            completion_tokens=None,
            is_demo=True,
        )

    @staticmethod
    def _extract_grounded_summary(prompt: str) -> str:
        lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
        return "\n".join(lines[:6])

    @staticmethod
    def _structured_demo_response(prompt: str) -> dict[str, Any]:
        lower = prompt.lower()
        category = "General Queries"
        if any(w in lower for w in ("refund", "money back", "return", "reimburse")):
            category = "Refunds"
        elif any(w in lower for w in ("ship", "delivery", "tracking", "carrier", "arrived")):
            category = "Shipping"
        elif any(w in lower for w in ("charge", "card", "invoice", "payment", "declined")):
            category = "Payments"
        elif any(w in lower for w in ("order", "cancel", "item missing", "wrong item")):
            category = "Order Issues"
        elif any(w in lower for w in ("login", "error", "bug", "crash", "website", "app")):
            category = "Technical Issues"
        elif any(w in lower for w in ("warranty", "spec", "size", "material", "product")):
            category = "Product Information"

        priority = "medium"
        if any(w in lower for w in ("urgent", "immediately", "asap", "fraud", "double charged")):
            priority = "urgent"
        elif any(w in lower for w in ("broken", "damaged", "delay", "still waiting", "cancel")):
            priority = "high"
        elif any(w in lower for w in ("question", "curious", "wondering")):
            priority = "low"

        sentiment = "neutral"
        if any(w in lower for w in ("furious", "unacceptable", "terrible", "worst", "angry")):
            sentiment = "angry"
        elif any(w in lower for w in ("frustrated", "disappointed", "still waiting", "delay")):
            sentiment = "frustrated"
        elif any(w in lower for w in ("thanks", "love", "great", "appreciate")):
            sentiment = "positive"

        order_match = re.search(r"\b(NR-\d+|ORD-\d+|#\d{4,})\b", prompt, re.IGNORECASE)
        entities = {"order_numbers": [order_match.group(1).upper()] if order_match else []}
        return {
            "category": category,
            "priority": priority,
            "sentiment": sentiment,
            "entities": entities,
        }


def get_llm_provider() -> BaseLLMProvider:
    """Factory returning configured LLM provider, falling back safely to Demo mode."""
    settings = get_settings()
    if settings.ai_provider_mode == "openai_compatible" and settings.llm_api_key.strip():
        return OpenAICompatibleLLMProvider(
            api_key=settings.llm_api_key.strip(),
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    if settings.ai_provider_mode == "openai_compatible" and not settings.llm_api_key.strip():
        logger.warning("AI_PROVIDER_MODE=openai_compatible without LLM_API_KEY; using DemoLLMProvider")
    return DemoLLMProvider()
