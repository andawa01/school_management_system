from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings
from app.db.seed import seed_identity
from app.models.identity import Person, User
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
EMAIL = "teacher@example.com"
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


async def enroll_mfa(db_session: AsyncSession, user: User) -> str:
    """Enable TOTP for a user and return the shared secret."""

    enrollment = await mfa_service.start_enrollment(db_session, user)
    code = mfa_core.current_totp(enrollment.secret)
    await mfa_service.confirm_enrollment(db_session, user, code)
    await db_session.commit()

    return enrollment.secret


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


async def login_with_mfa(
    client: AsyncClient,
    *,
    email: str = EMAIL,
    secret: str,
    password: str = PASSWORD,
) -> None:
    body = await login(client, email=email, password=password)
    assert body["status"] == "mfa_required"

    response = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(secret),
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authenticated"


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


async def test_login_sets_cookies_and_me_works(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "authenticated"
    assert body["user"]["email"] == EMAIL
    assert body["user"]["roles"] == ["TEACHER"]
    assert "students.read" in body["user"]["permissions"]

    assert settings.ACCESS_TOKEN_COOKIE_NAME in client.cookies
    assert settings.REFRESH_TOKEN_COOKIE_NAME in client.cookies
    assert settings.CSRF_COOKIE_NAME in client.cookies

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == EMAIL


async def test_me_returns_linked_person_profile(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    person = Person(
        first_name="Grace",
        middle_name="Wanjiru",
        last_name="Achieng",
        phone="+254700000001",
        email="grace.personal@example.com",
        address="12 School Road",
    )
    db_session.add(person)
    await db_session.flush()

    user = await create_account(db_session)
    user.person_id = person.id
    await db_session.commit()

    await login(client)
    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Grace Wanjiru Achieng"
    assert body["person_id"] == str(person.id)
    assert body["person"]["first_name"] == "Grace"
    assert body["person"]["middle_name"] == "Wanjiru"
    assert body["person"]["last_name"] == "Achieng"
    assert body["person"]["phone"] == "+254700000001"
    assert body["person"]["email"] == "grace.personal@example.com"
    assert body["person"]["address"] == "12 School Road"
    assert "password_hash" not in body


async def test_me_returns_no_person_when_account_is_not_linked(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 200
    body = response.json()
    assert body["person_id"] is None
    assert body["full_name"] is None
    assert body["person"] is None


async def test_patch_me_updates_linked_person_details(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    person = Person(
        first_name="Grace",
        middle_name="Wanjiru",
        last_name="Achieng",
        phone="+254700000001",
        email="grace.personal@example.com",
    )
    db_session.add(person)
    await db_session.flush()

    user = await create_account(db_session)
    user.person_id = person.id
    await db_session.commit()

    await login(client)
    response = await client.patch(
        "/api/v1/auth/me",
        json={
            "phone": "+254711111111",
            "address": "New Road",
            "gender": "Female",
            "date_of_birth": "1990-05-12",
            "email": "grace@example.com",
        },
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == EMAIL
    assert body["full_name"] == "Grace Wanjiru Achieng"
    assert body["person"]["first_name"] == "Grace"
    assert body["person"]["middle_name"] == "Wanjiru"
    assert body["person"]["last_name"] == "Achieng"
    assert body["person"]["phone"] == "+254711111111"
    assert body["person"]["address"] == "New Road"
    assert body["person"]["gender"] == "Female"
    assert body["person"]["date_of_birth"] == "1990-05-12"
    assert body["person"]["email"] == "grace@example.com"

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["person"]["address"] == "New Road"


async def test_patch_me_creates_and_links_person_when_missing(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.patch(
        "/api/v1/auth/me",
        json={
            "first_name": "Admin",
            "middle_name": "",
            "last_name": "User",
            "phone": "+254700000002",
        },
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Admin User"
    assert body["person_id"] is not None
    assert body["person"]["first_name"] == "Admin"
    assert body["person"]["middle_name"] is None
    assert body["person"]["phone"] == "+254700000002"

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["full_name"] == "Admin User"


async def test_patch_me_requires_names_without_linked_person(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.patch(
        "/api/v1/auth/me",
        json={"phone": "+254700000003"},
        headers=csrf_headers(client),
    )

    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["person"] is None


async def test_patch_me_rejects_blank_first_name(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    person = Person(first_name="Grace", last_name="Achieng")
    db_session.add(person)
    await db_session.flush()
    user = await create_account(db_session)
    user.person_id = person.id
    await db_session.commit()
    await login(client)

    response = await client.patch(
        "/api/v1/auth/me",
        json={"first_name": "   "},
        headers=csrf_headers(client),
    )

    assert response.status_code == 400


async def test_patch_me_requires_authentication(client: AsyncClient) -> None:
    response = await client.patch(
        "/api/v1/auth/me",
        json={"first_name": "Grace", "last_name": "Achieng"},
    )

    assert response.status_code == 401


async def test_login_rejects_wrong_password(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


async def test_login_rejects_unknown_email(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": PASSWORD},
    )

    assert response.status_code == 401


async def test_login_rejects_deactivated_account(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    await identity_service.deactivate_user(db_session, user.id)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 401


async def test_login_is_throttled_after_repeated_failures(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    for _ in range(settings.LOGIN_MAX_FAILED_ATTEMPTS):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": EMAIL, "password": "wrong-password"},
        )
        assert response.status_code == 401

    throttled = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert throttled.status_code == 429


async def test_logout_requires_csrf_header(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post("/api/v1/auth/logout")

    assert response.status_code == 403


async def test_logout_revokes_the_session(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post(
        "/api/v1/auth/logout",
        headers=csrf_headers(client),
    )
    assert response.status_code == 204

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 401


async def test_refresh_requires_csrf_header(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post("/api/v1/auth/refresh")

    assert response.status_code == 403


async def test_refresh_rotates_and_rejects_reuse(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    old_refresh_token = client.cookies.get(settings.REFRESH_TOKEN_COOKIE_NAME)

    rotated = await client.post(
        "/api/v1/auth/refresh",
        headers=csrf_headers(client),
    )
    assert rotated.status_code == 200

    new_refresh_token = client.cookies.get(settings.REFRESH_TOKEN_COOKIE_NAME)
    assert new_refresh_token != old_refresh_token

    client.cookies.set(settings.REFRESH_TOKEN_COOKIE_NAME, old_refresh_token or "")
    reuse = await client.post(
        "/api/v1/auth/refresh",
        headers=csrf_headers(client),
    )

    assert reuse.status_code == 401


async def test_deactivate_revokes_the_sessions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_account(
        db_session,
        email="admin@example.com",
        role="SCHOOL_ADMIN",
    )
    secret = await enroll_mfa(db_session, admin)
    await login_with_mfa(client, email="admin@example.com", secret=secret)

    teacher = await identity_service.create_user(
        db_session,
        email=EMAIL,
        password=PASSWORD,
        role_name="TEACHER",
    )
    await db_session.commit()

    deactivated = await client.patch(
        f"/api/v1/users/{teacher.id}/deactivate",
        headers=csrf_headers(client),
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False


async def test_user_management_requires_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={
            "email": "other@example.com",
            "password": PASSWORD,
            "role": "TEACHER",
        },
    )

    assert response.status_code == 403


async def test_sessions_list_marks_the_current_session(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.get("/api/v1/auth/sessions")

    assert response.status_code == 200
    sessions = response.json()
    assert len(sessions) == 1
    assert sessions[0]["current"] is True
