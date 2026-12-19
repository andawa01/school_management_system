from datetime import date
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.academics import AcademicYear, ClassSection, GradeLevel
from app.models.identity import Person, User
from app.models.people import Staff
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
HEAD_TEACHER_EMAIL = "head@example.com"
TEACHER_EMAIL = "teacher@example.com"
RECEPTIONIST_EMAIL = "reception@example.com"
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


async def login_role(
    client: AsyncClient,
    db_session: AsyncSession,
    *,
    email: str,
    role: str,
) -> User:
    user = await create_account(db_session, email=email, role=role)

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authenticated", response.text

    return user


async def setup_academics(db_session: AsyncSession) -> dict:
    year = AcademicYear(
        name="2026",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        status="ACTIVE",
        is_current=True,
    )
    next_year = AcademicYear(
        name="2027",
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
        status="PLANNED",
        is_current=False,
    )
    grade1 = GradeLevel(name="Grade 1", code="G1", sequence=1)
    grade2 = GradeLevel(name="Grade 2", code="G2", sequence=2)
    db_session.add_all([year, next_year, grade1, grade2])
    await db_session.flush()

    section_a = ClassSection(
        grade_level_id=grade1.id,
        code="G1A",
        name="Grade 1 Blue",
        capacity=5,
        is_active=True,
    )
    section_b = ClassSection(
        grade_level_id=grade1.id,
        code="G1B",
        name="Grade 1 Red",
        capacity=None,
        is_active=True,
    )
    section_g2 = ClassSection(
        grade_level_id=grade2.id,
        code="G2A",
        name="Grade 2 Blue",
        capacity=None,
        is_active=True,
    )
    db_session.add_all([section_a, section_b, section_g2])
    await db_session.flush()

    return {
        "year": year,
        "next_year": next_year,
        "grade1": grade1,
        "grade2": grade2,
        "section_a": section_a,
        "section_b": section_b,
        "section_g2": section_g2,
    }


async def create_staff(db_session: AsyncSession) -> Staff:
    person = Person(first_name="John", last_name="Doe")
    db_session.add(person)
    await db_session.flush()

    staff = Staff(
        person_id=person.id,
        employee_number=f"EMP-{uuid4().hex[:8]}",
        job_title="Teacher",
        hire_date=date(2026, 1, 1),
    )
    db_session.add(staff)
    await db_session.flush()
    return staff


async def create_student(
    client: AsyncClient,
    *,
    first_name: str = "Amina",
) -> dict:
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


async def enroll_student(
    client: AsyncClient,
    *,
    student_id: str,
    academic_year_id: str,
    enrollment_date: str = "2026-01-15",
) -> dict:
    response = await client.post(
        "/api/v1/enrollments",
        json={
            "student_id": student_id,
            "academic_year_id": academic_year_id,
            "enrollment_date": enrollment_date,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def place_student(
    client: AsyncClient,
    *,
    enrollment_id: str,
    class_section_id: str,
    start_date: str = "2026-02-01",
) -> dict:
    response = await client.post(
        f"/api/v1/enrollments/{enrollment_id}/placements",
        json={
            "class_section_id": class_section_id,
            "start_date": start_date,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def propose(
    client: AsyncClient,
    *,
    student_id: str,
    source_academic_year_id: str,
    target_academic_year_id: str,
    decision: str,
    target_class_section_id: str | None = None,
):
    return await client.post(
        "/api/v1/promotions",
        json={
            "student_id": student_id,
            "source_academic_year_id": source_academic_year_id,
            "target_academic_year_id": target_academic_year_id,
            "decision": decision,
            "target_class_section_id": target_class_section_id,
        },
        headers=csrf_headers(client),
    )


async def review(
    client: AsyncClient,
    decision_id: str,
    *,
    approve: bool = True,
):
    return await client.post(
        f"/api/v1/promotions/{decision_id}/review",
        json={"approve": approve},
        headers=csrf_headers(client),
    )


async def test_enroll_student_without_placement(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)

    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )

    assert enrollment["status"] == "ENROLLED"
    assert enrollment["student_id"] == student["id"]

    duplicate = await client.post(
        "/api/v1/enrollments",
        json={
            "student_id": student["id"],
            "academic_year_id": str(data["year"].id),
            "enrollment_date": "2026-01-20",
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409

    listed = await client.get(
        "/api/v1/enrollments",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    placements = await client.get(
        f"/api/v1/enrollments/{enrollment['id']}/placements",
    )
    assert placements.status_code == 200
    assert placements.json() == []


async def test_place_student_and_read_roster(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)
    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )

    placement = await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
    )
    assert placement["end_date"] is None
    assert placement["reason"] == "INITIAL_PLACEMENT"

    second = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/placements",
        json={
            "class_section_id": str(data["section_b"].id),
            "start_date": "2026-04-01",
        },
        headers=csrf_headers(client),
    )
    assert second.status_code == 409

    roster = await client.get(
        f"/api/v1/class-sections/{data['section_a'].id}/roster",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert roster.status_code == 200, roster.text
    entries = roster.json()
    assert len(entries) == 1
    assert entries[0]["student_id"] == student["id"]
    assert entries[0]["first_name"] == "Amina"
    assert entries[0]["admission_number"] == student["admission_number"]


async def test_placement_dates_follow_academic_year(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)
    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )

    outside = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/placements",
        json={
            "class_section_id": str(data["section_a"].id),
            "start_date": "2027-01-05",
        },
        headers=csrf_headers(client),
    )
    assert outside.status_code == 400

    await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
        start_date="2026-02-01",
    )

    # Withdrawing closes the active placement. A new placement must not
    # overlap the closed period.
    withdrawn = await client.patch(
        f"/api/v1/enrollments/{enrollment['id']}",
        json={"status": "WITHDRAWN"},
        headers=csrf_headers(client),
    )
    assert withdrawn.status_code == 200

    overlap = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/placements",
        json={
            "class_section_id": str(data["section_b"].id),
            "start_date": "2026-03-01",
        },
        headers=csrf_headers(client),
    )
    assert overlap.status_code == 409


async def test_class_capacity_is_enforced(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    data["section_a"].capacity = 2
    await db_session.flush()
    await login_admin(client, db_session)

    enrollments = []
    for name in ("Amina", "Brian", "Carla"):
        student = await create_student(client, first_name=name)
        enrollments.append(
            await enroll_student(
                client,
                student_id=student["id"],
                academic_year_id=str(data["year"].id),
            )
        )

    await place_student(
        client,
        enrollment_id=enrollments[0]["id"],
        class_section_id=str(data["section_a"].id),
    )
    await place_student(
        client,
        enrollment_id=enrollments[1]["id"],
        class_section_id=str(data["section_a"].id),
    )

    full = await client.post(
        f"/api/v1/enrollments/{enrollments[2]['id']}/placements",
        json={
            "class_section_id": str(data["section_a"].id),
            "start_date": "2026-02-01",
        },
        headers=csrf_headers(client),
    )
    assert full.status_code == 409

    roster = await client.get(
        f"/api/v1/class-sections/{data['section_a'].id}/roster",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert len(roster.json()) == 2


async def test_transfer_preserves_history(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)
    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )
    await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
        start_date="2026-02-01",
    )

    transfer = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/transfers",
        json={
            "class_section_id": str(data["section_b"].id),
            "effective_date": "2026-03-01",
            "notes": "Family request",
        },
        headers=csrf_headers(client),
    )
    assert transfer.status_code == 201, transfer.text
    assert transfer.json()["reason"] == "TRANSFER"
    assert transfer.json()["start_date"] == "2026-03-01"
    assert transfer.json()["end_date"] is None

    placements = await client.get(
        f"/api/v1/enrollments/{enrollment['id']}/placements",
    )
    rows = placements.json()
    assert len(rows) == 2
    assert rows[0]["class_section_id"] == str(data["section_a"].id)
    assert rows[0]["end_date"] == "2026-02-28"
    assert rows[1]["class_section_id"] == str(data["section_b"].id)

    old_roster = await client.get(
        f"/api/v1/class-sections/{data['section_a'].id}/roster",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert old_roster.json() == []

    new_roster = await client.get(
        f"/api/v1/class-sections/{data['section_b'].id}/roster",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert len(new_roster.json()) == 1

    same_class = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/transfers",
        json={
            "class_section_id": str(data["section_b"].id),
            "effective_date": "2026-04-01",
        },
        headers=csrf_headers(client),
    )
    assert same_class.status_code == 400

    early = await client.post(
        f"/api/v1/enrollments/{enrollment['id']}/transfers",
        json={
            "class_section_id": str(data["section_a"].id),
            "effective_date": "2026-03-01",
        },
        headers=csrf_headers(client),
    )
    assert early.status_code == 400


async def test_enrollment_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    listed = await client.get("/api/v1/enrollments")
    assert listed.status_code == 200

    forbidden = await client.post(
        "/api/v1/enrollments",
        json={
            "student_id": student["id"],
            "academic_year_id": str(data["year"].id),
            "enrollment_date": "2026-01-15",
        },
        headers=csrf_headers(client),
    )
    assert forbidden.status_code == 403

    await login_role(
        client,
        db_session,
        email=RECEPTIONIST_EMAIL,
        role="RECEPTIONIST",
    )

    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )
    await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
    )

    cannot_propose = await propose(
        client,
        student_id=student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(data["next_year"].id),
        decision="UNASSIGNED",
    )
    assert cannot_propose.status_code == 403


async def test_class_teacher_assignments(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    staff_one = await create_staff(db_session)
    staff_two = await create_staff(db_session)
    await login_admin(client, db_session)

    first = await client.post(
        "/api/v1/class-teacher-assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_a"].id),
            "staff_id": str(staff_one.id),
            "effective_from": "2026-01-10",
        },
        headers=csrf_headers(client),
    )
    assert first.status_code == 201, first.text
    assert first.json()["effective_to"] is None

    overlap = await client.post(
        "/api/v1/class-teacher-assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_a"].id),
            "staff_id": str(staff_two.id),
            "effective_from": "2026-02-01",
        },
        headers=csrf_headers(client),
    )
    assert overlap.status_code == 409

    outside = await client.post(
        "/api/v1/class-teacher-assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
            "staff_id": str(staff_one.id),
            "effective_from": "2027-01-01",
        },
        headers=csrf_headers(client),
    )
    assert outside.status_code == 400

    ended = await client.patch(
        f"/api/v1/class-teacher-assignments/{first.json()['id']}",
        json={"effective_to": "2026-06-30"},
        headers=csrf_headers(client),
    )
    assert ended.status_code == 200, ended.text
    assert ended.json()["effective_to"] == "2026-06-30"

    after = await client.post(
        "/api/v1/class-teacher-assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_a"].id),
            "staff_id": str(staff_two.id),
            "effective_from": "2026-07-01",
        },
        headers=csrf_headers(client),
    )
    assert after.status_code == 201, after.text

    listed = await client.get(
        "/api/v1/class-teacher-assignments",
        params={"class_section_id": str(data["section_a"].id)},
    )
    assert len(listed.json()) == 2

    await login_role(client, db_session, email=TEACHER_EMAIL, role="TEACHER")
    forbidden = await client.post(
        "/api/v1/class-teacher-assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
            "staff_id": str(staff_one.id),
            "effective_from": "2026-01-10",
        },
        headers=csrf_headers(client),
    )
    assert forbidden.status_code == 403


async def test_promotion_creates_next_year_enrollment(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)
    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )
    await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
        start_date="2026-02-01",
    )

    proposed = await propose(
        client,
        student_id=student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(data["next_year"].id),
        decision="PROMOTE",
        target_class_section_id=str(data["section_g2"].id),
    )
    assert proposed.status_code == 201, proposed.text
    decision = proposed.json()
    assert decision["status"] == "PROPOSED"

    self_review = await review(client, decision["id"])
    assert self_review.status_code == 403

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )

    approved = await review(client, decision["id"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["reviewed_by_user_id"] is not None

    again = await review(client, decision["id"])
    assert again.status_code == 409

    next_enrollments = await client.get(
        "/api/v1/enrollments",
        params={
            "student_id": student["id"],
            "academic_year_id": str(data["next_year"].id),
        },
    )
    rows = next_enrollments.json()
    assert len(rows) == 1
    assert rows[0]["status"] == "ENROLLED"
    assert rows[0]["enrollment_date"] == "2027-01-01"

    placements = await client.get(
        f"/api/v1/enrollments/{rows[0]['id']}/placements",
    )
    placement_rows = placements.json()
    assert len(placement_rows) == 1
    assert placement_rows[0]["class_section_id"] == str(data["section_g2"].id)
    assert placement_rows[0]["reason"] == "PROMOTION"
    assert placement_rows[0]["start_date"] == "2027-01-01"


async def test_promotion_repeat_transfer_withdraw_and_unassigned(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)

    students = {}
    for name in ("Amina", "Brian", "Carla", "David", "Ester"):
        students[name] = await create_student(client, first_name=name)

    enrollment_ids = {}
    for name, student in students.items():
        enrollment = await enroll_student(
            client,
            student_id=student["id"],
            academic_year_id=str(data["year"].id),
        )
        enrollment_ids[name] = enrollment["id"]

    # Give every student a current placement except Ester.
    for name in ("Amina", "Brian", "Carla", "David"):
        await place_student(
            client,
            enrollment_id=enrollment_ids[name],
            class_section_id=str(data["section_a"].id),
            start_date="2026-02-01",
        )

    decisions = {
        "Amina": ("REPEAT", str(data["section_b"].id)),
        "Brian": ("TRANSFER", None),
        "Carla": ("WITHDRAW", None),
        "David": ("UNASSIGNED", None),
        "Ester": ("UNASSIGNED", None),
    }

    proposed_ids = {}
    for name, (decision, section_id) in decisions.items():
        response = await propose(
            client,
            student_id=students[name]["id"],
            source_academic_year_id=str(data["year"].id),
            target_academic_year_id=str(data["next_year"].id),
            decision=decision,
            target_class_section_id=section_id,
        )
        assert response.status_code == 201, response.text
        proposed_ids[name] = response.json()["id"]

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )

    for decision_id in proposed_ids.values():
        approved = await review(client, decision_id)
        assert approved.status_code == 200, approved.text

    # Repeat: next year enrollment in the same grade.
    repeat_rows = (
        await client.get(
            "/api/v1/enrollments",
            params={
                "student_id": students["Amina"]["id"],
                "academic_year_id": str(data["next_year"].id),
            },
        )
    ).json()
    assert len(repeat_rows) == 1
    repeat_placements = (
        await client.get(f"/api/v1/enrollments/{repeat_rows[0]['id']}/placements")
    ).json()
    assert repeat_placements[0]["class_section_id"] == str(data["section_b"].id)
    assert repeat_placements[0]["reason"] == "ADMINISTRATIVE_CHANGE"

    # Transfer out and withdrawal close the source enrollment and keep no
    # next year enrollment.
    for name, expected_status in (("Brian", "TRANSFERRED"), ("Carla", "WITHDRAWN")):
        source = await client.get(f"/api/v1/enrollments/{enrollment_ids[name]}")
        assert source.json()["status"] == expected_status

        placements = (
            await client.get(f"/api/v1/enrollments/{enrollment_ids[name]}/placements")
        ).json()
        assert placements[0]["end_date"] == "2026-12-31"

        next_rows = (
            await client.get(
                "/api/v1/enrollments",
                params={
                    "student_id": students[name]["id"],
                    "academic_year_id": str(data["next_year"].id),
                },
            )
        ).json()
        assert next_rows == []

    # Unassigned: next year enrollment without a class placement.
    unassigned_rows = (
        await client.get(
            "/api/v1/enrollments",
            params={
                "student_id": students["David"]["id"],
                "academic_year_id": str(data["next_year"].id),
            },
        )
    ).json()
    assert len(unassigned_rows) == 1
    unassigned_placements = (
        await client.get(f"/api/v1/enrollments/{unassigned_rows[0]['id']}/placements")
    ).json()
    assert unassigned_placements == []

    # Ester had no class placement and stays unassigned next year.
    ester_rows = (
        await client.get(
            "/api/v1/enrollments",
            params={
                "student_id": students["Ester"]["id"],
                "academic_year_id": str(data["next_year"].id),
            },
        )
    ).json()
    assert len(ester_rows) == 1


async def test_rejected_promotion_decision_changes_nothing(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    await login_admin(client, db_session)
    student = await create_student(client)
    enrollment = await enroll_student(
        client,
        student_id=student["id"],
        academic_year_id=str(data["year"].id),
    )
    await place_student(
        client,
        enrollment_id=enrollment["id"],
        class_section_id=str(data["section_a"].id),
    )

    proposed = await propose(
        client,
        student_id=student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(data["next_year"].id),
        decision="PROMOTE",
        target_class_section_id=str(data["section_g2"].id),
    )
    assert proposed.status_code == 201, proposed.text

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )
    rejected = await review(client, proposed.json()["id"], approve=False)
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"

    next_rows = (
        await client.get(
            "/api/v1/enrollments",
            params={
                "student_id": student["id"],
                "academic_year_id": str(data["next_year"].id),
            },
        )
    ).json()
    assert next_rows == []


async def test_promotion_decision_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    closed_year = AcademicYear(
        name="2025",
        start_date=date(2025, 1, 1),
        end_date=date(2025, 12, 31),
        status="CLOSED",
        is_current=False,
    )
    next_year = data["next_year"]
    next_year.status = "PLANNED"
    db_session.add(closed_year)
    await db_session.flush()

    await login_admin(client, db_session)
    placed_student = await create_student(client, first_name="Amina")
    unplaced_student = await create_student(client, first_name="Brian")
    outsider = await create_student(client, first_name="Carla")

    placed_enrollment = await enroll_student(
        client,
        student_id=placed_student["id"],
        academic_year_id=str(data["year"].id),
    )
    await place_student(
        client,
        enrollment_id=placed_enrollment["id"],
        class_section_id=str(data["section_a"].id),
    )

    unplaced_enrollment = await enroll_student(
        client,
        student_id=unplaced_student["id"],
        academic_year_id=str(data["year"].id),
    )

    same_year = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(data["year"].id),
        decision="UNASSIGNED",
    )
    assert same_year.status_code == 400

    earlier_year = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(closed_year.id),
        decision="UNASSIGNED",
    )
    assert earlier_year.status_code == 400

    closed_target = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(closed_year.id),
        decision="UNASSIGNED",
    )
    assert closed_target.status_code == 400

    not_enrolled = await propose(
        client,
        student_id=outsider["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="UNASSIGNED",
    )
    assert not_enrolled.status_code == 400

    missing_section = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="PROMOTE",
    )
    assert missing_section.status_code == 400

    wrong_grade = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="PROMOTE",
        target_class_section_id=str(data["section_b"].id),
    )
    assert wrong_grade.status_code == 400

    unassigned_with_section = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="UNASSIGNED",
        target_class_section_id=str(data["section_a"].id),
    )
    assert unassigned_with_section.status_code == 400

    repeat_without_placement = await propose(
        client,
        student_id=unplaced_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="REPEAT",
        target_class_section_id=str(data["section_a"].id),
    )
    assert repeat_without_placement.status_code == 400

    valid = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="PROMOTE",
        target_class_section_id=str(data["section_g2"].id),
    )
    assert valid.status_code == 201, valid.text

    duplicate = await propose(
        client,
        student_id=placed_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="PROMOTE",
        target_class_section_id=str(data["section_g2"].id),
    )
    assert duplicate.status_code == 409

    # A student already enrolled in the target year cannot get a decision.
    await enroll_student(
        client,
        student_id=unplaced_student["id"],
        academic_year_id=str(next_year.id),
    )
    already_enrolled = await propose(
        client,
        student_id=unplaced_student["id"],
        source_academic_year_id=str(data["year"].id),
        target_academic_year_id=str(next_year.id),
        decision="UNASSIGNED",
    )
    assert already_enrolled.status_code == 409

    # The unplaced enrollment stays valid.
    placement_rows = (
        await client.get(
            f"/api/v1/enrollments/{unplaced_enrollment['id']}/placements",
        )
    ).json()
    assert placement_rows == []


async def test_promotion_respects_class_capacity(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_academics(db_session)
    data["section_g2"].capacity = 1
    await db_session.flush()
    await login_admin(client, db_session)

    decision_ids = []
    for name in ("Amina", "Brian"):
        student = await create_student(client, first_name=name)
        enrollment = await enroll_student(
            client,
            student_id=student["id"],
            academic_year_id=str(data["year"].id),
        )
        await place_student(
            client,
            enrollment_id=enrollment["id"],
            class_section_id=str(data["section_a"].id),
        )
        proposed = await propose(
            client,
            student_id=student["id"],
            source_academic_year_id=str(data["year"].id),
            target_academic_year_id=str(data["next_year"].id),
            decision="PROMOTE",
            target_class_section_id=str(data["section_g2"].id),
        )
        assert proposed.status_code == 201, proposed.text
        decision_ids.append(proposed.json()["id"])

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )

    first = await review(client, decision_ids[0])
    assert first.status_code == 200, first.text

    second = await review(client, decision_ids[1])
    assert second.status_code == 409
