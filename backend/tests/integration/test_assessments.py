from datetime import date, timedelta
from typing import Any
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
    Subject,
)
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.identity import Person, User
from app.models.people import Staff, Student
from app.models.timetable import ClassSubjectAssignment
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
HEAD_TEACHER_EMAIL = "head@example.com"
TEACHER_EMAIL = "teacher@example.com"
TEACHER2_EMAIL = "teacher2@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME
ADMIN_TOTP_SECRET: str | None = None

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
YEAR_START = TODAY - timedelta(days=180)
YEAR_END = TODAY + timedelta(days=180)
TERM_START = TODAY - timedelta(days=90)
TERM_END = TODAY + timedelta(days=90)


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(app_settings.CSRF_COOKIE_NAME) or ""}


async def post_json(
    client: AsyncClient,
    url: str,
    payload: Any | None = None,
) -> Any:
    return await client.post(url, json=payload, headers=csrf_headers(client))


async def patch_json(client: AsyncClient, url: str, payload: Any) -> Any:
    return await client.patch(url, json=payload, headers=csrf_headers(client))


async def put_json(client: AsyncClient, url: str, payload: Any) -> Any:
    return await client.put(url, json=payload, headers=csrf_headers(client))


async def delete_request(client: AsyncClient, url: str) -> Any:
    return await client.delete(url, headers=csrf_headers(client))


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


async def login_admin(client: AsyncClient, db_session: AsyncSession) -> User:
    admin = await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")
    enrollment = await mfa_service.start_enrollment(db_session, admin)
    await mfa_service.confirm_enrollment(
        db_session,
        admin,
        mfa_core.current_totp(enrollment.secret),
    )
    await db_session.commit()

    global ADMIN_TOTP_SECRET
    ADMIN_TOTP_SECRET = enrollment.secret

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


async def login_existing_admin(client: AsyncClient) -> None:
    assert ADMIN_TOTP_SECRET is not None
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
            "code": mfa_core.current_totp(ADMIN_TOTP_SECRET),
        },
    )
    assert verify.status_code == 200, verify.text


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
) -> None:
    enrollment = Enrollment(
        student_id=student.id,
        academic_year_id=year.id,
        enrollment_date=YEAR_START,
        status="ENROLLED",
    )
    db_session.add(enrollment)
    await db_session.flush()

    if section is not None:
        db_session.add(
            ClassPlacement(
                enrollment_id=enrollment.id,
                class_section_id=section.id,
                start_date=start_date or YEAR_START,
                end_date=None,
                reason="INITIAL_PLACEMENT",
            )
        )
        await db_session.flush()


async def setup_assessment_base(db_session: AsyncSession) -> dict[str, Any]:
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
        start_date=TERM_START,
        end_date=TERM_END,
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
    math = Subject(code="MATH", name="Mathematics", is_active=True)
    english = Subject(code="ENG", name="English", is_active=True)
    db_session.add_all([section_a, section_b, math, english])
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

    db_session.add_all(
        [
            ClassSubjectAssignment(
                academic_year_id=year.id,
                class_section_id=section_a.id,
                subject_id=math.id,
                staff_id=teacher_one.id,
                effective_from=YEAR_START,
                effective_to=None,
            ),
            ClassSubjectAssignment(
                academic_year_id=year.id,
                class_section_id=section_a.id,
                subject_id=english.id,
                staff_id=teacher_two.id,
                effective_from=YEAR_START,
                effective_to=None,
            ),
            ClassSubjectAssignment(
                academic_year_id=year.id,
                class_section_id=section_b.id,
                subject_id=math.id,
                staff_id=teacher_two.id,
                effective_from=YEAR_START,
                effective_to=None,
            ),
        ]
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
    await db_session.commit()

    return {
        "year": year,
        "term": term,
        "section_a": section_a,
        "section_b": section_b,
        "math": math,
        "english": english,
        "teacher_one": teacher_one,
        "teacher_two": teacher_two,
        "student_one": student_one,
        "student_two": student_two,
        "student_b": student_b,
        "future_student": future_student,
        "unplaced_student": unplaced_student,
    }


async def create_active_scale(client: AsyncClient) -> str:
    response = await post_json(
        client,
        "/api/v1/grading-scales",
        {"name": "Default Scale", "version": 1, "status": "ACTIVE"},
    )
    assert response.status_code == 201, response.text
    scale_id = response.json()["id"]

    levels = [
        (0, 59, "C", 4),
        (60, 79, "B", 8),
        (80, 100, "A", 12),
    ]
    for minimum, maximum, grade, points in levels:
        level_response = await post_json(
            client,
            f"/api/v1/grading-scales/{scale_id}/levels",
            {
                "minimum_percentage": minimum,
                "maximum_percentage": maximum,
                "grade": grade,
                "points": points,
            },
        )
        assert level_response.status_code == 201, level_response.text

    return scale_id


def assessment_payload(
    base: dict[str, Any],
    scale_id: str,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "academic_term_id": str(base["term"].id),
        "class_section_id": str(base["section_a"].id),
        "subject_id": str(base["math"].id),
        "grading_scale_id": scale_id,
        "title": "Term 1 CAT",
        "assessment_type": "CAT",
        "assessment_date": TODAY.isoformat(),
        "maximum_marks": 100,
        "weight_percentage": 20,
    }
    payload.update(overrides)
    return payload


async def create_assessment_via_api(
    client: AsyncClient,
    base: dict[str, Any],
    scale_id: str,
    **overrides: Any,
) -> dict[str, Any]:
    response = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(base, scale_id, **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def enter_results(
    client: AsyncClient,
    assessment_id: str,
    results: list[dict[str, Any]],
) -> Any:
    return await put_json(
        client,
        f"/api/v1/assessments/{assessment_id}/results",
        {"results": results},
    )


async def test_grading_scale_versioning_and_range_rules(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)

    overlap = await post_json(
        client,
        f"/api/v1/grading-scales/{scale_id}/levels",
        {
            "minimum_percentage": 55,
            "maximum_percentage": 65,
            "grade": "D",
            "points": 5,
        },
    )
    assert overlap.status_code == 409

    duplicate_grade = await post_json(
        client,
        f"/api/v1/grading-scales/{scale_id}/levels",
        {
            "minimum_percentage": 50,
            "maximum_percentage": 54,
            "grade": "c",
            "points": 4,
        },
    )
    assert duplicate_grade.status_code == 409

    invalid_range = await post_json(
        client,
        f"/api/v1/grading-scales/{scale_id}/levels",
        {
            "minimum_percentage": 70,
            "maximum_percentage": 60,
            "grade": "D",
            "points": 5,
        },
    )
    assert invalid_range.status_code == 400

    duplicate_version = await post_json(
        client,
        "/api/v1/grading-scales",
        {"name": "Default Scale", "version": 1, "status": "DRAFT"},
    )
    assert duplicate_version.status_code == 409

    second_active = await post_json(
        client,
        "/api/v1/grading-scales",
        {"name": "Default Scale", "version": 2, "status": "ACTIVE"},
    )
    assert second_active.status_code == 409

    draft = await post_json(
        client,
        "/api/v1/grading-scales",
        {"name": "Default Scale", "version": 2, "status": "DRAFT"},
    )
    assert draft.status_code == 201, draft.text
    draft_id = draft.json()["id"]

    activate_fail = await patch_json(
        client,
        f"/api/v1/grading-scales/{draft_id}",
        {"status": "ACTIVE"},
    )
    assert activate_fail.status_code == 409

    archive = await patch_json(
        client,
        f"/api/v1/grading-scales/{scale_id}",
        {"status": "ARCHIVED"},
    )
    assert archive.status_code == 200
    assert archive.json()["status"] == "ARCHIVED"

    activate = await patch_json(
        client,
        f"/api/v1/grading-scales/{draft_id}",
        {"status": "ACTIVE"},
    )
    assert activate.status_code == 200
    assert activate.json()["status"] == "ACTIVE"

    unused_delete = await delete_request(
        client,
        f"/api/v1/grading-scales/{scale_id}",
    )
    assert unused_delete.status_code == 204

    teacher = await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    assert teacher is not None
    read_scales = await client.get("/api/v1/grading-scales")
    assert read_scales.status_code == 200
    assert len(read_scales.json()) == 1

    forbidden_create = await post_json(
        client,
        "/api/v1/grading-scales",
        {"name": "Teacher Scale", "version": 1, "status": "DRAFT"},
    )
    assert forbidden_create.status_code == 403


async def test_assessment_creation_validation_and_teacher_access(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)

    outside_term = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(
            base,
            scale_id,
            assessment_date=(TERM_END + timedelta(days=1)).isoformat(),
        ),
    )
    assert outside_term.status_code == 400

    no_assignment = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(
            base,
            scale_id,
            class_section_id=str(base["section_b"].id),
            subject_id=str(base["english"].id),
        ),
    )
    assert no_assignment.status_code == 400

    invalid_marks = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(base, scale_id, maximum_marks=0),
    )
    assert invalid_marks.status_code == 422

    valid = await create_assessment_via_api(client, base, scale_id)
    assert valid["workflow_status"] == "NOT_SUBMITTED"
    assert valid["operational_status"] == "OPEN"

    other = await create_assessment_via_api(
        client,
        base,
        scale_id,
        title="Math Red CAT",
        class_section_id=str(base["section_b"].id),
    )

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    listed = await client.get("/api/v1/assessments")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [valid["id"]]

    own_read = await client.get(f"/api/v1/assessments/{valid['id']}")
    assert own_read.status_code == 200

    other_read = await client.get(f"/api/v1/assessments/{other['id']}")
    assert other_read.status_code == 403

    other_results = await client.get(f"/api/v1/assessments/{other['id']}/results")
    assert other_results.status_code == 403

    forbidden_create = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(
            base,
            scale_id,
            subject_id=str(base["english"].id),
        ),
    )
    assert forbidden_create.status_code == 403

    forbidden_other_create = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(
            base,
            scale_id,
            class_section_id=str(base["section_b"].id),
        ),
    )
    assert forbidden_other_create.status_code == 403

    edited = await patch_json(
        client,
        f"/api/v1/assessments/{valid['id']}",
        {"title": "Updated CAT", "maximum_marks": 50},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Updated CAT"
    assert edited.json()["maximum_marks"] == 50

    bad_date = await patch_json(
        client,
        f"/api/v1/assessments/{valid['id']}",
        {"assessment_date": (TERM_END + timedelta(days=1)).isoformat()},
    )
    assert bad_date.status_code == 400


async def test_result_entry_validation_and_grade_calculation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)
    assessment = await create_assessment_via_api(client, base, scale_id)
    assessment_id = assessment["id"]

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    entered = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 80,
                "remarks": "Good work",
            },
            {
                "student_id": str(base["student_two"].id),
                "marks_obtained": 79,
            },
        ],
    )
    assert entered.status_code == 200, entered.text
    rows = {row["student_id"]: row for row in entered.json()}
    assert rows[str(base["student_one"].id)]["grade_snapshot"] == "A"
    assert rows[str(base["student_one"].id)]["points_snapshot"] == 12
    assert rows[str(base["student_two"].id)]["grade_snapshot"] == "B"
    assert rows[str(base["student_two"].id)]["points_snapshot"] == 8

    too_high = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 101,
            }
        ],
    )
    assert too_high.status_code == 400

    wrong_class = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_b"].id),
                "marks_obtained": 50,
            }
        ],
    )
    assert wrong_class.status_code == 400

    future_student = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["future_student"].id),
                "marks_obtained": 50,
            }
        ],
    )
    assert future_student.status_code == 400

    unplaced = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["unplaced_student"].id),
                "marks_obtained": 50,
            }
        ],
    )
    assert unplaced.status_code == 400

    duplicate = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 40,
            },
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 45,
            },
        ],
    )
    assert duplicate.status_code == 400

    updated = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 60,
            }
        ],
    )
    assert updated.status_code == 200, updated.text
    updated_rows = {row["student_id"]: row for row in updated.json()}
    assert updated_rows[str(base["student_one"].id)]["grade_snapshot"] == "B"
    assert updated_rows[str(base["student_one"].id)]["points_snapshot"] == 8

    await login_existing_admin(client)
    result_row = updated_rows[str(base["student_one"].id)]
    revisions = await client.get(
        f"/api/v1/results/{result_row['id']}/revisions",
    )
    assert revisions.status_code == 200
    assert revisions.json() == []

    listed = await client.get(f"/api/v1/assessments/{assessment_id}/results")
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    not_submitted = await client.get(
        f"/api/v1/assessments/{assessment_id}/results",
    )
    assert not_submitted.status_code == 200


async def test_result_workflow_submit_return_approve_publish(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    admin = await login_admin(client, db_session)
    assert admin is not None
    scale_id = await create_active_scale(client)
    assessment_id = ""

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    teacher_created = await post_json(
        client,
        "/api/v1/assessments",
        assessment_payload(base, scale_id),
    )
    assert teacher_created.status_code == 201, teacher_created.text
    assessment_id = teacher_created.json()["id"]

    entered = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 80,
            }
        ],
    )
    assert entered.status_code == 200, entered.text
    result_id = entered.json()[0]["id"]

    submitted = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["workflow_status"] == "SUBMITTED"

    locked_entry = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 50,
            }
        ],
    )
    assert locked_entry.status_code == 409

    resubmit_conflict = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert resubmit_conflict.status_code == 409

    forbidden_review = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "APPROVE"},
    )
    assert forbidden_review.status_code == 403

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )

    return_without_comment = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "RETURN"},
    )
    assert return_without_comment.status_code == 400

    returned = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {
            "decision": "RETURN",
            "review_comment": "Check the marks for Amina.",
        },
    )
    assert returned.status_code == 200, returned.text
    assert returned.json()["workflow_status"] == "RETURNED"
    assert returned.json()["returned_at"] is not None

    await login_existing(client, TEACHER_EMAIL)
    corrected = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 90,
            }
        ],
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()[0]["grade_snapshot"] == "A"

    resubmitted = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert resubmitted.status_code == 200, resubmitted.text
    assert resubmitted.json()["workflow_status"] == "SUBMITTED"
    assert resubmitted.json()["returned_at"] is None

    await login_existing(client, HEAD_TEACHER_EMAIL)
    forbidden_publish = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/publish",
    )
    assert forbidden_publish.status_code == 403

    approved = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "APPROVE", "review_comment": "Looks good."},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["workflow_status"] == "APPROVED"

    await login_existing_admin(client)
    publish = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/publish",
    )
    assert publish.status_code == 200, publish.text
    published = publish.json()
    assert published["workflow_status"] == "PUBLISHED"
    assert published["published_at"] is not None

    locked_edit = await patch_json(
        client,
        f"/api/v1/assessments/{assessment_id}",
        {"title": "Changed after publish"},
    )
    assert locked_edit.status_code == 409

    locked_results = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 50,
            }
        ],
    )
    assert locked_results.status_code == 409

    locked_scale = await patch_json(
        client,
        f"/api/v1/grading-scales/{scale_id}",
        {"status": "ARCHIVED"},
    )
    assert locked_scale.status_code == 409

    locked_level = await post_json(
        client,
        f"/api/v1/grading-scales/{scale_id}/levels",
        {
            "minimum_percentage": 0,
            "maximum_percentage": 10,
            "grade": "F",
            "points": 0,
        },
    )
    assert locked_level.status_code == 409

    locked_delete = await delete_request(
        client,
        f"/api/v1/grading-scales/{scale_id}",
    )
    assert locked_delete.status_code == 409

    scale_levels = (await client.get(f"/api/v1/grading-scales/{scale_id}")).json()[
        "levels"
    ]
    level_id = scale_levels[0]["id"]
    locked_level_delete = await delete_request(
        client,
        f"/api/v1/grading-scales/{scale_id}/levels/{level_id}",
    )
    assert locked_level_delete.status_code == 409

    revisions = await client.get(f"/api/v1/results/{result_id}/revisions")
    assert revisions.status_code == 200
    assert len(revisions.json()) == 1
    revision = revisions.json()[0]
    assert revision["previous_marks"] == 80
    assert revision["new_marks"] == 90
    assert revision["reason"] == "Updated after return for correction."


async def test_submitter_cannot_review_own_results(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)
    assessment = await create_assessment_via_api(client, base, scale_id)
    assessment_id = assessment["id"]

    entered = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 70,
            }
        ],
    )
    assert entered.status_code == 200
    assert entered.json()[0]["grade_snapshot"] == "B"

    submitted = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert submitted.status_code == 200

    publish_early = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/publish",
    )
    assert publish_early.status_code == 409

    self_review = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "APPROVE"},
    )
    assert self_review.status_code == 403

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )
    approved = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "APPROVE"},
    )
    assert approved.status_code == 200

    await login_existing_admin(client)
    published = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/publish",
    )
    assert published.status_code == 200
    assert published.json()["workflow_status"] == "PUBLISHED"


async def test_result_corrections_and_revision_history(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)
    assessment = await create_assessment_via_api(client, base, scale_id)
    assessment_id = assessment["id"]

    entered = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 80,
            },
            {
                "student_id": str(base["student_two"].id),
                "marks_obtained": 79,
            },
        ],
    )
    assert entered.status_code == 200, entered.text
    results_by_student = {row["student_id"]: row for row in entered.json()}
    first_result = results_by_student[str(base["student_one"].id)]
    second_result = results_by_student[str(base["student_two"].id)]

    submitted = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert submitted.status_code == 200

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )
    approved = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/review",
        {"decision": "APPROVE"},
    )
    assert approved.status_code == 200

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    published = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/publish",
    )
    assert published.status_code == 403

    same_marks = await post_json(
        client,
        "/api/v1/results/corrections",
        {
            "exam_result_id": first_result["id"],
            "proposed_marks": 80,
            "reason": "No change",
        },
    )
    assert same_marks.status_code == 400

    too_high = await post_json(
        client,
        "/api/v1/results/corrections",
        {
            "exam_result_id": first_result["id"],
            "proposed_marks": 120,
            "reason": "Too high",
        },
    )
    assert too_high.status_code == 400

    requested = await post_json(
        client,
        "/api/v1/results/corrections",
        {
            "exam_result_id": first_result["id"],
            "proposed_marks": 50,
            "reason": "Marking error",
        },
    )
    assert requested.status_code == 201, requested.text
    correction_id = requested.json()["id"]
    assert requested.json()["status"] == "PENDING"
    assert requested.json()["original_marks"] == 80

    duplicate_pending = await post_json(
        client,
        "/api/v1/results/corrections",
        {
            "exam_result_id": first_result["id"],
            "proposed_marks": 60,
            "reason": "Another request",
        },
    )
    assert duplicate_pending.status_code == 409

    teacher_approve = await post_json(
        client,
        f"/api/v1/results/corrections/{correction_id}/review",
        {"approve": True},
    )
    assert teacher_approve.status_code == 403

    await login_existing(client, HEAD_TEACHER_EMAIL)
    approved_correction = await post_json(
        client,
        f"/api/v1/results/corrections/{correction_id}/review",
        {"approve": True, "review_comment": "Confirmed."},
    )
    assert approved_correction.status_code == 200, approved_correction.text
    assert approved_correction.json()["status"] == "APPROVED"

    results_after = await client.get(
        f"/api/v1/assessments/{assessment_id}/results",
    )
    assert results_after.status_code == 200
    updated = {
        row["student_id"]: row
        for row in results_after.json()
        if row["id"] == first_result["id"]
    }[str(base["student_one"].id)]
    assert updated["marks_obtained"] == 50
    assert updated["grade_snapshot"] == "C"
    assert updated["points_snapshot"] == 4

    revisions = await client.get(
        f"/api/v1/results/{first_result['id']}/revisions",
    )
    assert revisions.status_code == 200, revisions.text
    history = revisions.json()
    assert len(history) == 1
    assert history[0]["previous_marks"] == 80
    assert history[0]["previous_grade"] == "A"
    assert history[0]["previous_points"] == 12
    assert history[0]["new_marks"] == 50
    assert history[0]["new_grade"] == "C"
    assert history[0]["new_points"] == 4
    assert history[0]["reason"] == "Marking error"

    # Admin requests a correction, then cannot approve his own request.
    await login_existing_admin(client)
    admin_request = await post_json(
        client,
        "/api/v1/results/corrections",
        {
            "exam_result_id": second_result["id"],
            "proposed_marks": 75,
            "reason": "Second check",
        },
    )
    assert admin_request.status_code == 201, admin_request.text
    admin_request_id = admin_request.json()["id"]

    self_approve = await post_json(
        client,
        f"/api/v1/results/corrections/{admin_request_id}/review",
        {"approve": True},
    )
    assert self_approve.status_code == 403

    await login_existing(client, HEAD_TEACHER_EMAIL)
    rejected = await post_json(
        client,
        f"/api/v1/results/corrections/{admin_request_id}/review",
        {"approve": False, "review_comment": "Marks are correct."},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"

    second_revisions = await client.get(
        f"/api/v1/results/{second_result['id']}/revisions",
    )
    assert second_revisions.status_code == 200
    assert second_revisions.json() == []

    second_result_after = await client.get(
        f"/api/v1/assessments/{assessment_id}/results",
    )
    second = {
        row["student_id"]: row
        for row in second_result_after.json()
        if row["id"] == second_result["id"]
    }[str(base["student_two"].id)]
    assert second["marks_obtained"] == 79


async def test_published_results_reporting_and_report_card(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)

    published_assessment = await create_assessment_via_api(
        client,
        base,
        scale_id,
        title="Published CAT",
    )
    pending_assessment = await create_assessment_via_api(
        client,
        base,
        scale_id,
        title="Approved Not Published CAT",
    )

    for item in (published_assessment, pending_assessment):
        entered = await enter_results(
            client,
            item["id"],
            [
                {
                    "student_id": str(base["student_one"].id),
                    "marks_obtained": 80,
                }
            ],
        )
        assert entered.status_code == 200, entered.text
        submitted = await post_json(
            client,
            f"/api/v1/assessments/{item['id']}/submit",
        )
        assert submitted.status_code == 200, submitted.text

    await login_role(
        client,
        db_session,
        email=HEAD_TEACHER_EMAIL,
        role="HEAD_TEACHER",
    )
    for item in (published_assessment, pending_assessment):
        approved = await post_json(
            client,
            f"/api/v1/assessments/{item['id']}/review",
            {"decision": "APPROVE"},
        )
        assert approved.status_code == 200, approved.text

    await login_existing_admin(client)
    published = await post_json(
        client,
        f"/api/v1/assessments/{published_assessment['id']}/publish",
    )
    assert published.status_code == 200, published.text

    term_id = str(base["term"].id)
    student_one_id = str(base["student_one"].id)
    reported = await client.get(
        f"/api/v1/results/published?academic_term_id={term_id}",
    )
    assert reported.status_code == 200, reported.text
    rows = reported.json()
    assert len(rows) == 1
    row = rows[0]
    assert row["assessment_title"] == "Published CAT"
    assert row["student_id"] == student_one_id
    assert row["marks_obtained"] == 80
    assert row["grade_snapshot"] == "A"
    assert row["points_snapshot"] == 12
    assert row["percentage"] == 80.0

    filtered = await client.get(
        f"/api/v1/results/published?academic_term_id={term_id}"
        f"&subject_id={base['english'].id}",
    )
    assert filtered.status_code == 200
    assert filtered.json() == []

    report = await client.get(
        f"/api/v1/results/report-card?student_id={student_one_id}"
        f"&academic_term_id={term_id}",
    )
    assert report.status_code == 200, report.text
    card = report.json()
    assert card["student_id"] == student_one_id
    assert len(card["results"]) == 1
    assert card["results"][0]["assessment_title"] == "Published CAT"
    assert card["total_points"] == 12
    assert card["average_percentage"] == 80.0

    student_two_id = str(base["student_two"].id)
    empty_card = await client.get(
        f"/api/v1/results/report-card?student_id={student_two_id}"
        f"&academic_term_id={term_id}",
    )
    assert empty_card.status_code == 200
    assert empty_card.json()["results"] == []
    assert empty_card.json()["total_points"] == 0
    assert empty_card.json()["average_percentage"] == 0.0

    await login_role(
        client,
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )
    forbidden_report = await client.get(
        f"/api/v1/results/published?academic_term_id={term_id}",
    )
    assert forbidden_report.status_code == 403


async def test_operational_cancel_blocks_entry_and_workflow(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    base = await setup_assessment_base(db_session)
    await login_admin(client, db_session)
    scale_id = await create_active_scale(client)
    assessment = await create_assessment_via_api(client, base, scale_id)
    assessment_id = assessment["id"]

    entered = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 70,
            }
        ],
    )
    assert entered.status_code == 200

    closed = await patch_json(
        client,
        f"/api/v1/assessments/{assessment_id}",
        {"operational_status": "CLOSED"},
    )
    assert closed.status_code == 200
    assert closed.json()["operational_status"] == "CLOSED"

    closed_entry = await enter_results(
        client,
        assessment_id,
        [
            {
                "student_id": str(base["student_one"].id),
                "marks_obtained": 75,
            }
        ],
    )
    assert closed_entry.status_code == 409

    cancelled = await patch_json(
        client,
        f"/api/v1/assessments/{assessment_id}",
        {"operational_status": "CANCELLED"},
    )
    assert cancelled.status_code == 200

    cancelled_submit = await post_json(
        client,
        f"/api/v1/assessments/{assessment_id}/submit",
    )
    assert cancelled_submit.status_code == 409
