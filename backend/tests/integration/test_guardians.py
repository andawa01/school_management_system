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


async def create_student(client: AsyncClient, first_name: str = "Amina") -> dict:
    response = await client.post(
        "/api/v1/students",
        json={
            "first_name": first_name,
            "last_name": "Otieno",
            "admission_date": "2026-01-10",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_guardian(
    client: AsyncClient,
    *,
    first_name: str = "Mary",
    last_name: str = "Otieno",
) -> dict:
    response = await client.post(
        "/api/v1/guardians",
        json={
            "first_name": first_name,
            "last_name": last_name,
            "phone": "+254700000001",
            "occupation": "Teacher",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def link_guardian(
    client: AsyncClient,
    *,
    student_id: str,
    guardian_id: str,
    is_primary: bool = False,
    relationship: str = "Mother",
) -> dict:
    response = await client.post(
        f"/api/v1/students/{student_id}/guardians",
        json={
            "guardian_id": guardian_id,
            "relationship": relationship,
            "is_primary": is_primary,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_and_read_guardian(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    guardian = await create_guardian(client)
    assert guardian["occupation"] == "Teacher"
    assert guardian["person"]["first_name"] == "Mary"

    read = await client.get(f"/api/v1/guardians/{guardian['id']}")
    assert read.status_code == 200
    assert read.json()["person"]["phone"] == "+254700000001"

    listed = await client.get("/api/v1/guardians", params={"search": "mary"})
    assert [row["id"] for row in listed.json()] == [guardian["id"]]


async def test_update_guardian(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    guardian = await create_guardian(client)

    response = await client.patch(
        f"/api/v1/guardians/{guardian['id']}",
        json={"occupation": "Farmer", "last_name": "Onyango"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    assert response.json()["occupation"] == "Farmer"
    assert response.json()["person"]["last_name"] == "Onyango"


async def test_link_guardian_to_student(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    guardian = await create_guardian(client)

    link = await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=guardian["id"],
    )
    assert link["relationship"] == "Mother"
    assert link["guardian"]["id"] == guardian["id"]

    roster = await client.get(f"/api/v1/students/{student['id']}/guardians")
    assert [row["id"] for row in roster.json()] == [link["id"]]

    guardian_students = await client.get(
        f"/api/v1/guardians/{guardian['id']}/students",
    )
    assert [row["id"] for row in guardian_students.json()] == [link["id"]]


async def test_duplicate_link_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    guardian = await create_guardian(client)

    await link_guardian(client, student_id=student["id"], guardian_id=guardian["id"])

    duplicate = await client.post(
        f"/api/v1/students/{student['id']}/guardians",
        json={"guardian_id": guardian["id"], "relationship": "Mother"},
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409


async def test_only_one_primary_guardian_per_student(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    mother = await create_guardian(client, first_name="Mary")
    father = await create_guardian(client, first_name="John")

    await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=mother["id"],
        is_primary=True,
    )
    second = await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=father["id"],
        is_primary=True,
        relationship="Father",
    )

    roster = (await client.get(f"/api/v1/students/{student['id']}/guardians")).json()
    primary = [row["guardian_id"] for row in roster if row["is_primary"]]
    assert primary == [father["id"]]
    assert second["is_primary"] is True


async def test_promote_another_primary_guardian(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    mother = await create_guardian(client, first_name="Mary")
    father = await create_guardian(client, first_name="John")

    mother_link = await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=mother["id"],
        is_primary=True,
    )
    father_link = await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=father["id"],
        relationship="Father",
    )

    promoted = await client.patch(
        f"/api/v1/student-guardians/{father_link['id']}",
        json={"is_primary": True},
        headers=csrf_headers(client),
    )
    assert promoted.status_code == 200
    assert promoted.json()["is_primary"] is True

    roster = (await client.get(f"/api/v1/students/{student['id']}/guardians")).json()
    primary = [row["guardian_id"] for row in roster if row["is_primary"]]
    assert primary == [father["id"]]
    assert mother_link["guardian_id"] == mother["id"]


async def test_guardian_can_have_many_students(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    first = await create_student(client, first_name="Amina")
    second = await create_student(client, first_name="Brian")
    guardian = await create_guardian(client)

    await link_guardian(client, student_id=first["id"], guardian_id=guardian["id"])
    await link_guardian(client, student_id=second["id"], guardian_id=guardian["id"])

    links = (await client.get(f"/api/v1/guardians/{guardian['id']}/students")).json()
    assert {row["student_id"] for row in links} == {first["id"], second["id"]}


async def test_student_can_have_many_guardians(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    mother = await create_guardian(client, first_name="Mary")
    father = await create_guardian(client, first_name="John")

    await link_guardian(client, student_id=student["id"], guardian_id=mother["id"])
    await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=father["id"],
        relationship="Father",
    )

    roster = (await client.get(f"/api/v1/students/{student['id']}/guardians")).json()
    assert {row["guardian_id"] for row in roster} == {mother["id"], father["id"]}


async def test_remove_link(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    guardian = await create_guardian(client)
    link = await link_guardian(
        client,
        student_id=student["id"],
        guardian_id=guardian["id"],
    )

    response = await client.delete(
        f"/api/v1/student-guardians/{link['id']}",
        headers=csrf_headers(client),
    )
    assert response.status_code == 204

    roster = (await client.get(f"/api/v1/students/{student['id']}/guardians")).json()
    assert roster == []


async def test_guardian_writes_need_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_teacher(client, db_session)

    write = await client.post(
        "/api/v1/guardians",
        json={"first_name": "Mary", "last_name": "Otieno"},
        headers=csrf_headers(client),
    )
    read = await client.get("/api/v1/guardians")

    assert write.status_code == 403
    assert read.status_code == 200


async def test_guardian_creation_is_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    guardian = await create_guardian(client)

    response = await client.get(
        "/api/v1/audit-logs",
        params={"entity_id": guardian["id"]},
    )
    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["action"] == "guardian.created"
    assert entry["after_data"]["first_name"] == "Mary"
