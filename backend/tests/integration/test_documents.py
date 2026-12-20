from httpx import AsyncClient, Response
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

PDF_BYTES = b"%PDF-1.4 test document"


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


async def create_student(client: AsyncClient) -> dict:
    response = await client.post(
        "/api/v1/students",
        json={
            "first_name": "Amina",
            "last_name": "Otieno",
            "admission_date": "2026-01-10",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_staff(client: AsyncClient) -> dict:
    response = await client.post(
        "/api/v1/staff",
        json={
            "first_name": "Peter",
            "last_name": "Mwangi",
            "employee_number": "EMP-0001",
            "job_title": "Teacher",
            "hire_date": "2026-01-05",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def upload_student_document(
    client: AsyncClient,
    student_id: str,
    *,
    filename: str = "birth.pdf",
    content: bytes = PDF_BYTES,
    content_type: str = "application/pdf",
) -> Response:
    return await client.post(
        f"/api/v1/students/{student_id}/documents",
        files={"file": (filename, content, content_type)},
        data={"document_type": "Birth Certificate", "description": "Scanned copy"},
        headers=csrf_headers(client),
    )


async def test_upload_list_download_student_document(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)

    upload = await upload_student_document(client, student["id"])
    assert upload.status_code == 201, upload.text
    document = upload.json()
    assert document["document_type"] == "Birth Certificate"
    assert document["stored_file"]["original_filename"] == "birth.pdf"
    assert document["stored_file"]["file_size"] == len(PDF_BYTES)

    listed = await client.get(f"/api/v1/students/{student['id']}/documents")
    assert [row["id"] for row in listed.json()] == [document["id"]]

    download = await client.get(
        f"/api/v1/students/{student['id']}/documents/{document['id']}/download",
    )
    assert download.status_code == 200
    assert download.content == PDF_BYTES
    assert "birth.pdf" in download.headers["content-disposition"]


async def test_disallowed_file_type_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)

    response = await upload_student_document(
        client,
        student["id"],
        filename="notes.txt",
        content=b"plain text",
        content_type="text/plain",
    )
    assert response.status_code == 400


async def test_empty_file_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)

    response = await upload_student_document(
        client,
        student["id"],
        content=b"",
    )
    assert response.status_code == 400


async def test_disguised_file_content_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)

    response = await upload_student_document(
        client,
        student["id"],
        filename="fake.pdf",
        content=b"this is not a PDF",
        content_type="application/pdf",
    )
    assert response.status_code == 400
    assert "content" in response.json()["detail"].lower()


async def test_delete_student_document(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    document = (await upload_student_document(client, student["id"])).json()

    removed = await client.delete(
        f"/api/v1/students/{student['id']}/documents/{document['id']}",
        headers=csrf_headers(client),
    )
    assert removed.status_code == 204

    listed = await client.get(f"/api/v1/students/{student['id']}/documents")
    assert listed.json() == []

    download = await client.get(
        f"/api/v1/students/{student['id']}/documents/{document['id']}/download",
    )
    assert download.status_code == 404


async def test_student_document_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    document = (await upload_student_document(client, student["id"])).json()

    await login_teacher(client, db_session)

    read = await client.get(f"/api/v1/students/{student['id']}/documents")
    download = await client.get(
        f"/api/v1/students/{student['id']}/documents/{document['id']}/download",
    )
    upload = await upload_student_document(client, student["id"])

    assert read.status_code == 200
    assert download.status_code == 200
    assert upload.status_code == 403


async def test_staff_document_round_trip(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    staff = await create_staff(client)

    upload = await client.post(
        f"/api/v1/staff/{staff['id']}/documents",
        files={"file": ("contract.pdf", PDF_BYTES, "application/pdf")},
        data={"document_type": "Contract"},
        headers=csrf_headers(client),
    )
    assert upload.status_code == 201, upload.text
    document = upload.json()

    listed = await client.get(f"/api/v1/staff/{staff['id']}/documents")
    assert [row["id"] for row in listed.json()] == [document["id"]]

    download = await client.get(
        f"/api/v1/staff/{staff['id']}/documents/{document['id']}/download",
    )
    assert download.content == PDF_BYTES

    removed = await client.delete(
        f"/api/v1/staff/{staff['id']}/documents/{document['id']}",
        headers=csrf_headers(client),
    )
    assert removed.status_code == 204


async def test_staff_document_needs_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    staff = await create_staff(client)

    await login_teacher(client, db_session)
    response = await client.get(f"/api/v1/staff/{staff['id']}/documents")
    assert response.status_code == 403


async def test_student_document_upload_is_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    document = (await upload_student_document(client, student["id"])).json()

    response = await client.get(
        "/api/v1/audit-logs",
        params={"entity_id": document["id"]},
    )
    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["action"] == "student_document.created"
    assert entry["after_data"]["original_filename"] == "birth.pdf"
