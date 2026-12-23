"""Student records and admission-number generation.

The caller commits the transaction. Admission numbers come from a counter
table that only moves up, so a number is never reused. The counter update
is one atomic upsert, so concurrent requests cannot get the same number.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.models.identity import Person
from app.models.people import Student
from app.models.settings import SystemSetting
from app.services.settings_service import SYSTEM_SETTING_DEFINITIONS

MAX_GENERATION_TRIES = 1000


async def get_student(db: AsyncSession, student_id: uuid.UUID) -> Student:
    student = await db.get(Student, student_id)

    if student is None:
        raise NotFoundError("The student does not exist.")

    return student


async def _admission_format(db: AsyncSession) -> str:
    stored = await db.scalar(
        select(SystemSetting).where(
            SystemSetting.setting_key == "admission_number_format",
        )
    )

    if stored is not None and isinstance(stored.setting_value, str):
        return stored.setting_value

    return str(SYSTEM_SETTING_DEFINITIONS["admission_number_format"].default)


def format_admission_number(template: str, *, year: int, sequence: int) -> str:
    """Fill a format such as ``ADM-{year}-{sequence:04d}``."""

    try:
        return template.format(year=year, sequence=sequence)
    except (KeyError, IndexError, ValueError):
        raise BadRequestError(
            "The admission number format is not valid. Use {year} and {sequence}.",
        ) from None


async def _next_sequence(db: AsyncSession, year: int) -> int:
    """Increment the counter for one year and return the new value."""

    result = await db.execute(
        text(
            """
            INSERT INTO admission_number_counters (year, last_value)
            VALUES (:year, 1)
            ON CONFLICT (year)
            DO UPDATE SET last_value = admission_number_counters.last_value + 1
            RETURNING last_value
            """
        ),
        {"year": year},
    )
    return int(result.scalar_one())


async def _admission_number_exists(db: AsyncSession, number: str) -> bool:
    statement = select(Student.id).where(
        func.lower(Student.admission_number) == number.strip().lower(),
    )
    return await db.scalar(statement) is not None


async def generate_admission_number(
    db: AsyncSession,
    *,
    admission_date: date,
) -> str:
    """Build the next admission number for the admission year."""

    template = await _admission_format(db)
    year = admission_date.year

    # A manual legacy number may already use the next generated value, so
    # keep going until the value is free. The counter still only moves up.
    for _ in range(MAX_GENERATION_TRIES):
        sequence = await _next_sequence(db, year)
        candidate = format_admission_number(template, year=year, sequence=sequence)

        if not await _admission_number_exists(db, candidate):
            return candidate

    raise ConflictError("Could not generate a free admission number.")


def _clean_person_fields(fields: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}

    for key, value in fields.items():
        if isinstance(value, str):
            value = value.strip() or None
        cleaned[key] = value

    for key in ("first_name", "last_name"):
        if key in cleaned and not cleaned[key]:
            raise BadRequestError("The first name and last name are required.")

    return cleaned


def _check_dates(date_of_birth: date | None, admission_date: date) -> None:
    if date_of_birth is not None and date_of_birth >= admission_date:
        raise BadRequestError(
            "The date of birth must be before the admission date.",
        )


async def create_student(
    db: AsyncSession,
    *,
    person_fields: dict[str, Any],
    admission_number: str | None,
    admission_date: date,
    status: str,
) -> Student:
    clean = _clean_person_fields(person_fields)
    _check_dates(clean.get("date_of_birth"), admission_date)

    formatted = admission_number.strip() if admission_number else ""
    number = formatted or await generate_admission_number(
        db,
        admission_date=admission_date,
    )

    if formatted and await _admission_number_exists(db, number):
        raise ConflictError("The admission number is already in use.")

    person = Person(**clean)
    db.add(person)
    await db.flush()

    student = Student(
        person=person,
        admission_number=number,
        admission_date=admission_date,
        status=status,
    )
    db.add(student)
    await db.flush()

    return student


async def list_students(
    db: AsyncSession,
    *,
    status: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Student], int]:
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

    statement = statement.order_by(
        Person.last_name,
        Person.first_name,
        Student.admission_number,
    )

    return await fetch_page(db, statement, page)


async def update_student(
    db: AsyncSession,
    student_id: uuid.UUID,
    *,
    person_fields: dict[str, Any],
    admission_date: date | None = None,
    status: str | None = None,
) -> Student:
    student = await get_student(db, student_id)
    person = student.person

    clean = _clean_person_fields(person_fields)

    new_admission_date = (
        admission_date if admission_date is not None else student.admission_date
    )
    new_dob = clean.get("date_of_birth", person.date_of_birth)
    _check_dates(new_dob, new_admission_date)

    for key, value in clean.items():
        setattr(person, key, value)

    student.admission_date = new_admission_date

    if status is not None:
        student.status = status

    await db.flush()

    return student


async def archive_student(db: AsyncSession, student_id: uuid.UUID) -> Student:
    student = await get_student(db, student_id)
    student.status = "ARCHIVED"
    await db.flush()
    return student
