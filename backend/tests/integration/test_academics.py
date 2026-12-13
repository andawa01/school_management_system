from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.academics import AcademicYear
from app.models.identity import User
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
TEACHER_EMAIL = "teacher@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME

YEAR = {
    "name": "2026",
    "start_date": "2026-01-05",
    "end_date": "2026-12-04",
}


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


async def make_year(
    client: AsyncClient,
    *,
    name: str = "2026",
    start_date: str = "2026-01-05",
    end_date: str = "2026-12-04",
    is_current: bool = False,
) -> dict:
    response = await client.post(
        "/api/v1/academic-years",
        json={
            "name": name,
            "start_date": start_date,
            "end_date": end_date,
            "is_current": is_current,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_academic_years_crud(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    created = await make_year(client)
    assert created["name"] == "2026"
    assert created["status"] == "PLANNED"
    assert created["is_current"] is False

    listed = await client.get("/api/v1/academic-years")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = await client.patch(
        f"/api/v1/academic-years/{created['id']}",
        json={"status": "ACTIVE"},
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "ACTIVE"

    deleted = await client.delete(
        f"/api/v1/academic-years/{created['id']}",
        headers=csrf_headers(client),
    )
    assert deleted.status_code == 204

    missing = await client.get(f"/api/v1/academic-years/{created['id']}")
    assert missing.status_code == 404


async def test_only_one_year_is_current(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    first = await make_year(client, name="2025", is_current=True)
    second = await make_year(
        client,
        name="2026",
        start_date="2026-01-05",
        end_date="2026-12-04",
        is_current=True,
    )

    listed = (await client.get("/api/v1/academic-years")).json()
    current = [row["id"] for row in listed if row["is_current"]]

    assert current == [second["id"]]
    assert first["id"] not in current


async def test_the_database_rejects_a_second_current_year(
    db_session: AsyncSession,
) -> None:
    db_session.add(
        AcademicYear(
            name="2025",
            start_date=date(2025, 1, 6),
            end_date=date(2025, 12, 5),
            is_current=True,
        )
    )
    await db_session.commit()

    db_session.add(
        AcademicYear(
            name="2026",
            start_date=date(2026, 1, 5),
            end_date=date(2026, 12, 4),
            is_current=True,
        )
    )

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()


async def test_year_dates_must_be_in_order(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    response = await client.post(
        "/api/v1/academic-years",
        json={
            "name": "2026",
            "start_date": "2026-12-04",
            "end_date": "2026-01-05",
        },
        headers=csrf_headers(client),
    )

    assert response.status_code == 400


async def test_duplicate_year_name_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    await make_year(client)

    response = await client.post(
        "/api/v1/academic-years",
        json=YEAR,
        headers=csrf_headers(client),
    )

    assert response.status_code == 409


async def test_terms_must_stay_inside_the_year(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    outside = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2025-12-01",
            "end_date": "2026-03-31",
        },
        headers=csrf_headers(client),
    )
    assert outside.status_code == 400

    valid = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-01-05",
            "end_date": "2026-04-03",
        },
        headers=csrf_headers(client),
    )
    assert valid.status_code == 201, valid.text


async def test_terms_must_not_overlap(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-01-05",
            "end_date": "2026-04-03",
        },
        headers=csrf_headers(client),
    )

    overlap = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 2,
            "name": "Term 2",
            "start_date": "2026-04-03",
            "end_date": "2026-07-31",
        },
        headers=csrf_headers(client),
    )
    assert overlap.status_code == 409

    duplicate_number = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1 again",
            "start_date": "2026-05-01",
            "end_date": "2026-07-31",
        },
        headers=csrf_headers(client),
    )
    assert duplicate_number.status_code == 409


async def test_a_shorter_year_cannot_leave_terms_outside(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-01-05",
            "end_date": "2026-04-03",
        },
        headers=csrf_headers(client),
    )

    response = await client.patch(
        f"/api/v1/academic-years/{year['id']}",
        json={"start_date": "2026-02-01"},
        headers=csrf_headers(client),
    )

    assert response.status_code == 400


async def test_a_year_with_terms_cannot_be_deleted(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-01-05",
            "end_date": "2026-04-03",
        },
        headers=csrf_headers(client),
    )

    response = await client.delete(
        f"/api/v1/academic-years/{year['id']}",
        headers=csrf_headers(client),
    )

    assert response.status_code == 409


async def test_duplicate_grade_code_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    first = await client.post(
        "/api/v1/grade-levels",
        json={"name": "Grade 1", "code": "G1", "sequence": 1},
        headers=csrf_headers(client),
    )
    assert first.status_code == 201

    duplicate_code = await client.post(
        "/api/v1/grade-levels",
        json={"name": "Grade One", "code": "g1", "sequence": 2},
        headers=csrf_headers(client),
    )
    assert duplicate_code.status_code == 409

    duplicate_sequence = await client.post(
        "/api/v1/grade-levels",
        json={"name": "Grade Two", "code": "G2", "sequence": 1},
        headers=csrf_headers(client),
    )
    assert duplicate_sequence.status_code == 409


async def test_duplicate_class_code_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    grade = (
        await client.post(
            "/api/v1/grade-levels",
            json={"name": "Grade 1", "code": "G1", "sequence": 1},
            headers=csrf_headers(client),
        )
    ).json()

    first = await client.post(
        "/api/v1/class-sections",
        json={
            "grade_level_id": grade["id"],
            "code": "G1-BLUE",
            "name": "Grade 1 Blue",
            "capacity": 40,
        },
        headers=csrf_headers(client),
    )
    assert first.status_code == 201

    duplicate = await client.post(
        "/api/v1/class-sections",
        json={
            "grade_level_id": grade["id"],
            "code": "G1-BLUE",
            "name": "Grade 1 Blue again",
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409


async def test_class_sections_are_not_tied_to_a_year(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    grade = (
        await client.post(
            "/api/v1/grade-levels",
            json={"name": "Grade 1", "code": "G1", "sequence": 1},
            headers=csrf_headers(client),
        )
    ).json()

    section = (
        await client.post(
            "/api/v1/class-sections",
            json={
                "grade_level_id": grade["id"],
                "code": "G1-BLUE",
                "name": "Grade 1 Blue",
            },
            headers=csrf_headers(client),
        )
    ).json()

    assert "academic_year_id" not in section
    assert "class_teacher_id" not in section
    assert "room_name" not in section

    # Two academic years pass, and the section stays the same record.
    await make_year(client, name="2026")
    await make_year(
        client,
        name="2027",
        start_date="2027-01-04",
        end_date="2027-12-03",
    )

    listed = (await client.get("/api/v1/class-sections")).json()
    assert [row["id"] for row in listed] == [section["id"]]

    filtered = await client.get(
        "/api/v1/class-sections",
        params={"grade_level_id": grade["id"]},
    )
    assert len(filtered.json()) == 1


async def test_a_grade_with_sections_cannot_be_deleted(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    grade = (
        await client.post(
            "/api/v1/grade-levels",
            json={"name": "Grade 1", "code": "G1", "sequence": 1},
            headers=csrf_headers(client),
        )
    ).json()

    await client.post(
        "/api/v1/class-sections",
        json={
            "grade_level_id": grade["id"],
            "code": "G1-BLUE",
            "name": "Grade 1 Blue",
        },
        headers=csrf_headers(client),
    )

    response = await client.delete(
        f"/api/v1/grade-levels/{grade['id']}",
        headers=csrf_headers(client),
    )

    assert response.status_code == 409


async def test_subjects_and_rooms_crud(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    subject = await client.post(
        "/api/v1/subjects",
        json={"code": "MATH", "name": "Mathematics"},
        headers=csrf_headers(client),
    )
    assert subject.status_code == 201
    assert subject.json()["is_active"] is True

    duplicate = await client.post(
        "/api/v1/subjects",
        json={"code": "math", "name": "Maths"},
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409

    room = await client.post(
        "/api/v1/rooms",
        json={"name": "Room A", "capacity": 35},
        headers=csrf_headers(client),
    )
    assert room.status_code == 201
    assert room.json()["status"] == "AVAILABLE"

    updated = await client.patch(
        f"/api/v1/rooms/{room.json()['id']}",
        json={"status": "MAINTENANCE"},
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "MAINTENANCE"

    listed = await client.get("/api/v1/subjects")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


async def test_academic_writes_need_the_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_teacher(client, db_session)

    write = await client.post(
        "/api/v1/academic-years",
        json=YEAR,
        headers=csrf_headers(client),
    )
    read = await client.get("/api/v1/academic-years")

    assert write.status_code == 403
    assert read.status_code == 200


async def test_promoting_a_year_to_current_demotes_the_previous(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    await make_year(client, name="2025", is_current=True)
    second = await make_year(
        client,
        name="2026",
        start_date="2026-01-05",
        end_date="2026-12-04",
    )

    response = await client.patch(
        f"/api/v1/academic-years/{second['id']}",
        json={"is_current": True},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200
    assert response.json()["is_current"] is True

    listed = (await client.get("/api/v1/academic-years")).json()
    current = [row["id"] for row in listed if row["is_current"]]
    assert current == [second["id"]]


async def test_adjacent_terms_are_allowed(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    first = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-01-05",
            "end_date": "2026-04-03",
        },
        headers=csrf_headers(client),
    )
    assert first.status_code == 201, first.text

    # The next term starts the day after the first one ends. That is not an overlap.
    second = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 2,
            "name": "Term 2",
            "start_date": "2026-04-04",
            "end_date": "2026-07-31",
        },
        headers=csrf_headers(client),
    )
    assert second.status_code == 201, second.text


async def test_term_end_must_be_after_start(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    response = await client.post(
        f"/api/v1/academic-years/{year['id']}/terms",
        json={
            "term_number": 1,
            "name": "Term 1",
            "start_date": "2026-06-01",
            "end_date": "2026-05-01",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 400


async def test_term_update_keeps_dates_valid(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    year = await make_year(client)

    term = (
        await client.post(
            f"/api/v1/academic-years/{year['id']}/terms",
            json={
                "term_number": 1,
                "name": "Term 1",
                "start_date": "2026-01-05",
                "end_date": "2026-04-03",
            },
            headers=csrf_headers(client),
        )
    ).json()

    outside_year = await client.patch(
        f"/api/v1/academic-years/{year['id']}/terms/{term['id']}",
        json={"end_date": "2027-01-01"},
        headers=csrf_headers(client),
    )
    assert outside_year.status_code == 400


async def test_academic_changes_are_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    year = await make_year(client)

    await client.post(
        "/api/v1/subjects",
        json={"code": "ENG", "name": "English"},
        headers=csrf_headers(client),
    )

    response = await client.get(
        "/api/v1/audit-logs",
        params={"entity_id": year["id"]},
    )
    assert response.status_code == 200
    assert response.json()[0]["action"] == "academic_year.created"
    assert response.json()[0]["after_data"]["name"] == "2026"
