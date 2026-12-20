"""Request safety middleware.

CSRF protection for cookie authentication: the login response sets a
readable csrf_token cookie. Every unsafe request that carries an
authentication cookie must send the same value in the X-CSRF-Token
header. A browser Origin or Referer header, when present, must also be
on the CORS allowlist.

The other middleware adds security response headers, a request ID and
one structured access log line per request. Request bodies and query
strings are never logged.
"""

import logging
import re
import secrets
import time
import uuid
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings
from app.core.exceptions import PROBLEM_JSON

logger = logging.getLogger(__name__)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# These endpoints do not depend on an auth cookie. The login and MFA
# challenge endpoints carry their proof in the request body. Password
# reset is open to users without a session.
EXEMPT_PATHS = {
    f"{settings.API_V1_PREFIX}/auth/login",
    f"{settings.API_V1_PREFIX}/auth/mfa/verify",
}
EXEMPT_PREFIXES = (f"{settings.API_V1_PREFIX}/auth/password-reset/",)

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if not self._needs_check(request):
            return await call_next(request)

        cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
        header_token = request.headers.get(settings.CSRF_HEADER_NAME)

        if (
            not cookie_token
            or not header_token
            or not secrets.compare_digest(cookie_token, header_token)
        ):
            return _forbidden(request, "The CSRF token is missing or does not match.")

        if not self._request_origin_is_allowed(request):
            return _forbidden(request, "The request origin is not allowed.")

        return await call_next(request)

    def _needs_check(self, request: Request) -> bool:
        if request.method in SAFE_METHODS:
            return False

        path = request.url.path

        if path in EXEMPT_PATHS:
            return False

        if path.startswith(EXEMPT_PREFIXES):
            return False

        has_auth_cookie = (
            settings.ACCESS_TOKEN_COOKIE_NAME in request.cookies
            or settings.REFRESH_TOKEN_COOKIE_NAME in request.cookies
        )

        return has_auth_cookie

    def _request_origin_is_allowed(self, request: Request) -> bool:
        allowed = {origin.rstrip("/") for origin in settings.cors_origin_list}
        origin = request.headers.get("origin")

        if origin is not None:
            return origin.rstrip("/") in allowed

        referer = request.headers.get("referer")

        if referer:
            parsed = urlparse(referer)
            referer_origin = f"{parsed.scheme}://{parsed.netloc}"
            return referer_origin in allowed

        # Non-browser clients may omit both headers. The CSRF double-submit
        # check still applies to them.
        return True


def _forbidden(request: Request, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "type": "about:blank",
            "title": "Forbidden",
            "status": 403,
            "detail": detail,
            "instance": request.url.path,
        },
        media_type=PROBLEM_JSON,
    )


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Add security headers, a request ID and one access log line."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if _REQUEST_ID_RE.match(incoming) else str(uuid.uuid4())
        started = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )

        # Swagger and ReDoc load assets from a CDN, so keep their CSP open.
        if not (
            request.url.path.startswith("/docs")
            or request.url.path.startswith("/redoc")
            or request.url.path == "/openapi.json"
        ):
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'"
            )

        if settings.COOKIE_SECURE or request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        logger.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )

        return response
