"""Full-day attendance, correction workflow and summaries.

The caller commits the transaction. Session rows are locked for state
changes, so two requests cannot submit, lock or edit at the same time.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.models.academics import AcademicTerm, AcademicYear, ClassSection
from app.models.attendance import (
    ATTENDANCE_STATUSES,
    AttendanceCorrectionRequest,
    AttendanceRecord,
    AttendanceSession,
)
from app.models.enrollment import (
    ClassPlacement,
    ClassTeacherAssignment,
    Enrollment,
)
from app.models.identity import Person, User
from app.models.people import Staff, Student
from app.models.timetable import ClassSubjectAssignment


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None

    clean = value.strip()
    return clean or None


def _get_year_for_date_statement(attendance_date: date) -> Any:
    return (
        select(AcademicYear)
        .where(
            AcademicYear.start_date <= attendance_date,
            AcademicYear.end_date >= attendance_date,
        )
        .order_by(AcademicYear.start_date.desc())
        .limit(1)
    )


async def _get_year(db: AsyncSession, year_id: uuid.UUID) -> AcademicYear:
    year = await db.get(AcademicYear, year_id)

    if year is None:
        raise NotFoundError("The academic year does not exist.")

    return year


async def get_year_for_date(
    db: AsyncSession,
    attendance_date: date,
) -> AcademicYear:
    year = await db.scalar(_get_year_for_date_statement(attendance_date))

    if year is None:
        raise BadRequestError(
            "The attendance date is not inside any academic year.",
        )

    return year


# --- Sessions ----------------------------------------------------------


async def get_session(db: AsyncSession, session_id: uuid.UUID) -> AttendanceSession:
    session = await db.get(AttendanceSession, session_id)

    if session is None:
        raise NotFoundError("The attendance session does not exist.")

    return session


async def _lock_session(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> AttendanceSession:
    result = await db.execute(
        select(AttendanceSession)
        .where(AttendanceSession.id == session_id)
        .with_for_update()
    )
    session = result.scalar_one_or_none()

    if session is None:
        raise NotFoundError("The attendance session does not exist.")

    return session


async def list_sessions(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    attendance_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    status: str | None = None,
    search: str | None = None,
    allowed_class_ids: set[uuid.UUID] | None = None,
    page: PageParams | None = None,
) -> tuple[list[AttendanceSession], int]:
    if allowed_class_ids is not None and not allowed_class_ids:
        return [], 0

    if from_date is not None and to_date is not None and from_date > to_date:
        raise BadRequestError("The start date must be on or before the end date.")

    statement = select(AttendanceSession)

    if academic_year_id is not None:
        statement = statement.where(
            AttendanceSession.academic_year_id == academic_year_id,
        )

    if academic_term_id is not None:
        statement = statement.where(
            AttendanceSession.academic_term_id == academic_term_id,
        )

    if class_section_id is not None:
        statement = statement.where(
            AttendanceSession.class_section_id == class_section_id,
        )

    if attendance_date is not None:
        statement = statement.where(
            AttendanceSession.attendance_date == attendance_date,
        )

    if from_date is not None:
        statement = statement.where(AttendanceSession.attendance_date >= from_date)

    if to_date is not None:
        statement = statement.where(AttendanceSession.attendance_date <= to_date)

    if status is not None:
        statement = statement.where(AttendanceSession.status == status)

    if allowed_class_ids is not None:
        statement = statement.where(
            AttendanceSession.class_section_id.in_(allowed_class_ids),
        )

    if search:
        pattern = like_pattern(search)
        matching_sections = select(ClassSection.id).where(
            matches_any(pattern, ClassSection.code, ClassSection.name)
        )
        statement = statement.where(
            AttendanceSession.class_section_id.in_(matching_sections)
        )

    statement = statement.order_by(
        AttendanceSession.attendance_date.desc(),
        AttendanceSession.created_at.desc(),
    )

    return await fetch_page(db, statement, page)


async def create_session(
    db: AsyncSession,
    *,
    class_section_id: uuid.UUID,
    attendance_date: date,
    session_type: str,
    notes: str | None,
    taken_by: User,
) -> AttendanceSession:
    section = await db.get(ClassSection, class_section_id)

    if section is None:
        raise NotFoundError("The class section does not exist.")

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    year = await get_year_for_date(db, attendance_date)

    existing = await db.scalar(
        select(AttendanceSession.id).where(
            AttendanceSession.class_section_id == section.id,
            AttendanceSession.attendance_date == attendance_date,
            AttendanceSession.session_type == session_type,
        )
    )

    if existing is not None:
        raise ConflictError(
            "An attendance session already exists for this class and date.",
        )

    term_id = await db.scalar(
        select(AcademicTerm.id)
        .where(
            AcademicTerm.academic_year_id == year.id,
            AcademicTerm.start_date <= attendance_date,
            AcademicTerm.end_date >= attendance_date,
        )
        .limit(1)
    )

    session = AttendanceSession(
        academic_year_id=year.id,
        academic_term_id=term_id,
        class_section_id=section.id,
        attendance_date=attendance_date,
        session_type=session_type,
        taken_by=taken_by.id,
        status="OPEN",
        notes=_clean_text(notes),
    )
    db.add(session)
    await db.flush()

    return session


async def submit_session(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> AttendanceSession:
    session = await _lock_session(db, session_id)

    if session.status == "SUBMITTED":
        raise ConflictError("The attendance session is already submitted.")

    if session.status == "LOCKED":
        raise ConflictError("The attendance session is locked.")

    session.status = "SUBMITTED"
    session.submitted_at = datetime.now(UTC)
    await db.flush()

    return session


async def lock_session(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> AttendanceSession:
    session = await _lock_session(db, session_id)

    if session.status == "LOCKED":
        raise ConflictError("The attendance session is already locked.")

    if session.status != "SUBMITTED":
        raise ConflictError("Only a submitted session can be locked.")

    pending = await db.scalar(
        select(AttendanceCorrectionRequest.id)
        .join(
            AttendanceRecord,
            AttendanceCorrectionRequest.attendance_record_id == AttendanceRecord.id,
        )
        .where(
            AttendanceRecord.attendance_session_id == session.id,
            AttendanceCorrectionRequest.review_status == "PENDING",
        )
        .limit(1)
    )

    if pending is not None:
        raise ConflictError(
            "The session has pending correction requests.",
        )

    session.status = "LOCKED"
    session.locked_at = datetime.now(UTC)
    await db.flush()

    return session


# --- Attendance records ------------------------------------------------


def _check_session_open(session: AttendanceSession) -> None:
    if session.status == "LOCKED":
        raise ConflictError("The attendance session is locked.")

    if session.status != "OPEN":
        raise ConflictError(
            "The attendance session is submitted. Request a correction instead.",
        )


async def _valid_student_ids(
    db: AsyncSession,
    *,
    session: AttendanceSession,
    student_ids: list[uuid.UUID],
) -> set[uuid.UUID]:
    if not student_ids:
        return set()

    rows = await db.execute(
        select(Enrollment.student_id)
        .join(ClassPlacement, ClassPlacement.enrollment_id == Enrollment.id)
        .where(
            Enrollment.student_id.in_(student_ids),
            Enrollment.academic_year_id == session.academic_year_id,
            ClassPlacement.class_section_id == session.class_section_id,
            ClassPlacement.start_date <= session.attendance_date,
            or_(
                ClassPlacement.end_date.is_(None),
                ClassPlacement.end_date >= session.attendance_date,
            ),
        )
    )
    return set(rows.scalars())


async def _session_record_rows(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> list[dict[str, Any]]:
    statement = (
        select(
            AttendanceRecord.id,
            AttendanceRecord.attendance_session_id,
            AttendanceRecord.student_id,
            Student.admission_number,
            Person.first_name,
            Person.last_name,
            AttendanceRecord.status,
            AttendanceRecord.arrival_time,
            AttendanceRecord.remarks,
            AttendanceRecord.recorded_by,
            AttendanceRecord.created_at,
            AttendanceRecord.updated_at,
        )
        .join(Student, AttendanceRecord.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(AttendanceRecord.attendance_session_id == session_id)
        .order_by(
            Person.last_name,
            Person.first_name,
            Student.admission_number,
        )
    )

    rows = await db.execute(statement)
    return [dict(row._mapping) for row in rows]


async def list_session_records(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> list[dict[str, Any]]:
    await get_session(db, session_id)
    return await _session_record_rows(db, session_id)


async def bulk_record_attendance(
    db: AsyncSession,
    session_id: uuid.UUID,
    *,
    records: list[dict[str, Any]],
    user: User,
) -> list[dict[str, Any]]:
    session = await _lock_session(db, session_id)
    _check_session_open(session)

    if not records:
        raise BadRequestError("At least one attendance record is required.")

    student_ids = [entry["student_id"] for entry in records]

    if len(set(student_ids)) != len(student_ids):
        raise BadRequestError("A student appears more than once in the records.")

    valid_ids = await _valid_student_ids(
        db,
        session=session,
        student_ids=student_ids,
    )
    missing = [
        str(student_id) for student_id in student_ids if student_id not in valid_ids
    ]

    if missing:
        raise BadRequestError(
            "Some students are not placed in this class on the attendance date.",
        )

    existing_rows = await db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.attendance_session_id == session.id,
            AttendanceRecord.student_id.in_(student_ids),
        )
    )
    existing = {row.student_id: row for row in existing_rows.scalars()}

    for entry in records:
        student_id = entry["student_id"]
        status = entry["status"]
        arrival_time = entry.get("arrival_time")
        remarks = _clean_text(entry.get("remarks"))

        record = existing.get(student_id)

        if record is None:
            db.add(
                AttendanceRecord(
                    attendance_session_id=session.id,
                    student_id=student_id,
                    status=status,
                    arrival_time=arrival_time,
                    remarks=remarks,
                    recorded_by=user.id,
                )
            )
        else:
            record.status = status
            record.arrival_time = arrival_time
            record.remarks = remarks
            record.recorded_by = user.id

    session.taken_by = user.id
    await db.flush()

    return await _session_record_rows(db, session.id)


# --- Correction requests -----------------------------------------------


async def get_attendance_record(
    db: AsyncSession,
    record_id: uuid.UUID,
) -> AttendanceRecord:
    record = await db.get(AttendanceRecord, record_id)

    if record is None:
        raise NotFoundError("The attendance record does not exist.")

    return record


async def get_correction_request(
    db: AsyncSession,
    request_id: uuid.UUID,
) -> AttendanceCorrectionRequest:
    correction = await db.get(AttendanceCorrectionRequest, request_id)

    if correction is None:
        raise NotFoundError("The attendance correction request does not exist.")

    return correction


async def list_correction_requests(
    db: AsyncSession,
    *,
    status: str | None = None,
    attendance_record_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    requested_by_user_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[AttendanceCorrectionRequest], int]:
    statement = select(AttendanceCorrectionRequest)

    if session_id is not None:
        statement = statement.join(
            AttendanceRecord,
            AttendanceCorrectionRequest.attendance_record_id == AttendanceRecord.id,
        ).where(AttendanceRecord.attendance_session_id == session_id)

    if status is not None:
        statement = statement.where(
            AttendanceCorrectionRequest.review_status == status,
        )

    if attendance_record_id is not None:
        statement = statement.where(
            AttendanceCorrectionRequest.attendance_record_id == attendance_record_id,
        )

    if requested_by_user_id is not None:
        statement = statement.where(
            AttendanceCorrectionRequest.requested_by == requested_by_user_id,
        )

    if search:
        pattern = like_pattern(search)
        statement = statement.where(
            matches_any(
                pattern,
                AttendanceCorrectionRequest.reason,
                AttendanceCorrectionRequest.proposed_remarks,
            )
        )

    statement = statement.order_by(AttendanceCorrectionRequest.created_at.desc())

    return await fetch_page(db, statement, page)


async def create_correction_request(
    db: AsyncSession,
    *,
    attendance_record_id: uuid.UUID,
    proposed_status: str,
    proposed_arrival_time: Any,
    proposed_arrival_time_given: bool,
    proposed_remarks: str | None,
    proposed_remarks_given: bool,
    reason: str,
    requested_by: User,
) -> AttendanceCorrectionRequest:
    record = await get_attendance_record(db, attendance_record_id)
    session = await get_session(db, record.attendance_session_id)

    if session.status == "OPEN":
        raise ConflictError(
            "The attendance session is open. Edit the attendance record directly.",
        )

    if session.status == "LOCKED":
        raise ConflictError("The attendance session is locked.")

    if proposed_status not in ATTENDANCE_STATUSES:
        raise BadRequestError("The attendance status is not valid.")

    pending = await db.scalar(
        select(AttendanceCorrectionRequest.id).where(
            AttendanceCorrectionRequest.attendance_record_id == record.id,
            AttendanceCorrectionRequest.review_status == "PENDING",
        )
    )

    if pending is not None:
        raise ConflictError(
            "A correction request is already pending for this record.",
        )

    clean_reason = _clean_text(reason)

    if clean_reason is None:
        raise BadRequestError("The correction reason is required.")

    new_arrival = (
        proposed_arrival_time if proposed_arrival_time_given else record.arrival_time
    )
    new_remarks = (
        _clean_text(proposed_remarks) if proposed_remarks_given else record.remarks
    )

    if (
        proposed_status == record.status
        and new_arrival == record.arrival_time
        and new_remarks == record.remarks
    ):
        raise BadRequestError("The correction does not change the attendance record.")

    correction = AttendanceCorrectionRequest(
        attendance_record_id=record.id,
        requested_by=requested_by.id,
        old_status=record.status,
        proposed_status=proposed_status,
        old_arrival_time=record.arrival_time,
        proposed_arrival_time=new_arrival,
        old_remarks=record.remarks,
        proposed_remarks=new_remarks,
        reason=clean_reason,
        review_status="PENDING",
    )
    db.add(correction)
    await db.flush()

    return correction


async def review_correction_request(
    db: AsyncSession,
    request_id: uuid.UUID,
    *,
    reviewer: User,
    approve: bool,
    review_comment: str | None,
) -> AttendanceCorrectionRequest:
    result = await db.execute(
        select(AttendanceCorrectionRequest)
        .where(AttendanceCorrectionRequest.id == request_id)
        .with_for_update()
    )
    correction = result.scalar_one_or_none()

    if correction is None:
        raise NotFoundError("The attendance correction request does not exist.")

    if correction.review_status != "PENDING":
        raise ConflictError("The correction request has already been reviewed.")

    if correction.requested_by == reviewer.id:
        raise ForbiddenError(
            "A different reviewer must decide the correction request.",
        )

    record = await db.get(AttendanceRecord, correction.attendance_record_id)

    if record is None:
        raise NotFoundError("The attendance record does not exist.")

    session = await get_session(db, record.attendance_session_id)

    if session.status == "LOCKED":
        raise ConflictError("The attendance session is locked.")

    if approve:
        record.status = correction.proposed_status
        record.arrival_time = correction.proposed_arrival_time
        record.remarks = correction.proposed_remarks
        record.recorded_by = reviewer.id

    correction.review_status = "APPROVED" if approve else "REJECTED"
    correction.reviewed_by = reviewer.id
    correction.reviewed_at = datetime.now(UTC)
    correction.review_comment = _clean_text(review_comment)
    await db.flush()

    return correction


# --- Teacher access ----------------------------------------------------


async def get_staff_for_user(db: AsyncSession, user: User) -> Staff | None:
    """Match a login account to a staff record by email address."""

    return await db.scalar(
        select(Staff)
        .join(Person, Staff.person_id == Person.id)
        .where(func.lower(Person.email) == user.email.strip().lower())
    )


async def teacher_can_take_attendance(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    class_section_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    attendance_date: date,
) -> bool:
    """A teacher can mark a class they teach or lead on the date."""

    class_teacher = await db.scalar(
        select(ClassTeacherAssignment.id)
        .where(
            ClassTeacherAssignment.staff_id == staff_id,
            ClassTeacherAssignment.class_section_id == class_section_id,
            ClassTeacherAssignment.academic_year_id == academic_year_id,
            ClassTeacherAssignment.effective_from <= attendance_date,
            or_(
                ClassTeacherAssignment.effective_to.is_(None),
                ClassTeacherAssignment.effective_to >= attendance_date,
            ),
        )
        .limit(1)
    )

    if class_teacher is not None:
        return True

    subject_teacher = await db.scalar(
        select(ClassSubjectAssignment.id)
        .where(
            ClassSubjectAssignment.staff_id == staff_id,
            ClassSubjectAssignment.class_section_id == class_section_id,
            ClassSubjectAssignment.academic_year_id == academic_year_id,
            ClassSubjectAssignment.effective_from <= attendance_date,
            or_(
                ClassSubjectAssignment.effective_to.is_(None),
                ClassSubjectAssignment.effective_to >= attendance_date,
            ),
        )
        .limit(1)
    )

    return subject_teacher is not None


async def teacher_class_ids(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    academic_year_id: uuid.UUID | None = None,
) -> set[uuid.UUID]:
    """Class sections a teacher leads or teaches in the academic year."""

    class_ids: set[uuid.UUID] = set()

    class_statement = select(ClassTeacherAssignment.class_section_id).where(
        ClassTeacherAssignment.staff_id == staff_id,
    )
    subject_statement = select(ClassSubjectAssignment.class_section_id).where(
        ClassSubjectAssignment.staff_id == staff_id,
    )

    if academic_year_id is not None:
        class_statement = class_statement.where(
            ClassTeacherAssignment.academic_year_id == academic_year_id,
        )
        subject_statement = subject_statement.where(
            ClassSubjectAssignment.academic_year_id == academic_year_id,
        )

    class_rows = await db.execute(class_statement)
    class_ids.update(class_rows.scalars())

    subject_rows = await db.execute(subject_statement)
    class_ids.update(subject_rows.scalars())

    return class_ids


# --- Summary -----------------------------------------------------------


async def list_attendance_summary(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    class_section_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    allowed_class_ids: set[uuid.UUID] | None = None,
    page: PageParams | None = None,
) -> tuple[list[dict[str, Any]], int]:
    year = await _get_year(db, academic_year_id)

    if from_date is not None and to_date is not None and from_date > to_date:
        raise BadRequestError("The start date must be on or before the end date.")

    if allowed_class_ids is not None and not allowed_class_ids:
        return [], 0

    if academic_term_id is not None:
        term = await db.get(AcademicTerm, academic_term_id)

        if term is None:
            raise NotFoundError("The academic term does not exist.")

    def status_count(status: str) -> Any:
        return func.coalesce(
            func.sum(case((AttendanceRecord.status == status, 1), else_=0)),
            0,
        )

    statement = (
        select(
            Student.id.label("student_id"),
            Student.admission_number,
            Person.first_name,
            Person.last_name,
            status_count("PRESENT").label("present"),
            status_count("ABSENT").label("absent"),
            status_count("LATE").label("late"),
            status_count("EXCUSED").label("excused"),
            status_count("HALF_DAY").label("half_day"),
            func.count(AttendanceRecord.id).label("total"),
        )
        .join(AttendanceRecord, AttendanceRecord.student_id == Student.id)
        .join(
            AttendanceSession,
            AttendanceRecord.attendance_session_id == AttendanceSession.id,
        )
        .join(Person, Student.person_id == Person.id)
        .where(
            AttendanceSession.academic_year_id == year.id,
            AttendanceSession.status.in_(("SUBMITTED", "LOCKED")),
        )
        .group_by(
            Student.id,
            Student.admission_number,
            Person.first_name,
            Person.last_name,
        )
        .order_by(
            Person.last_name,
            Person.first_name,
            Student.admission_number,
        )
    )

    if class_section_id is not None:
        statement = statement.where(
            AttendanceSession.class_section_id == class_section_id,
        )

    if academic_term_id is not None:
        statement = statement.where(
            AttendanceSession.academic_term_id == academic_term_id,
        )

    if student_id is not None:
        statement = statement.where(AttendanceRecord.student_id == student_id)

    if from_date is not None:
        statement = statement.where(
            AttendanceSession.attendance_date >= from_date,
        )

    if to_date is not None:
        statement = statement.where(
            AttendanceSession.attendance_date <= to_date,
        )

    if allowed_class_ids is not None:
        statement = statement.where(
            AttendanceSession.class_section_id.in_(allowed_class_ids),
        )

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                Person.first_name,
                Person.last_name,
                Student.admission_number,
            )
        )

    total = int(
        await db.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
        or 0
    )

    if page is not None:
        statement = statement.limit(page.limit).offset(page.offset)

    rows = await db.execute(statement)
    summary: list[dict[str, Any]] = []

    for row in rows:
        data = dict(row._mapping)
        present = int(data["present"] or 0)
        absent = int(data["absent"] or 0)
        late = int(data["late"] or 0)
        excused = int(data["excused"] or 0)
        half_day = int(data["half_day"] or 0)
        total = int(data["total"] or 0)
        attended = present + late + half_day
        rate = round(attended / total * 100, 2) if total else 0.0

        summary.append(
            {
                "student_id": data["student_id"],
                "admission_number": data["admission_number"],
                "first_name": data["first_name"],
                "last_name": data["last_name"],
                "present": present,
                "absent": absent,
                "late": late,
                "excused": excused,
                "half_day": half_day,
                "total": total,
                "attendance_rate": rate,
            }
        )

    return summary, total
