from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.services import identity_service

PASSWORD = "correct-horse-battery"
EMAIL = "staff@example.com"
ADMIN_EMAIL = "admin@example.com"
CSRF_HEADER = settings.CSRF_HEADER_NAME


async def create_account(
    db_session: AsyncSession,
    *,
    email: str = EMAIL,
    role: str = "TEACHER",
) -> User:
    await seed_identity(db_session)
    user = await identity_service.create_user(
        db_session,
        email=email,
        password=PASSWORD,
        role_name=role,
    )
    await db_session.commit()
    return user


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


async def login(
    client: AsyncClient,
    *,
    email: str = EMAIL,
    password: str = PASSWORD,
) -> dict:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def enroll_with_session(client: AsyncClient) -> tuple[str, list[str]]:
    """Enroll TOTP while signed in. Returns the secret and codes."""

    start = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={},
        headers=csrf_headers(client),
    )
    assert start.status_code == 200, start.text

    secret = start.json()["secret"]

    confirm = await client.post(
        "/api/v1/auth/mfa/totp/confirm",
        json={"code": mfa_core.current_totp(secret)},
        headers=csrf_headers(client),
    )
    assert confirm.status_code == 200, confirm.text

    return secret, confirm.json()["recovery_codes"]


async def test_session_enrollment_enables_mfa(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    start = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={},
        headers=csrf_headers(client),
    )

    assert start.status_code == 200
    assert start.json()["otpauth_uri"].startswith("otpauth://totp/")
    assert len(start.json()["secret"]) >= 32

    confirm = await client.post(
        "/api/v1/auth/mfa/totp/confirm",
        json={"code": mfa_core.current_totp(start.json()["secret"])},
        headers=csrf_headers(client),
    )

    assert confirm.status_code == 200
    assert confirm.json()["status"] == "enabled"
    assert len(confirm.json()["recovery_codes"]) == settings.MFA_RECOVERY_CODE_COUNT

    status = await client.get("/api/v1/auth/mfa")
    assert status.status_code == 200
    assert status.json()["enabled"] is True


async def test_login_requires_mfa_after_enrollment(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    secret, _ = await enroll_with_session(client)

    await client.post(
        "/api/v1/auth/logout",
        headers=csrf_headers(client),
    )

    body = await login(client)

    assert body["status"] == "mfa_required"
    assert body["challenge_token"]
    assert settings.ACCESS_TOKEN_COOKIE_NAME not in client.cookies

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(secret),
        },
    )

    assert verify.status_code == 200
    assert verify.json()["status"] == "authenticated"
    assert settings.ACCESS_TOKEN_COOKIE_NAME in client.cookies

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200


async def test_mfa_verify_rejects_a_wrong_code(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    await enroll_with_session(client)
    await client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    body = await login(client)

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"challenge_token": body["challenge_token"], "code": "000000"},
    )

    assert verify.status_code == 401
    assert verify.headers["content-type"].startswith("application/problem+json")


async def test_mfa_verify_rejects_a_bad_challenge_token(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"challenge_token": "not-a-token", "code": "123456"},
    )

    assert verify.status_code == 401


async def test_recovery_code_works_once(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    _, recovery_codes = await enroll_with_session(client)
    await client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    body = await login(client)

    first = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": recovery_codes[0],
        },
    )
    assert first.status_code == 200

    await client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    body = await login(client)

    again = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": recovery_codes[0],
        },
    )
    assert again.status_code == 401


async def test_school_admin_must_enroll_mfa_at_login(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")

    body = await login(client, email=ADMIN_EMAIL)

    assert body["status"] == "mfa_enrollment_required"
    assert settings.ACCESS_TOKEN_COOKIE_NAME not in client.cookies

    challenge = body["challenge_token"]

    start = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={"challenge_token": challenge},
    )
    assert start.status_code == 200

    secret = start.json()["secret"]

    confirm = await client.post(
        "/api/v1/auth/mfa/totp/confirm",
        json={"challenge_token": challenge, "code": mfa_core.current_totp(secret)},
    )

    assert confirm.status_code == 200
    assert confirm.json()["status"] == "enabled"
    assert settings.ACCESS_TOKEN_COOKIE_NAME in client.cookies

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["roles"] == ["SCHOOL_ADMIN"]

    # The next login asks for the code.
    await client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    body = await login(client, email=ADMIN_EMAIL)
    assert body["status"] == "mfa_required"


async def test_school_admin_cannot_disable_mfa(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")

    body = await login(client, email=ADMIN_EMAIL)
    challenge = body["challenge_token"]

    start = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={"challenge_token": challenge},
    )
    secret = start.json()["secret"]

    await client.post(
        "/api/v1/auth/mfa/totp/confirm",
        json={"challenge_token": challenge, "code": mfa_core.current_totp(secret)},
    )

    response = await client.post(
        "/api/v1/auth/mfa/disable",
        json={
            "password": PASSWORD,
            "code": mfa_core.current_totp(secret),
        },
        headers=csrf_headers(client),
    )

    assert response.status_code == 403


async def test_staff_can_disable_mfa_with_password_and_code(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    secret, _ = await enroll_with_session(client)

    wrong_password = await client.post(
        "/api/v1/auth/mfa/disable",
        json={"password": "wrong-password", "code": mfa_core.current_totp(secret)},
        headers=csrf_headers(client),
    )
    assert wrong_password.status_code == 400

    disabled = await client.post(
        "/api/v1/auth/mfa/disable",
        json={"password": PASSWORD, "code": mfa_core.current_totp(secret)},
        headers=csrf_headers(client),
    )
    assert disabled.status_code == 204

    status = await client.get("/api/v1/auth/mfa")
    assert status.json()["enabled"] is False


async def test_replacing_enabled_mfa_needs_the_password(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    await enroll_with_session(client)

    without_password = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={},
        headers=csrf_headers(client),
    )
    assert without_password.status_code == 400

    with_password = await client.post(
        "/api/v1/auth/mfa/totp/start",
        json={"password": PASSWORD},
        headers=csrf_headers(client),
    )
    assert with_password.status_code == 200


async def test_mfa_start_needs_csrf_for_a_session(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post("/api/v1/auth/mfa/totp/start", json={})

    assert response.status_code == 403
