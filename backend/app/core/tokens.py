from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from jwt import InvalidTokenError

from app.core.config import settings


def create_access_token(
    user_id: str,
    session_id: str,
) -> str:
    """Create a short-lived JWT access token."""

    now = datetime.now(UTC)

    payload = {
        "sub": user_id,
        "sid": session_id,
        "jti": str(uuid4()),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_mfa_challenge_token(user_id: str, purpose: str) -> str:
    """Create a short-lived token for one MFA step.

    The purpose is "mfa" after a password check, or "enrollment" when
    the account must set up MFA before it can sign in.
    """

    now = datetime.now(UTC)

    payload = {
        "sub": user_id,
        "jti": str(uuid4()),
        "type": "mfa_challenge",
        "purpose": purpose,
        "iat": now,
        "exp": now + timedelta(minutes=settings.MFA_CHALLENGE_EXPIRE_MINUTES),
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_mfa_challenge_token(token: str) -> dict | None:
    """Validate an MFA challenge token and return its claims."""

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "require": ["sub", "jti", "iat", "exp"],
            },
        )

        if payload.get("type") != "mfa_challenge":
            return None

        return payload

    except InvalidTokenError:
        return None


def decode_access_token(token: str) -> dict | None:
    """Validate and decode an access token."""

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "require": ["sub", "sid", "jti", "iat", "exp"],
            },
        )

        if payload.get("type") != "access":
            return None

        return payload

    except InvalidTokenError:
        return None
