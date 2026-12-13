from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.models.security import PasswordResetToken
from app.services import identity_service, password_reset_service

PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "a-new-long-password"
EMAIL = "staff@example.com"
CSRF_HEADER = settings.CSRF_HEADER_NAME


async def create_account(
    db_session: AsyncSession,
    *,
    email: str = EMAIL,
) -> User:
    await seed_identity(db_session)
    user = await identity_service.create_user(
        db_session,
        email=email,
        password=PASSWORD,
        role_name="TEACHER",
    )
    await db_session.commit()
    return user


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


async def token_count(db_session: AsyncSession) -> int:
    count = await db_session.scalar(
        select(func.count()).select_from(PasswordResetToken)
    )
    return int(count or 0)


async def test_request_always_answers_accepted(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    known = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": EMAIL},
    )
    unknown = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nobody@example.com"},
    )

    assert known.status_code == 202
    assert unknown.status_code == 202
    assert known.json() == unknown.json()

    # Only the real account gets a token.
    assert await token_count(db_session) == 1


async def test_inactive_account_gets_no_token(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    await identity_service.deactivate_user(db_session, user.id)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": EMAIL},
    )

    assert response.status_code == 202
    assert await token_count(db_session) == 0


async def test_reset_changes_the_password_and_ends_sessions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200

    raw_token = await password_reset_service.create_reset_token(db_session, user)
    await db_session.commit()

    confirm = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": NEW_PASSWORD},
    )
    assert confirm.status_code == 200

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 401

    old_password = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert old_password.status_code == 401

    new_password = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": NEW_PASSWORD},
    )
    assert new_password.status_code == 200
    assert new_password.json()["status"] == "authenticated"


async def test_token_works_once(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    raw_token = await password_reset_service.create_reset_token(db_session, user)
    await db_session.commit()

    first = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": NEW_PASSWORD},
    )
    assert first.status_code == 200

    second = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "another-long-password"},
    )
    assert second.status_code == 400


async def test_expired_token_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    raw_token = await password_reset_service.create_reset_token(db_session, user)

    token = await db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
        )
    )
    assert token is not None
    token.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 400


async def test_short_new_password_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    raw_token = await password_reset_service.create_reset_token(db_session, user)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "short"},
    )

    assert response.status_code == 400


async def test_new_request_invalidates_older_tokens(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)

    first_token = await password_reset_service.create_reset_token(db_session, user)
    await db_session.commit()
    await password_reset_service.create_reset_token(db_session, user)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": first_token, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 400
