"""Academic years, terms and the academic catalog.

The caller commits the transaction. Rules that span several rows, such as
"one current year" and "terms do not overlap", are checked here. Single
row rules also exist as database constraints.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, inspect, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.models.academics import (
    AcademicTerm,
    AcademicYear,
    ClassSection,
    GradeLevel,
    Room,
    Subject,
)

Model = type[Any]


def snapshot(instance: object) -> dict[str, Any]:
    """Column values of a row, ready for an audit record."""

    mapper = inspect(instance).mapper
    return {attr.key: getattr(instance, attr.key) for attr in mapper.column_attrs}


async def _count(db: AsyncSession, statement: Any) -> int:
    return int(await db.scalar(statement) or 0)


async def _duplicate(
    db: AsyncSession,
    model: Model,
    column: Any,
    value: Any,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(model.id).where(func.lower(column) == str(value).strip().lower())

    if exclude_id is not None:
        statement = statement.where(model.id != exclude_id)

    return await db.scalar(statement) is not None


# --- Academic years ----------------------------------------------------


async def list_academic_years(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[AcademicYear], int]:
    statement = select(AcademicYear)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(func.lower(AcademicYear.name).like(pattern))

    statement = statement.order_by(
        AcademicYear.start_date.desc(),
        AcademicYear.name,
    )
    return await fetch_page(db, statement, page)


async def get_academic_year(db: AsyncSession, year_id: uuid.UUID) -> AcademicYear:
    year = await db.get(AcademicYear, year_id)

    if year is None:
        raise NotFoundError("The academic year does not exist.")

    return year


def _check_year_dates(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise BadRequestError("The end date must be after the start date.")


async def set_current_year(db: AsyncSession, year: AcademicYear) -> None:
    """Make one year current and clear every other one."""

    await db.execute(
        update(AcademicYear)
        .where(
            AcademicYear.id != year.id,
            AcademicYear.is_current.is_(True),
        )
        .values(is_current=False)
        .execution_options(synchronize_session=False)
    )

    year.is_current = True
    await db.flush()


async def create_academic_year(
    db: AsyncSession,
    *,
    name: str,
    start_date: date,
    end_date: date,
    status: str,
    is_current: bool,
) -> AcademicYear:
    clean_name = name.strip()

    if not clean_name:
        raise BadRequestError("The academic year name is required.")

    _check_year_dates(start_date, end_date)

    if await _duplicate(db, AcademicYear, AcademicYear.name, clean_name):
        raise ConflictError("An academic year with this name already exists.")

    year = AcademicYear(
        name=clean_name,
        start_date=start_date,
        end_date=end_date,
        status=status,
        is_current=False,
    )
    db.add(year)
    await db.flush()

    if is_current:
        await set_current_year(db, year)

    return year


async def update_academic_year(
    db: AsyncSession,
    year_id: uuid.UUID,
    *,
    name: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    status: str | None = None,
    is_current: bool | None = None,
) -> AcademicYear:
    year = await get_academic_year(db, year_id)

    new_start = start_date if start_date is not None else year.start_date
    new_end = end_date if end_date is not None else year.end_date
    _check_year_dates(new_start, new_end)

    if name is not None:
        clean_name = name.strip()

        if not clean_name:
            raise BadRequestError("The academic year name is required.")

        if await _duplicate(
            db,
            AcademicYear,
            AcademicYear.name,
            clean_name,
            exclude_id=year.id,
        ):
            raise ConflictError("An academic year with this name already exists.")

        year.name = clean_name

    year.start_date = new_start
    year.end_date = new_end

    if status is not None:
        year.status = status

    # Terms must stay inside the year. A shorter year can break that.
    if (start_date is not None or end_date is not None) and await _count(
        db,
        select(func.count())
        .select_from(AcademicTerm)
        .where(
            AcademicTerm.academic_year_id == year.id,
            ((AcademicTerm.start_date < new_start) | (AcademicTerm.end_date > new_end)),
        ),
    ):
        raise BadRequestError(
            "The new dates would leave some terms outside the academic year.",
        )

    if is_current is True:
        await set_current_year(db, year)
    elif is_current is False:
        year.is_current = False

    await db.flush()
    await db.refresh(year)

    return year


async def delete_academic_year(db: AsyncSession, year_id: uuid.UUID) -> AcademicYear:
    year = await get_academic_year(db, year_id)

    if await _count(
        db,
        select(func.count())
        .select_from(AcademicTerm)
        .where(AcademicTerm.academic_year_id == year.id),
    ):
        raise ConflictError(
            "The academic year has terms. Remove the terms first.",
        )

    await db.delete(year)
    await db.flush()

    return year


# --- Academic terms ----------------------------------------------------


async def list_terms(
    db: AsyncSession,
    year_id: uuid.UUID,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[AcademicTerm], int]:
    await get_academic_year(db, year_id)

    statement = select(AcademicTerm).where(AcademicTerm.academic_year_id == year_id)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(func.lower(AcademicTerm.name).like(pattern))

    statement = statement.order_by(AcademicTerm.term_number)
    return await fetch_page(db, statement, page)


async def get_term(db: AsyncSession, term_id: uuid.UUID) -> AcademicTerm:
    term = await db.get(AcademicTerm, term_id)

    if term is None:
        raise NotFoundError("The academic term does not exist.")

    return term


async def _validate_term(
    db: AsyncSession,
    year: AcademicYear,
    *,
    term_id: uuid.UUID | None,
    term_number: int,
    start_date: date,
    end_date: date,
) -> None:
    if end_date <= start_date:
        raise BadRequestError("The end date must be after the start date.")

    if start_date < year.start_date or end_date > year.end_date:
        raise BadRequestError(
            "The term dates must fall inside the academic year "
            f"({year.start_date} to {year.end_date}).",
        )

    number_taken = select(AcademicTerm.id).where(
        AcademicTerm.academic_year_id == year.id,
        AcademicTerm.term_number == term_number,
    )

    if term_id is not None:
        number_taken = number_taken.where(AcademicTerm.id != term_id)

    if await db.scalar(number_taken) is not None:
        raise ConflictError(
            f"Term number {term_number} already exists in this academic year.",
        )

    overlap = select(AcademicTerm.id).where(
        AcademicTerm.academic_year_id == year.id,
        AcademicTerm.start_date <= end_date,
        AcademicTerm.end_date >= start_date,
    )

    if term_id is not None:
        overlap = overlap.where(AcademicTerm.id != term_id)

    if await db.scalar(overlap) is not None:
        raise ConflictError(
            "The term dates overlap another term in this academic year.",
        )


async def create_term(
    db: AsyncSession,
    year_id: uuid.UUID,
    *,
    term_number: int,
    name: str,
    start_date: date,
    end_date: date,
    status: str,
) -> AcademicTerm:
    year = await get_academic_year(db, year_id)

    clean_name = name.strip()

    if not clean_name:
        raise BadRequestError("The term name is required.")

    await _validate_term(
        db,
        year,
        term_id=None,
        term_number=term_number,
        start_date=start_date,
        end_date=end_date,
    )

    term = AcademicTerm(
        academic_year_id=year.id,
        term_number=term_number,
        name=clean_name,
        start_date=start_date,
        end_date=end_date,
        status=status,
    )
    db.add(term)
    await db.flush()

    return term


async def update_term(
    db: AsyncSession,
    term_id: uuid.UUID,
    *,
    term_number: int | None = None,
    name: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    status: str | None = None,
) -> AcademicTerm:
    term = await get_term(db, term_id)
    year = await get_academic_year(db, term.academic_year_id)

    new_number = term_number if term_number is not None else term.term_number
    new_start = start_date if start_date is not None else term.start_date
    new_end = end_date if end_date is not None else term.end_date

    await _validate_term(
        db,
        year,
        term_id=term.id,
        term_number=new_number,
        start_date=new_start,
        end_date=new_end,
    )

    if name is not None:
        clean_name = name.strip()

        if not clean_name:
            raise BadRequestError("The term name is required.")

        term.name = clean_name

    term.term_number = new_number
    term.start_date = new_start
    term.end_date = new_end

    if status is not None:
        term.status = status

    await db.flush()
    await db.refresh(term)

    return term


async def delete_term(db: AsyncSession, term_id: uuid.UUID) -> AcademicTerm:
    term = await get_term(db, term_id)
    await db.delete(term)
    await db.flush()
    return term


# --- Grade levels ------------------------------------------------------


async def list_grade_levels(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[GradeLevel], int]:
    statement = select(GradeLevel)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(GradeLevel.name).like(pattern),
                func.lower(GradeLevel.code).like(pattern),
            )
        )

    statement = statement.order_by(GradeLevel.sequence)
    return await fetch_page(db, statement, page)


async def get_grade_level(db: AsyncSession, grade_id: uuid.UUID) -> GradeLevel:
    grade = await db.get(GradeLevel, grade_id)

    if grade is None:
        raise NotFoundError("The grade level does not exist.")

    return grade


async def _check_grade_fields(
    db: AsyncSession,
    *,
    name: str | None,
    code: str | None,
    sequence: int | None,
    exclude_id: uuid.UUID | None,
) -> None:
    if code is not None:
        clean_code = code.strip()

        if not clean_code:
            raise BadRequestError("The grade level code is required.")

        if await _duplicate(
            db,
            GradeLevel,
            GradeLevel.code,
            clean_code,
            exclude_id=exclude_id,
        ):
            raise ConflictError("A grade level with this code already exists.")

    if name is not None:
        clean_name = name.strip()

        if not clean_name:
            raise BadRequestError("The grade level name is required.")

        if await _duplicate(
            db,
            GradeLevel,
            GradeLevel.name,
            clean_name,
            exclude_id=exclude_id,
        ):
            raise ConflictError("A grade level with this name already exists.")

    if sequence is not None:
        statement = select(GradeLevel.id).where(GradeLevel.sequence == sequence)

        if exclude_id is not None:
            statement = statement.where(GradeLevel.id != exclude_id)

        if await db.scalar(statement) is not None:
            raise ConflictError("Another grade level already uses this sequence.")


async def create_grade_level(
    db: AsyncSession,
    *,
    name: str,
    code: str,
    sequence: int,
    is_active: bool,
) -> GradeLevel:
    await _check_grade_fields(
        db,
        name=name,
        code=code,
        sequence=sequence,
        exclude_id=None,
    )

    grade = GradeLevel(
        name=name.strip(),
        code=code.strip(),
        sequence=sequence,
        is_active=is_active,
    )
    db.add(grade)
    await db.flush()

    return grade


async def update_grade_level(
    db: AsyncSession,
    grade_id: uuid.UUID,
    *,
    name: str | None = None,
    code: str | None = None,
    sequence: int | None = None,
    is_active: bool | None = None,
) -> GradeLevel:
    grade = await get_grade_level(db, grade_id)

    await _check_grade_fields(
        db,
        name=name,
        code=code,
        sequence=sequence,
        exclude_id=grade.id,
    )

    if name is not None:
        grade.name = name.strip()

    if code is not None:
        grade.code = code.strip()

    if sequence is not None:
        grade.sequence = sequence

    if is_active is not None:
        grade.is_active = is_active

    await db.flush()
    await db.refresh(grade)

    return grade


async def delete_grade_level(db: AsyncSession, grade_id: uuid.UUID) -> GradeLevel:
    grade = await get_grade_level(db, grade_id)

    if await _count(
        db,
        select(func.count())
        .select_from(ClassSection)
        .where(ClassSection.grade_level_id == grade.id),
    ):
        raise ConflictError(
            "The grade level has class sections. Remove them first.",
        )

    await db.delete(grade)
    await db.flush()

    return grade


# --- Class sections ----------------------------------------------------


async def list_class_sections(
    db: AsyncSession,
    *,
    grade_level_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[ClassSection], int]:
    statement = select(ClassSection)

    if grade_level_id is not None:
        statement = statement.where(ClassSection.grade_level_id == grade_level_id)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(ClassSection.code).like(pattern),
                func.lower(ClassSection.name).like(pattern),
            )
        )

    statement = statement.order_by(ClassSection.code)
    return await fetch_page(db, statement, page)


async def get_class_section(
    db: AsyncSession,
    section_id: uuid.UUID,
) -> ClassSection:
    section = await db.get(ClassSection, section_id)

    if section is None:
        raise NotFoundError("The class section does not exist.")

    return section


async def _check_section_fields(
    db: AsyncSession,
    *,
    grade_level_id: uuid.UUID,
    code: str,
    exclude_id: uuid.UUID | None,
) -> None:
    await get_grade_level(db, grade_level_id)

    if await _duplicate(
        db,
        ClassSection,
        ClassSection.code,
        code,
        exclude_id=exclude_id,
    ):
        raise ConflictError("A class section with this code already exists.")


async def create_class_section(
    db: AsyncSession,
    *,
    grade_level_id: uuid.UUID,
    code: str,
    name: str,
    capacity: int | None,
    is_active: bool,
) -> ClassSection:
    await _check_section_fields(
        db,
        grade_level_id=grade_level_id,
        code=code,
        exclude_id=None,
    )

    section = ClassSection(
        grade_level_id=grade_level_id,
        code=code.strip(),
        name=name.strip(),
        capacity=capacity,
        is_active=is_active,
    )
    db.add(section)
    await db.flush()

    return section


async def update_class_section(
    db: AsyncSession,
    section_id: uuid.UUID,
    *,
    grade_level_id: uuid.UUID | None = None,
    code: str | None = None,
    name: str | None = None,
    capacity: int | None = None,
    is_active: bool | None = None,
) -> ClassSection:
    section = await get_class_section(db, section_id)

    await _check_section_fields(
        db,
        grade_level_id=grade_level_id or section.grade_level_id,
        code=code or section.code,
        exclude_id=section.id,
    )

    if grade_level_id is not None:
        section.grade_level_id = grade_level_id

    if code is not None:
        section.code = code.strip()

    if name is not None:
        section.name = name.strip()

    if capacity is not None:
        section.capacity = capacity

    if is_active is not None:
        section.is_active = is_active

    await db.flush()
    await db.refresh(section)

    return section


async def delete_class_section(
    db: AsyncSession,
    section_id: uuid.UUID,
) -> ClassSection:
    section = await get_class_section(db, section_id)
    await db.delete(section)
    await db.flush()
    return section


# --- Subjects ----------------------------------------------------------


async def list_subjects(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Subject], int]:
    statement = select(Subject)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Subject.code).like(pattern),
                func.lower(Subject.name).like(pattern),
                func.lower(Subject.description).like(pattern),
            )
        )

    statement = statement.order_by(Subject.code)
    return await fetch_page(db, statement, page)


async def get_subject(db: AsyncSession, subject_id: uuid.UUID) -> Subject:
    subject = await db.get(Subject, subject_id)

    if subject is None:
        raise NotFoundError("The subject does not exist.")

    return subject


async def create_subject(
    db: AsyncSession,
    *,
    code: str,
    name: str,
    description: str | None,
    is_active: bool,
) -> Subject:
    if await _duplicate(db, Subject, Subject.code, code):
        raise ConflictError("A subject with this code already exists.")

    subject = Subject(
        code=code.strip(),
        name=name.strip(),
        description=(
            description.strip() if description and description.strip() else None
        ),
        is_active=is_active,
    )
    db.add(subject)
    await db.flush()

    return subject


async def update_subject(
    db: AsyncSession,
    subject_id: uuid.UUID,
    *,
    code: str | None = None,
    name: str | None = None,
    description: str | None = None,
    is_active: bool | None = None,
) -> Subject:
    subject = await get_subject(db, subject_id)

    if code is not None and await _duplicate(
        db,
        Subject,
        Subject.code,
        code,
        exclude_id=subject.id,
    ):
        raise ConflictError("A subject with this code already exists.")

    if code is not None:
        subject.code = code.strip()

    if name is not None:
        subject.name = name.strip()

    if description is not None:
        subject.description = description.strip() or None

    if is_active is not None:
        subject.is_active = is_active

    await db.flush()
    await db.refresh(subject)

    return subject


async def delete_subject(db: AsyncSession, subject_id: uuid.UUID) -> Subject:
    subject = await get_subject(db, subject_id)
    await db.delete(subject)
    await db.flush()
    return subject


# --- Rooms -------------------------------------------------------------


async def list_rooms(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Room], int]:
    statement = select(Room)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(func.lower(Room.name).like(pattern))

    statement = statement.order_by(Room.name)
    return await fetch_page(db, statement, page)


async def get_room(db: AsyncSession, room_id: uuid.UUID) -> Room:
    room = await db.get(Room, room_id)

    if room is None:
        raise NotFoundError("The room does not exist.")

    return room


async def create_room(
    db: AsyncSession,
    *,
    name: str,
    capacity: int | None,
    status: str,
) -> Room:
    if await _duplicate(db, Room, Room.name, name):
        raise ConflictError("A room with this name already exists.")

    room = Room(name=name.strip(), capacity=capacity, status=status)
    db.add(room)
    await db.flush()

    return room


async def update_room(
    db: AsyncSession,
    room_id: uuid.UUID,
    *,
    name: str | None = None,
    capacity: int | None = None,
    status: str | None = None,
) -> Room:
    room = await get_room(db, room_id)

    if name is not None and await _duplicate(
        db,
        Room,
        Room.name,
        name,
        exclude_id=room.id,
    ):
        raise ConflictError("A room with this name already exists.")

    if name is not None:
        room.name = name.strip()

    if capacity is not None:
        room.capacity = capacity

    if status is not None:
        room.status = status

    await db.flush()
    await db.refresh(room)

    return room


async def delete_room(db: AsyncSession, room_id: uuid.UUID) -> Room:
    room = await get_room(db, room_id)
    await db.delete(room)
    await db.flush()
    return room
