from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.api.v1.auth import build_user_response
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.identity import User
from app.schemas.auth import UserCreateRequest, UserResponse
from app.services import identity_service, session_service

router = APIRouter(prefix="/users", tags=["users"])

ManageUsers = Annotated[AuthContext, Depends(require_permission("users.manage"))]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreateRequest,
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
    await db.commit()

    return await build_user_response(db, user)


@router.patch("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    user_id: UUID,
    context: ManageUsers,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """Deactivate an account and revoke all of its sessions."""

    user = await identity_service.deactivate_user(db, user_id)
    await session_service.revoke_user_sessions(db, user_id, "account_deactivated")
    await db.commit()

    return await build_user_response(db, user)


@router.delete(
    "/{user_id}/sessions",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_user_sessions(
    user_id: UUID,
    context: ManageUsers,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Revoke every session of one user."""

    user = await db.get(User, user_id)

    if user is None:
        raise NotFoundError("The user does not exist.")

    await session_service.revoke_user_sessions(db, user_id, "administrator_revoked")
    await db.commit()
