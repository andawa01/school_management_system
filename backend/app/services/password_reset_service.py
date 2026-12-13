"""Password reset with hashed, single-use, expiring tokens.

The caller commits the transaction.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError
from app.core.security import hash_password
from app.models.identity import User
from app.models.security import PasswordResetToken
from app.services import identity_service, session_service


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


async def create_reset_token(db: AsyncSession, user: User) -> str:
    """Create one reset token and return it in plain form, once."""

    now = datetime.now(UTC)

    # Older unused tokens stop working.
    await db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )

    raw_token = secrets.token_urlsafe(32)

    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now
            + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
        )
    )
    await db.flush()

    return raw_token


async def reset_password(
    db: AsyncSession,
    *,
    raw_token: str,
    new_password: str,
) -> User:
    """Set a new password and end every session of the user."""

    now = datetime.now(UTC)

    token = await db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_reset_token(raw_token))
        .with_for_update()
    )

    if token is None or token.used_at is not None or token.expires_at <= now:
        raise BadRequestError("The password reset token is not valid.")

    identity_service.validate_password(new_password)

    user = await db.get(User, token.user_id)

    if user is None or not user.is_active:
        raise BadRequestError("The password reset token is not valid.")

    user.password_hash = hash_password(new_password)
    token.used_at = now

    await session_service.revoke_user_sessions(db, user.id, "password_reset")
    await db.flush()

    return user
