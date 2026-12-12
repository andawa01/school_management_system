"""Helpers for the authentication cookies.

The access and refresh tokens are HttpOnly. The CSRF token is readable
by JavaScript, because the frontend must send it back in a header.
"""

from typing import Literal, cast

from fastapi import Response

from app.core.config import settings

REFRESH_COOKIE_PATH = f"{settings.API_V1_PREFIX}/auth"

SameSite = Literal["lax", "strict", "none"]


def _same_site() -> SameSite:
    return cast(SameSite, settings.COOKIE_SAMESITE.lower())


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    secure = settings.COOKIE_SECURE
    same_site = _same_site()

    response.set_cookie(
        key=settings.ACCESS_TOKEN_COOKIE_NAME,
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        httponly=True,
        secure=secure,
        samesite=same_site,
    )
    response.set_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite=same_site,
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/",
        httponly=False,
        secure=secure,
        samesite=same_site,
    )


def clear_auth_cookies(response: Response) -> None:
    secure = settings.COOKIE_SECURE
    same_site = _same_site()

    response.delete_cookie(
        settings.ACCESS_TOKEN_COOKIE_NAME,
        path="/",
        secure=secure,
        httponly=True,
        samesite=same_site,
    )
    response.delete_cookie(
        settings.REFRESH_TOKEN_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=secure,
        httponly=True,
        samesite=same_site,
    )
    response.delete_cookie(
        settings.CSRF_COOKIE_NAME,
        path="/",
        secure=secure,
        samesite=same_site,
    )
