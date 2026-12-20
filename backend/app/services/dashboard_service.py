"""Role-specific dashboard summaries with a short in-process cache."""

import time
import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.assessment import Assessment
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.finance import Invoice, Payment
from app.models.identity import User
from app.models.people import Guardian, Student
from app.services import (
    attendance_service,
    finance_report_service,
    report_service,
)

ROLE_VIEWS: dict[str, str] = {
    "SCHOOL_ADMIN": "admin",
    "HEAD_TEACHER": "head_teacher",
    "TEACHER": "teacher",
    "ACCOUNTANT": "accountant",
    "RECEPTIONIST": "receptionist",
}

_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def clear_dashboard_cache() -> None:
    _cache.clear()


def _cache_key(user_id: uuid.UUID, roles: list[str]) -> str:
    return f"{user_id}:{','.join(sorted(roles))}"


async def _attendance_rate(db: AsyncSession) -> float:
    rows = await db.execute(
        select(AttendanceRecord.status, func.count())
        .join(
            AttendanceSession,
            AttendanceRecord.attendance_session_id == AttendanceSession.id,
        )
        .where(AttendanceSession.status.in_(("SUBMITTED", "LOCKED")))
        .group_by(AttendanceRecord.status)
    )
    counts = {status: int(count) for status, count in rows.all()}
    total = sum(counts.values())
    if total == 0:
        return 0.0
    attended = (
        counts.get("PRESENT", 0) + counts.get("LATE", 0) + counts.get("HALF_DAY", 0)
    )
    return round(attended / total * 100, 2)


async def _admin_view(db: AsyncSession) -> dict[str, Any]:
    counts = await report_service.dashboard_counts(db)
    today = date.today()
    first_day = today.replace(day=1)
    collections = await finance_report_service.collections_report(
        db,
        date_from=first_day,
        date_to=today,
    )
    outstanding = await finance_report_service.outstanding_balances(db)
    total_guardians = int(
        await db.scalar(select(func.count()).select_from(Guardian)) or 0
    )
    return {
        **counts,
        "total_guardians": total_guardians,
        "collections_this_month": collections["net_collected"],
        "outstanding_total": outstanding["total_outstanding"],
    }


async def _head_teacher_view(db: AsyncSession) -> dict[str, Any]:
    counts = await report_service.dashboard_counts(db)
    published_assessments = int(
        await db.scalar(
            select(func.count())
            .select_from(Assessment)
            .where(Assessment.workflow_status == "PUBLISHED")
        )
        or 0
    )
    return {
        **counts,
        "published_assessments": published_assessments,
        "attendance_rate": await _attendance_rate(db),
    }


async def _teacher_view(
    db: AsyncSession,
    *,
    user: User,
) -> dict[str, Any]:
    year = await report_service.current_year(db)
    staff = await attendance_service.get_staff_for_user(db, user)
    class_ids: set[uuid.UUID] = set()

    if staff is not None:
        class_ids = await attendance_service.teacher_class_ids(
            db,
            staff_id=staff.id,
            academic_year_id=year.id if year is not None else None,
        )

    student_count = 0
    if class_ids:
        statement = (
            select(func.count(func.distinct(Enrollment.student_id)))
            .join(
                ClassPlacement,
                ClassPlacement.enrollment_id == Enrollment.id,
            )
            .where(
                ClassPlacement.class_section_id.in_(class_ids),
                ClassPlacement.end_date.is_(None),
            )
        )
        if year is not None:
            statement = statement.where(
                Enrollment.academic_year_id == year.id,
            )
        student_count = int(await db.scalar(statement) or 0)

    return {
        "assigned_classes": len(class_ids),
        "assigned_students": student_count,
        "today_sessions": await report_service.today_attendance_sessions(
            db,
            class_ids=class_ids,
            today=date.today(),
        ),
    }


async def _accountant_view(db: AsyncSession) -> dict[str, Any]:
    today = date.today()
    first_day = today.replace(day=1)
    collections = await finance_report_service.collections_report(
        db,
        date_from=first_day,
        date_to=today,
    )
    outstanding = await finance_report_service.outstanding_balances(db)
    overdue_count = sum(1 for item in outstanding["items"] if item["days_overdue"] > 0)
    invoice_count = int(
        await db.scalar(
            select(func.count()).select_from(Invoice).where(Invoice.status != "VOID")
        )
        or 0
    )
    payments_this_month = int(
        await db.scalar(
            select(func.count())
            .select_from(Payment)
            .where(
                Payment.payment_date >= first_day,
                Payment.payment_date <= today,
                Payment.status.in_(("COMPLETED", "PARTIALLY_REVERSED", "REVERSED")),
            )
        )
        or 0
    )
    return {
        "collections_this_month": collections["net_collected"],
        "outstanding_total": outstanding["total_outstanding"],
        "overdue_invoice_count": overdue_count,
        "invoice_count": invoice_count,
        "payments_this_month": payments_this_month,
    }


async def _receptionist_view(db: AsyncSession) -> dict[str, Any]:
    counts = await report_service.dashboard_counts(db)
    today = date.today()
    first_day = today.replace(day=1)
    admitted_this_month = int(
        await db.scalar(
            select(func.count())
            .select_from(Student)
            .where(
                Student.admission_date >= first_day,
                Student.admission_date <= today,
            )
        )
        or 0
    )
    total_guardians = int(
        await db.scalar(select(func.count()).select_from(Guardian)) or 0
    )
    year = await report_service.current_year(db)
    enrollments_current_year = 0
    if year is not None:
        enrollments_current_year = int(
            await db.scalar(
                select(func.count())
                .select_from(Enrollment)
                .where(Enrollment.academic_year_id == year.id)
            )
            or 0
        )
    return {
        "active_students": counts["active_students"],
        "students_admitted_this_month": admitted_this_month,
        "total_guardians": total_guardians,
        "enrollments_current_year": enrollments_current_year,
    }


async def _build_dashboard(
    db: AsyncSession,
    *,
    user: User,
    roles: list[str],
) -> dict[str, Any]:
    views: list[str] = []
    data: dict[str, Any] = {
        "generated_at": datetime.now(UTC),
        "views": views,
        "admin": None,
        "head_teacher": None,
        "teacher": None,
        "accountant": None,
        "receptionist": None,
    }

    if "SCHOOL_ADMIN" in roles:
        views.append("admin")
        data["admin"] = await _admin_view(db)
    if "HEAD_TEACHER" in roles:
        views.append("head_teacher")
        data["head_teacher"] = await _head_teacher_view(db)
    if "TEACHER" in roles:
        views.append("teacher")
        data["teacher"] = await _teacher_view(db, user=user)
    if "ACCOUNTANT" in roles:
        views.append("accountant")
        data["accountant"] = await _accountant_view(db)
    if "RECEPTIONIST" in roles:
        views.append("receptionist")
        data["receptionist"] = await _receptionist_view(db)

    return data


async def get_dashboard(
    db: AsyncSession,
    *,
    user: User,
    roles: list[str],
) -> dict[str, Any]:
    """Return the role-specific dashboard. Small results are cached briefly."""

    ttl = settings.DASHBOARD_CACHE_TTL_SECONDS
    key = _cache_key(user.id, roles)

    if ttl > 0:
        hit = _cache.get(key)
        if hit is not None and hit[0] > time.monotonic():
            return hit[1]

    data = await _build_dashboard(db, user=user, roles=roles)

    if ttl > 0:
        _cache[key] = (time.monotonic() + ttl, data)

    return data
