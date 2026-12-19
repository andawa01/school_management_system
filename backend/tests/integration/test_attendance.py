from datetime import date, timedelta
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.academics import (
    AcademicTerm,
    AcademicYear,
    ClassSection,
    GradeLevel,
)
from app.models.enrollment import (
    ClassPlacement,
    ClassTeacherAssignment,
    Enrollment,
)
from app.models.identity import Person, User
from app.models.people import Staff, Student
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
HEAD_TEACHER_EMAIL = "head@example.com"
TEACHER_EMAIL = "teacher@example.com"
TEACHER2_EMAIL = "teacher2@example.com"
RECEPTIONIST_EMAIL = "reception@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)
YEAR_START = TODAY - timedelta(days=180)
YEAR_END = TODAY + timedelta(days=180)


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
    await login_existing(client, email)
    return user


async def login_existing(client: AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authenticated", response.text


async def create_staff(
    db_session: AsyncSession,
    *,
    first_name: str,
    email: str,
) -> Staff:
    person = Person(first_name=first_name, last_name="Doe", email=email)
    db_session.add(person)
    await db_session.flush()

    staff = Staff(
        person_id=person.id,
        employee_number=f"EMP-{uuid4().hex[:8]}",
        job_title="Teacher",
        hire_date=YEAR_START,
    )
    db_session.add(staff)
    await db_session.flush()
    return staff


async def create_student_model(
    db_session: AsyncSession,
    *,
    first_name: str,
) -> Student:
    person = Person(first_name=first_name, last_name="Otieno")
    db_session.add(person)
    await db_session.flush()

    student = Student(
        person_id=person.id,
        admission_number=f"ADM-{uuid4().hex[:8]}",
        admission_date=YEAR_START,
        status="ACTIVE",
    )
    db_session.add(student)
    await db_session.flush()
    return student


async def enroll_and_place(
    db_session: AsyncSession,
    *,
    student: Student,
    year: AcademicYear,
    section: ClassSection | None,
    start_date: date | None = None,
) -> Enrollment:
    enrollment = Enrollment(
        student_id=student.id,
        academic_year_id=year.id,
        enrollment_date=YEAR_START,
        status="ENROLLED",
    )
    db_session.add(enrollment)
    await db_session.flush()

    if section is not None:
        placement = ClassPlacement(
            enrollment_id=enrollment.id,
            class_section_id=section.id,
            start_date=start_date or YEAR_START,
            end_date=None,
            reason="INITIAL_PLACEMENT",
        )
        db_session.add(placement)
        await db_session.flush()

    return enrollment


async def setup_attendance(db_session: AsyncSession) -> dict:
    year = AcademicYear(
        name="2026",
        start_date=YEAR_START,
        end_date=YEAR_END,
        status="ACTIVE",
        is_current=True,
    )
    db_session.add(year)
    await db_session.flush()

    term = AcademicTerm(
        academic_year_id=year.id,
        term_number=1,
        name="Term 1",
        start_date=YESTERDAY - timedelta(days=60),
        end_date=TOMORROW + timedelta(days=60),
        status="ACTIVE",
    )
    grade = GradeLevel(name="Grade 1", code="G1", sequence=1)
    db_session.add_all([term, grade])
    await db_session.flush()

    section_a = ClassSection(
        grade_level_id=grade.id,
        code="G1A",
        name="Grade 1 Blue",
        is_active=True,
    )
    section_b = ClassSection(
        grade_level_id=grade.id,
        code="G1B",
        name="Grade 1 Red",
        is_active=True,
    )
    db_session.add_all([section_a, section_b])
    await db_session.flush()

    teacher_one = await create_staff(
        db_session,
        first_name="John",
        email=TEACHER_EMAIL,
    )
    teacher_two = await create_staff(
        db_session,
        first_name="Mary",
        email=TEACHER2_EMAIL,
    )

    db_session.add(
        ClassTeacherAssignment(
            academic_year_id=year.id,
            class_section_id=section_a.id,
            staff_id=teacher_one.id,
            effective_from=YEAR_START,
            effective_to=None,
        )
    )
    await db_session.flush()

    student_one = await create_student_model(db_session, first_name="Amina")
    student_two = await create_student_model(db_session, first_name="Brian")
    student_b = await create_student_model(db_session, first_name="Carla")
    future_student = await create_student_model(db_session, first_name="David")
    unplaced_student = await create_student_model(db_session, first_name="Ester")

    await enroll_and_place(
        db_session,
        student=student_one,
        year=year,
        section=section_a,
    )
    await enroll_and_place(
        db_session,
        student=student_two,
        year=year,
        section=section_a,
    )
    await enroll_and_place(
        db_session,
        student=student_b,
        year=year,
        section=section_b,
    )
    await enroll_and_place(
        db_session,
        student=future_student,
        year=year,
        section=section_a,
        start_date=TOMORROW,
    )
    await enroll_and_place(
        db_session,
        student=unplaced_student,
        year=year,
        section=None,
    )

    return {
        "year": year,
        "term": term,
        "section_a": section_a,
        "section_b": section_b,
        "teacher_one": teacher_one,
        "teacher_two": teacher_two,
        "student_one": student_one,
        "student_two": student_two,
        "student_b": student_b,
        "future_student": future_student,
        "unplaced_student": unplaced_student,
    }


async def create_session(
    client: AsyncClient,
    *,
    class_section_id: str,
    attendance_date: str,
    notes: str | None = None,
) -> dict:
    response = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": class_section_id,
            "attendance_date": attendance_date,
            "notes": notes,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def save_records(
    client: AsyncClient,
    session_id: str,
    records: list[dict],
) -> list[dict]:
    response = await client.put(
        f"/api/v1/attendance/sessions/{session_id}/records",
        json={"records": records},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    return response.json()


async def submit_session(client: AsyncClient, session_id: str) -> dict:
    response = await client.post(
        f"/api/v1/attendance/sessions/{session_id}/submit",
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    return response.json()


async def session_records(client: AsyncClient, session_id: str) -> list[dict]:
    response = await client.get(f"/api/v1/attendance/sessions/{session_id}/records")
    assert response.status_code == 200, response.text
    return response.json()


async def test_create_session_and_bulk_records(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    admin = await login_admin(client, db_session)

    session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
        notes="Morning",
    )
    assert session["status"] == "OPEN"
    assert session["session_type"] == "FULL_DAY"
    assert session["academic_year_id"] == str(data["year"].id)
    assert session["academic_term_id"] == str(data["term"].id)
    assert session["taken_by"] == str(admin.id)

    duplicate = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(data["section_a"].id),
            "attendance_date": TODAY.isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409

    saved = await save_records(
        client,
        session["id"],
        [
            {"student_id": str(data["student_one"].id), "status": "PRESENT"},
            {
                "student_id": str(data["student_two"].id),
                "status": "LATE",
                "arrival_time": "08:15:00",
                "remarks": " Traffic ",
            },
        ],
    )
    assert len(saved) == 2

    by_student = {row["student_id"]: row for row in saved}
    assert by_student[str(data["student_one"].id)]["status"] == "PRESENT"
    late_row = by_student[str(data["student_two"].id)]
    assert late_row["status"] == "LATE"
    assert late_row["arrival_time"] == "08:15:00"
    assert late_row["remarks"] == "Traffic"
    assert late_row["first_name"] == "Brian"

    updated = await save_records(
        client,
        session["id"],
        [{"student_id": str(data["student_one"].id), "status": "ABSENT"}],
    )
    assert len(updated) == 2

    records = await session_records(client, session["id"])
    statuses = {row["student_id"]: row["status"] for row in records}
    assert statuses[str(data["student_one"].id)] == "ABSENT"
    assert statuses[str(data["student_two"].id)] == "LATE"

    listed = await client.get(
        "/api/v1/attendance/sessions",
        params={
            "class_section_id": str(data["section_a"].id),
            "attendance_date": TODAY.isoformat(),
        },
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    read = await client.get(f"/api/v1/attendance/sessions/{session['id']}")
    assert read.status_code == 200
    assert read.json()["notes"] == "Morning"


async def test_attendance_requires_valid_placement(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)
    session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )

    for student_key in ("student_b", "future_student", "unplaced_student"):
        response = await client.put(
            f"/api/v1/attendance/sessions/{session['id']}/records",
            json={
                "records": [
                    {
                        "student_id": str(data[student_key].id),
                        "status": "PRESENT",
                    }
                ]
            },
            headers=csrf_headers(client),
        )
        assert response.status_code == 400, response.text

    assert await session_records(client, session["id"]) == []

    duplicate = await client.put(
        f"/api/v1/attendance/sessions/{session['id']}/records",
        json={
            "records": [
                {"student_id": str(data["student_one"].id), "status": "PRESENT"},
                {"student_id": str(data["student_one"].id), "status": "ABSENT"},
            ]
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 400

    empty = await client.put(
        f"/api/v1/attendance/sessions/{session['id']}/records",
        json={"records": []},
        headers=csrf_headers(client),
    )
    assert empty.status_code == 422

    bad_status = await client.put(
        f"/api/v1/attendance/sessions/{session['id']}/records",
        json={
            "records": [{"student_id": str(data["student_one"].id), "status": "SICK"}]
        },
        headers=csrf_headers(client),
    )
    assert bad_status.status_code == 422


async def test_session_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    outside = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(data["section_a"].id),
            "attendance_date": (YEAR_END + timedelta(days=1)).isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert outside.status_code == 400

    missing_section = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(uuid4()),
            "attendance_date": TODAY.isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert missing_section.status_code == 404

    bad_type = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(data["section_a"].id),
            "attendance_date": TODAY.isoformat(),
            "session_type": "MORNING",
        },
        headers=csrf_headers(client),
    )
    assert bad_type.status_code == 422

    bad_range = await client.get(
        "/api/v1/attendance/sessions",
        params={
            "from_date": TODAY.isoformat(),
            "to_date": YESTERDAY.isoformat(),
        },
    )
    assert bad_range.status_code == 400


async def test_workflow_submit_and_lock(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )

    open_lock = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert open_lock.status_code == 409

    saved = await save_records(
        client,
        session["id"],
        [{"student_id": str(data["student_one"].id), "status": "PRESENT"}],
    )
    record_id = saved[0]["id"]

    submitted = await submit_session(client, session["id"])
    assert submitted["status"] == "SUBMITTED"
    assert submitted["submitted_at"] is not None

    again = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/submit",
        headers=csrf_headers(client),
    )
    assert again.status_code == 409

    edit_submitted = await client.put(
        f"/api/v1/attendance/sessions/{session['id']}/records",
        json={
            "records": [{"student_id": str(data["student_one"].id), "status": "ABSENT"}]
        },
        headers=csrf_headers(client),
    )
    assert edit_submitted.status_code == 409

    locked = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["status"] == "LOCKED"
    assert locked.json()["locked_at"] is not None

    lock_again = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert lock_again.status_code == 409

    edit_locked = await client.put(
        f"/api/v1/attendance/sessions/{session['id']}/records",
        json={
            "records": [{"student_id": str(data["student_one"].id), "status": "ABSENT"}]
        },
        headers=csrf_headers(client),
    )
    assert edit_locked.status_code == 409

    submit_locked = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/submit",
        headers=csrf_headers(client),
    )
    assert submit_locked.status_code == 409

    correction_locked = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": record_id,
            "proposed_status": "ABSENT",
            "reason": "Late change",
        },
        headers=csrf_headers(client),
    )
    assert correction_locked.status_code == 409


async def test_teacher_access_and_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    own_session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )
    other_session = await create_session(
        client,
        class_section_id=str(data["section_b"].id),
        attendance_date=TODAY.isoformat(),
    )

    teacher = await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    listed = await client.get("/api/v1/attendance/sessions")
    assert listed.status_code == 200
    ids = [row["id"] for row in listed.json()]
    assert ids == [own_session["id"]]

    assert (
        await client.get(f"/api/v1/attendance/sessions/{own_session['id']}")
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/attendance/sessions/{other_session['id']}")
    ).status_code == 403

    forbidden_other = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(data["section_b"].id),
            "attendance_date": TOMORROW.isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert forbidden_other.status_code == 403

    tomorrow_session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TOMORROW.isoformat(),
    )
    assert tomorrow_session["taken_by"] == str(teacher.id)

    saved = await save_records(
        client,
        own_session["id"],
        [{"student_id": str(data["student_one"].id), "status": "PRESENT"}],
    )
    assert saved[0]["recorded_by"] == str(teacher.id)

    await submit_session(client, tomorrow_session["id"])

    cannot_lock = await client.post(
        f"/api/v1/attendance/sessions/{tomorrow_session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert cannot_lock.status_code == 403

    cannot_review = await client.post(
        f"/api/v1/attendance/corrections/{uuid4()}/review",
        json={"approve": True},
        headers=csrf_headers(client),
    )
    assert cannot_review.status_code == 403

    await login_role(
        client,
        db_session,
        email=TEACHER2_EMAIL,
        role="TEACHER",
    )
    empty_list = await client.get("/api/v1/attendance/sessions")
    assert empty_list.status_code == 200
    assert empty_list.json() == []

    unassigned_read = await client.get(
        f"/api/v1/attendance/sessions/{own_session['id']}",
    )
    assert unassigned_read.status_code == 403

    unassigned_create = await client.post(
        "/api/v1/attendance/sessions",
        json={
            "class_section_id": str(data["section_a"].id),
            "attendance_date": (TODAY + timedelta(days=2)).isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert unassigned_create.status_code == 403

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )
    all_sessions = await client.get("/api/v1/attendance/sessions")
    assert all_sessions.status_code == 200
    assert len(all_sessions.json()) == 3

    cannot_mark = await client.put(
        f"/api/v1/attendance/sessions/{tomorrow_session['id']}/records",
        json={
            "records": [
                {"student_id": str(data["student_one"].id), "status": "PRESENT"}
            ]
        },
        headers=csrf_headers(client),
    )
    assert cannot_mark.status_code == 403

    head_lock = await client.post(
        f"/api/v1/attendance/sessions/{tomorrow_session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert head_lock.status_code == 200, head_lock.text
    assert head_lock.json()["status"] == "LOCKED"

    await login_role(
        client,
        db_session,
        email=RECEPTIONIST_EMAIL,
        role="RECEPTIONIST",
    )
    no_permission = await client.get("/api/v1/attendance/sessions")
    assert no_permission.status_code == 403


async def test_corrections_approve_reject_and_history(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )
    saved = await save_records(
        client,
        session["id"],
        [
            {
                "student_id": str(data["student_one"].id),
                "status": "PRESENT",
                "remarks": "On time",
            },
            {
                "student_id": str(data["student_two"].id),
                "status": "PRESENT",
            },
        ],
    )
    records = {row["student_id"]: row for row in saved}
    first_record = records[str(data["student_one"].id)]
    second_record = records[str(data["student_two"].id)]

    await submit_session(client, session["id"])

    # The administrator can request a correction but cannot review it.
    admin_request = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": second_record["id"],
            "proposed_status": "ABSENT",
            "reason": "Office note",
        },
        headers=csrf_headers(client),
    )
    assert admin_request.status_code == 201, admin_request.text

    self_review = await client.post(
        f"/api/v1/attendance/corrections/{admin_request.json()['id']}/review",
        json={"approve": True},
        headers=csrf_headers(client),
    )
    assert self_review.status_code == 403

    teacher = await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    teacher_request = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": first_record["id"],
            "proposed_status": "LATE",
            "proposed_arrival_time": "08:20:00",
            "reason": "Bus delay",
        },
        headers=csrf_headers(client),
    )
    assert teacher_request.status_code == 201, teacher_request.text
    correction = teacher_request.json()
    assert correction["old_status"] == "PRESENT"
    assert correction["proposed_status"] == "LATE"
    assert correction["old_arrival_time"] is None
    assert correction["proposed_arrival_time"] == "08:20:00"
    assert correction["old_remarks"] == "On time"
    assert correction["proposed_remarks"] == "On time"
    assert correction["review_status"] == "PENDING"
    assert correction["requested_by"] == str(teacher.id)

    duplicate = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": first_record["id"],
            "proposed_status": "ABSENT",
            "reason": "Another note",
        },
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 409

    teacher_review = await client.post(
        f"/api/v1/attendance/corrections/{correction['id']}/review",
        json={"approve": True},
        headers=csrf_headers(client),
    )
    assert teacher_review.status_code == 403

    own_list = await client.get("/api/v1/attendance/corrections")
    assert own_list.status_code == 200
    assert len(own_list.json()) == 1

    head_teacher = await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )

    all_requests = await client.get("/api/v1/attendance/corrections")
    assert all_requests.status_code == 200
    assert len(all_requests.json()) == 2

    rejected_admin = await client.post(
        f"/api/v1/attendance/corrections/{admin_request.json()['id']}/review",
        json={"approve": False, "review_comment": "Not needed"},
        headers=csrf_headers(client),
    )
    assert rejected_admin.status_code == 200, rejected_admin.text
    assert rejected_admin.json()["review_status"] == "REJECTED"

    approved = await client.post(
        f"/api/v1/attendance/corrections/{correction['id']}/review",
        json={"approve": True, "review_comment": "Checked"},
        headers=csrf_headers(client),
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["review_status"] == "APPROVED"
    assert approved.json()["reviewed_by"] == str(head_teacher.id)
    assert approved.json()["reviewed_at"] is not None

    after = await session_records(client, session["id"])
    updated_first = next(
        row for row in after if row["student_id"] == str(data["student_one"].id)
    )
    assert updated_first["status"] == "LATE"
    assert updated_first["arrival_time"] == "08:20:00"
    assert updated_first["remarks"] == "On time"
    assert updated_first["recorded_by"] == str(head_teacher.id)

    history = await client.get(
        "/api/v1/attendance/corrections",
        params={"attendance_record_id": first_record["id"]},
    )
    assert len(history.json()) == 1
    assert history.json()[0]["old_status"] == "PRESENT"

    await login_existing(client, TEACHER_EMAIL)
    second_request = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": first_record["id"],
            "proposed_status": "EXCUSED",
            "proposed_remarks": "Doctor note",
            "reason": "Medical",
        },
        headers=csrf_headers(client),
    )
    assert second_request.status_code == 201, second_request.text
    assert second_request.json()["old_remarks"] == "On time"

    await login_existing(client, HEAD_TEACHER_EMAIL)
    rejected = await client.post(
        f"/api/v1/attendance/corrections/{second_request.json()['id']}/review",
        json={"approve": False},
        headers=csrf_headers(client),
    )
    assert rejected.status_code == 200
    assert rejected.json()["review_status"] == "REJECTED"

    unchanged = await session_records(client, session["id"])
    still_first = next(
        row for row in unchanged if row["student_id"] == str(data["student_one"].id)
    )
    assert still_first["status"] == "LATE"
    assert still_first["remarks"] == "On time"

    # A rejected request allows a new request. A pending request blocks lock.
    await login_existing(client, TEACHER_EMAIL)
    third_request = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": first_record["id"],
            "proposed_status": "EXCUSED",
            "reason": "New note",
        },
        headers=csrf_headers(client),
    )
    assert third_request.status_code == 201, third_request.text

    await login_existing(client, HEAD_TEACHER_EMAIL)
    blocked_lock = await client.post(
        f"/api/v1/attendance/sessions/{session['id']}/lock",
        headers=csrf_headers(client),
    )
    assert blocked_lock.status_code == 409

    session_read = await client.get(
        f"/api/v1/attendance/sessions/{session['id']}",
    )
    assert session_read.status_code == 200


async def test_correction_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    section_a_session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )
    saved = await save_records(
        client,
        section_a_session["id"],
        [{"student_id": str(data["student_one"].id), "status": "PRESENT"}],
    )
    record_id = saved[0]["id"]

    open_session = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": record_id,
            "proposed_status": "ABSENT",
            "reason": "Too early",
        },
        headers=csrf_headers(client),
    )
    assert open_session.status_code == 409

    await submit_session(client, section_a_session["id"])

    section_b_session = await create_session(
        client,
        class_section_id=str(data["section_b"].id),
        attendance_date=YESTERDAY.isoformat(),
    )
    section_b_saved = await save_records(
        client,
        section_b_session["id"],
        [{"student_id": str(data["student_b"].id), "status": "PRESENT"}],
    )
    section_b_record_id = section_b_saved[0]["id"]
    await submit_session(client, section_b_session["id"])

    no_change = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": record_id,
            "proposed_status": "PRESENT",
            "reason": "Nothing changes",
        },
        headers=csrf_headers(client),
    )
    assert no_change.status_code == 400

    blank_reason = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": record_id,
            "proposed_status": "ABSENT",
            "reason": "   ",
        },
        headers=csrf_headers(client),
    )
    assert blank_reason.status_code == 400

    bad_status = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": record_id,
            "proposed_status": "SICK",
            "reason": "Bad status",
        },
        headers=csrf_headers(client),
    )
    assert bad_status.status_code == 422

    missing_record = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": str(uuid4()),
            "proposed_status": "ABSENT",
            "reason": "Missing",
        },
        headers=csrf_headers(client),
    )
    assert missing_record.status_code == 404

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    other_class = await client.post(
        "/api/v1/attendance/corrections",
        json={
            "attendance_record_id": section_b_record_id,
            "proposed_status": "ABSENT",
            "reason": "Wrong class",
        },
        headers=csrf_headers(client),
    )
    assert other_class.status_code == 403

    denied_read = await client.get(
        f"/api/v1/attendance/sessions/{section_b_session['id']}",
    )
    assert denied_read.status_code == 403


async def test_attendance_summary(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_attendance(db_session)
    await login_admin(client, db_session)

    today_session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=TODAY.isoformat(),
    )
    await save_records(
        client,
        today_session["id"],
        [
            {"student_id": str(data["student_one"].id), "status": "PRESENT"},
            {"student_id": str(data["student_two"].id), "status": "ABSENT"},
        ],
    )
    await submit_session(client, today_session["id"])

    yesterday_session = await create_session(
        client,
        class_section_id=str(data["section_a"].id),
        attendance_date=YESTERDAY.isoformat(),
    )
    await save_records(
        client,
        yesterday_session["id"],
        [
            {"student_id": str(data["student_one"].id), "status": "LATE"},
            {"student_id": str(data["student_two"].id), "status": "PRESENT"},
        ],
    )
    await submit_session(client, yesterday_session["id"])

    summary = await client.get(
        "/api/v1/attendance/summary",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert summary.status_code == 200, summary.text
    rows = {row["first_name"]: row for row in summary.json()}
    assert set(rows) == {"Amina", "Brian"}

    amina = rows["Amina"]
    assert amina["present"] == 1
    assert amina["late"] == 1
    assert amina["absent"] == 0
    assert amina["total"] == 2
    assert amina["attendance_rate"] == 100.0

    brian = rows["Brian"]
    assert brian["present"] == 1
    assert brian["absent"] == 1
    assert brian["total"] == 2
    assert brian["attendance_rate"] == 50.0

    one_student = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "student_id": str(data["student_one"].id),
        },
    )
    assert len(one_student.json()) == 1
    assert one_student.json()[0]["first_name"] == "Amina"

    today_only = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "from_date": TODAY.isoformat(),
        },
    )
    today_rows = {row["first_name"]: row for row in today_only.json()}
    assert today_rows["Amina"]["present"] == 1
    assert today_rows["Amina"]["total"] == 1
    assert today_rows["Brian"]["absent"] == 1
    assert today_rows["Brian"]["attendance_rate"] == 0.0

    term_filtered = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "academic_term_id": str(data["term"].id),
        },
    )
    assert len(term_filtered.json()) == 2

    other_class = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
        },
    )
    assert other_class.status_code == 200
    assert other_class.json() == []

    bad_range = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "from_date": TODAY.isoformat(),
            "to_date": YESTERDAY.isoformat(),
        },
    )
    assert bad_range.status_code == 400

    missing_year = await client.get(
        "/api/v1/attendance/summary",
        params={"academic_year_id": str(uuid4())},
    )
    assert missing_year.status_code == 404

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    own_summary = await client.get(
        "/api/v1/attendance/summary",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert own_summary.status_code == 200
    assert len(own_summary.json()) == 2

    forbidden_summary = await client.get(
        "/api/v1/attendance/summary",
        params={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
        },
    )
    assert forbidden_summary.status_code == 403
