"""Departments and staff records.

The caller commits the transaction. Staff records and user accounts are
separate; this module never creates a login account.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.models.identity import Person
from app.models.people import Department, Staff

# --- Departments -------------------------------------------------------


async def get_department(db: AsyncSession, department_id: uuid.UUID) -> Department:
    department = await db.get(Department, department_id)

    if department is None:
        raise NotFoundError("The department does not exist.")

    return department


async def _department_name_taken(
    db: AsyncSession,
    name: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(Department.id).where(
        func.lower(Department.name) == name.strip().lower(),
    )

    if exclude_id is not None:
        statement = statement.where(Department.id != exclude_id)

    return await db.scalar(statement) is not None


async def create_department(
    db: AsyncSession,
    *,
    name: str,
    description: str | None,
    is_active: bool,
) -> Department:
    clean_name = name.strip()

    if not clean_name:
        raise BadRequestError("The department name is required.")

    if await _department_name_taken(db, clean_name):
        raise ConflictError("A department with this name already exists.")

    department = Department(
        name=clean_name,
        description=(
            description.strip() if description and description.strip() else None
        ),
        is_active=is_active,
    )
    db.add(department)
    await db.flush()

    return department


async def list_departments(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Department], int]:
    statement = select(Department)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Department.name).like(pattern),
                func.lower(Department.description).like(pattern),
            )
        )

    statement = statement.order_by(Department.name)
    return await fetch_page(db, statement, page)


async def update_department(
    db: AsyncSession,
    department_id: uuid.UUID,
    *,
    name: str | None = None,
    description: str | None = None,
    description_set: bool = False,
    is_active: bool | None = None,
) -> Department:
    department = await get_department(db, department_id)

    if name is not None:
        clean_name = name.strip()

        if not clean_name:
            raise BadRequestError("The department name is required.")

        if await _department_name_taken(
            db,
            clean_name,
            exclude_id=department_id,
        ):
            raise ConflictError("A department with this name already exists.")

        department.name = clean_name

    if description_set:
        department.description = (
            description.strip() if description and description.strip() else None
        )

    if is_active is not None:
        department.is_active = is_active

    await db.flush()

    return department


def department_snapshot(department: Department) -> dict[str, Any]:
    return {
        "name": department.name,
        "description": department.description,
        "is_active": department.is_active,
    }


# --- Staff -------------------------------------------------------------


async def get_staff(db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    staff = await db.get(Staff, staff_id)

    if staff is None:
        raise NotFoundError("The staff record does not exist.")

    return staff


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


async def _employee_number_taken(db: AsyncSession, number: str) -> bool:
    statement = select(Staff.id).where(
        func.lower(Staff.employee_number) == number.strip().lower(),
    )
    return await db.scalar(statement) is not None


async def _ensure_department(db: AsyncSession, department_id: uuid.UUID) -> None:
    await get_department(db, department_id)


async def create_staff(
    db: AsyncSession,
    *,
    person_fields: dict[str, Any],
    employee_number: str,
    department_id: uuid.UUID | None,
    job_title: str,
    employment_type: str,
    employment_status: str,
    hire_date: date,
) -> Staff:
    clean = _clean_person_fields(person_fields)

    number = employee_number.strip()

    if not number:
        raise BadRequestError("The employee number is required.")

    if await _employee_number_taken(db, number):
        raise ConflictError("The employee number is already in use.")

    if department_id is not None:
        await _ensure_department(db, department_id)

    person = Person(**clean)
    db.add(person)
    await db.flush()

    staff = Staff(
        person=person,
        employee_number=number,
        department_id=department_id,
        job_title=job_title.strip(),
        employment_type=employment_type,
        employment_status=employment_status,
        hire_date=hire_date,
    )
    db.add(staff)
    await db.flush()

    return staff


async def list_staff(
    db: AsyncSession,
    *,
    department_id: uuid.UUID | None = None,
    employment_status: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Staff], int]:
    statement = select(Staff).join(Person, Staff.person_id == Person.id)

    if department_id is not None:
        statement = statement.where(Staff.department_id == department_id)

    if employment_status is not None:
        statement = statement.where(Staff.employment_status == employment_status)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Staff.employee_number).like(pattern),
                func.lower(Person.first_name).like(pattern),
                func.lower(Person.last_name).like(pattern),
            )
        )

    statement = statement.order_by(Person.last_name, Person.first_name)

    return await fetch_page(db, statement, page)


async def update_staff(
    db: AsyncSession,
    staff_id: uuid.UUID,
    *,
    person_fields: dict[str, Any],
    department_id: uuid.UUID | None = None,
    department_set: bool = False,
    job_title: str | None = None,
    employment_type: str | None = None,
    employment_status: str | None = None,
    hire_date: date | None = None,
) -> Staff:
    staff = await get_staff(db, staff_id)
    person = staff.person

    clean = _clean_person_fields(person_fields)

    for key, value in clean.items():
        setattr(person, key, value)

    if department_set:
        if department_id is not None:
            await _ensure_department(db, department_id)
        staff.department_id = department_id

    if job_title is not None:
        staff.job_title = job_title.strip()

    if employment_type is not None:
        staff.employment_type = employment_type

    if employment_status is not None:
        staff.employment_status = employment_status

    if hire_date is not None:
        staff.hire_date = hire_date

    await db.flush()

    return staff


def staff_snapshot(staff: Staff) -> dict[str, Any]:
    person = staff.person
    return {
        "employee_number": staff.employee_number,
        "department_id": staff.department_id,
        "job_title": staff.job_title,
        "employment_type": staff.employment_type,
        "employment_status": staff.employment_status,
        "hire_date": staff.hire_date,
        "first_name": person.first_name,
        "middle_name": person.middle_name,
        "last_name": person.last_name,
        "date_of_birth": person.date_of_birth,
        "gender": person.gender,
        "phone": person.phone,
        "email": person.email,
        "address": person.address,
    }
