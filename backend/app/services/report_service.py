"""Report data builders for the reports API and report exports.

All report data is derived from authoritative records. Published report
cards and academic reports read published results only. Report access is
enforced here as well as in the API dependencies.
"""

import uuid
from collections import Counter
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ForbiddenError
from app.core.pagination import PageParams
from app.models.academics import AcademicYear, ClassSection
from app.models.attendance import AttendanceSession
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.identity import Person, User
from app.models.people import Staff, Student
from app.services import (
    assessment_service,
    attendance_service,
    auth_service,
    finance_report_service,
    staff_service,
)


def _page_items(items: list[Any], page: PageParams | None) -> list[Any]:
    if page is None:
        return items
    return items[page.offset : page.offset + page.limit]


REPORT_TYPES = (
    "STUDENT_SUMMARY",
    "ATTENDANCE_SUMMARY",
    "ACADEMIC_SUMMARY",
    "REPORT_CARD",
    "FINANCIAL_SUMMARY",
    "STAFF_SUMMARY",
)

REPORT_TYPE_PERMISSIONS: dict[str, set[str]] = {
    "STUDENT_SUMMARY": {"students.read"},
    "ATTENDANCE_SUMMARY": {"attendance.read"},
    "ACADEMIC_SUMMARY": {"reports.academic.read"},
    "REPORT_CARD": {"reports.academic.read"},
    "FINANCIAL_SUMMARY": {"reports.financial.read"},
    "STAFF_SUMMARY": {"staff.manage"},
}

VIEW_ALL_ATTENDANCE_ROLES = {"SCHOOL_ADMIN", "HEAD_TEACHER"}


def _full_name(
    first_name: str,
    middle_name: str | None,
    last_name: str,
) -> str:
    parts = [first_name, middle_name, last_name]
    return " ".join(part for part in parts if part)


def _require_any(
    permissions: list[str],
    codes: set[str],
    message: str,
) -> None:
    if not (set(permissions) & codes):
        raise ForbiddenError(message)


def _filter_uuid(
    config: dict[str, Any],
    key: str,
    *,
    required: bool = False,
) -> uuid.UUID | None:
    value = config.get(key)
    if value is None or str(value).strip() == "":
        if required:
            raise BadRequestError(f"The {key} filter is required.")
        return None
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        raise BadRequestError(f"The {key} filter is not valid.") from None


def _filter_text(config: dict[str, Any], key: str) -> str | None:
    value = config.get(key)
    if value is None:
        return None
    clean = str(value).strip()
    return clean or None


def _filter_date(config: dict[str, Any], key: str) -> date | None:
    value = config.get(key)
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise BadRequestError(f"The {key} filter is not valid.") from None


def _validate_date_range(
    date_from: date | None,
    date_to: date | None,
) -> None:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise BadRequestError("The start date must be on or before the end date.")


async def _access(
    db: AsyncSession,
    user: User,
) -> tuple[list[str], list[str]]:
    return await auth_service.user_roles_and_permissions(db, user.id)


async def ensure_report_access(
    db: AsyncSession,
    *,
    report_type: str,
    user: User,
) -> None:
    if report_type not in REPORT_TYPE_PERMISSIONS:
        raise BadRequestError("The report type is not valid.")
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        REPORT_TYPE_PERMISSIONS[report_type],
        "You do not have permission to access this report.",
    )


async def student_report(
    db: AsyncSession,
    *,
    user: User,
    status: str | None = None,
    search: str | None = None,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"students.read"},
        "The students.read permission is required.",
    )

    if class_section_id is not None and academic_year_id is None:
        current_year = await db.scalar(
            select(AcademicYear).where(AcademicYear.is_current.is_(True))
        )
        if current_year is None:
            raise BadRequestError("The academic_year_id filter is required.")
        academic_year_id = current_year.id

    statement = select(Student).join(Person, Student.person_id == Person.id)

    if status is not None:
        statement = statement.where(Student.status == status)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Student.admission_number).like(pattern),
                func.lower(Person.first_name).like(pattern),
                func.lower(Person.last_name).like(pattern),
            )
        )

    if academic_year_id is not None or class_section_id is not None:
        statement = (
            statement.join(
                Enrollment,
                Enrollment.student_id == Student.id,
            )
            .join(
                ClassPlacement,
                ClassPlacement.enrollment_id == Enrollment.id,
            )
            .where(
                Enrollment.academic_year_id == academic_year_id,
                ClassPlacement.end_date.is_(None),
            )
        )
        if class_section_id is not None:
            statement = statement.where(
                ClassPlacement.class_section_id == class_section_id,
            )

    statement = statement.order_by(
        Person.last_name,
        Person.first_name,
        Student.admission_number,
    )
    students = list((await db.execute(statement)).scalars().unique())

    class_map: dict[uuid.UUID, str] = {}
    student_ids = [student.id for student in students]
    if student_ids:
        rows = await db.execute(
            select(
                Enrollment.student_id,
                ClassSection.name,
                ClassPlacement.start_date,
            )
            .join(
                ClassPlacement,
                ClassPlacement.enrollment_id == Enrollment.id,
            )
            .join(
                ClassSection,
                ClassSection.id == ClassPlacement.class_section_id,
            )
            .where(
                Enrollment.student_id.in_(student_ids),
                ClassPlacement.end_date.is_(None),
            )
            .order_by(ClassPlacement.start_date.desc())
        )
        for student_id, class_name, _ in rows.all():
            class_map.setdefault(student_id, class_name)

    items: list[dict[str, Any]] = []
    for student in students:
        person = student.person
        items.append(
            {
                "student_id": student.id,
                "admission_number": student.admission_number,
                "full_name": _full_name(
                    person.first_name,
                    person.middle_name,
                    person.last_name,
                ),
                "admission_date": student.admission_date,
                "status": student.status,
                "current_class": class_map.get(student.id),
            }
        )

    by_status = dict(Counter(item["status"] for item in items))
    total = len(items)
    return {
        "items": _page_items(items, page),
        "total": total,
        "summary": {
            "total_students": total,
            "active_students": by_status.get("ACTIVE", 0),
            "by_status": by_status,
        },
    }


async def attendance_report(
    db: AsyncSession,
    *,
    user: User,
    academic_year_id: uuid.UUID,
    academic_term_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    roles, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"attendance.read"},
        "The attendance.read permission is required.",
    )
    _validate_date_range(from_date, to_date)

    allowed_class_ids: set[uuid.UUID] | None = None
    if not (set(roles) & VIEW_ALL_ATTENDANCE_ROLES):
        staff = await attendance_service.get_staff_for_user(db, user)
        allowed = (
            await attendance_service.teacher_class_ids(
                db,
                staff_id=staff.id,
                academic_year_id=academic_year_id,
            )
            if staff is not None
            else set()
        )
        if class_section_id is not None and class_section_id not in allowed:
            raise ForbiddenError(
                "You can only view attendance for your assigned classes.",
            )
        allowed_class_ids = allowed

    rows, _ = await attendance_service.list_attendance_summary(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        academic_term_id=academic_term_id,
        student_id=student_id,
        from_date=from_date,
        to_date=to_date,
        search=search,
        allowed_class_ids=allowed_class_ids,
    )

    items: list[dict[str, Any]] = []
    total_records = 0
    attended_records = 0
    for row in rows:
        attended = row["present"] + row["late"] + row["half_day"]
        total_records += row["total"]
        attended_records += attended
        items.append(
            {
                "student_id": row["student_id"],
                "admission_number": row["admission_number"],
                "first_name": row["first_name"],
                "last_name": row["last_name"],
                "full_name": f"{row['first_name']} {row['last_name']}",
                "present": row["present"],
                "absent": row["absent"],
                "late": row["late"],
                "excused": row["excused"],
                "half_day": row["half_day"],
                "total": row["total"],
                "attendance_rate": row["attendance_rate"],
            }
        )

    overall_rate = (
        round(attended_records / total_records * 100, 2) if total_records else 0.0
    )
    total = len(items)
    return {
        "items": _page_items(items, page),
        "total": total,
        "summary": {
            "student_count": total,
            "total_records": total_records,
            "attendance_rate": overall_rate,
        },
    }


async def academic_report(
    db: AsyncSession,
    *,
    user: User,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"reports.academic.read"},
        "The reports.academic.read permission is required.",
    )

    rows, _ = await assessment_service.list_published_results(
        db,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        student_id=student_id,
        search=search,
    )

    grouped: dict[uuid.UUID, dict[str, Any]] = {}
    for row in rows:
        entry = grouped.get(row["student_id"])
        if entry is None:
            entry = {
                "student_id": row["student_id"],
                "admission_number": row["admission_number"],
                "first_name": row["first_name"],
                "last_name": row["last_name"],
                "assessment_count": 0,
                "percentage_total": 0.0,
                "total_points": 0,
            }
            grouped[row["student_id"]] = entry

        entry["assessment_count"] += 1
        entry["percentage_total"] += float(row["percentage"])
        entry["total_points"] += int(row["points_snapshot"] or 0)

    items: list[dict[str, Any]] = []
    for entry in grouped.values():
        count = entry["assessment_count"]
        average = round(entry["percentage_total"] / count, 2) if count else 0.0
        items.append(
            {
                "student_id": entry["student_id"],
                "admission_number": entry["admission_number"],
                "first_name": entry["first_name"],
                "last_name": entry["last_name"],
                "full_name": f"{entry['first_name']} {entry['last_name']}",
                "assessment_count": count,
                "average_percentage": average,
                "total_points": entry["total_points"],
            }
        )

    items.sort(key=lambda item: (item["last_name"], item["first_name"]))
    overall_average = (
        round(
            sum(float(row["percentage"]) for row in rows) / len(rows),
            2,
        )
        if rows
        else 0.0
    )
    total = len(items)
    return {
        "items": _page_items(items, page),
        "total": total,
        "summary": {
            "student_count": total,
            "result_count": len(rows),
            "average_percentage": overall_average,
        },
    }


async def report_card_report(
    db: AsyncSession,
    *,
    user: User,
    student_id: uuid.UUID,
    academic_term_id: uuid.UUID,
) -> dict[str, Any]:
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"reports.academic.read"},
        "The reports.academic.read permission is required.",
    )
    return await assessment_service.get_report_card(
        db,
        student_id=student_id,
        academic_term_id=academic_term_id,
    )


async def staff_report(
    db: AsyncSession,
    *,
    user: User,
    department_id: uuid.UUID | None = None,
    employment_status: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"staff.manage"},
        "The staff.manage permission is required.",
    )

    rows, _ = await staff_service.list_staff(
        db,
        department_id=department_id,
        employment_status=employment_status,
        search=search,
    )

    items: list[dict[str, Any]] = []
    for member in rows:
        person = member.person
        department = member.department
        items.append(
            {
                "staff_id": member.id,
                "employee_number": member.employee_number,
                "full_name": _full_name(
                    person.first_name,
                    person.middle_name,
                    person.last_name,
                ),
                "department": department.name if department is not None else None,
                "job_title": member.job_title,
                "employment_type": member.employment_type,
                "employment_status": member.employment_status,
                "hire_date": member.hire_date,
            }
        )

    by_status = dict(Counter(item["employment_status"] for item in items))
    total = len(items)
    return {
        "items": _page_items(items, page),
        "total": total,
        "summary": {
            "total_staff": total,
            "active_staff": by_status.get("ACTIVE", 0),
            "by_status": by_status,
        },
    }


async def financial_report(
    db: AsyncSession,
    *,
    user: User,
    filter_config: dict[str, Any],
) -> dict[str, Any]:
    _, permissions = await _access(db, user)
    _require_any(
        permissions,
        {"reports.financial.read"},
        "The reports.financial.read permission is required.",
    )

    section = (_filter_text(filter_config, "section") or "student_balances").lower()
    academic_year_id = _filter_uuid(filter_config, "academic_year_id")
    academic_term_id = _filter_uuid(filter_config, "academic_term_id")
    student_id = _filter_uuid(filter_config, "student_id")
    payment_id = _filter_uuid(filter_config, "payment_id")
    date_from = _filter_date(filter_config, "date_from")
    date_to = _filter_date(filter_config, "date_to")
    _validate_date_range(date_from, date_to)

    if section == "student_balances":
        report = await finance_report_service.student_balances(
            db,
            academic_year_id=academic_year_id,
            academic_term_id=academic_term_id,
        )
    elif section == "invoice_statements":
        report = await finance_report_service.invoice_statements(
            db,
            student_id=student_id,
            academic_year_id=academic_year_id,
            academic_term_id=academic_term_id,
        )
    elif section == "collections":
        report = await finance_report_service.collections_report(
            db,
            date_from=date_from,
            date_to=date_to,
        )
    elif section == "outstanding_balances":
        report = await finance_report_service.outstanding_balances(
            db,
            student_id=student_id,
            academic_year_id=academic_year_id,
            academic_term_id=academic_term_id,
        )
    elif section == "payment_reconciliation":
        report = await finance_report_service.payment_reconciliation(
            db,
            payment_id=payment_id,
            student_id=student_id,
            date_from=date_from,
            date_to=date_to,
        )
    else:
        raise BadRequestError("The financial report section is not valid.")

    return {"section": section, "report": report}


async def build_report(
    db: AsyncSession,
    *,
    report_type: str,
    filter_config: dict[str, Any],
    user: User,
) -> dict[str, Any]:
    if report_type == "STUDENT_SUMMARY":
        academic_year_id = _filter_uuid(filter_config, "academic_year_id")
        class_section_id = _filter_uuid(filter_config, "class_section_id")
        return await student_report(
            db,
            user=user,
            status=_filter_text(filter_config, "status"),
            search=_filter_text(filter_config, "search"),
            academic_year_id=academic_year_id,
            class_section_id=class_section_id,
        )

    if report_type == "ATTENDANCE_SUMMARY":
        academic_year_id = _filter_uuid(
            filter_config,
            "academic_year_id",
            required=True,
        )
        assert academic_year_id is not None
        return await attendance_report(
            db,
            user=user,
            academic_year_id=academic_year_id,
            academic_term_id=_filter_uuid(filter_config, "academic_term_id"),
            class_section_id=_filter_uuid(filter_config, "class_section_id"),
            student_id=_filter_uuid(filter_config, "student_id"),
            from_date=_filter_date(filter_config, "from_date"),
            to_date=_filter_date(filter_config, "to_date"),
        )

    if report_type == "ACADEMIC_SUMMARY":
        return await academic_report(
            db,
            user=user,
            academic_year_id=_filter_uuid(filter_config, "academic_year_id"),
            academic_term_id=_filter_uuid(filter_config, "academic_term_id"),
            class_section_id=_filter_uuid(filter_config, "class_section_id"),
            subject_id=_filter_uuid(filter_config, "subject_id"),
            student_id=_filter_uuid(filter_config, "student_id"),
        )

    if report_type == "REPORT_CARD":
        student_id = _filter_uuid(
            filter_config,
            "student_id",
            required=True,
        )
        academic_term_id = _filter_uuid(
            filter_config,
            "academic_term_id",
            required=True,
        )
        assert student_id is not None
        assert academic_term_id is not None
        return await report_card_report(
            db,
            user=user,
            student_id=student_id,
            academic_term_id=academic_term_id,
        )

    if report_type == "FINANCIAL_SUMMARY":
        return await financial_report(
            db,
            user=user,
            filter_config=filter_config,
        )

    if report_type == "STAFF_SUMMARY":
        return await staff_report(
            db,
            user=user,
            department_id=_filter_uuid(filter_config, "department_id"),
            employment_status=_filter_text(filter_config, "employment_status"),
            search=_filter_text(filter_config, "search"),
        )

    raise BadRequestError("The report type is not valid.")


async def dashboard_counts(db: AsyncSession) -> dict[str, int]:
    """Small reusable counts for dashboard summaries."""

    active_students = int(
        await db.scalar(
            select(func.count()).select_from(Student).where(Student.status == "ACTIVE")
        )
        or 0
    )
    active_staff = int(
        await db.scalar(
            select(func.count())
            .select_from(Staff)
            .where(Staff.employment_status == "ACTIVE")
        )
        or 0
    )
    active_classes = int(
        await db.scalar(
            select(func.count())
            .select_from(ClassSection)
            .where(ClassSection.is_active.is_(True))
        )
        or 0
    )
    return {
        "active_students": active_students,
        "active_staff": active_staff,
        "active_classes": active_classes,
    }


async def current_year(db: AsyncSession) -> AcademicYear | None:
    return await db.scalar(
        select(AcademicYear).where(AcademicYear.is_current.is_(True))
    )


async def today_attendance_sessions(
    db: AsyncSession,
    *,
    class_ids: set[uuid.UUID],
    today: date,
) -> int:
    if not class_ids:
        return 0
    count = await db.scalar(
        select(func.count())
        .select_from(AttendanceSession)
        .where(
            AttendanceSession.class_section_id.in_(class_ids),
            AttendanceSession.attendance_date == today,
        )
    )
    return int(count or 0)
