import secrets
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, get_auth_context
from app.core.config import settings
from app.core.cookies import clear_auth_cookies, set_auth_cookies
from app.core.database import get_db
from app.core.exceptions import NotFoundError, UnauthorizedError
from app.core.tokens import create_access_token
from app.models.identity import Person, User
from app.models.security import UserSession
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MessageResponse,
    SessionResponse,
    UserPersonResponse,
    UserProfileUpdate,
    UserResponse,
)
from app.services import (
    audit_service,
    auth_service,
    identity_service,
    session_service,
)

router = APIRouter(prefix="/auth", tags=["auth"])


async def build_user_response(db: AsyncSession, user: User) -> UserResponse:
    roles, permissions = await auth_service.user_roles_and_permissions(db, user.id)
    person = await db.get(Person, user.person_id) if user.person_id else None
    full_name = None
    if person is not None:
        name_parts = [person.first_name, person.middle_name, person.last_name]
        full_name = " ".join(part for part in name_parts if part) or None

    return UserResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        roles=roles,
        permissions=permissions,
        person_id=user.person_id,
        full_name=full_name,
        person=(
            UserPersonResponse.model_validate(person) if person is not None else None
        ),
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LoginResponse:
    """Check the password. Then continue with MFA, or open a session."""

    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    try:
        result = await auth_service.login(
            db,
            email=payload.email,
            password=payload.password,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except UnauthorizedError:
        await audit_service.record_event(
            db,
            action=audit_service.LOGIN_FAILED,
            entity_type=audit_service.ENTITY_USER,
            ip_address=ip_address,
            user_agent=user_agent,
            after={"email": payload.email.strip().lower()},
        )
        # The failed attempt and its audit row must survive the 401.
        await db.commit()
        raise

    await audit_service.record_event(
        db,
        action=(
            audit_service.LOGIN_SUCCEEDED
            if result.status == "authenticated"
            else audit_service.LOGIN_CHALLENGE
        ),
        entity_type=audit_service.ENTITY_USER,
        entity_id=result.user.id,
        actor=result.user,
        ip_address=ip_address,
        user_agent=user_agent,
        after={"status": result.status},
    )

    await db.commit()

    if result.status != "authenticated":
        return LoginResponse(
            status=result.status,
            challenge_token=result.challenge_token,
        )

    set_auth_cookies(
        response,
        access_token=result.access_token or "",
        refresh_token=result.refresh_token or "",
        csrf_token=result.csrf_token or "",
    )

    return LoginResponse(
        status="authenticated",
        user=await build_user_response(db, result.user),
    )


@router.post("/refresh", response_model=MessageResponse)
async def refresh(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    """Rotate the refresh token and issue a new access token."""

    raw_refresh_token = request.cookies.get(settings.REFRESH_TOKEN_COOKIE_NAME)

    if not raw_refresh_token:
        raise UnauthorizedError("The refresh token is missing.")

    result = await session_service.rotate_refresh_token(db, raw_refresh_token)

    if result.status != "rotated" or result.user_session is None:
        if result.status == "reuse_detected" and result.user_session is not None:
            await audit_service.record_event(
                db,
                action=audit_service.REFRESH_REUSE_DETECTED,
                entity_type=audit_service.ENTITY_SESSION,
                entity_id=result.user_session.id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )

        # Commit any reuse revocation before reporting the failure.
        await db.commit()
        raise UnauthorizedError("The refresh token is not valid.")

    now = datetime.now(UTC)

    if session_service.session_expired_by_inactivity(result.user_session, now):
        await session_service.revoke_session(db, result.user_session, "inactivity")
        await db.commit()
        raise UnauthorizedError("The session expired from inactivity.")

    user = await db.get(User, result.user_session.user_id)

    if user is None or not user.is_active:
        await session_service.revoke_session(
            db, result.user_session, "account_inactive"
        )
        await db.commit()
        raise UnauthorizedError("The account is not active.")

    await db.commit()

    set_auth_cookies(
        response,
        access_token=create_access_token(str(user.id), str(result.user_session.id)),
        refresh_token=result.raw_refresh_token or "",
        csrf_token=request.cookies.get(settings.CSRF_COOKIE_NAME)
        or secrets.token_urlsafe(32),
    )

    return MessageResponse(status="refreshed")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Revoke the current session and clear the cookies."""

    await session_service.revoke_session(db, context.user_session, "logout")
    await audit_service.record_event(
        db,
        action=audit_service.LOGOUT,
        entity_type=audit_service.ENTITY_SESSION,
        entity_id=context.user_session.id,
        actor=context.user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await db.commit()

    clear_auth_cookies(response)


@router.get("/me", response_model=UserResponse)
async def me(
    context: Annotated[AuthContext, Depends(get_auth_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """Return the signed-in user, with roles and permissions."""

    return await build_user_response(db, context.user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UserProfileUpdate,
    request: Request,
    context: Annotated[AuthContext, Depends(get_auth_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """Update the signed-in user's linked person details."""

    data = payload.model_dump(exclude_unset=True)
    person_fields = {
        key: data[key] for key in identity_service.PERSON_FIELDS if key in data
    }

    if not person_fields:
        return await build_user_response(db, context.user)

    person = await identity_service.get_user_person(db, context.user)
    before = identity_service.person_snapshot(person)

    person = await identity_service.update_own_profile(
        db,
        context.user,
        person_fields=person_fields,
    )

    await audit_service.record_event(
        db,
        action=audit_service.USER_PROFILE_UPDATED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=context.user.id,
        actor=context.user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        before=before,
        after=identity_service.person_snapshot(person),
    )
    await db.commit()

    return await build_user_response(db, context.user)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SessionResponse]:
    """List the open sessions of the signed-in user."""

    now = datetime.now(UTC)
    rows = await db.execute(
        select(UserSession).where(
            UserSession.user_id == context.user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )

    return [
        SessionResponse(
            id=user_session.id,
            created_at=user_session.created_at,
            last_activity_at=user_session.last_activity_at,
            expires_at=user_session.expires_at,
            ip_address=(
                str(user_session.ip_address)
                if user_session.ip_address is not None
                else None
            ),
            user_agent=user_session.user_agent,
            current=user_session.id == context.user_session.id,
        )
        for user_session in rows.scalars()
    ]


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_own_session(
    session_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Revoke one of the signed-in user's own sessions."""

    user_session = await db.get(UserSession, session_id)

    if user_session is None or user_session.user_id != context.user.id:
        raise NotFoundError("The session does not exist.")

    await session_service.revoke_session(db, user_session, "user_revoked")
    await db.commit()
