from datetime import date, timedelta
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.academics import (
    AcademicYear,
    ClassSection,
    GradeLevel,
    Room,
    Subject,
)
from app.models.identity import Person, User
from app.models.people import Staff
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
TEACHER_EMAIL = "teacher@example.com"
TEACHER2_EMAIL = "teacher2@example.com"
RECEPTIONIST_EMAIL = "reception@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME

TODAY = date.today()
YEAR_START = TODAY - timedelta(days=180)
YEAR_END = TODAY + timedelta(days=180)


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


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


async def create_staff(
    db_session: AsyncSession,
    *,
    first_name: str,
    email: str | None = None,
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


async def setup_timetable(db_session: AsyncSession) -> dict:
    year = AcademicYear(
        name="2026",
        start_date=YEAR_START,
        end_date=YEAR_END,
        status="ACTIVE",
        is_current=True,
    )
    grade = GradeLevel(name="Grade 1", code="G1", sequence=1)
    db_session.add_all([year, grade])
    await db_session.flush()

    section_a = ClassSection(
        grade_level_id=grade.id,
        code="G1A",
        name="Grade 1 Blue",
        capacity=40,
        is_active=True,
    )
    section_b = ClassSection(
        grade_level_id=grade.id,
        code="G1B",
        name="Grade 1 Red",
        capacity=40,
        is_active=True,
    )
    math = Subject(code="MATH", name="Mathematics")
    english = Subject(code="ENG", name="English")
    room_a = Room(name="Room 1", capacity=40, status="AVAILABLE")
    room_b = Room(name="Room 2", capacity=40, status="AVAILABLE")
    room_closed = Room(name="Room 3", capacity=40, status="CLOSED")
    db_session.add_all(
        [section_a, section_b, math, english, room_a, room_b, room_closed]
    )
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

    return {
        "year": year,
        "section_a": section_a,
        "section_b": section_b,
        "math": math,
        "english": english,
        "room_a": room_a,
        "room_b": room_b,
        "room_closed": room_closed,
        "teacher_one": teacher_one,
        "teacher_two": teacher_two,
    }


async def create_assignment(
    client: AsyncClient,
    data: dict,
    *,
    section_key: str = "section_a",
    subject_key: str = "math",
    teacher_key: str = "teacher_one",
    effective_from: str | None = None,
    effective_to: str | None = None,
) -> dict:
    response = await client.post(
        "/api/v1/timetable/assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data[section_key].id),
            "subject_id": str(data[subject_key].id),
            "staff_id": str(data[teacher_key].id),
            "effective_from": effective_from or day(-100),
            "effective_to": effective_to,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_slot(
    client: AsyncClient,
    *,
    assignment_id: str,
    day_of_week: int = 1,
    start_time: str = "09:00:00",
    end_time: str = "10:00:00",
    effective_from: str | None = None,
    effective_to: str | None = None,
    room_id: str | None = None,
) -> dict:
    response = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment_id,
            "room_id": room_id,
            "day_of_week": day_of_week,
            "start_time": start_time,
            "end_time": end_time,
            "effective_from": effective_from or day(-100),
            "effective_to": effective_to,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_manage_class_subject_assignment(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    assignment = await create_assignment(client, data)

    listed = await client.get(
        "/api/v1/timetable/assignments",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    read = await client.get(f"/api/v1/timetable/assignments/{assignment['id']}")
    assert read.status_code == 200
    assert read.json()["staff_id"] == str(data["teacher_one"].id)

    overlap = await client.post(
        "/api/v1/timetable/assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_a"].id),
            "subject_id": str(data["math"].id),
            "staff_id": str(data["teacher_two"].id),
            "effective_from": day(-10),
        },
        headers=csrf_headers(client),
    )
    assert overlap.status_code == 409

    await create_assignment(client, data, subject_key="english")

    outside = await client.post(
        "/api/v1/timetable/assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
            "subject_id": str(data["math"].id),
            "staff_id": str(data["teacher_one"].id),
            "effective_from": (YEAR_START - timedelta(days=1)).isoformat(),
        },
        headers=csrf_headers(client),
    )
    assert outside.status_code == 400

    bad_order = await client.post(
        "/api/v1/timetable/assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
            "subject_id": str(data["math"].id),
            "staff_id": str(data["teacher_one"].id),
            "effective_from": day(-10),
            "effective_to": day(-20),
        },
        headers=csrf_headers(client),
    )
    assert bad_order.status_code == 400

    updated = await client.patch(
        f"/api/v1/timetable/assignments/{assignment['id']}",
        json={
            "staff_id": str(data["teacher_two"].id),
            "effective_to": day(10),
        },
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["staff_id"] == str(data["teacher_two"].id)
    assert updated.json()["effective_to"] == day(10)

    next_period = await create_assignment(
        client,
        data,
        effective_from=day(11),
    )

    deleted = await client.delete(
        f"/api/v1/timetable/assignments/{next_period['id']}",
        headers=csrf_headers(client),
    )
    assert deleted.status_code == 204

    missing = await client.get(
        f"/api/v1/timetable/assignments/{next_period['id']}",
    )
    assert missing.status_code == 404


async def test_assignment_dates_cover_slots_and_deletion(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    assignment = await create_assignment(client, data)
    await create_slot(
        client,
        assignment_id=assignment["id"],
        effective_from=day(-50),
    )

    shrunk_start = await client.patch(
        f"/api/v1/timetable/assignments/{assignment['id']}",
        json={"effective_from": day(-40)},
        headers=csrf_headers(client),
    )
    assert shrunk_start.status_code == 400

    shortened = await client.patch(
        f"/api/v1/timetable/assignments/{assignment['id']}",
        json={"effective_to": day(10)},
        headers=csrf_headers(client),
    )
    assert shortened.status_code == 400

    delete_with_slot = await client.delete(
        f"/api/v1/timetable/assignments/{assignment['id']}",
        headers=csrf_headers(client),
    )
    assert delete_with_slot.status_code == 409


async def test_timetable_views_and_slot_crud(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)
    assignment = await create_assignment(client, data)

    slot = await create_slot(
        client,
        assignment_id=assignment["id"],
        room_id=str(data["room_a"].id),
    )
    assert slot["day_of_week"] == 1
    assert slot["start_time"] == "09:00:00"
    assert slot["end_time"] == "10:00:00"

    listed = await client.get(
        "/api/v1/timetable",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert listed.status_code == 200, listed.text
    entries = listed.json()
    assert len(entries) == 1
    assert entries[0]["slot_id"] == slot["id"]
    assert entries[0]["class_section_name"] == "Grade 1 Blue"
    assert entries[0]["subject_code"] == "MATH"
    assert entries[0]["staff_name"] == "John Doe"
    assert entries[0]["room_name"] == "Room 1"

    class_view = await client.get(
        f"/api/v1/timetable/classes/{data['section_a'].id}",
        params={
            "academic_year_id": str(data["year"].id),
            "on_date": day(0),
        },
    )
    assert class_view.status_code == 200
    assert len(class_view.json()) == 1

    teacher_view = await client.get(
        f"/api/v1/timetable/teachers/{data['teacher_one'].id}",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert teacher_view.status_code == 200
    assert len(teacher_view.json()) == 1

    filtered = await client.get(
        "/api/v1/timetable/slots",
        params={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_a"].id),
            "day_of_week": 1,
        },
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    empty_day = await client.get(
        "/api/v1/timetable/slots",
        params={
            "academic_year_id": str(data["year"].id),
            "day_of_week": 2,
        },
    )
    assert empty_day.json() == []

    read_slot = await client.get(f"/api/v1/timetable/slots/{slot['id']}")
    assert read_slot.status_code == 200

    updated = await client.patch(
        f"/api/v1/timetable/slots/{slot['id']}",
        json={
            "room_id": str(data["room_b"].id),
            "start_time": "10:00:00",
            "end_time": "11:00:00",
        },
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["start_time"] == "10:00:00"
    assert updated.json()["end_time"] == "11:00:00"
    assert updated.json()["room_id"] == str(data["room_b"].id)

    started = await client.delete(
        f"/api/v1/timetable/slots/{slot['id']}",
        headers=csrf_headers(client),
    )
    assert started.status_code == 409

    future = await create_slot(
        client,
        assignment_id=assignment["id"],
        day_of_week=2,
        start_time="09:00:00",
        end_time="10:00:00",
        effective_from=day(30),
    )

    ended = await client.patch(
        f"/api/v1/timetable/slots/{future['id']}",
        json={"effective_to": day(60)},
        headers=csrf_headers(client),
    )
    assert ended.status_code == 200, ended.text
    assert ended.json()["effective_to"] == day(60)

    removed = await client.delete(
        f"/api/v1/timetable/slots/{future['id']}",
        headers=csrf_headers(client),
    )
    assert removed.status_code == 204

    gone = await client.get(f"/api/v1/timetable/slots/{future['id']}")
    assert gone.status_code == 404


async def test_slot_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)
    assignment = await create_assignment(
        client,
        data,
        effective_from=day(-100),
        effective_to=day(50),
    )

    same_time = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "09:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert same_time.status_code == 400

    reversed_time = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 1,
            "start_time": "10:00:00",
            "end_time": "09:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert reversed_time.status_code == 400

    bad_day = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 8,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert bad_day.status_code == 422

    before_assignment = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-120),
        },
        headers=csrf_headers(client),
    )
    assert before_assignment.status_code == 400

    after_assignment = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(60),
        },
        headers=csrf_headers(client),
    )
    assert after_assignment.status_code == 400

    slot_after_end = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-50),
            "effective_to": day(60),
        },
        headers=csrf_headers(client),
    )
    assert slot_after_end.status_code == 400

    closed_room = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "room_id": str(data["room_closed"].id),
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert closed_room.status_code == 400

    missing_room = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": assignment["id"],
            "room_id": str(uuid4()),
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert missing_room.status_code == 404


async def test_teacher_double_booking_is_blocked(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    math = await create_assignment(
        client,
        data,
        section_key="section_a",
        subject_key="math",
        teacher_key="teacher_one",
    )
    english = await create_assignment(
        client,
        data,
        section_key="section_b",
        subject_key="english",
        teacher_key="teacher_one",
    )

    await create_slot(
        client,
        assignment_id=math["id"],
        day_of_week=1,
        start_time="09:00:00",
        end_time="10:00:00",
    )

    clash = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": english["id"],
            "day_of_week": 1,
            "start_time": "09:30:00",
            "end_time": "10:30:00",
            "effective_from": day(-100),
        },
        headers=csrf_headers(client),
    )
    assert clash.status_code == 409

    adjacent = await create_slot(
        client,
        assignment_id=english["id"],
        day_of_week=1,
        start_time="10:00:00",
        end_time="11:00:00",
    )
    assert adjacent["day_of_week"] == 1


async def test_class_overlap_is_blocked(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    math = await create_assignment(
        client,
        data,
        subject_key="math",
        teacher_key="teacher_one",
    )
    english = await create_assignment(
        client,
        data,
        subject_key="english",
        teacher_key="teacher_two",
    )

    await create_slot(
        client,
        assignment_id=math["id"],
        day_of_week=1,
        start_time="09:00:00",
        end_time="10:00:00",
    )

    clash = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": english["id"],
            "day_of_week": 1,
            "start_time": "09:30:00",
            "end_time": "10:30:00",
            "effective_from": day(-100),
        },
        headers=csrf_headers(client),
    )
    assert clash.status_code == 409

    await create_slot(
        client,
        assignment_id=english["id"],
        day_of_week=1,
        start_time="10:00:00",
        end_time="11:00:00",
    )


async def test_room_double_booking_is_blocked(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    first = await create_assignment(
        client,
        data,
        section_key="section_a",
        subject_key="math",
        teacher_key="teacher_one",
    )
    second = await create_assignment(
        client,
        data,
        section_key="section_b",
        subject_key="math",
        teacher_key="teacher_two",
    )

    await create_slot(
        client,
        assignment_id=first["id"],
        room_id=str(data["room_a"].id),
    )

    clash = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": second["id"],
            "room_id": str(data["room_a"].id),
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-100),
        },
        headers=csrf_headers(client),
    )
    assert clash.status_code == 409

    no_room = await create_slot(
        client,
        assignment_id=second["id"],
    )
    assert no_room["room_id"] is None

    later = await create_slot(
        client,
        assignment_id=second["id"],
        day_of_week=1,
        start_time="10:00:00",
        end_time="11:00:00",
        room_id=str(data["room_a"].id),
    )
    assert later["room_id"] == str(data["room_a"].id)


async def test_effective_dates_preserve_history(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)
    assignment = await create_assignment(client, data)

    old_slot = await create_slot(
        client,
        assignment_id=assignment["id"],
        day_of_week=1,
        start_time="09:00:00",
        end_time="10:00:00",
        effective_from=day(-100),
        effective_to=day(-1),
    )

    new_slot = await create_slot(
        client,
        assignment_id=assignment["id"],
        day_of_week=1,
        start_time="09:00:00",
        end_time="10:00:00",
        effective_from=day(0),
    )

    old_view = await client.get(
        f"/api/v1/timetable/classes/{data['section_a'].id}",
        params={
            "academic_year_id": str(data["year"].id),
            "on_date": day(-10),
        },
    )
    assert [row["slot_id"] for row in old_view.json()] == [old_slot["id"]]

    new_view = await client.get(
        f"/api/v1/timetable/classes/{data['section_a'].id}",
        params={
            "academic_year_id": str(data["year"].id),
            "on_date": day(0),
        },
    )
    assert [row["slot_id"] for row in new_view.json()] == [new_slot["id"]]

    all_slots = await client.get(
        "/api/v1/timetable/slots",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert len(all_slots.json()) == 2

    change_old = await client.patch(
        f"/api/v1/timetable/slots/{old_slot['id']}",
        json={"start_time": "08:00:00"},
        headers=csrf_headers(client),
    )
    assert change_old.status_code == 409

    delete_old = await client.delete(
        f"/api/v1/timetable/slots/{old_slot['id']}",
        headers=csrf_headers(client),
    )
    assert delete_old.status_code == 409


async def test_teacher_timetable_access(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await setup_timetable(db_session)
    await login_admin(client, db_session)

    own_assignment = await create_assignment(
        client,
        data,
        section_key="section_a",
        subject_key="math",
        teacher_key="teacher_one",
    )
    other_assignment = await create_assignment(
        client,
        data,
        section_key="section_b",
        subject_key="english",
        teacher_key="teacher_two",
    )

    await create_slot(
        client,
        assignment_id=own_assignment["id"],
        day_of_week=1,
    )
    other_slot = await create_slot(
        client,
        assignment_id=other_assignment["id"],
        day_of_week=2,
    )

    await login_role(client, db_session, email=TEACHER_EMAIL, role="TEACHER")

    own_view = await client.get(
        f"/api/v1/timetable/teachers/{data['teacher_one'].id}",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert own_view.status_code == 200
    assert len(own_view.json()) == 1

    other_view = await client.get(
        f"/api/v1/timetable/teachers/{data['teacher_two'].id}",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert other_view.status_code == 403

    own_class = await client.get(
        f"/api/v1/timetable/classes/{data['section_a'].id}",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert own_class.status_code == 200

    other_class = await client.get(
        f"/api/v1/timetable/classes/{data['section_b'].id}",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert other_class.status_code == 403

    visible = await client.get(
        "/api/v1/timetable",
        params={"academic_year_id": str(data["year"].id)},
    )
    assert visible.status_code == 200
    assert len(visible.json()) == 1

    wrong_teacher_filter = await client.get(
        "/api/v1/timetable",
        params={
            "academic_year_id": str(data["year"].id),
            "staff_id": str(data["teacher_two"].id),
        },
    )
    assert wrong_teacher_filter.status_code == 403

    other_slot_read = await client.get(f"/api/v1/timetable/slots/{other_slot['id']}")
    assert other_slot_read.status_code == 403

    cannot_assign = await client.post(
        "/api/v1/timetable/assignments",
        json={
            "academic_year_id": str(data["year"].id),
            "class_section_id": str(data["section_b"].id),
            "subject_id": str(data["math"].id),
            "staff_id": str(data["teacher_one"].id),
            "effective_from": day(-100),
        },
        headers=csrf_headers(client),
    )
    assert cannot_assign.status_code == 403

    cannot_add_slot = await client.post(
        "/api/v1/timetable/slots",
        json={
            "class_subject_assignment_id": own_assignment["id"],
            "day_of_week": 3,
            "start_time": "09:00:00",
            "end_time": "10:00:00",
            "effective_from": day(-50),
        },
        headers=csrf_headers(client),
    )
    assert cannot_add_slot.status_code == 403

    await login_role(
        client,
        db_session,
        email=RECEPTIONIST_EMAIL,
        role="RECEPTIONIST",
    )
    no_permission = await client.get("/api/v1/timetable")
    assert no_permission.status_code == 403
