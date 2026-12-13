"""Password reset by email token."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.schemas.auth import (
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.services import audit_service, identity_service, password_reset_service

logger = logging.getLogger(__name__)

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
    """Create a reset token. The answer is the same for every email.

    There is no mail service yet. In development the token is written to
    the log, so the flow can be tested.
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

        if settings.DEBUG:
            logger.info(
                "password_reset_token_created",
                extra={"user_id": str(user.id), "token": raw_token},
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
