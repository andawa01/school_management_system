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


async def create_department(client: AsyncClient, name: str = "Science") -> dict:
    response = await client.post(
        "/api/v1/departments",
        json={"name": name, "description": "Science subjects"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_staff(
    client: AsyncClient,
    *,
    employee_number: str = "EMP-0001",
    department_id: str | None = None,
    first_name: str = "Peter",
) -> dict:
    body = {
        "first_name": first_name,
        "last_name": "Mwangi",
        "employee_number": employee_number,
        "job_title": "Teacher",
        "hire_date": "2026-01-05",
    }
    if department_id is not None:
        body["department_id"] = department_id
    response = await client.post(
        "/api/v1/staff",
        json=body,
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_department_crud(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    department = await create_department(client)
    assert department["name"] == "Science"

    duplicate = await client.post(
        "/api/v1/departments",
        json={"name": "science"},
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409

    updated = await client.patch(
        f"/api/v1/departments/{department['id']}",
        json={"is_active": False},
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False

    listed = await client.get("/api/v1/departments")
    assert [row["id"] for row in listed.json()] == [department["id"]]


async def test_create_staff_with_department(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    department = await create_department(client)

    staff = await create_staff(client, department_id=department["id"])

    assert staff["employee_number"] == "EMP-0001"
    assert staff["employment_status"] == "ACTIVE"
    assert staff["employment_type"] == "FULL_TIME"
    assert staff["person"]["first_name"] == "Peter"
    assert staff["department"]["id"] == department["id"]


async def test_duplicate_employee_number_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    await create_staff(client, employee_number="EMP-0001")

    duplicate = await client.post(
        "/api/v1/staff",
        json={
            "first_name": "Other",
            "last_name": "Person",
            "employee_number": "emp-0001",
            "job_title": "Teacher",
            "hire_date": "2026-01-05",
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409


async def test_staff_filter_and_search(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    science = await create_department(client, name="Science")
    arts = await create_department(client, name="Arts")

    await create_staff(
        client,
        employee_number="EMP-0001",
        department_id=science["id"],
        first_name="Peter",
    )
    await create_staff(
        client,
        employee_number="EMP-0002",
        department_id=arts["id"],
        first_name="Grace",
    )

    by_department = await client.get(
        "/api/v1/staff",
        params={"department_id": science["id"]},
    )
    assert [row["employee_number"] for row in by_department.json()] == ["EMP-0001"]

    by_search = await client.get("/api/v1/staff", params={"search": "grace"})
    assert [row["employee_number"] for row in by_search.json()] == ["EMP-0002"]


async def test_update_employment_status(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    staff = await create_staff(client)

    response = await client.patch(
        f"/api/v1/staff/{staff['id']}",
        json={"employment_status": "ON_LEAVE", "job_title": "Head of Science"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    assert response.json()["employment_status"] == "ON_LEAVE"
    assert response.json()["job_title"] == "Head of Science"

    listed = await client.get(
        "/api/v1/staff",
        params={"employment_status": "ON_LEAVE"},
    )
    assert [row["id"] for row in listed.json()] == [staff["id"]]


async def test_staff_with_unknown_department_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    response = await client.post(
        "/api/v1/staff",
        json={
            "first_name": "Peter",
            "last_name": "Mwangi",
            "employee_number": "EMP-0001",
            "department_id": "00000000-0000-0000-0000-000000000000",
            "job_title": "Teacher",
            "hire_date": "2026-01-05",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 404


async def test_staff_endpoints_need_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_teacher(client, db_session)

    list_response = await client.get("/api/v1/staff")
    write_response = await client.post(
        "/api/v1/departments",
        json={"name": "Science"},
        headers=csrf_headers(client),
    )

    assert list_response.status_code == 403
    assert write_response.status_code == 403


async def test_staff_creation_is_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    staff = await create_staff(client)

    response = await client.get(
        "/api/v1/audit-logs",
        params={"entity_id": staff["id"]},
    )
    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["action"] == "staff.created"
    assert entry["after_data"]["employee_number"] == "EMP-0001"
