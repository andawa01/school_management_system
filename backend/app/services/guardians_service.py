"""Guardians and the links between guardians and students.

The caller commits the transaction. A student may have many guardians, a
guardian may have many students, and only one guardian per student is
primary. The primary rule is also a partial unique index.
"""

import uuid
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.models.identity import Person
from app.models.people import Guardian, Student, StudentGuardian


async def get_guardian(db: AsyncSession, guardian_id: uuid.UUID) -> Guardian:
    guardian = await db.get(Guardian, guardian_id)

    if guardian is None:
        raise NotFoundError("The guardian does not exist.")

    return guardian


async def get_link(db: AsyncSession, link_id: uuid.UUID) -> StudentGuardian:
    link = await db.get(StudentGuardian, link_id)

    if link is None:
        raise NotFoundError("The guardian link does not exist.")

    return link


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


def guardian_snapshot(guardian: Guardian) -> dict[str, Any]:
    person = guardian.person
    return {
        "occupation": guardian.occupation,
        "first_name": person.first_name,
        "middle_name": person.middle_name,
        "last_name": person.last_name,
        "date_of_birth": person.date_of_birth,
        "gender": person.gender,
        "phone": person.phone,
        "email": person.email,
        "address": person.address,
    }


def link_snapshot(link: StudentGuardian) -> dict[str, Any]:
    return {
        "student_id": link.student_id,
        "guardian_id": link.guardian_id,
        "relationship": link.relationship,
        "is_primary": link.is_primary,
        "is_emergency_contact": link.is_emergency_contact,
        "can_receive_notifications": link.can_receive_notifications,
    }


async def create_guardian(
    db: AsyncSession,
    *,
    person_fields: dict[str, Any],
    occupation: str | None,
) -> Guardian:
    clean = _clean_person_fields(person_fields)

    person = Person(**clean)
    db.add(person)
    await db.flush()

    guardian = Guardian(
        person=person,
        occupation=occupation.strip() if occupation and occupation.strip() else None,
    )
    db.add(guardian)
    await db.flush()

    return guardian


async def list_guardians(
    db: AsyncSession,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Guardian], int]:
    statement = select(Guardian).join(Person, Guardian.person_id == Person.id)

    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Person.first_name).like(pattern),
                func.lower(Person.last_name).like(pattern),
                func.lower(Person.phone).like(pattern),
            )
        )

    statement = statement.order_by(Person.last_name, Person.first_name)

    return await fetch_page(db, statement, page)


async def update_guardian(
    db: AsyncSession,
    guardian_id: uuid.UUID,
    *,
    person_fields: dict[str, Any],
    occupation: str | None = None,
    occupation_set: bool = False,
) -> Guardian:
    guardian = await get_guardian(db, guardian_id)
    person = guardian.person

    clean = _clean_person_fields(person_fields)

    for key, value in clean.items():
        setattr(person, key, value)

    if occupation_set:
        guardian.occupation = (
            occupation.strip() if occupation and occupation.strip() else None
        )

    await db.flush()

    return guardian


async def _clear_primary(db: AsyncSession, student_id: uuid.UUID) -> None:
    await db.execute(
        update(StudentGuardian)
        .where(
            StudentGuardian.student_id == student_id,
            StudentGuardian.is_primary.is_(True),
        )
        .values(is_primary=False)
    )


async def add_link(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    guardian_id: uuid.UUID,
    relationship: str,
    is_primary: bool,
    is_emergency_contact: bool,
    can_receive_notifications: bool,
) -> StudentGuardian:
    student = await db.get(Student, student_id)

    if student is None:
        raise NotFoundError("The student does not exist.")

    await get_guardian(db, guardian_id)

    name = relationship.strip()

    if not name:
        raise BadRequestError("The relationship is required.")

    taken = select(StudentGuardian.id).where(
        StudentGuardian.student_id == student_id,
        StudentGuardian.guardian_id == guardian_id,
    )

    if await db.scalar(taken) is not None:
        raise ConflictError("This guardian is already linked to the student.")

    if is_primary:
        await _clear_primary(db, student_id)

    link = StudentGuardian(
        student_id=student_id,
        guardian_id=guardian_id,
        relationship=name,
        is_primary=is_primary,
        is_emergency_contact=is_emergency_contact,
        can_receive_notifications=can_receive_notifications,
    )
    db.add(link)
    await db.flush()

    return link


async def update_link(
    db: AsyncSession,
    link_id: uuid.UUID,
    *,
    relationship: str | None = None,
    is_primary: bool | None = None,
    is_emergency_contact: bool | None = None,
    can_receive_notifications: bool | None = None,
) -> StudentGuardian:
    link = await get_link(db, link_id)

    if relationship is not None:
        name = relationship.strip()

        if not name:
            raise BadRequestError("The relationship is required.")

        link.relationship = name

    if is_primary is not None:
        if is_primary:
            await _clear_primary(db, link.student_id)
        link.is_primary = is_primary

    if is_emergency_contact is not None:
        link.is_emergency_contact = is_emergency_contact

    if can_receive_notifications is not None:
        link.can_receive_notifications = can_receive_notifications

    await db.flush()

    return link


async def remove_link(db: AsyncSession, link_id: uuid.UUID) -> None:
    link = await get_link(db, link_id)
    await db.delete(link)
    await db.flush()


async def links_for_student(
    db: AsyncSession,
    student_id: uuid.UUID,
) -> list[StudentGuardian]:
    student = await db.get(Student, student_id)

    if student is None:
        raise NotFoundError("The student does not exist.")

    rows = await db.execute(
        select(StudentGuardian)
        .where(StudentGuardian.student_id == student_id)
        .order_by(
            StudentGuardian.is_primary.desc(),
            StudentGuardian.created_at,
        )
    )
    return list(rows.scalars().unique())


async def links_for_guardian(
    db: AsyncSession,
    guardian_id: uuid.UUID,
) -> list[StudentGuardian]:
    await get_guardian(db, guardian_id)

    rows = await db.execute(
        select(StudentGuardian)
        .where(StudentGuardian.guardian_id == guardian_id)
        .order_by(StudentGuardian.created_at)
    )
    return list(rows.scalars().unique())
