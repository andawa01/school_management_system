import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
)
from app.models.identity import User
from app.models.security import RefreshToken, UserSession


@dataclass
class RefreshTokenRotationResult:
    status: Literal["rotated", "invalid", "reuse_detected"]
    user_session: UserSession | None = None
    raw_refresh_token: str | None = None


def session_is_usable(user_session: UserSession, now: datetime) -> bool:
    """Report whether a session may still be used."""

    return user_session.revoked_at is None and user_session.expires_at > now


def session_expired_by_inactivity(user_session: UserSession, now: datetime) -> bool:
    """Report whether the session passed its inactivity limit."""

    inactivity = timedelta(minutes=settings.SESSION_INACTIVITY_MINUTES)
    return now - user_session.last_activity_at > inactivity


async def revoke_session(
    db: AsyncSession,
    user_session: UserSession,
    reason: str,
) -> None:
    """Revoke one session and its refresh tokens.

    The caller commits the transaction.
    """

    now = datetime.now(UTC)

    if user_session.revoked_at is None:
        user_session.revoked_at = now
        user_session.revocation_reason = reason

    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.session_id == user_session.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
        .execution_options(synchronize_session=False)
    )

    await db.flush()


async def revoke_user_sessions(
    db: AsyncSession,
    user_id: uuid.UUID,
    reason: str,
) -> int:
    """Revoke every open session of a user. Returns the number revoked.

    The caller commits the transaction.
    """

    sessions = (
        await db.execute(
            select(UserSession).where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
            )
        )
    ).scalars()

    revoked = 0
    for user_session in sessions:
        await revoke_session(db, user_session, reason)
        revoked += 1

    return revoked


async def create_session_with_refresh_token(
    db: AsyncSession,
    user_id: uuid.UUID,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[UserSession, str]:
    """Create a user session and its initial refresh token."""

    now = datetime.now(UTC)

    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    raw_refresh_token = generate_refresh_token()

    user_session = UserSession(
        user_id=user_id,
        ip_address=ip_address,
        user_agent=user_agent,
        last_activity_at=now,
        expires_at=expires_at,
    )

    db.add(user_session)
    await db.flush()

    refresh_token = RefreshToken(
        session_id=user_session.id,
        token_hash=hash_refresh_token(raw_refresh_token),
        expires_at=expires_at,
    )

    db.add(refresh_token)
    await db.flush()

    return user_session, raw_refresh_token


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh_token: str,
) -> RefreshTokenRotationResult:
    """
    Validate and rotate a refresh token.

    The caller is responsible for committing the transaction.
    In particular, reuse detection must be committed so that
    session revocation is persisted.
    """

    now = datetime.now(UTC)
    token_hash = hash_refresh_token(raw_refresh_token)

    # Lock the token and its session to prevent concurrent rotation.
    result = await db.execute(
        select(RefreshToken, UserSession, User.is_active)
        .join(
            UserSession,
            RefreshToken.session_id == UserSession.id,
        )
        .join(
            User,
            UserSession.user_id == User.id,
        )
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update(of=(RefreshToken, UserSession))
    )

    record = result.one_or_none()

    if record is None:
        return RefreshTokenRotationResult(status="invalid")

    refresh_token, user_session, user_is_active = record

    # Reject sessions that are already revoked or belong to
    # inactive users.
    if user_session.revoked_at is not None or not user_is_active:
        return RefreshTokenRotationResult(status="invalid")

    # Reuse of a previously consumed token is a security event.
    if refresh_token.used_at is not None:
        user_session.revoked_at = now
        user_session.revocation_reason = "refresh_token_reuse"

        # Revoke every refresh token belonging to this session.
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.session_id == user_session.id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
            .execution_options(synchronize_session=False)
        )

        refresh_token.revoked_at = now

        # Do not raise here. The caller must commit this revocation.
        return RefreshTokenRotationResult(
            status="reuse_detected",
            user_session=user_session,
        )

    # Reject revoked or expired tokens and expired sessions.
    if (
        refresh_token.revoked_at is not None
        or refresh_token.expires_at <= now
        or user_session.expires_at <= now
    ):
        return RefreshTokenRotationResult(status="invalid")

    # Generate the replacement token.
    new_raw_token = generate_refresh_token()

    new_refresh_token = RefreshToken(
        session_id=user_session.id,
        token_hash=hash_refresh_token(new_raw_token),
        expires_at=user_session.expires_at,
    )

    # Mark the old token as consumed.
    refresh_token.used_at = now

    db.add(new_refresh_token)
    await db.flush()

    # Link the old token to its replacement.
    refresh_token.replaced_by_id = new_refresh_token.id

    user_session.last_activity_at = now

    await db.flush()

    return RefreshTokenRotationResult(
        status="rotated",
        user_session=user_session,
        raw_refresh_token=new_raw_token,
    )
