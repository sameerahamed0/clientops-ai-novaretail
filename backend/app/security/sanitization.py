"""Input sanitization, upload validation, prompt-injection defense, and rate limiting."""

import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import HTTPException, Request, status

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"execute\s+(shell|sql|arbitrary)\s+command", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s*key|secret)", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
]


def sanitize_filename(filename: str) -> str:
    """Strip path traversal components and unsafe characters from uploaded filenames."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    if not cleaned:
        cleaned = "document"
    return cleaned[:180]


def validate_upload_file(filename: str, size_bytes: int, max_size_bytes: int) -> str:
    """Validate extension and file size; return normalized lowercase extension."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if size_bytes <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )
    if size_bytes > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB",
        )
    return ext


def contains_prompt_injection(text: str) -> bool:
    """Detect common instruction-hijacking patterns inside untrusted text."""
    return any(p.search(text) for p in _INJECTION_PATTERNS)


def sanitize_retrieved_context(text: str) -> tuple[str, bool]:
    """Neutralize prompt-injection directives found in retrieved knowledge chunks."""
    flagged = contains_prompt_injection(text)
    if not flagged:
        return text, False
    sanitized = text
    for pattern in _INJECTION_PATTERNS:
        sanitized = pattern.sub("[FILTERED_UNTRUSTED_DIRECTIVE]", sanitized)
    return sanitized, True


class SlidingWindowRateLimiter:
    """Simple in-memory sliding-window rate limiter per client IP."""

    def __init__(self, requests_per_minute: int = 120) -> None:
        self.requests_per_minute = requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        if self.requests_per_minute <= 0:
            return
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._hits[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.requests_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry shortly.",
            )
        bucket.append(now)
