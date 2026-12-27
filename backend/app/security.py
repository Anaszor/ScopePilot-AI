"""API security middleware: OWASP headers, sliding-window rate limiting, body limits & audit log."""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from app.config import get_settings

logger = logging.getLogger("scopepilot.security")

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
_AUDIT_LOG: deque[dict[str, Any]] = deque(maxlen=250)
_RATE_BUCKETS: dict[str, deque[float]] = {}


def record_audit_event(
    action: str,
    actor: str,
    outcome: str = "allowed",
    resource: str = "",
    detail: str = "",
) -> None:
    """Append a structured security event to the in-memory ring buffer and server log."""
    entry = {
        "id": str(uuid4())[:8],
        "timestamp": datetime.now(UTC).isoformat(),
        "action": action,
        "actor": actor,
        "outcome": outcome,
        "resource": resource,
        "detail": detail[:240],
    }
    _AUDIT_LOG.appendleft(entry)
    log_level = logging.WARNING if outcome in {"denied", "rate_limited", "failed"} else logging.INFO
    logger.log(
        log_level,
        "SECURITY_AUDIT action=%s outcome=%s actor=%s resource=%s detail=%s",
        action,
        outcome,
        actor,
        resource,
        detail[:160],
    )


def list_audit_events(limit: int = 80) -> list[dict[str, Any]]:
    """Return newest security audit entries (Admin Console only)."""
    return list(_AUDIT_LOG)[: max(1, min(limit, 250))]


def reset_rate_limits() -> None:
    """Clear rate-limit buckets (used by automated test suites)."""
    _RATE_BUCKETS.clear()


def validate_resource_id(value: str, label: str = "resource_id") -> str:
    """Validate path/body resource IDs against path-traversal or injection payloads."""
    cleaned = value.strip()
    if not _SAFE_ID_RE.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} format.",
        )
    return cleaned


def safe_download_filename(filename: str) -> str:
    """Sanitize Content-Disposition filename against header injection."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", filename).strip("._")
    return cleaned[:120] or "scopepilot_export"


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "local")
    session_hdr = request.headers.get("x-client-session-key", "")[:16]
    return f"{ip}:{session_hdr}" if session_hdr else ip


class SecurityMiddleware(BaseHTTPMiddleware):
    """Applies OWASP response headers, request body limits, correlation IDs, and API rate limiting."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        request_id = request.headers.get("x-request-id") or str(uuid4())[:12]
        path = request.url.path

        # 1. Payload size guard on /api/* requests
        if path.startswith("/api/"):
            content_length = request.headers.get("content-length")
            if (
                content_length
                and content_length.isdigit()
                and int(content_length) > settings.max_request_body_bytes
            ):
                record_audit_event(
                    action="payload_too_large",
                    actor=_client_key(request),
                    outcome="denied",
                    resource=path,
                    detail=f"Content-Length {content_length} > {settings.max_request_body_bytes}",
                )
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"error": "payload_too_large", "detail": "Request body exceeds 256 KB limit."},
                    headers={"X-Request-ID": request_id},
                )

        # 2. Sliding-window rate limiting on /api/* (excludes health check)
        rate_remaining: int | None = None
        rate_limit: int | None = None
        if settings.rate_limit_enabled and path.startswith("/api/") and path != "/api/health":
            is_heavy = path in {"/api/chat", "/api/llm/test"}
            limit = settings.rate_limit_chat_per_min if is_heavy else settings.rate_limit_api_per_min
            bucket_name = f"{'heavy' if is_heavy else 'api'}:{_client_key(request)}"
            now = time.monotonic()
            window_start = now - 60.0
            bucket = _RATE_BUCKETS.setdefault(bucket_name, deque())
            while bucket and bucket[0] < window_start:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(60 - (now - bucket[0])))
                record_audit_event(
                    action="rate_limit",
                    actor=_client_key(request),
                    outcome="rate_limited",
                    resource=path,
                    detail=f"Exceeded {limit}/min",
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": "rate_limit_exceeded",
                        "detail": "Too many requests. Please wait a moment and try again.",
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(limit),
                        "X-RateLimit-Remaining": "0",
                        "X-Request-ID": request_id,
                    },
                )
            bucket.append(now)
            rate_limit = limit
            rate_remaining = max(0, limit - len(bucket))

        response = await call_next(request)

        # 3. OWASP Security Headers on every response
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        proto = request.headers.get("x-forwarded-proto", request.url.scheme)
        if proto == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store, max-age=0")
            response.headers.setdefault("Pragma", "no-cache")
            if rate_limit is not None and rate_remaining is not None:
                response.headers["X-RateLimit-Limit"] = str(rate_limit)
                response.headers["X-RateLimit-Remaining"] = str(rate_remaining)

        return response
