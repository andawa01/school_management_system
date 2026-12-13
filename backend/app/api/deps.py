"""Authentication and authorization dependencies."""

import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.tokens import decode_access_token
from app.models.identity import User
from app.models.security import UserSession
from app.services import auth_service, session_service


@dataclass
class AuthContext:
    user: User
    user_session: UserSession
    roles: list[str]
    permissions: list[str]


async def get_auth_context(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthContext:
    """Load the user and session behind the access token cookie."""

    token = request.cookies.get(settings.ACCESS_TOKEN_COOKIE_NAME)

    if not token:
        raise UnauthorizedError("Authentication required.")

    payload = decode_access_token(token)

    if payload is None:
        raise UnauthorizedError("The access token is not valid.")

    try:
        session_id = uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError):
        raise UnauthorizedError("The access token is not valid.") from None

    user_session = await db.get(UserSession, session_id)
    now = datetime.now(UTC)

    if user_session is None or not session_service.session_is_usable(user_session, now):
        raise UnauthorizedError("The session is no longer valid.")

    if session_service.session_expired_by_inactivity(user_session, now):
        await session_service.revoke_session(db, user_session, "inactivity")
        await db.commit()
        raise UnauthorizedError("The session expired from inactivity.")

    user = await db.get(User, user_session.user_id)

    if user is None or not user.is_active:
        raise UnauthorizedError("The account is not active.")

    roles, permissions = await auth_service.user_roles_and_permissions(db, user.id)

    return AuthContext(
        user=user,
        user_session=user_session,
        roles=roles,
        permissions=permissions,
    )


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]


def require_permission(
    code: str,
) -> Callable[..., Coroutine[Any, Any, AuthContext]]:
    """Build a dependency that requires one permission code."""

    async def check_permission(context: CurrentAuth) -> AuthContext:
        if code not in context.permissions:
            raise ForbiddenError(f"The permission {code} is required.")

        return context

    return check_permission
