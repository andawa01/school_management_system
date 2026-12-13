"""Shared test fixtures.

Tests run against a real PostgreSQL database. The database name is
TEST_DATABASE_URL, or DATABASE_URL with "_test" added to its name.
The database is created if it does not exist, and its schema is rebuilt
from the SQLAlchemy models once per test session.

Each test runs inside an outer transaction that is rolled back at the end.
A session commit only releases a savepoint, so committed data stays
invisible to other tests.
"""

import asyncio
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.database import get_db
from app.main import create_app
from app.models import Base
from app.models.security.audit_log import (
    AUDIT_LOG_FUNCTION_SQL,
    AUDIT_LOG_TRIGGER_SQL,
)


def test_database_url() -> str:
    if settings.TEST_DATABASE_URL:
        return settings.TEST_DATABASE_URL

    url = make_url(settings.DATABASE_URL)
    return url.set(database=f"{url.database}_test").render_as_string(
        hide_password=False
    )


async def _recreate_schema(url: str) -> None:
    """Create the test database when missing, then rebuild its schema."""

    parsed = make_url(url)
    connection = await asyncpg.connect(
        user=parsed.username,
        password=parsed.password,
        host=parsed.host,
        port=parsed.port or 5432,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            parsed.database,
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{parsed.database}"')
    finally:
        await connection.close()

    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as db_connection:
            await db_connection.run_sync(Base.metadata.drop_all)
            await db_connection.run_sync(Base.metadata.create_all)
            # Match the migration: audit rows are append-only.
            await db_connection.execute(text(AUDIT_LOG_FUNCTION_SQL))
            await db_connection.execute(text(AUDIT_LOG_TRIGGER_SQL))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def database_url() -> str:
    url = test_database_url()
    asyncio.run(_recreate_schema(url))
    return url


@pytest_asyncio.fixture
async def test_engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """A session whose work is rolled back when the test ends."""

    async with test_engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """An API client that shares the test session and its transaction."""

    application = create_app()

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    application.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client

    application.dependency_overrides.clear()
