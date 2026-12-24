from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
TEACHER_EMAIL = "teacher@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME


async def create_account(
    db_session: AsyncSession,
    *,
    email: str,
    role: str,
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
    return {CSRF_HEADER: client.cookies.get(app_settings.CSRF_COOKIE_NAME) or ""}


async def login_admin(client: AsyncClient, db_session: AsyncSession) -> User:
    admin = await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")
    enrollment = await mfa_service.start_enrollment(db_session, admin)
    await mfa_service.confirm_enrollment(
        db_session,
        admin,
        mfa_core.current_totp(enrollment.secret),
    )
    await db_session.commit()

    body = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": PASSWORD},
        )
    ).json()

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(enrollment.secret),
        },
    )
    assert verify.status_code == 200, verify.text

    return admin


async def login_teacher(client: AsyncClient, db_session: AsyncSession) -> User:
    teacher = await create_account(db_session, email=TEACHER_EMAIL, role="TEACHER")

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEACHER_EMAIL, "password": PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "authenticated"

    return teacher


def student_body(**overrides: object) -> dict:
    body = {
        "first_name": "Amina",
        "last_name": "Otieno",
        "date_of_birth": "2016-03-14",
        "gender": "FEMALE",
        "admission_date": "2026-01-10",
    }
    body.update(overrides)
    return body


async def create_student(client: AsyncClient, **overrides: object) -> dict:
    response = await client.post(
        "/api/v1/students",
        json=student_body(**overrides),
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_student_generates_admission_number(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    created = await create_student(client)

    assert created["admission_number"] == "ADM-2026-0001"
    assert created["status"] == "ACTIVE"
    assert created["person"]["first_name"] == "Amina"
    assert created["person"]["last_name"] == "Otieno"

    listed = await client.get("/api/v1/students")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    read = await client.get(f"/api/v1/students/{created['id']}")
    assert read.status_code == 200
    assert read.json()["admission_number"] == "ADM-2026-0001"


async def test_admission_numbers_count_up_per_year(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    first = await create_student(client)
    second = await create_student(client, first_name="Brian")
    other_year = await create_student(
        client,
        first_name="Cate",
        admission_date="2027-01-12",
    )

    assert first["admission_number"] == "ADM-2026-0001"
    assert second["admission_number"] == "ADM-2026-0002"
    assert other_year["admission_number"] == "ADM-2027-0001"


async def test_manual_legacy_number_is_kept_and_unique(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    manual = await create_student(client, admission_number="LEGACY-0042")
    assert manual["admission_number"] == "LEGACY-0042"

    duplicate = await client.post(
        "/api/v1/students",
        json=student_body(
            first_name="Duplicate",
            admission_number="LEGACY-0042",
        ),
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409


async def test_generated_number_skips_a_taken_value(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    # A manual number already uses the first generated value.
    await create_student(client, admission_number="ADM-2026-0001")

    created = await create_student(client, first_name="Brian")
    assert created["admission_number"] == "ADM-2026-0002"


async def test_date_of_birth_must_be_before_admission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    response = await client.post(
        "/api/v1/students",
        json=student_body(date_of_birth="2026-02-01"),
        headers=csrf_headers(client),
    )
    assert response.status_code == 400


async def test_update_student_and_person(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    created = await create_student(client)

    response = await client.patch(
        f"/api/v1/students/{created['id']}",
        json={"first_name": "Amina Jane", "status": "INACTIVE"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["person"]["first_name"] == "Amina Jane"
    assert body["status"] == "INACTIVE"
    assert body["admission_number"] == "ADM-2026-0001"


async def test_archive_keeps_the_record_and_number(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    created = await create_student(client)

    archived = await client.post(
        f"/api/v1/students/{created['id']}/archive",
        headers=csrf_headers(client),
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"
    assert archived.json()["admission_number"] == "ADM-2026-0001"

    # The number is not recycled for the next admission.
    next_student = await create_student(client, first_name="Brian")
    assert next_student["admission_number"] == "ADM-2026-0002"

    filtered = await client.get("/api/v1/students", params={"status": "ARCHIVED"})
    assert [row["id"] for row in filtered.json()] == [created["id"]]


async def test_search_finds_students_by_name(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    await create_student(client, first_name="Amina", last_name="Otieno")
    await create_student(client, first_name="Brian", last_name="Kamau")

    response = await client.get("/api/v1/students", params={"search": "kamau"})
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["person"]["last_name"] == "Kamau"


async def test_student_writes_need_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_teacher(client, db_session)

    write = await client.post(
        "/api/v1/students",
        json=student_body(),
        headers=csrf_headers(client),
    )
    read = await client.get("/api/v1/students")

    assert write.status_code == 403
    assert read.status_code == 200


async def test_student_creation_is_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    created = await create_student(client)

    response = await client.get(
        "/api/v1/audit-logs",
        params={"entity_id": created["id"]},
    )
    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["action"] == "student.created"
    assert entry["after_data"]["admission_number"] == "ADM-2026-0001"


async def test_student_list_pages_and_reports_total(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    for index in range(3):
        await create_student(client, first_name=f"Learner{index}")

    full = await client.get("/api/v1/students")
    assert full.status_code == 200
    assert len(full.json()) == 3
    assert full.headers["x-total-count"] == "3"

    first = await client.get("/api/v1/students", params={"page": 1, "page_size": 2})
    assert first.status_code == 200
    assert len(first.json()) == 2
    assert first.headers["x-total-count"] == "3"

    second = await client.get("/api/v1/students", params={"page": 2, "page_size": 2})
    assert len(second.json()) == 1

    searched = await client.get(
        "/api/v1/students",
        params={"search": "Learner1", "page": 1, "page_size": 2},
    )
    assert [row["person"]["first_name"] for row in searched.json()] == ["Learner1"]
    assert searched.headers["x-total-count"] == "1"
