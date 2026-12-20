import io
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import select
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
from app.models.assessment import Assessment, ExamResult, GradingScale
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.enrollment import Enrollment
from app.models.finance import Invoice
from app.models.identity import User
from app.models.reports import ReportExport
from app.models.security import AuditLog
from app.services import (
    dashboard_service,
    identity_service,
    mfa_service,
    report_export_service,
)

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME
ADMIN_TOTP_SECRET: str | None = None

TODAY = date.today()
UTC_NOW = datetime.now(UTC)


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(app_settings.CSRF_COOKIE_NAME) or ""}


async def post_json(
    client: AsyncClient,
    url: str,
    payload: Any | None = None,
) -> Any:
    return await client.post(url, json=payload, headers=csrf_headers(client))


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


async def login_existing_account(client: AsyncClient, *, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authenticated", response.text


async def login_role(
    client: AsyncClient,
    db_session: AsyncSession,
    *,
    email: str,
    role: str,
) -> User:
    user = await create_account(db_session, email=email, role=role)
    await login_existing_account(client, email=email)
    return user


async def create_student(
    client: AsyncClient,
    *,
    first_name: str = "Amina",
    last_name: str = "Otieno",
) -> dict[str, Any]:
    response = await post_json(
        client,
        "/api/v1/students",
        {
            "first_name": first_name,
            "last_name": last_name,
            "admission_date": TODAY.isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_staff(client: AsyncClient) -> dict[str, Any]:
    response = await post_json(
        client,
        "/api/v1/staff",
        {
            "first_name": "Peter",
            "last_name": "Mwangi",
            "employee_number": f"EMP-{uuid4().hex[:6]}",
            "job_title": "Teacher",
            "hire_date": "2026-01-05",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def setup_academic_base(
    db_session: AsyncSession,
    *,
    admin: User,
    student_id: UUID,
) -> dict[str, Any]:
    year = AcademicYear(
        name="2026",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        status="ACTIVE",
        is_current=True,
    )
    db_session.add(year)
    await db_session.flush()

    term = AcademicTerm(
        academic_year_id=year.id,
        term_number=1,
        name="Term 1",
        start_date=date(2026, 1, 10),
        end_date=date(2026, 4, 10),
        status="ACTIVE",
    )
    grade = GradeLevel(name="Grade 1", code="G1", sequence=1)
    db_session.add_all([term, grade])
    await db_session.flush()

    section = ClassSection(
        grade_level_id=grade.id,
        code="G1A",
        name="Grade 1 Blue",
        is_active=True,
    )
    subject = Subject(code="MATH", name="Mathematics", is_active=True)
    scale = GradingScale(name="Default", version=1, status="DRAFT")
    db_session.add_all([section, subject, scale])
    await db_session.flush()

    enrollment = Enrollment(
        student_id=student_id,
        academic_year_id=year.id,
        enrollment_date=TODAY,
        status="ENROLLED",
    )
    db_session.add(enrollment)
    await db_session.flush()

    return {
        "year": year,
        "term": term,
        "section": section,
        "subject": subject,
        "scale": scale,
        "enrollment": enrollment,
    }


async def test_student_and_staff_reports_and_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)
    staff = await create_staff(client)

    students = await client.get(
        "/api/v1/reports/students",
        params={"status": "ACTIVE"},
    )
    assert students.status_code == 200, students.text
    body = students.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["admission_number"] == student["admission_number"]
    assert body["items"][0]["status"] == "ACTIVE"
    assert body["summary"]["total_students"] == 1
    assert body["summary"]["active_students"] == 1
    assert body["summary"]["by_status"] == {"ACTIVE": 1}

    staff_report = await client.get("/api/v1/reports/staff")
    assert staff_report.status_code == 200, staff_report.text
    staff_body = staff_report.json()
    assert len(staff_body["items"]) == 1
    assert staff_body["items"][0]["employee_number"] == staff["employee_number"]
    assert staff_body["items"][0]["full_name"] == "Peter Mwangi"
    assert staff_body["summary"]["total_staff"] == 1

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    assert (await client.get("/api/v1/reports/students")).status_code == 200
    assert (await client.get("/api/v1/reports/staff")).status_code == 403
    assert (await client.get("/api/v1/reports/academic")).status_code == 403
    assert (
        await post_json(
            client,
            "/api/v1/report-exports",
            {"report_type": "STUDENT_SUMMARY", "file_format": "CSV"},
        )
    ).status_code == 403

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    assert (await client.get("/api/v1/reports/students")).status_code == 200
    assert (await client.get("/api/v1/reports/staff")).status_code == 403


async def test_attendance_and_academic_reports_published_only(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)
    student = await create_student(client)
    student_id = UUID(student["id"])
    base = await setup_academic_base(
        db_session,
        admin=admin,
        student_id=student_id,
    )

    session = AttendanceSession(
        academic_year_id=base["year"].id,
        academic_term_id=base["term"].id,
        class_section_id=base["section"].id,
        attendance_date=TODAY,
        session_type="FULL_DAY",
        taken_by=admin.id,
        status="SUBMITTED",
        submitted_at=UTC_NOW,
    )
    db_session.add(session)
    await db_session.flush()
    db_session.add(
        AttendanceRecord(
            attendance_session_id=session.id,
            student_id=student_id,
            status="PRESENT",
            recorded_by=admin.id,
        )
    )

    published = Assessment(
        academic_term_id=base["term"].id,
        class_section_id=base["section"].id,
        subject_id=base["subject"].id,
        grading_scale_id=base["scale"].id,
        title="Midterm mathematics",
        assessment_type="MIDTERM",
        assessment_date=TODAY,
        maximum_marks=100,
        created_by=admin.id,
        workflow_status="PUBLISHED",
        published_by=admin.id,
        published_at=UTC_NOW,
    )
    draft = Assessment(
        academic_term_id=base["term"].id,
        class_section_id=base["section"].id,
        subject_id=base["subject"].id,
        grading_scale_id=base["scale"].id,
        title="Draft mathematics",
        assessment_type="CAT",
        assessment_date=TODAY,
        maximum_marks=100,
        created_by=admin.id,
        workflow_status="NOT_SUBMITTED",
    )
    db_session.add_all([published, draft])
    await db_session.flush()
    db_session.add_all(
        [
            ExamResult(
                assessment_id=published.id,
                student_id=student_id,
                marks_obtained=80,
                grade_snapshot="A",
                points_snapshot=4,
                entered_by=admin.id,
            ),
            ExamResult(
                assessment_id=draft.id,
                student_id=student_id,
                marks_obtained=10,
                grade_snapshot="E",
                points_snapshot=1,
                entered_by=admin.id,
            ),
        ]
    )
    await db_session.commit()

    attendance = await client.get(
        "/api/v1/reports/attendance",
        params={"academic_year_id": str(base["year"].id)},
    )
    assert attendance.status_code == 200, attendance.text
    attendance_body = attendance.json()
    assert len(attendance_body["items"]) == 1
    assert attendance_body["items"][0]["present"] == 1
    assert attendance_body["items"][0]["attendance_rate"] == 100.0
    assert attendance_body["summary"]["attendance_rate"] == 100.0

    bad_range = await client.get(
        "/api/v1/reports/attendance",
        params={
            "academic_year_id": str(base["year"].id),
            "from_date": TODAY.isoformat(),
            "to_date": (TODAY - timedelta(days=1)).isoformat(),
        },
    )
    assert bad_range.status_code == 400

    academic = await client.get(
        "/api/v1/reports/academic",
        params={"academic_term_id": str(base["term"].id)},
    )
    assert academic.status_code == 200, academic.text
    academic_body = academic.json()
    assert len(academic_body["items"]) == 1
    assert academic_body["items"][0]["assessment_count"] == 1
    assert academic_body["items"][0]["average_percentage"] == 80.0
    assert academic_body["items"][0]["total_points"] == 4
    assert academic_body["summary"]["result_count"] == 1
    assert academic_body["summary"]["average_percentage"] == 80.0

    card = await client.get(
        "/api/v1/reports/report-cards",
        params={
            "student_id": str(student_id),
            "academic_term_id": str(base["term"].id),
        },
    )
    assert card.status_code == 200, card.text
    card_body = card.json()
    assert len(card_body["results"]) == 1
    assert card_body["results"][0]["marks_obtained"] == 80
    assert card_body["average_percentage"] == 80.0


async def test_report_exports_formats_download_and_background(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: Any,
) -> None:
    await login_admin(client, db_session)
    student = await create_student(client)

    csv_export = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "STUDENT_SUMMARY",
            "file_format": "CSV",
            "filter_config": {},
        },
    )
    assert csv_export.status_code == 201, csv_export.text
    csv_body = csv_export.json()
    assert csv_body["status"] == "COMPLETED"
    assert csv_body["stored_file_id"] is not None
    assert csv_body["expires_at"] is not None
    csv_id = csv_body["id"]

    csv_download = await client.get(
        f"/api/v1/report-exports/{csv_id}/download",
    )
    assert csv_download.status_code == 200, csv_download.text
    assert csv_download.headers["content-type"] == "text/csv"
    assert "Admission number" in csv_download.text
    assert student["admission_number"] in csv_download.text

    xlsx_export = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "STUDENT_SUMMARY",
            "file_format": "XLSX",
            "filter_config": {},
        },
    )
    assert xlsx_export.status_code == 201, xlsx_export.text
    xlsx_download = await client.get(
        f"/api/v1/report-exports/{xlsx_export.json()['id']}/download",
    )
    assert xlsx_download.status_code == 200, xlsx_download.text
    assert "spreadsheetml" in xlsx_download.headers["content-type"]
    workbook = load_workbook(io.BytesIO(xlsx_download.content))
    sheet = workbook.active
    assert sheet["A1"].value == "Student report"
    assert sheet["A3"].value == "Admission number"
    assert sheet["A4"].value == student["admission_number"]

    pdf_export = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "STUDENT_SUMMARY",
            "file_format": "PDF",
            "filter_config": {},
        },
    )
    assert pdf_export.status_code == 201, pdf_export.text
    assert pdf_export.json()["status"] == "COMPLETED"
    pdf_download = await client.get(
        f"/api/v1/report-exports/{pdf_export.json()['id']}/download",
    )
    assert pdf_download.status_code == 200, pdf_download.text
    assert pdf_download.headers["content-type"] == "application/pdf"
    assert pdf_download.content.startswith(b"%PDF")

    downloaded_audit = list(
        (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.action == "report_export.downloaded",
                )
            )
        ).scalars()
    )
    assert len(downloaded_audit) >= 3

    listed = await client.get("/api/v1/report-exports")
    assert listed.status_code == 200, listed.text
    assert len(listed.json()) == 3

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    assert (
        await post_json(
            client,
            "/api/v1/report-exports",
            {"report_type": "STUDENT_SUMMARY", "file_format": "CSV"},
        )
    ).status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    other = await client.get(f"/api/v1/report-exports/{csv_id}")
    assert other.status_code == 404
    accountant_export = await post_json(
        client,
        "/api/v1/report-exports",
        {"report_type": "STUDENT_SUMMARY", "file_format": "CSV"},
    )
    assert accountant_export.status_code == 201, accountant_export.text
    assert accountant_export.json()["generated_by"] != csv_body["generated_by"]

    await login_existing_admin(client)
    monkeypatch.setattr(app_settings, "REPORT_EXPORT_BACKGROUND_THRESHOLD", 0)
    pending = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "STUDENT_SUMMARY",
            "file_format": "PDF",
            "filter_config": {},
        },
    )
    assert pending.status_code == 201, pending.text
    pending_body = pending.json()
    assert pending_body["status"] == "PENDING"
    assert pending_body["stored_file_id"] is None

    not_ready = await client.get(
        f"/api/v1/report-exports/{pending_body['id']}/download",
    )
    assert not_ready.status_code == 409

    await report_export_service.process_export(
        db_session,
        UUID(pending_body["id"]),
    )
    await db_session.commit()

    completed = await client.get(
        f"/api/v1/report-exports/{pending_body['id']}",
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"
    ready = await client.get(
        f"/api/v1/report-exports/{pending_body['id']}/download",
    )
    assert ready.status_code == 200, ready.text
    assert ready.content.startswith(b"%PDF")

    expired_count = await report_export_service.expire_report_exports(
        db_session,
        now=datetime.now(UTC) + timedelta(days=30),
    )
    await db_session.commit()
    assert expired_count >= 1
    stored_export = await db_session.get(
        ReportExport,
        UUID(pending_body["id"]),
    )
    assert stored_export is not None
    assert stored_export.status == "EXPIRED"
    assert stored_export.stored_file_id is None

    expired_download = await client.get(
        f"/api/v1/report-exports/{pending_body['id']}/download",
    )
    assert expired_download.status_code == 409


async def test_financial_report_export(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)
    student = await create_student(client)
    student_id = UUID(student["id"])
    base = await setup_academic_base(
        db_session,
        admin=admin,
        student_id=student_id,
    )
    invoice = Invoice(
        student_id=student_id,
        enrollment_id=base["enrollment"].id,
        academic_year_id=base["year"].id,
        academic_term_id=base["term"].id,
        invoice_number=f"INV-TEST-{uuid4().hex[:6]}",
        issue_date=TODAY,
        due_date=TODAY + timedelta(days=30),
        total_amount=Decimal("1000.00"),
        status="ISSUED",
        issued_by=admin.id,
        issued_at=UTC_NOW,
    )
    db_session.add(invoice)
    await db_session.commit()

    export = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "FINANCIAL_SUMMARY",
            "file_format": "CSV",
            "filter_config": {"section": "student_balances"},
        },
    )
    assert export.status_code == 201, export.text
    export_body = export.json()
    assert export_body["status"] == "COMPLETED"
    download = await client.get(
        f"/api/v1/report-exports/{export_body['id']}/download",
    )
    assert download.status_code == 200, download.text
    assert student["admission_number"] in download.text
    assert "1000.00" in download.text

    bad_section = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "FINANCIAL_SUMMARY",
            "file_format": "CSV",
            "filter_config": {"section": "not_a_section"},
        },
    )
    assert bad_section.status_code == 400

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    accountant_export = await post_json(
        client,
        "/api/v1/report-exports",
        {
            "report_type": "FINANCIAL_SUMMARY",
            "file_format": "CSV",
            "filter_config": {"section": "student_balances"},
        },
    )
    assert accountant_export.status_code == 201, accountant_export.text


async def test_saved_report_filters(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    created = await post_json(
        client,
        "/api/v1/reports/filters",
        {
            "name": "Active students",
            "report_type": "STUDENT_SUMMARY",
            "filter_config": {"status": "ACTIVE"},
        },
    )
    assert created.status_code == 201, created.text
    filter_id = created.json()["id"]
    assert created.json()["name"] == "Active students"

    listed = await client.get("/api/v1/reports/filters")
    assert listed.status_code == 200, listed.text
    assert [row["id"] for row in listed.json()] == [filter_id]

    duplicate = await post_json(
        client,
        "/api/v1/reports/filters",
        {
            "name": "active students",
            "report_type": "STUDENT_SUMMARY",
            "filter_config": {},
        },
    )
    assert duplicate.status_code == 409

    invalid_type = await post_json(
        client,
        "/api/v1/reports/filters",
        {
            "name": "Bad report",
            "report_type": "NOT_A_REPORT",
            "filter_config": {},
        },
    )
    assert invalid_type.status_code == 400

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    forbidden = await post_json(
        client,
        "/api/v1/reports/filters",
        {
            "name": "Academic filter",
            "report_type": "ACADEMIC_SUMMARY",
            "filter_config": {},
        },
    )
    assert forbidden.status_code == 403

    teacher_filter = await post_json(
        client,
        "/api/v1/reports/filters",
        {
            "name": "My student filter",
            "report_type": "STUDENT_SUMMARY",
            "filter_config": {"status": "ACTIVE"},
        },
    )
    assert teacher_filter.status_code == 201, teacher_filter.text
    teacher_filter_id = teacher_filter.json()["id"]

    not_owner = await delete_request(
        client,
        f"/api/v1/reports/filters/{filter_id}",
    )
    assert not_owner.status_code == 404

    deleted = await delete_request(
        client,
        f"/api/v1/reports/filters/{teacher_filter_id}",
    )
    assert deleted.status_code == 204
    remaining = await client.get("/api/v1/reports/filters")
    assert remaining.json() == []


async def test_dashboard_role_views_and_cache(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    dashboard_service.clear_dashboard_cache()
    await login_admin(client, db_session)
    await create_student(client)

    admin_dashboard = await client.get("/api/v1/dashboard")
    assert admin_dashboard.status_code == 200, admin_dashboard.text
    admin_body = admin_dashboard.json()
    assert admin_body["views"] == ["admin"]
    assert admin_body["admin"] is not None
    assert admin_body["admin"]["active_students"] >= 1
    assert admin_body["head_teacher"] is None

    cached = await client.get("/api/v1/dashboard")
    assert cached.status_code == 200, cached.text
    assert cached.json()["generated_at"] == admin_body["generated_at"]

    await login_role(
        client,
        db_session,
        email="headteacher@example.com",
        role="HEAD_TEACHER",
    )
    head_dashboard = await client.get("/api/v1/dashboard")
    assert head_dashboard.status_code == 200, head_dashboard.text
    head_body = head_dashboard.json()
    assert head_body["views"] == ["head_teacher"]
    assert head_body["head_teacher"] is not None
    assert "attendance_rate" in head_body["head_teacher"]

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    teacher_dashboard = await client.get("/api/v1/dashboard")
    assert teacher_dashboard.status_code == 200, teacher_dashboard.text
    teacher_body = teacher_dashboard.json()
    assert teacher_body["views"] == ["teacher"]
    assert teacher_body["teacher"] is not None
    assert teacher_body["teacher"]["assigned_classes"] >= 0

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    accountant_dashboard = await client.get("/api/v1/dashboard")
    assert accountant_dashboard.status_code == 200, accountant_dashboard.text
    accountant_body = accountant_dashboard.json()
    assert accountant_body["views"] == ["accountant"]
    assert accountant_body["accountant"] is not None
    assert "outstanding_total" in accountant_body["accountant"]

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    receptionist_dashboard = await client.get("/api/v1/dashboard")
    assert receptionist_dashboard.status_code == 200, receptionist_dashboard.text
    receptionist_body = receptionist_dashboard.json()
    assert receptionist_body["views"] == ["receptionist"]
    assert receptionist_body["receptionist"] is not None
    assert receptionist_body["receptionist"]["active_students"] >= 1
    assert receptionist_body["receptionist"]["students_admitted_this_month"] >= 1
