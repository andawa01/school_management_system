"""MFA endpoints: verification, enrollment and disabling."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentAuth, get_auth_context
from app.api.v1.auth import build_user_response
from app.core.config import settings
from app.core.cookies import set_auth_cookies
from app.core.database import get_db
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.security import verify_password
from app.core.tokens import decode_mfa_challenge_token
from app.models.identity import User
from app.schemas.auth import LoginResponse
from app.schemas.mfa import (
    MfaChallengeRequest,
    MfaConfirmRequest,
    MfaConfirmResponse,
    MfaDisableRequest,
    MfaStartResponse,
    MfaStatusResponse,
    MfaVerifyRequest,
)
from app.services import audit_service, auth_service, mfa_service

router = APIRouter(prefix="/auth/mfa", tags=["mfa"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def _user_from_challenge(
    db: AsyncSession,
    challenge_token: str,
    purpose: str,
) -> User:
    claims = decode_mfa_challenge_token(challenge_token)

    if claims is None or claims.get("purpose") != purpose:
        raise UnauthorizedError("The MFA challenge is not valid.")

    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError):
        raise UnauthorizedError("The MFA challenge is not valid.") from None

    user = await db.get(User, user_id)

    if user is None or not user.is_active:
        raise UnauthorizedError("The account is not active.")

    return user


async def _session_user(request: Request, db: AsyncSession) -> User:
    context = await get_auth_context(request, db)
    return context.user


def _normalize_code(code: str) -> str:
    return code.strip().replace(" ", "")


@router.post("/verify", response_model=LoginResponse)
async def verify_mfa(
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LoginResponse:
    """Check a TOTP or recovery code and open the session."""

    user = await _user_from_challenge(
        db,
        payload.challenge_token,
        mfa_service.CHALLENGE_PURPOSE_MFA,
    )

    if not await mfa_service.verify_code(db, user.id, _normalize_code(payload.code)):
        await auth_service.record_login_attempt(
            db,
            email=user.email,
            ip_address=_client_ip(request),
            successful=False,
        )
        await audit_service.record_event(
            db,
            action=audit_service.MFA_VERIFICATION_FAILED,
            entity_type=audit_service.ENTITY_USER,
            entity_id=user.id,
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        await db.commit()
        raise UnauthorizedError("The verification code is not valid.")

    await audit_service.record_event(
        db,
        action=audit_service.MFA_VERIFIED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        actor=user,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    result = await auth_service.complete_login(
        db,
        user,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await db.commit()

    set_auth_cookies(
        response,
        access_token=result.access_token or "",
        refresh_token=result.refresh_token or "",
        csrf_token=result.csrf_token or "",
    )

    return LoginResponse(
        status="authenticated",
        user=await build_user_response(db, user),
    )


@router.get("", response_model=MfaStatusResponse)
async def mfa_status(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MfaStatusResponse:
    """Report whether the signed-in user has MFA enabled."""

    return MfaStatusResponse(
        enabled=await mfa_service.has_enabled_mfa(db, context.user.id),
    )


@router.post("/totp/start", response_model=MfaStartResponse)
async def start_totp(
    payload: MfaChallengeRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MfaStartResponse:
    """Create a pending TOTP secret and return the otpauth URI.

    An enrollment challenge token is accepted. A signed-in user can also
    replace a method, but must confirm the current password first.
    """

    if payload.challenge_token:
        user = await _user_from_challenge(
            db,
            payload.challenge_token,
            mfa_service.CHALLENGE_PURPOSE_ENROLLMENT,
        )
    else:
        user = await _session_user(request, db)

    # Replacing an enabled method must never happen with the session alone.
    if await mfa_service.has_enabled_mfa(db, user.id) and (
        not payload.password
        or not verify_password(payload.password, user.password_hash)
    ):
        raise BadRequestError(
            "Your current password is required to replace MFA.",
        )

    enrollment = await mfa_service.start_enrollment(db, user)
    await db.commit()

    return MfaStartResponse(
        secret=enrollment.secret,
        otpauth_uri=enrollment.otpauth_uri,
    )


@router.post("/totp/confirm", response_model=MfaConfirmResponse)
async def confirm_totp(
    payload: MfaConfirmRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MfaConfirmResponse:
    """Enable TOTP with one valid code and return fresh recovery codes."""

    if payload.challenge_token:
        user = await _user_from_challenge(
            db,
            payload.challenge_token,
            mfa_service.CHALLENGE_PURPOSE_ENROLLMENT,
        )
    else:
        user = await _session_user(request, db)

    recovery_codes = await mfa_service.confirm_enrollment(
        db,
        user,
        _normalize_code(payload.code),
    )

    await audit_service.record_event(
        db,
        action=audit_service.MFA_ENABLED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=user.id,
        actor=user,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        after={"method": "TOTP"},
    )

    if payload.challenge_token:
        result = await auth_service.complete_login(
            db,
            user,
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )

        set_auth_cookies(
            response,
            access_token=result.access_token or "",
            refresh_token=result.refresh_token or "",
            csrf_token=result.csrf_token or "",
        )

    await db.commit()

    return MfaConfirmResponse(status="enabled", recovery_codes=recovery_codes)


@router.post("/disable", status_code=status.HTTP_204_NO_CONTENT)
async def disable_mfa(
    payload: MfaDisableRequest,
    request: Request,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Remove MFA. The password and one valid code are required."""

    roles, _ = await auth_service.user_roles_and_permissions(db, context.user.id)

    if any(role in settings.mfa_required_role_list for role in roles):
        raise ForbiddenError("MFA is required for this role.")

    if not verify_password(payload.password, context.user.password_hash):
        raise BadRequestError("The password is not valid.")

    if not await mfa_service.verify_code(
        db,
        context.user.id,
        _normalize_code(payload.code),
    ):
        raise BadRequestError("The verification code is not valid.")

    await mfa_service.disable_mfa(db, context.user.id)

    await audit_service.record_event(
        db,
        action=audit_service.MFA_DISABLED,
        entity_type=audit_service.ENTITY_USER,
        entity_id=context.user.id,
        actor=context.user,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    await db.commit()
