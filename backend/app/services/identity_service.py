"""User account management.

There is no public registration. Accounts are created by an administrator,
or once for the initial SCHOOL_ADMIN account through the bootstrap.
"""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.identity import (
    Person,
    Role,
    User,
    UserRoleAssignment,
)

MINIMUM_PASSWORD_LENGTH = 12
SCHOOL_ADMIN_ROLE = "SCHOOL_ADMIN"


class BootstrapNotAllowedError(ConflictError):
    title = "Bootstrap Not Allowed"


def validate_password(password: str) -> None:
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise BadRequestError(
            f"The password must have at least {MINIMUM_PASSWORD_LENGTH} characters.",
        )


async def get_role(db: AsyncSession, role_name: str) -> Role:
    role = await db.scalar(select(Role).where(Role.name == role_name))

    if role is None:
        raise NotFoundError(f"The role {role_name} does not exist.")

    return role


async def find_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(
        select(User).where(func.lower(User.email) == email.strip().lower())
    )


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    role_name: str,
) -> User:
    """Create a user account and assign one role.

    The caller commits the transaction.
    """

    normalized_email = email.strip().lower()

    if not normalized_email or "@" not in normalized_email:
        raise BadRequestError("A valid email address is required.")

    validate_password(password)

    if await find_user_by_email(db, normalized_email) is not None:
        raise ConflictError("A user with this email already exists.")

    role = await get_role(db, role_name)

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    db.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
    await db.flush()

    return user


PERSON_FIELDS = (
    "first_name",
    "middle_name",
    "last_name",
    "date_of_birth",
    "gender",
    "phone",
    "email",
    "address",
)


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


async def get_user_person(db: AsyncSession, user: User) -> Person | None:
    if user.person_id is None:
        return None
    return await db.get(Person, user.person_id)


def person_snapshot(person: Person | None) -> dict[str, Any] | None:
    if person is None:
        return None
    return {
        "first_name": person.first_name,
        "middle_name": person.middle_name,
        "last_name": person.last_name,
        "date_of_birth": person.date_of_birth,
        "gender": person.gender,
        "phone": person.phone,
        "email": person.email,
        "address": person.address,
    }


async def update_own_profile(
    db: AsyncSession,
    user: User,
    *,
    person_fields: dict[str, Any],
) -> Person:
    """Update the person linked to a user. Create and link one when missing."""

    clean = _clean_person_fields(person_fields)
    person = await get_user_person(db, user)

    if person is None:
        if not clean.get("first_name") or not clean.get("last_name"):
            raise BadRequestError(
                "Enter your first name and last name to create your profile.",
            )
        person = Person(**clean)
        db.add(person)
        await db.flush()
        user.person_id = person.id
    else:
        for key, value in clean.items():
            setattr(person, key, value)

    await db.flush()
    return person


async def administrator_exists(db: AsyncSession) -> bool:
    count = await db.scalar(
        select(func.count())
        .select_from(UserRoleAssignment)
        .join(Role, UserRoleAssignment.role_id == Role.id)
        .join(User, UserRoleAssignment.user_id == User.id)
        .where(Role.name == SCHOOL_ADMIN_ROLE, User.is_active.is_(True))
    )

    return bool(count)


async def bootstrap_school_admin(
    db: AsyncSession,
    *,
    email: str,
    password: str,
) -> User:
    """Create the initial SCHOOL_ADMIN account.

    It is allowed only while no active SCHOOL_ADMIN exists.
    The caller commits the transaction.
    """

    if await administrator_exists(db):
        raise BootstrapNotAllowedError(
            "An active SCHOOL_ADMIN already exists. Use create-user instead.",
        )

    return await create_user(
        db,
        email=email,
        password=password,
        role_name=SCHOOL_ADMIN_ROLE,
    )


async def deactivate_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    """Deactivate an account. The caller commits the transaction."""

    user = await db.get(User, user_id)

    if user is None:
        raise NotFoundError("The user does not exist.")

    user.is_active = False
    await db.flush()

    return user
