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
