from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.api.v1.auth import build_user_response
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.identity import User
from app.schemas.auth import UserCreateRequest, UserResponse
from app.services import audit_service, identity_service, session_service

router = APIRouter(prefix="/users", tags=["users"])

ManageUsers = Annotated[AuthContext, Depends(require_permission("users.manage"))]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreateRequest,
    request: Request,
    context: ManageUsers,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """Create a staff account with one role."""

    user = await identity_service.create_user(
        db,
        email=payload.email,
        password=payload.password,
        role_name=payload.role,
    )

    await audit_service.record_event(
        db,
        action=audit_service.USER_CREATED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        actor=context.user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        after={"email": user.email, "role": payload.role},
    )

    await db.commit()

    return await build_user_response(db, user)


@router.patch("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    user_id: UUID,
    request: Request,
    context: ManageUsers,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """Deactivate an account and revoke all of its sessions."""

    user = await identity_service.deactivate_user(db, user_id)
    await session_service.revoke_user_sessions(db, user_id, "account_deactivated")

    await audit_service.record_event(
        db,
        action=audit_service.USER_DEACTIVATED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        actor=context.user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        before={"is_active": True},
        after={"is_active": False, "email": user.email},
    )

    await db.commit()

    return await build_user_response(db, user)


@router.delete(
    "/{user_id}/sessions",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_user_sessions(
    user_id: UUID,
    request: Request,
    context: ManageUsers,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Revoke every session of one user."""

    user = await db.get(User, user_id)

    if user is None:
        raise NotFoundError("The user does not exist.")

    revoked = await session_service.revoke_user_sessions(
        db,
        user_id,
        "administrator_revoked",
    )

    await audit_service.record_event(
        db,
        action=audit_service.USER_SESSIONS_REVOKED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        actor=context.user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        after={"sessions_revoked": revoked},
    )

    await db.commit()
