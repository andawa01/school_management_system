"""Append-only audit events.

The caller commits the transaction. Events must be recorded in the same
transaction as the change they describe, so both are saved or neither.
"""

import uuid
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import User
from app.models.security import AuditLog

# Action names. Keep them stable: audit queries filter on them.
LOGIN_SUCCEEDED = "auth.login_succeeded"
LOGIN_CHALLENGE = "auth.login_challenge_issued"
LOGIN_FAILED = "auth.login_failed"
LOGOUT = "auth.logout"
REFRESH_REUSE_DETECTED = "auth.refresh_reuse_detected"
MFA_VERIFIED = "auth.mfa_verified"
MFA_VERIFICATION_FAILED = "auth.mfa_verification_failed"
MFA_ENABLED = "auth.mfa_enabled"
MFA_DISABLED = "auth.mfa_disabled"
PASSWORD_RESET_REQUESTED = "auth.password_reset_requested"  # noqa: S105
PASSWORD_RESET_COMPLETED = "auth.password_reset_completed"  # noqa: S105
USER_CREATED = "user.created"
USER_DEACTIVATED = "user.deactivated"
USER_SESSIONS_REVOKED = "user.sessions_revoked"
SETTINGS_SCHOOL_UPDATED = "settings.school_updated"
SETTINGS_SYSTEM_UPDATED = "settings.system_updated"
SETTINGS_SYSTEM_RESET = "settings.system_reset"

ENTITY_USER = "user"
ENTITY_SESSION = "user_session"
ENTITY_SCHOOL_SETTINGS = "school_settings"
ENTITY_SYSTEM_SETTING = "system_setting"


def _json_data(value: dict[str, Any] | None) -> dict[str, Any] | None:
    """Make the data safe for a JSONB column."""

    if value is None:
        return None

    encoded: dict[str, Any] = jsonable_encoder(value)
    return encoded


async def record_event(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    actor: User | None = None,
    actor_source: str = "api",
    ip_address: str | None = None,
    user_agent: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> AuditLog:
    """Add one audit row. The caller commits the transaction."""

    entry = AuditLog(
        actor_user_id=actor.id if actor is not None else None,
        actor_type="USER" if actor is not None else "SYSTEM",
        actor_source=actor_source,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_data=_json_data(before),
        after_data=_json_data(after),
        ip_address=ip_address,
        user_agent=user_agent[:500] if user_agent else None,
    )

    db.add(entry)
    await db.flush()

    return entry
