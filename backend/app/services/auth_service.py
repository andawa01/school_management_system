"""Password login, login throttling and user payloads."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import TooManyRequestsError, UnauthorizedError
from app.core.security import verify_password
from app.core.tokens import create_access_token, create_mfa_challenge_token
from app.models.identity import (
    Permission,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
)
from app.models.security import LoginAttempt, UserSession
from app.services import identity_service, mfa_service, session_service

LoginStatus = Literal["authenticated", "mfa_required", "mfa_enrollment_required"]


@dataclass
class LoginResult:
    status: LoginStatus
    user: User
    user_session: UserSession | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    csrf_token: str | None = None
    challenge_token: str | None = None


async def record_login_attempt(
    db: AsyncSession,
    *,
    email: str,
    ip_address: str | None,
    successful: bool,
) -> None:
    db.add(
        LoginAttempt(
            email=email.strip().lower(),
            ip_address=ip_address,
            successful=successful,
        )
    )
    await db.flush()


async def recent_failed_attempts(db: AsyncSession, email: str) -> int:
    since = datetime.now(UTC) - timedelta(minutes=settings.LOGIN_FAILURE_WINDOW_MINUTES)

    count = await db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.email == email.strip().lower(),
            LoginAttempt.successful.is_(False),
            LoginAttempt.attempted_at >= since,
        )
    )

    return int(count or 0)


async def recent_failed_attempts_by_ip(
    db: AsyncSession,
    ip_address: str,
) -> int:
    since = datetime.now(UTC) - timedelta(minutes=settings.LOGIN_FAILURE_WINDOW_MINUTES)

    count = await db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.ip_address == ip_address,
            LoginAttempt.successful.is_(False),
            LoginAttempt.attempted_at >= since,
        )
    )

    return int(count or 0)


async def login(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> LoginResult:
    """Check the credentials and open a session.

    The caller commits the transaction.
    """

    if await recent_failed_attempts(db, email) >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
        raise TooManyRequestsError(
            "Too many failed login attempts. Try again later.",
        )

    if (
        ip_address
        and await recent_failed_attempts_by_ip(db, ip_address)
        >= settings.LOGIN_MAX_FAILED_ATTEMPTS_PER_IP
    ):
        raise TooManyRequestsError(
            "Too many failed login attempts from this address. Try again later.",
        )

    user = await identity_service.find_user_by_email(db, email)

    if user is None or not user.is_active:
        await record_login_attempt(
            db,
            email=email,
            ip_address=ip_address,
            successful=False,
        )
        raise UnauthorizedError("Invalid email or password.")

    if not verify_password(password, user.password_hash):
        await record_login_attempt(
            db,
            email=email,
            ip_address=ip_address,
            successful=False,
        )
        raise UnauthorizedError("Invalid email or password.")

    await record_login_attempt(
        db,
        email=email,
        ip_address=ip_address,
        successful=True,
    )

    if await mfa_service.has_enabled_mfa(db, user.id):
        return LoginResult(
            status="mfa_required",
            user=user,
            challenge_token=create_mfa_challenge_token(
                str(user.id),
                mfa_service.CHALLENGE_PURPOSE_MFA,
            ),
        )

    roles, _ = await user_roles_and_permissions(db, user.id)

    if any(role in settings.mfa_required_role_list for role in roles):
        return LoginResult(
            status="mfa_enrollment_required",
            user=user,
            challenge_token=create_mfa_challenge_token(
                str(user.id),
                mfa_service.CHALLENGE_PURPOSE_ENROLLMENT,
            ),
        )

    return await complete_login(
        db,
        user,
        ip_address=ip_address,
        user_agent=user_agent,
    )


async def complete_login(
    db: AsyncSession,
    user: User,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> LoginResult:
    """Open a session after every authentication step has passed."""

    user_session, refresh_token = (
        await session_service.create_session_with_refresh_token(
            db,
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )

    user.last_login_at = datetime.now(UTC)

    return LoginResult(
        status="authenticated",
        user=user,
        user_session=user_session,
        access_token=create_access_token(str(user.id), str(user_session.id)),
        refresh_token=refresh_token,
        csrf_token=secrets.token_urlsafe(32),
    )


async def user_roles_and_permissions(
    db: AsyncSession,
    user_id: object,
) -> tuple[list[str], list[str]]:
    role_rows = await db.execute(
        select(Role.name)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(UserRoleAssignment.user_id == user_id)
    )
    roles = sorted(role_rows.scalars())

    permission_rows = await db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(
            UserRoleAssignment,
            UserRoleAssignment.role_id == RolePermission.role_id,
        )
        .where(UserRoleAssignment.user_id == user_id)
        .distinct()
    )
    permissions = sorted(permission_rows.scalars())

    return roles, permissions
