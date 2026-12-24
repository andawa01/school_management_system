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
USER_PROFILE_UPDATED = "user.profile_updated"
USER_DEACTIVATED = "user.deactivated"
USER_SESSIONS_REVOKED = "user.sessions_revoked"
SETTINGS_SCHOOL_UPDATED = "settings.school_updated"
SETTINGS_SYSTEM_UPDATED = "settings.system_updated"
SETTINGS_SYSTEM_RESET = "settings.system_reset"

ENTITY_USER = "user"
ENTITY_SESSION = "user_session"
ENTITY_SCHOOL_SETTINGS = "school_settings"
ENTITY_SYSTEM_SETTING = "system_setting"
ENTITY_ACADEMIC_YEAR = "academic_year"
ENTITY_ACADEMIC_TERM = "academic_term"
ENTITY_GRADE_LEVEL = "grade_level"
ENTITY_CLASS_SECTION = "class_section"
ENTITY_SUBJECT = "subject"
ENTITY_ROOM = "room"
ENTITY_STUDENT = "student"
ENTITY_GUARDIAN = "guardian"
ENTITY_STUDENT_GUARDIAN = "student_guardian"
ENTITY_DEPARTMENT = "department"
ENTITY_STAFF = "staff"
ENTITY_STORED_FILE = "stored_file"
ENTITY_STUDENT_DOCUMENT = "student_document"
ENTITY_STAFF_DOCUMENT = "staff_document"
ENTITY_ENROLLMENT = "enrollment"
ENTITY_CLASS_PLACEMENT = "class_placement"
ENTITY_CLASS_TEACHER_ASSIGNMENT = "class_teacher_assignment"
ENTITY_PROMOTION_DECISION = "promotion_decision"
ENTITY_CLASS_SUBJECT_ASSIGNMENT = "class_subject_assignment"
ENTITY_TIMETABLE_SLOT = "timetable_slot"
ENTITY_ATTENDANCE_SESSION = "attendance_session"
ENTITY_ATTENDANCE_RECORD = "attendance_record"
ENTITY_ATTENDANCE_CORRECTION = "attendance_correction_request"
ENTITY_GRADING_SCALE = "grading_scale"
ENTITY_GRADING_SCALE_LEVEL = "grading_scale_level"
ENTITY_ASSESSMENT = "assessment"
ENTITY_EXAM_RESULT = "exam_result"
ENTITY_RESULT_CORRECTION = "result_correction_request"
ENTITY_RESULT_REVISION = "result_revision"
ENTITY_FEE_CATEGORY = "fee_category"
ENTITY_FEE_STRUCTURE = "fee_structure"
ENTITY_FEE_STRUCTURE_ITEM = "fee_structure_item"
ENTITY_FEE_DISCOUNT = "fee_discount"
ENTITY_INVOICE = "invoice"
ENTITY_INVOICE_ITEM = "invoice_item"
ENTITY_INVOICE_ADJUSTMENT = "invoice_adjustment"
ENTITY_PAYMENT_METHOD = "payment_method"
ENTITY_PAYMENT = "payment"
ENTITY_PAYMENT_ALLOCATION = "payment_allocation"
ENTITY_PAYMENT_TRANSACTION = "payment_transaction"
ENTITY_REFUND = "refund"
ENTITY_REFUND_ALLOCATION = "refund_allocation"
ENTITY_PAYMENT_ADJUSTMENT_REQUEST = "payment_adjustment_request"
ENTITY_PAYMENT_REVERSAL = "payment_reversal"
ENTITY_PAYMENT_REVERSAL_ALLOCATION = "payment_reversal_allocation"
ENTITY_ANNOUNCEMENT = "announcement"
ENTITY_ACADEMIC_EVENT = "academic_event"
ENTITY_REPORT_EXPORT = "report_export"
ENTITY_BACKUP_RECORD = "backup_record"
ENTITY_RESTORE_TEST_RECORD = "restore_test_record"


def structure_action(entity_type: str, verb: str) -> str:
    """Build a stable action name, such as academic_year.created."""

    return f"{entity_type}.{verb}"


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


async def record_structure_change(
    db: AsyncSession,
    *,
    actor: User,
    ip_address: str | None,
    user_agent: str | None,
    entity_type: str,
    verb: str,
    entity_id: uuid.UUID,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> AuditLog:
    """Record a create, update or delete of an academic record."""

    return await record_event(
        db,
        action=structure_action(entity_type, verb),
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor,
        ip_address=ip_address,
        user_agent=user_agent,
        before=before,
        after=after,
    )
