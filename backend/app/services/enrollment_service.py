"""Enrollments, class placements, transfers and annual promotion.

The caller commits the transaction. Rules that span several rows are
checked here, and rows that take part in capacity checks are locked, so
two concurrent requests cannot exceed a class capacity.

A placement is in one class section from ``start_date`` to ``end_date``,
both inclusive. A null ``end_date`` means the placement is active.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.models.academics import AcademicYear, ClassSection, GradeLevel
from app.models.enrollment import (
    ClassPlacement,
    ClassTeacherAssignment,
    Enrollment,
    PromotionDecision,
)
from app.models.identity import Person, User
from app.models.people import Staff, Student

PLACEMENTS_NEED_SECTION = ("PROMOTE", "REPEAT")
DECISIONS_WITHOUT_SECTION = ("TRANSFER", "WITHDRAW", "UNASSIGNED")


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None

    clean = value.strip()
    return clean or None


def _end_of_period(end_date: date | None, year: AcademicYear) -> date:
    """The last day a period covers, for overlap checks."""

    return end_date if end_date is not None else year.end_date


# --- Lookups -----------------------------------------------------------


async def get_enrollment(db: AsyncSession, enrollment_id: uuid.UUID) -> Enrollment:
    enrollment = await db.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise NotFoundError("The enrollment does not exist.")

    return enrollment


async def _lock_enrollment(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
) -> Enrollment:
    result = await db.execute(
        select(Enrollment).where(Enrollment.id == enrollment_id).with_for_update()
    )
    enrollment = result.scalar_one_or_none()

    if enrollment is None:
        raise NotFoundError("The enrollment does not exist.")

    return enrollment


async def _get_year(db: AsyncSession, year_id: uuid.UUID) -> AcademicYear:
    year = await db.get(AcademicYear, year_id)

    if year is None:
        raise NotFoundError("The academic year does not exist.")

    return year


async def _get_section(db: AsyncSession, section_id: uuid.UUID) -> ClassSection:
    section = await db.get(ClassSection, section_id)

    if section is None:
        raise NotFoundError("The class section does not exist.")

    return section


async def _lock_section(db: AsyncSession, section_id: uuid.UUID) -> ClassSection:
    """Lock the class section row so capacity checks run one at a time."""

    result = await db.execute(
        select(ClassSection).where(ClassSection.id == section_id).with_for_update()
    )
    section = result.scalar_one_or_none()

    if section is None:
        raise NotFoundError("The class section does not exist.")

    return section


async def _get_active_placement(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
) -> ClassPlacement | None:
    return await db.scalar(
        select(ClassPlacement).where(
            ClassPlacement.enrollment_id == enrollment_id,
            ClassPlacement.end_date.is_(None),
        )
    )


# --- Enrollments -------------------------------------------------------


def _matching_student_ids(pattern: str) -> Any:
    return (
        select(Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(
            matches_any(
                pattern,
                Person.first_name,
                Person.last_name,
                Student.admission_number,
            )
        )
    )


async def list_enrollments(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    status: str | None = None,
    class_section_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Enrollment], int]:
    statement = select(Enrollment)

    if class_section_id is not None:
        statement = statement.join(
            ClassPlacement,
            ClassPlacement.enrollment_id == Enrollment.id,
        ).where(
            ClassPlacement.class_section_id == class_section_id,
            ClassPlacement.end_date.is_(None),
        )

    if academic_year_id is not None:
        statement = statement.where(Enrollment.academic_year_id == academic_year_id)

    if student_id is not None:
        statement = statement.where(Enrollment.student_id == student_id)

    if status is not None:
        statement = statement.where(Enrollment.status == status)

    if search:
        statement = statement.where(
            Enrollment.student_id.in_(_matching_student_ids(like_pattern(search)))
        )

    statement = statement.order_by(
        Enrollment.enrollment_date.desc(),
        Enrollment.created_at,
    )

    return await fetch_page(db, statement, page)


async def create_enrollment(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    enrollment_date: date,
    notes: str | None = None,
) -> Enrollment:
    if await db.get(Student, student_id) is None:
        raise NotFoundError("The student does not exist.")

    await _get_year(db, academic_year_id)

    existing = await db.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == student_id,
            Enrollment.academic_year_id == academic_year_id,
        )
    )

    if existing is not None:
        raise ConflictError(
            "The student is already enrolled for this academic year.",
        )

    enrollment = Enrollment(
        student_id=student_id,
        academic_year_id=academic_year_id,
        enrollment_date=enrollment_date,
        status="ENROLLED",
        notes=_clean_text(notes),
    )
    db.add(enrollment)
    await db.flush()

    return enrollment


async def update_enrollment(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
    *,
    status: str | None = None,
    notes: str | None = None,
    notes_given: bool = False,
) -> Enrollment:
    enrollment = await get_enrollment(db, enrollment_id)

    if status is not None:
        enrollment.status = status

        # A student who leaves the school does not stay in a class.
        if status != "ENROLLED":
            active = await _get_active_placement(db, enrollment.id)

            if active is not None:
                year = await _get_year(db, enrollment.academic_year_id)
                close_date = min(max(date.today(), active.start_date), year.end_date)
                active.end_date = close_date

    if notes_given:
        enrollment.notes = _clean_text(notes)

    await db.flush()

    return enrollment


# --- Placements --------------------------------------------------------


def _check_placement_dates(
    year: AcademicYear,
    *,
    start_date: date,
    end_date: date | None,
) -> None:
    if start_date < year.start_date or start_date > year.end_date:
        raise BadRequestError(
            "The placement start date must fall inside the academic year "
            f"({year.start_date} to {year.end_date}).",
        )

    if end_date is not None:
        if end_date < start_date:
            raise BadRequestError(
                "The placement end date must be on or after the start date.",
            )

        if end_date > year.end_date:
            raise BadRequestError(
                "The placement end date must fall inside the academic year "
                f"({year.start_date} to {year.end_date}).",
            )


async def _placement_overlaps(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
    *,
    start_date: date,
    end_date: date | None,
    year: AcademicYear,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(ClassPlacement.id).where(
        ClassPlacement.enrollment_id == enrollment_id,
        ClassPlacement.start_date <= _end_of_period(end_date, year),
        or_(
            ClassPlacement.end_date.is_(None),
            ClassPlacement.end_date >= start_date,
        ),
    )

    if exclude_id is not None:
        statement = statement.where(ClassPlacement.id != exclude_id)

    return await db.scalar(statement) is not None


async def _active_count(
    db: AsyncSession,
    *,
    class_section_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> int:
    count = await db.scalar(
        select(func.count())
        .select_from(ClassPlacement)
        .join(Enrollment, ClassPlacement.enrollment_id == Enrollment.id)
        .where(
            ClassPlacement.class_section_id == class_section_id,
            Enrollment.academic_year_id == academic_year_id,
            ClassPlacement.end_date.is_(None),
        )
    )
    return int(count or 0)


async def _check_capacity(
    db: AsyncSession,
    section: ClassSection,
    *,
    academic_year_id: uuid.UUID,
) -> None:
    if section.capacity is None:
        return

    if (
        await _active_count(
            db,
            class_section_id=section.id,
            academic_year_id=academic_year_id,
        )
        >= section.capacity
    ):
        raise ConflictError("The class section is full.")


async def list_placements(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
) -> list[ClassPlacement]:
    await get_enrollment(db, enrollment_id)

    rows = await db.execute(
        select(ClassPlacement)
        .where(ClassPlacement.enrollment_id == enrollment_id)
        .order_by(ClassPlacement.start_date, ClassPlacement.created_at)
    )
    return list(rows.scalars())


async def add_placement(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
    *,
    class_section_id: uuid.UUID,
    start_date: date,
    reason: str,
    notes: str | None = None,
) -> ClassPlacement:
    enrollment = await _lock_enrollment(db, enrollment_id)
    year = await _get_year(db, enrollment.academic_year_id)
    section = await _get_section(db, class_section_id)

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    _check_placement_dates(year, start_date=start_date, end_date=None)

    if await _get_active_placement(db, enrollment.id) is not None:
        raise ConflictError(
            "The enrollment already has an active placement. "
            "Use a transfer to change the class.",
        )

    if await _placement_overlaps(
        db,
        enrollment.id,
        start_date=start_date,
        end_date=None,
        year=year,
    ):
        raise ConflictError("The placement overlaps an earlier placement period.")

    # Lock the section before the capacity check. The lock is held until
    # the caller commits, so two requests cannot take the last seat.
    locked_section = await _lock_section(db, class_section_id)
    await _check_capacity(
        db,
        locked_section,
        academic_year_id=enrollment.academic_year_id,
    )

    placement = ClassPlacement(
        enrollment_id=enrollment.id,
        class_section_id=locked_section.id,
        start_date=start_date,
        end_date=None,
        reason=reason,
        notes=_clean_text(notes),
    )
    db.add(placement)
    await db.flush()

    return placement


async def transfer_student(
    db: AsyncSession,
    enrollment_id: uuid.UUID,
    *,
    class_section_id: uuid.UUID,
    effective_date: date,
    notes: str | None = None,
) -> ClassPlacement:
    """Move a student to another class and keep the old placement."""

    enrollment = await _lock_enrollment(db, enrollment_id)
    year = await _get_year(db, enrollment.academic_year_id)
    active = await _get_active_placement(db, enrollment.id)

    if active is None:
        raise BadRequestError(
            "The enrollment has no active placement to transfer.",
        )

    if effective_date <= active.start_date:
        raise BadRequestError(
            "The transfer date must be after the current placement start date.",
        )

    _check_placement_dates(year, start_date=effective_date, end_date=None)

    section = await _get_section(db, class_section_id)

    if section.id == active.class_section_id:
        raise BadRequestError("The student is already in this class.")

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    locked_section = await _lock_section(db, class_section_id)
    await _check_capacity(
        db,
        locked_section,
        academic_year_id=enrollment.academic_year_id,
    )

    # Close the old placement the day before the transfer.
    active.end_date = effective_date - timedelta(days=1)
    await db.flush()

    placement = ClassPlacement(
        enrollment_id=enrollment.id,
        class_section_id=locked_section.id,
        start_date=effective_date,
        end_date=None,
        reason="TRANSFER",
        notes=_clean_text(notes),
    )
    db.add(placement)
    await db.flush()

    return placement


async def get_class_roster(
    db: AsyncSession,
    *,
    class_section_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """Active class members for one class section and academic year."""

    await _get_section(db, class_section_id)
    await _get_year(db, academic_year_id)

    statement = (
        select(
            ClassPlacement.id.label("placement_id"),
            ClassPlacement.enrollment_id,
            ClassPlacement.start_date.label("placement_start_date"),
            Student.id.label("student_id"),
            Student.admission_number,
            Person.first_name,
            Person.last_name,
        )
        .join(Enrollment, ClassPlacement.enrollment_id == Enrollment.id)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(
            ClassPlacement.class_section_id == class_section_id,
            ClassPlacement.end_date.is_(None),
            Enrollment.academic_year_id == academic_year_id,
        )
        .order_by(
            Person.last_name,
            Person.first_name,
            Student.admission_number,
        )
    )

    rows = await db.execute(statement)
    return [dict(row._mapping) for row in rows]


# --- Class teacher assignments -----------------------------------------


async def get_class_teacher_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
) -> ClassTeacherAssignment:
    assignment = await db.get(ClassTeacherAssignment, assignment_id)

    if assignment is None:
        raise NotFoundError("The class teacher assignment does not exist.")

    return assignment


async def list_class_teacher_assignments(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    staff_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[ClassTeacherAssignment], int]:
    statement = select(ClassTeacherAssignment)

    if academic_year_id is not None:
        statement = statement.where(
            ClassTeacherAssignment.academic_year_id == academic_year_id,
        )

    if class_section_id is not None:
        statement = statement.where(
            ClassTeacherAssignment.class_section_id == class_section_id,
        )

    if staff_id is not None:
        statement = statement.where(ClassTeacherAssignment.staff_id == staff_id)

    if search:
        pattern = like_pattern(search)
        matching_staff = (
            select(Staff.id)
            .join(Person, Staff.person_id == Person.id)
            .where(
                matches_any(
                    pattern,
                    Person.first_name,
                    Person.last_name,
                    Staff.employee_number,
                )
            )
        )
        matching_sections = select(ClassSection.id).where(
            matches_any(pattern, ClassSection.code, ClassSection.name)
        )
        statement = statement.where(
            or_(
                ClassTeacherAssignment.staff_id.in_(matching_staff),
                ClassTeacherAssignment.class_section_id.in_(matching_sections),
            )
        )

    statement = statement.order_by(
        ClassTeacherAssignment.effective_from.desc(),
        ClassTeacherAssignment.created_at,
    )

    return await fetch_page(db, statement, page)


def _check_teacher_dates(
    year: AcademicYear,
    *,
    effective_from: date,
    effective_to: date | None,
) -> None:
    if effective_from < year.start_date or effective_from > year.end_date:
        raise BadRequestError(
            "The assignment start date must fall inside the academic year "
            f"({year.start_date} to {year.end_date}).",
        )

    if effective_to is not None:
        if effective_to < effective_from:
            raise BadRequestError(
                "The assignment end date must be on or after the start date.",
            )

        if effective_to > year.end_date:
            raise BadRequestError(
                "The assignment end date must fall inside the academic year "
                f"({year.start_date} to {year.end_date}).",
            )


async def _teacher_assignment_overlaps(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    class_section_id: uuid.UUID,
    year: AcademicYear,
    effective_from: date,
    effective_to: date | None,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(ClassTeacherAssignment.id).where(
        ClassTeacherAssignment.academic_year_id == academic_year_id,
        ClassTeacherAssignment.class_section_id == class_section_id,
        ClassTeacherAssignment.effective_from <= _end_of_period(effective_to, year),
        or_(
            ClassTeacherAssignment.effective_to.is_(None),
            ClassTeacherAssignment.effective_to >= effective_from,
        ),
    )

    if exclude_id is not None:
        statement = statement.where(ClassTeacherAssignment.id != exclude_id)

    return await db.scalar(statement) is not None


async def create_class_teacher_assignment(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    class_section_id: uuid.UUID,
    staff_id: uuid.UUID,
    effective_from: date,
    effective_to: date | None = None,
) -> ClassTeacherAssignment:
    year = await _get_year(db, academic_year_id)
    await _get_section(db, class_section_id)

    if await db.get(Staff, staff_id) is None:
        raise NotFoundError("The staff member does not exist.")

    _check_teacher_dates(
        year,
        effective_from=effective_from,
        effective_to=effective_to,
    )

    if await _teacher_assignment_overlaps(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        year=year,
        effective_from=effective_from,
        effective_to=effective_to,
    ):
        raise ConflictError(
            "This class already has a class teacher for part of this period.",
        )

    assignment = ClassTeacherAssignment(
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        staff_id=staff_id,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    db.add(assignment)
    await db.flush()

    return assignment


async def update_class_teacher_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    *,
    effective_to: date,
) -> ClassTeacherAssignment:
    assignment = await get_class_teacher_assignment(db, assignment_id)
    year = await _get_year(db, assignment.academic_year_id)

    _check_teacher_dates(
        year,
        effective_from=assignment.effective_from,
        effective_to=effective_to,
    )

    if await _teacher_assignment_overlaps(
        db,
        academic_year_id=assignment.academic_year_id,
        class_section_id=assignment.class_section_id,
        year=year,
        effective_from=assignment.effective_from,
        effective_to=effective_to,
        exclude_id=assignment.id,
    ):
        raise ConflictError(
            "The new end date overlaps another assignment for this class.",
        )

    assignment.effective_to = effective_to
    await db.flush()

    return assignment


# --- Promotion decisions -----------------------------------------------


async def get_promotion_decision(
    db: AsyncSession,
    decision_id: uuid.UUID,
) -> PromotionDecision:
    decision = await db.get(PromotionDecision, decision_id)

    if decision is None:
        raise NotFoundError("The promotion decision does not exist.")

    return decision


async def list_promotion_decisions(
    db: AsyncSession,
    *,
    source_academic_year_id: uuid.UUID | None = None,
    target_academic_year_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    status: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[PromotionDecision], int]:
    statement = select(PromotionDecision)

    if source_academic_year_id is not None:
        statement = statement.where(
            PromotionDecision.source_academic_year_id == source_academic_year_id,
        )

    if target_academic_year_id is not None:
        statement = statement.where(
            PromotionDecision.target_academic_year_id == target_academic_year_id,
        )

    if student_id is not None:
        statement = statement.where(PromotionDecision.student_id == student_id)

    if status is not None:
        statement = statement.where(PromotionDecision.status == status)

    if search:
        statement = statement.where(
            PromotionDecision.student_id.in_(
                _matching_student_ids(like_pattern(search))
            )
        )

    statement = statement.order_by(PromotionDecision.created_at)

    return await fetch_page(db, statement, page)


async def _validate_target_section(
    db: AsyncSession,
    *,
    decision: str,
    target_class_section_id: uuid.UUID | None,
    enrollment: Enrollment,
) -> ClassSection | None:
    if decision in DECISIONS_WITHOUT_SECTION:
        if target_class_section_id is not None:
            raise BadRequestError(
                "This decision must not include a target class section.",
            )
        return None

    if target_class_section_id is None:
        raise BadRequestError(
            "This decision needs a target class section.",
        )

    section = await _get_section(db, target_class_section_id)

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    active = await _get_active_placement(db, enrollment.id)

    if active is None:
        if decision == "REPEAT":
            raise BadRequestError(
                "A repeat decision needs a current class placement.",
            )
        return section

    current_section = await _get_section(db, active.class_section_id)
    current_grade = await db.get(GradeLevel, current_section.grade_level_id)
    target_grade = await db.get(GradeLevel, section.grade_level_id)

    if current_grade is None or target_grade is None:
        raise BadRequestError("The grade level does not exist.")

    if decision == "PROMOTE":
        next_grade = await db.scalar(
            select(GradeLevel).where(GradeLevel.sequence == current_grade.sequence + 1)
        )

        if next_grade is None:
            raise BadRequestError(
                "There is no next grade level after the current grade.",
            )

        if section.grade_level_id != next_grade.id:
            raise BadRequestError(
                "The target class section is not in the next grade level.",
            )
    elif section.grade_level_id != current_section.grade_level_id:
        raise BadRequestError(
            "A repeat decision must use the same grade level.",
        )

    return section


async def propose_promotion_decision(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    source_academic_year_id: uuid.UUID,
    target_academic_year_id: uuid.UUID,
    decision: str,
    target_class_section_id: uuid.UUID | None,
    notes: str | None,
    proposed_by_user: User,
) -> PromotionDecision:
    if await db.get(Student, student_id) is None:
        raise NotFoundError("The student does not exist.")

    source_year = await _get_year(db, source_academic_year_id)
    target_year = await _get_year(db, target_academic_year_id)

    if target_year.id == source_year.id:
        raise BadRequestError(
            "The target academic year must differ from the source year.",
        )

    if target_year.start_date <= source_year.start_date:
        raise BadRequestError(
            "The target academic year must start after the source year.",
        )

    if target_year.status == "CLOSED":
        raise BadRequestError("The target academic year is closed.")

    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.academic_year_id == source_year.id,
        )
    )

    if enrollment is None:
        raise BadRequestError(
            "The student is not enrolled in the source academic year.",
        )

    target_enrollment = await db.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == student_id,
            Enrollment.academic_year_id == target_year.id,
        )
    )

    if target_enrollment is not None:
        raise ConflictError(
            "The student is already enrolled in the target academic year.",
        )

    existing = await db.scalar(
        select(PromotionDecision.id).where(
            PromotionDecision.student_id == student_id,
            PromotionDecision.source_academic_year_id == source_year.id,
        )
    )

    if existing is not None:
        raise ConflictError(
            "A promotion decision already exists for this student and year.",
        )

    await _validate_target_section(
        db,
        decision=decision,
        target_class_section_id=target_class_section_id,
        enrollment=enrollment,
    )

    record = PromotionDecision(
        student_id=student_id,
        source_academic_year_id=source_year.id,
        target_academic_year_id=target_year.id,
        decision=decision,
        target_class_section_id=target_class_section_id,
        status="PROPOSED",
        notes=_clean_text(notes),
        proposed_by_user_id=proposed_by_user.id,
    )
    db.add(record)
    await db.flush()

    return record


async def _close_source_enrollment(
    db: AsyncSession,
    *,
    decision: PromotionDecision,
) -> None:
    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == decision.student_id,
            Enrollment.academic_year_id == decision.source_academic_year_id,
        )
    )

    if enrollment is None:
        raise ConflictError(
            "The student is not enrolled in the source academic year.",
        )

    enrollment.status = (
        "TRANSFERRED" if decision.decision == "TRANSFER" else "WITHDRAWN"
    )

    source_year = await _get_year(db, decision.source_academic_year_id)
    active = await _get_active_placement(db, enrollment.id)

    if active is not None and active.start_date <= source_year.end_date:
        active.end_date = source_year.end_date

    await db.flush()


async def _apply_next_year_enrollment(
    db: AsyncSession,
    *,
    decision: PromotionDecision,
) -> Enrollment:
    target_year = await _get_year(db, decision.target_academic_year_id)

    if target_year.status == "CLOSED":
        raise BadRequestError("The target academic year is closed.")

    existing = await db.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == decision.student_id,
            Enrollment.academic_year_id == target_year.id,
        )
    )

    if existing is not None:
        raise ConflictError(
            "The student is already enrolled in the target academic year.",
        )

    section: ClassSection | None = None

    if decision.decision in PLACEMENTS_NEED_SECTION:
        section_id = decision.target_class_section_id

        if section_id is None:
            raise BadRequestError("This decision needs a target class section.")

        section = await _lock_section(db, section_id)

        if not section.is_active:
            raise BadRequestError("The class section is not active.")

        # Check capacity before any row is added, so a full class leaves
        # no partial work in the transaction.
        await _check_capacity(
            db,
            section,
            academic_year_id=target_year.id,
        )

    enrollment = Enrollment(
        student_id=decision.student_id,
        academic_year_id=target_year.id,
        enrollment_date=target_year.start_date,
        status="ENROLLED",
        notes=None,
    )
    db.add(enrollment)
    await db.flush()

    if section is not None:
        reason = (
            "PROMOTION" if decision.decision == "PROMOTE" else "ADMINISTRATIVE_CHANGE"
        )
        db.add(
            ClassPlacement(
                enrollment_id=enrollment.id,
                class_section_id=section.id,
                start_date=target_year.start_date,
                end_date=None,
                reason=reason,
                notes=decision.notes,
            )
        )
        await db.flush()

    return enrollment


async def review_promotion_decision(
    db: AsyncSession,
    decision_id: uuid.UUID,
    *,
    reviewer: User,
    approve: bool,
    review_notes: str | None,
) -> PromotionDecision:
    """Approve or reject a decision. Only a different reviewer can decide."""

    result = await db.execute(
        select(PromotionDecision)
        .where(PromotionDecision.id == decision_id)
        .with_for_update()
    )
    decision = result.scalar_one_or_none()

    if decision is None:
        raise NotFoundError("The promotion decision does not exist.")

    if decision.status != "PROPOSED":
        raise ConflictError("The promotion decision has already been reviewed.")

    if decision.proposed_by_user_id == reviewer.id:
        raise ForbiddenError(
            "A different administrator must review the promotion decision.",
        )

    if approve:
        if decision.decision in ("TRANSFER", "WITHDRAW"):
            await _close_source_enrollment(db, decision=decision)
        else:
            await _apply_next_year_enrollment(db, decision=decision)

    decision.status = "APPROVED" if approve else "REJECTED"
    decision.reviewed_by_user_id = reviewer.id
    decision.reviewed_at = datetime.now(UTC)
    decision.review_notes = _clean_text(review_notes)
    await db.flush()

    return decision
