import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError
from app.db.seed import seed_identity
from app.models.identity import (
    Role,
    User,
    UserRoleAssignment,
)
from app.services import identity_service
from app.services.identity_service import BootstrapNotAllowedError

PASSWORD = "correct-horse-battery"


async def _role_assignments(db: AsyncSession, user_id: object) -> set[str]:
    rows = await db.execute(
        select(Role.name)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(UserRoleAssignment.user_id == user_id)
    )
    return set(rows.scalars())


async def test_bootstrap_creates_school_admin(db_session: AsyncSession) -> None:
    await seed_identity(db_session)

    user = await identity_service.bootstrap_school_admin(
        db_session,
        email="Admin@Example.com",
        password=PASSWORD,
    )

    assert user.email == "admin@example.com"
    assert user.is_active is True
    assert user.password_hash != PASSWORD
    assert await _role_assignments(db_session, user.id) == {"SCHOOL_ADMIN"}


async def test_bootstrap_is_allowed_only_once(db_session: AsyncSession) -> None:
    await seed_identity(db_session)
    await identity_service.bootstrap_school_admin(
        db_session,
        email="admin@example.com",
        password=PASSWORD,
    )

    with pytest.raises(BootstrapNotAllowedError):
        await identity_service.bootstrap_school_admin(
            db_session,
            email="second-admin@example.com",
            password=PASSWORD,
        )


async def test_create_user_rejects_duplicate_email(
    db_session: AsyncSession,
) -> None:
    await seed_identity(db_session)
    await identity_service.create_user(
        db_session,
        email="teacher@example.com",
        password=PASSWORD,
        role_name="TEACHER",
    )

    with pytest.raises(ConflictError):
        await identity_service.create_user(
            db_session,
            email="TEACHER@example.com",
            password=PASSWORD,
            role_name="TEACHER",
        )


async def test_create_user_rejects_short_password(
    db_session: AsyncSession,
) -> None:
    await seed_identity(db_session)

    with pytest.raises(BadRequestError):
        await identity_service.create_user(
            db_session,
            email="teacher@example.com",
            password="short",
            role_name="TEACHER",
        )


async def test_create_user_assigns_the_requested_role(
    db_session: AsyncSession,
) -> None:
    await seed_identity(db_session)

    user = await identity_service.create_user(
        db_session,
        email="accountant@example.com",
        password=PASSWORD,
        role_name="ACCOUNTANT",
    )

    assert await _role_assignments(db_session, user.id) == {"ACCOUNTANT"}


async def test_deactivate_user_disables_the_account(
    db_session: AsyncSession,
) -> None:
    await seed_identity(db_session)
    user = await identity_service.create_user(
        db_session,
        email="teacher@example.com",
        password=PASSWORD,
        role_name="TEACHER",
    )

    await identity_service.deactivate_user(db_session, user.id)

    stored = await db_session.scalar(select(User).where(User.id == user.id))
    assert stored is not None
    assert stored.is_active is False
