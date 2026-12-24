from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.models.security import PasswordResetToken
from app.services import email_service, identity_service, password_reset_service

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


async def test_request_sends_password_reset_email(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_account(db_session)
    sent: dict[str, str] = {}

    async def fake_send(*, to_email: str, raw_token: str) -> bool:
        sent["to_email"] = to_email
        sent["raw_token"] = raw_token
        return True

    monkeypatch.setattr(email_service, "send_password_reset_email", fake_send)

    response = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": EMAIL},
    )

    assert response.status_code == 202
    assert sent["to_email"] == EMAIL
    assert len(sent["raw_token"]) >= 32


async def test_request_does_not_send_email_for_unknown_account(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def fake_send(*, to_email: str, raw_token: str) -> bool:
        calls.append(to_email)
        return True

    monkeypatch.setattr(email_service, "send_password_reset_email", fake_send)

    response = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nobody@example.com"},
    )

    assert response.status_code == 202
    assert calls == []


async def test_send_password_reset_email_posts_to_resend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: object) -> None:
            captured["client_kwargs"] = kwargs

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(
            self,
            url: str,
            *,
            headers: dict[str, str],
            json: dict[str, object],
        ) -> FakeResponse:
            captured["url"] = url
            captured["headers"] = headers
            captured["payload"] = json
            return FakeResponse()

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key")
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://school.example.com")
    monkeypatch.setattr(email_service.httpx, "AsyncClient", FakeClient)

    sent = await email_service.send_password_reset_email(
        to_email=EMAIL,
        raw_token="test-reset-token",
    )

    assert sent is True
    assert captured["url"] == "https://api.resend.com/emails"
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert headers["Authorization"] == "Bearer re_test_key"
    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert payload["to"] == [EMAIL]
    assert payload["subject"] == email_service.PASSWORD_RESET_SUBJECT
    assert payload["from"] == settings.EMAIL_FROM
    text = payload["text"]
    html_body = payload["html"]
    assert isinstance(text, str)
    assert isinstance(html_body, str)
    expected_url = (
        "https://school.example.com/auth/reset-password?token=test-reset-token"
    )
    assert expected_url in text
    assert expected_url in html_body


async def test_send_password_reset_email_returns_false_on_provider_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingClient:
        def __init__(self, **kwargs: object) -> None:
            return None

        async def __aenter__(self) -> "FailingClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> object:
            raise RuntimeError("network down")

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key")
    monkeypatch.setattr(email_service.httpx, "AsyncClient", FailingClient)

    sent = await email_service.send_password_reset_email(
        to_email=EMAIL,
        raw_token="test-reset-token",
    )

    assert sent is False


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
