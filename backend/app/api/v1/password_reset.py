"""Password reset by email token."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.auth import (
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.services import (
    audit_service,
    email_service,
    identity_service,
    password_reset_service,
)

router = APIRouter(prefix="/auth/password-reset", tags=["auth"])


@router.post(
    "/request",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    """Create a reset token and email the reset link.

    The answer is the same for every email. When no email provider is set,
    development writes the reset link to the log.
    """

    user = await identity_service.find_user_by_email(db, payload.email)

    if user is not None and user.is_active:
        raw_token = await password_reset_service.create_reset_token(db, user)
        await audit_service.record_event(
            db,
            action=audit_service.PASSWORD_RESET_REQUESTED,
            entity_type=audit_service.ENTITY_USER,
            entity_id=user.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        await db.commit()

        await email_service.send_password_reset_email(
            to_email=user.email,
            raw_token=raw_token,
        )

    return MessageResponse(status="accepted")


@router.post("/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    """Set a new password with a valid token. Ends every session."""

    user = await password_reset_service.reset_password(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
    )

    await audit_service.record_event(
        db,
        action=audit_service.PASSWORD_RESET_COMPLETED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        after={"sessions_revoked": True},
    )

    await db.commit()

    return MessageResponse(status="password_reset")
