"""Subject assignments and the weekly timetable.

The caller commits the transaction. Slot writes take a transaction-level
advisory lock, so two concurrent requests cannot create conflicting
lessons for the same teacher, class or room.
"""

import uuid
from datetime import date, time
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.models.academics import AcademicYear, ClassSection, Room, Subject
from app.models.identity import Person, User
from app.models.people import Staff
from app.models.timetable import ClassSubjectAssignment, TimetableSlot

# One lock for timetable writes. Timetable edits are rare, so a single
# lock keeps the conflict checks simple and safe.
TIMETABLE_LOCK_KEY = 760602


async def _lock_timetable(db: AsyncSession) -> None:
    await db.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": TIMETABLE_LOCK_KEY},
    )


def _period_end(
    end_date: date | None,
    fallback: date | None,
    year: AcademicYear,
) -> date:
    if end_date is not None:
        return end_date

    if fallback is not None:
        return fallback

    return year.end_date


# --- Lookups -----------------------------------------------------------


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


async def _get_subject(db: AsyncSession, subject_id: uuid.UUID) -> Subject:
    subject = await db.get(Subject, subject_id)

    if subject is None:
        raise NotFoundError("The subject does not exist.")

    return subject


async def _get_staff(db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    staff = await db.get(Staff, staff_id)

    if staff is None:
        raise NotFoundError("The staff member does not exist.")

    return staff


async def get_class_subject_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
) -> ClassSubjectAssignment:
    assignment = await db.get(ClassSubjectAssignment, assignment_id)

    if assignment is None:
        raise NotFoundError("The class subject assignment does not exist.")

    return assignment


async def get_timetable_slot(db: AsyncSession, slot_id: uuid.UUID) -> TimetableSlot:
    slot = await db.get(TimetableSlot, slot_id)

    if slot is None:
        raise NotFoundError("The timetable slot does not exist.")

    return slot


# --- Class subject assignments -----------------------------------------


def _check_assignment_dates(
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


async def _assignment_overlaps(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    class_section_id: uuid.UUID,
    subject_id: uuid.UUID,
    year: AcademicYear,
    effective_from: date,
    effective_to: date | None,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    end = _period_end(effective_to, None, year)

    statement = select(ClassSubjectAssignment.id).where(
        ClassSubjectAssignment.academic_year_id == academic_year_id,
        ClassSubjectAssignment.class_section_id == class_section_id,
        ClassSubjectAssignment.subject_id == subject_id,
        ClassSubjectAssignment.effective_from <= end,
        or_(
            ClassSubjectAssignment.effective_to.is_(None),
            ClassSubjectAssignment.effective_to >= effective_from,
        ),
    )

    if exclude_id is not None:
        statement = statement.where(ClassSubjectAssignment.id != exclude_id)

    return await db.scalar(statement) is not None


def _matching_assignment_ids(pattern: str) -> Any:
    matching_subjects = select(Subject.id).where(
        matches_any(pattern, Subject.code, Subject.name)
    )
    matching_sections = select(ClassSection.id).where(
        matches_any(pattern, ClassSection.code, ClassSection.name)
    )
    matching_staff = (
        select(Staff.id)
        .join(Person, Staff.person_id == Person.id)
        .where(matches_any(pattern, Person.first_name, Person.last_name))
    )
    return select(ClassSubjectAssignment.id).where(
        or_(
            ClassSubjectAssignment.subject_id.in_(matching_subjects),
            ClassSubjectAssignment.class_section_id.in_(matching_sections),
            ClassSubjectAssignment.staff_id.in_(matching_staff),
        )
    )


async def list_class_subject_assignments(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    staff_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[ClassSubjectAssignment], int]:
    statement = select(ClassSubjectAssignment)

    if academic_year_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.academic_year_id == academic_year_id,
        )

    if class_section_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.class_section_id == class_section_id,
        )

    if subject_id is not None:
        statement = statement.where(ClassSubjectAssignment.subject_id == subject_id)

    if staff_id is not None:
        statement = statement.where(ClassSubjectAssignment.staff_id == staff_id)

    if search:
        statement = statement.where(
            ClassSubjectAssignment.id.in_(
                _matching_assignment_ids(like_pattern(search))
            )
        )

    statement = statement.order_by(
        ClassSubjectAssignment.effective_from.desc(),
        ClassSubjectAssignment.created_at,
    )

    return await fetch_page(db, statement, page)


async def create_class_subject_assignment(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    class_section_id: uuid.UUID,
    subject_id: uuid.UUID,
    staff_id: uuid.UUID,
    effective_from: date,
    effective_to: date | None,
) -> ClassSubjectAssignment:
    await _lock_timetable(db)

    year = await _get_year(db, academic_year_id)
    section = await _get_section(db, class_section_id)
    subject = await _get_subject(db, subject_id)
    await _get_staff(db, staff_id)

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    if not subject.is_active:
        raise BadRequestError("The subject is not active.")

    _check_assignment_dates(
        year,
        effective_from=effective_from,
        effective_to=effective_to,
    )

    if await _assignment_overlaps(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        year=year,
        effective_from=effective_from,
        effective_to=effective_to,
    ):
        raise ConflictError(
            "This class already has this subject assigned for part of this period.",
        )

    assignment = ClassSubjectAssignment(
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        staff_id=staff_id,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    db.add(assignment)
    await db.flush()

    return assignment


async def _assignment_slots_fit(
    db: AsyncSession,
    *,
    assignment_id: uuid.UUID,
    effective_from: date,
    effective_to: date | None,
) -> bool:
    statement = (
        select(TimetableSlot.id)
        .where(
            TimetableSlot.class_subject_assignment_id == assignment_id,
            TimetableSlot.effective_from < effective_from,
        )
        .limit(1)
    )

    if await db.scalar(statement) is not None:
        return False

    if effective_to is None:
        return True

    outside = select(TimetableSlot.id).where(
        TimetableSlot.class_subject_assignment_id == assignment_id,
        or_(
            TimetableSlot.effective_from > effective_to,
            TimetableSlot.effective_to.is_(None),
            TimetableSlot.effective_to > effective_to,
        ),
    )

    return await db.scalar(outside.limit(1)) is None


async def update_class_subject_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    *,
    staff_id: uuid.UUID | None = None,
    effective_from: date | None = None,
    effective_to: date | None = None,
    effective_to_given: bool = False,
) -> ClassSubjectAssignment:
    await _lock_timetable(db)

    assignment = await get_class_subject_assignment(db, assignment_id)
    year = await _get_year(db, assignment.academic_year_id)

    new_staff_id = staff_id if staff_id is not None else assignment.staff_id
    new_from = (
        effective_from if effective_from is not None else assignment.effective_from
    )
    new_to = effective_to if effective_to_given else assignment.effective_to

    if staff_id is not None:
        await _get_staff(db, staff_id)

    _check_assignment_dates(
        year,
        effective_from=new_from,
        effective_to=new_to,
    )

    if not await _assignment_slots_fit(
        db,
        assignment_id=assignment.id,
        effective_from=new_from,
        effective_to=new_to,
    ):
        raise BadRequestError(
            "The new dates would leave some timetable slots outside the assignment.",
        )

    if await _assignment_overlaps(
        db,
        academic_year_id=assignment.academic_year_id,
        class_section_id=assignment.class_section_id,
        subject_id=assignment.subject_id,
        year=year,
        effective_from=new_from,
        effective_to=new_to,
        exclude_id=assignment.id,
    ):
        raise ConflictError(
            "This class already has this subject assigned for part of this period.",
        )

    assignment.staff_id = new_staff_id
    assignment.effective_from = new_from
    assignment.effective_to = new_to
    await db.flush()

    return assignment


async def delete_class_subject_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
) -> ClassSubjectAssignment:
    await _lock_timetable(db)

    assignment = await get_class_subject_assignment(db, assignment_id)

    has_slots = await db.scalar(
        select(TimetableSlot.id)
        .where(TimetableSlot.class_subject_assignment_id == assignment.id)
        .limit(1)
    )

    if has_slots is not None:
        raise ConflictError(
            "The assignment has timetable slots. Remove them first.",
        )

    await db.delete(assignment)
    await db.flush()

    return assignment


# --- Timetable slots ---------------------------------------------------


def _check_times(start_time: time, end_time: time) -> None:
    if end_time <= start_time:
        raise BadRequestError("The end time must be after the start time.")


async def _validate_room(db: AsyncSession, room_id: uuid.UUID | None) -> None:
    if room_id is None:
        return

    room = await db.get(Room, room_id)

    if room is None:
        raise NotFoundError("The room does not exist.")

    if room.status != "AVAILABLE":
        raise BadRequestError("The room is not available.")


def _check_slot_dates(
    assignment: ClassSubjectAssignment,
    year: AcademicYear,
    *,
    effective_from: date,
    effective_to: date | None,
) -> None:
    assignment_end = _period_end(
        assignment.effective_to,
        None,
        year,
    )

    if effective_from < assignment.effective_from or effective_from > assignment_end:
        raise BadRequestError(
            "The slot start date must fall inside the assignment period "
            f"({assignment.effective_from} to {assignment_end}).",
        )

    if effective_to is not None:
        if effective_to < effective_from:
            raise BadRequestError(
                "The slot end date must be on or after the start date.",
            )

        if effective_to > assignment_end:
            raise BadRequestError(
                "The slot end date must fall inside the assignment period "
                f"({assignment.effective_from} to {assignment_end}).",
            )


async def _find_slot_conflict(
    db: AsyncSession,
    *,
    assignment: ClassSubjectAssignment,
    year: AcademicYear,
    day_of_week: int,
    start_time: time,
    end_time: time,
    effective_from: date,
    effective_to: date | None,
    room_id: uuid.UUID | None,
    exclude_slot_id: uuid.UUID | None = None,
) -> str | None:
    period_end = _period_end(effective_to, assignment.effective_to, year)

    conditions = [
        ClassSubjectAssignment.academic_year_id == assignment.academic_year_id,
        TimetableSlot.day_of_week == day_of_week,
        TimetableSlot.start_time < end_time,
        TimetableSlot.end_time > start_time,
        TimetableSlot.effective_from <= period_end,
        func.coalesce(
            TimetableSlot.effective_to,
            ClassSubjectAssignment.effective_to,
            year.end_date,
        )
        >= effective_from,
    ]

    if exclude_slot_id is not None:
        conditions.append(TimetableSlot.id != exclude_slot_id)

    async def exists(extra: Any) -> bool:
        statement = (
            select(TimetableSlot.id)
            .join(
                ClassSubjectAssignment,
                TimetableSlot.class_subject_assignment_id == ClassSubjectAssignment.id,
            )
            .where(*conditions, extra)
            .limit(1)
        )
        return await db.scalar(statement) is not None

    if await exists(ClassSubjectAssignment.staff_id == assignment.staff_id):
        return "The teacher already has a lesson at this time."

    if await exists(
        ClassSubjectAssignment.class_section_id == assignment.class_section_id,
    ):
        return "The class already has a lesson at this time."

    if room_id is not None and await exists(TimetableSlot.room_id == room_id):
        return "The room is already booked at this time."

    return None


async def list_timetable_slots(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    staff_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    day_of_week: int | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[TimetableSlot], int]:
    statement = select(TimetableSlot)

    if academic_year_id is not None:
        statement = statement.join(
            ClassSubjectAssignment,
            TimetableSlot.class_subject_assignment_id == ClassSubjectAssignment.id,
        )

    needs_assignment_join = class_section_id is not None or staff_id is not None

    if needs_assignment_join and academic_year_id is None:
        statement = statement.join(
            ClassSubjectAssignment,
            TimetableSlot.class_subject_assignment_id == ClassSubjectAssignment.id,
        )

    if academic_year_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.academic_year_id == academic_year_id,
        )

    if class_section_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.class_section_id == class_section_id,
        )

    if staff_id is not None:
        statement = statement.where(ClassSubjectAssignment.staff_id == staff_id)

    if room_id is not None:
        statement = statement.where(TimetableSlot.room_id == room_id)

    if day_of_week is not None:
        statement = statement.where(TimetableSlot.day_of_week == day_of_week)

    if search:
        pattern = like_pattern(search)
        matching_rooms = select(Room.id).where(matches_any(pattern, Room.name))
        statement = statement.where(
            or_(
                TimetableSlot.class_subject_assignment_id.in_(
                    _matching_assignment_ids(pattern)
                ),
                TimetableSlot.room_id.in_(matching_rooms),
            )
        )

    statement = statement.order_by(
        TimetableSlot.day_of_week,
        TimetableSlot.start_time,
        TimetableSlot.created_at,
    )

    return await fetch_page(db, statement, page)


async def create_timetable_slot(
    db: AsyncSession,
    *,
    class_subject_assignment_id: uuid.UUID,
    room_id: uuid.UUID | None,
    day_of_week: int,
    start_time: time,
    end_time: time,
    effective_from: date,
    effective_to: date | None,
) -> TimetableSlot:
    await _lock_timetable(db)

    assignment = await get_class_subject_assignment(
        db,
        class_subject_assignment_id,
    )
    year = await _get_year(db, assignment.academic_year_id)

    _check_times(start_time, end_time)
    await _validate_room(db, room_id)
    _check_slot_dates(
        assignment,
        year,
        effective_from=effective_from,
        effective_to=effective_to,
    )

    conflict = await _find_slot_conflict(
        db,
        assignment=assignment,
        year=year,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        effective_from=effective_from,
        effective_to=effective_to,
        room_id=room_id,
    )

    if conflict is not None:
        raise ConflictError(conflict)

    slot = TimetableSlot(
        class_subject_assignment_id=assignment.id,
        room_id=room_id,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    db.add(slot)
    await db.flush()

    return slot


async def update_timetable_slot(
    db: AsyncSession,
    slot_id: uuid.UUID,
    *,
    room_id: uuid.UUID | None = None,
    room_id_given: bool = False,
    day_of_week: int | None = None,
    start_time: time | None = None,
    end_time: time | None = None,
    effective_from: date | None = None,
    effective_to: date | None = None,
    effective_to_given: bool = False,
) -> TimetableSlot:
    await _lock_timetable(db)

    slot = await get_timetable_slot(db, slot_id)

    if slot.effective_to is not None and slot.effective_to < date.today():
        raise ConflictError("Historical timetable slots cannot be changed.")

    assignment = await get_class_subject_assignment(
        db,
        slot.class_subject_assignment_id,
    )
    year = await _get_year(db, assignment.academic_year_id)

    new_room_id = room_id if room_id_given else slot.room_id
    new_day = day_of_week if day_of_week is not None else slot.day_of_week
    new_start = start_time if start_time is not None else slot.start_time
    new_end = end_time if end_time is not None else slot.end_time
    new_from = effective_from if effective_from is not None else slot.effective_from
    new_to = effective_to if effective_to_given else slot.effective_to

    _check_times(new_start, new_end)
    await _validate_room(db, new_room_id)
    _check_slot_dates(
        assignment,
        year,
        effective_from=new_from,
        effective_to=new_to,
    )

    conflict = await _find_slot_conflict(
        db,
        assignment=assignment,
        year=year,
        day_of_week=new_day,
        start_time=new_start,
        end_time=new_end,
        effective_from=new_from,
        effective_to=new_to,
        room_id=new_room_id,
        exclude_slot_id=slot.id,
    )

    if conflict is not None:
        raise ConflictError(conflict)

    slot.room_id = new_room_id
    slot.day_of_week = new_day
    slot.start_time = new_start
    slot.end_time = new_end
    slot.effective_from = new_from
    slot.effective_to = new_to
    await db.flush()

    return slot


async def delete_timetable_slot(
    db: AsyncSession,
    slot_id: uuid.UUID,
) -> TimetableSlot:
    await _lock_timetable(db)

    slot = await get_timetable_slot(db, slot_id)
    today = date.today()

    if slot.effective_to is not None and slot.effective_to < today:
        raise ConflictError("Historical timetable slots cannot be deleted.")

    if slot.effective_from <= today:
        raise ConflictError(
            "The timetable slot has started. Set an end date instead.",
        )

    await db.delete(slot)
    await db.flush()

    return slot


# --- Weekly views ------------------------------------------------------


async def list_timetable_entries(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    staff_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    day_of_week: int | None = None,
    on_date: date | None = None,
) -> list[dict[str, Any]]:
    statement = (
        select(
            TimetableSlot.id.label("slot_id"),
            TimetableSlot.class_subject_assignment_id.label("assignment_id"),
            ClassSubjectAssignment.academic_year_id,
            ClassSubjectAssignment.class_section_id,
            ClassSection.name.label("class_section_name"),
            ClassSubjectAssignment.subject_id,
            Subject.code.label("subject_code"),
            Subject.name.label("subject_name"),
            ClassSubjectAssignment.staff_id,
            Person.first_name.label("staff_first_name"),
            Person.last_name.label("staff_last_name"),
            TimetableSlot.room_id,
            Room.name.label("room_name"),
            TimetableSlot.day_of_week,
            TimetableSlot.start_time,
            TimetableSlot.end_time,
            TimetableSlot.effective_from,
            TimetableSlot.effective_to,
        )
        .join(
            ClassSubjectAssignment,
            TimetableSlot.class_subject_assignment_id == ClassSubjectAssignment.id,
        )
        .join(
            ClassSection,
            ClassSubjectAssignment.class_section_id == ClassSection.id,
        )
        .join(Subject, ClassSubjectAssignment.subject_id == Subject.id)
        .join(Staff, ClassSubjectAssignment.staff_id == Staff.id)
        .join(Person, Staff.person_id == Person.id)
        .outerjoin(Room, TimetableSlot.room_id == Room.id)
    )

    if academic_year_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.academic_year_id == academic_year_id,
        )

    if class_section_id is not None:
        statement = statement.where(
            ClassSubjectAssignment.class_section_id == class_section_id,
        )

    if staff_id is not None:
        statement = statement.where(ClassSubjectAssignment.staff_id == staff_id)

    if room_id is not None:
        statement = statement.where(TimetableSlot.room_id == room_id)

    if day_of_week is not None:
        statement = statement.where(TimetableSlot.day_of_week == day_of_week)

    if on_date is not None:
        statement = statement.where(
            TimetableSlot.effective_from <= on_date,
            or_(
                TimetableSlot.effective_to.is_(None),
                TimetableSlot.effective_to >= on_date,
            ),
            or_(
                ClassSubjectAssignment.effective_to.is_(None),
                ClassSubjectAssignment.effective_to >= on_date,
            ),
        )

    statement = statement.order_by(
        TimetableSlot.day_of_week,
        TimetableSlot.start_time,
        ClassSection.name,
        Subject.name,
    )

    rows = await db.execute(statement)
    entries: list[dict[str, Any]] = []

    for row in rows:
        data = dict(row._mapping)
        first_name = data.pop("staff_first_name")
        last_name = data.pop("staff_last_name")
        data["staff_name"] = f"{first_name} {last_name}"
        entries.append(data)

    return entries


async def get_class_timetable(
    db: AsyncSession,
    *,
    class_section_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    on_date: date,
) -> list[dict[str, Any]]:
    await _get_section(db, class_section_id)
    await _get_year(db, academic_year_id)

    return await list_timetable_entries(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        on_date=on_date,
    )


async def get_teacher_timetable(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    on_date: date,
) -> list[dict[str, Any]]:
    await _get_staff(db, staff_id)
    await _get_year(db, academic_year_id)

    return await list_timetable_entries(
        db,
        academic_year_id=academic_year_id,
        staff_id=staff_id,
        on_date=on_date,
    )


# --- Teacher access ----------------------------------------------------


async def get_staff_for_user(db: AsyncSession, user: User) -> Staff | None:
    """Match a login account to a staff record by email address."""

    return await db.scalar(
        select(Staff)
        .join(Person, Staff.person_id == Person.id)
        .where(func.lower(Person.email) == user.email.strip().lower())
    )


async def teacher_has_class_assignment(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    class_section_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> bool:
    return (
        await db.scalar(
            select(ClassSubjectAssignment.id)
            .where(
                ClassSubjectAssignment.staff_id == staff_id,
                ClassSubjectAssignment.class_section_id == class_section_id,
                ClassSubjectAssignment.academic_year_id == academic_year_id,
            )
            .limit(1)
        )
        is not None
    )
