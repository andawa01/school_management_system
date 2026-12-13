"""CSRF protection for cookie authentication.

The login response sets a readable csrf_token cookie. Every unsafe
request that carries an authentication cookie must send the same value
in the X-CSRF-Token header.
"""

import secrets

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings
from app.core.exceptions import PROBLEM_JSON

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
EXEMPT_PATHS = {f"{settings.API_V1_PREFIX}/auth/login"}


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
            return JSONResponse(
                status_code=403,
                content={
                    "type": "about:blank",
                    "title": "Forbidden",
                    "status": 403,
                    "detail": "The CSRF token is missing or does not match.",
                    "instance": request.url.path,
                },
                media_type=PROBLEM_JSON,
            )

        return await call_next(request)

    def _needs_check(self, request: Request) -> bool:
        if request.method in SAFE_METHODS:
            return False

        if request.url.path in EXEMPT_PATHS:
            return False

        has_auth_cookie = (
            settings.ACCESS_TOKEN_COOKIE_NAME in request.cookies
            or settings.REFRESH_TOKEN_COOKIE_NAME in request.cookies
        )

        return has_auth_cookie
