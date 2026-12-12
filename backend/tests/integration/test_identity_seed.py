from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.seed import (
    PERMISSION_SEEDS,
    ROLE_SEEDS,
    seed_identity,
)
from app.models.identity import (
    Permission,
    Role,
    RolePermission,
)


async def _counts(db: AsyncSession) -> tuple[int, int, int]:
    roles = await db.scalar(select(func.count()).select_from(Role))
    permissions = await db.scalar(select(func.count()).select_from(Permission))
    links = await db.scalar(select(func.count()).select_from(RolePermission))
    return int(roles or 0), int(permissions or 0), int(links or 0)


async def test_seed_creates_the_five_roles(db_session: AsyncSession) -> None:
    await seed_identity(db_session)

    names = set((await db_session.execute(select(Role.name))).scalars())

    assert names == set(ROLE_SEEDS)


async def test_seed_creates_permissions_and_links(db_session: AsyncSession) -> None:
    await seed_identity(db_session)

    codes = set((await db_session.execute(select(Permission.code))).scalars())
    assert codes == set(PERMISSION_SEEDS)

    roles, permissions, links = await _counts(db_session)
    assert roles == len(ROLE_SEEDS)
    assert permissions == len(PERMISSION_SEEDS)
    assert links > 0


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed_identity(db_session)
    first = await _counts(db_session)

    await seed_identity(db_session)
    second = await _counts(db_session)

    assert first == second


async def test_school_admin_gets_every_permission(db_session: AsyncSession) -> None:
    await seed_identity(db_session)

    admin_permissions = await db_session.scalar(
        select(func.count())
        .select_from(RolePermission)
        .join(Role, RolePermission.role_id == Role.id)
        .where(Role.name == "SCHOOL_ADMIN")
    )

    assert admin_permissions == len(PERMISSION_SEEDS)
