"""TOTP enrollment, verification and recovery codes.

The caller commits the transaction.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings
from app.core.exceptions import BadRequestError
from app.models.identity import User
from app.models.security import MfaRecoveryCode, UserMfaMethod

TOTP_METHOD = "TOTP"

CHALLENGE_PURPOSE_MFA = "mfa"
CHALLENGE_PURPOSE_ENROLLMENT = "enrollment"


@dataclass
class EnrollmentStart:
    secret: str
    otpauth_uri: str


async def get_totp_method(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> UserMfaMethod | None:
    return await db.scalar(
        select(UserMfaMethod).where(
            UserMfaMethod.user_id == user_id,
            UserMfaMethod.method_type == TOTP_METHOD,
        )
    )


async def has_enabled_mfa(db: AsyncSession, user_id: uuid.UUID) -> bool:
    count = await db.scalar(
        select(func.count())
        .select_from(UserMfaMethod)
        .where(
            UserMfaMethod.user_id == user_id,
            UserMfaMethod.method_type == TOTP_METHOD,
            UserMfaMethod.is_enabled.is_(True),
        )
    )

    return bool(count)


async def start_enrollment(db: AsyncSession, user: User) -> EnrollmentStart:
    """Create or replace a pending TOTP method.

    No code works yet. The method is enabled only after one valid code.
    """

    secret = mfa_core.generate_totp_secret()
    encrypted = mfa_core.encrypt_secret(secret)

    method = await get_totp_method(db, user.id)

    if method is None:
        db.add(
            UserMfaMethod(
                user_id=user.id,
                method_type=TOTP_METHOD,
                secret_encrypted=encrypted,
                is_enabled=False,
            )
        )
    else:
        method.secret_encrypted = encrypted
        method.is_enabled = False
        method.confirmed_at = None
        method.last_used_at = None

    await db.flush()

    return EnrollmentStart(
        secret=secret,
        otpauth_uri=mfa_core.build_totp_uri(
            secret,
            user.email,
            settings.MFA_ISSUER,
        ),
    )


async def confirm_enrollment(
    db: AsyncSession,
    user: User,
    code: str,
) -> list[str]:
    """Enable the pending method and return new recovery codes."""

    method = await get_totp_method(db, user.id)

    if method is None:
        raise BadRequestError("MFA enrollment was not started.")

    if method.is_enabled:
        raise BadRequestError("MFA is already enabled.")

    secret = mfa_core.decrypt_secret(method.secret_encrypted)

    if not mfa_core.verify_totp(secret, code):
        raise BadRequestError("The verification code is not valid.")

    now = datetime.now(UTC)
    method.is_enabled = True
    method.confirmed_at = now
    method.last_used_at = now

    recovery_codes = await replace_recovery_codes(db, user.id)

    await db.flush()

    return recovery_codes


async def replace_recovery_codes(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[str]:
    """Delete the old recovery codes and create a fresh set."""

    await db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user_id))

    raw_codes = [
        mfa_core.generate_recovery_code()
        for _ in range(settings.MFA_RECOVERY_CODE_COUNT)
    ]

    for raw_code in raw_codes:
        db.add(
            MfaRecoveryCode(
                user_id=user_id,
                code_hash=mfa_core.hash_recovery_code(raw_code),
            )
        )

    await db.flush()

    return raw_codes


async def consume_recovery_code(
    db: AsyncSession,
    user_id: uuid.UUID,
    code: str,
) -> bool:
    """Use one recovery code. Returns False when it is not usable."""

    row = await db.scalar(
        select(MfaRecoveryCode).where(
            MfaRecoveryCode.user_id == user_id,
            MfaRecoveryCode.code_hash == mfa_core.hash_recovery_code(code),
            MfaRecoveryCode.used_at.is_(None),
        )
    )

    if row is None:
        return False

    row.used_at = datetime.now(UTC)
    await db.flush()

    return True


async def verify_code(
    db: AsyncSession,
    user_id: uuid.UUID,
    code: str,
) -> bool:
    """Check a TOTP code first, then fall back to a recovery code."""

    method = await get_totp_method(db, user_id)

    if method is not None and method.is_enabled:
        secret = mfa_core.decrypt_secret(method.secret_encrypted)

        if mfa_core.verify_totp(secret, code):
            method.last_used_at = datetime.now(UTC)
            await db.flush()
            return True

    return await consume_recovery_code(db, user_id, code)


async def disable_mfa(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Remove every MFA method and recovery code of a user."""

    await db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user_id))
    await db.execute(delete(UserMfaMethod).where(UserMfaMethod.user_id == user_id))
    await db.flush()
