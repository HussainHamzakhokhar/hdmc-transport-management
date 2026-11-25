"""Structured request logging middleware."""
from __future__ import annotations

import json
import logging
import time
import uuid

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.live import bump_version, is_data_change

logger = logging.getLogger("hdmc.access")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        if is_data_change(request.method, request.url.path, response.status_code):
            # Tell open screens to refresh (see app/core/live.py).
            await run_in_threadpool(bump_version)
        log_entry = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }
        logger.info(json.dumps(log_entry))
        response.headers["X-Request-ID"] = request_id
        return response


# JSON-only API: nothing should ever be framed, sniffed into HTML, cached by a
# shared proxy, or allowed to load scripts.
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
_API_CSP = "default-src 'none'; frame-ancestors 'none'"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for k, v in _SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        path = request.url.path
        if not path.startswith(("/api/docs", "/api/redoc")):
            response.headers.setdefault("Content-Security-Policy", _API_CSP)
        if path.startswith("/api/v1/"):
            # Trips, money and personal details must not sit in any cache.
            response.headers.setdefault("Cache-Control", "no-store")
        if "server" in response.headers:
            del response.headers["server"]
        return response
