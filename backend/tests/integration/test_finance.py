import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.core.exceptions import BadRequestError, ConflictError
from app.db.seed import seed_identity
from app.models.academics import (
    AcademicTerm,
    AcademicYear,
    ClassSection,
    GradeLevel,
)
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.finance import (
    Invoice,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentTransaction,
)
from app.models.identity import Person, User
from app.models.people import Student
from app.services import finance_service, identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME
ADMIN_TOTP_SECRET: str | None = None

TODAY = date.today()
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


async def setup_finance_base(db_session: AsyncSession) -> dict[str, Any]:
    year = AcademicYear(
        name=f"{TODAY.year}",
        start_date=YEAR_START,
        end_date=YEAR_END,
        status="ACTIVE",
        is_current=True,
    )
    db_session.add(year)
    await db_session.flush()

    term1 = AcademicTerm(
        academic_year_id=year.id,
        term_number=1,
        name="Term 1",
        start_date=TERM_START,
        end_date=TERM_END,
        status="ACTIVE",
    )
    term2 = AcademicTerm(
        academic_year_id=year.id,
        term_number=2,
        name="Term 2",
        start_date=TERM_END + timedelta(days=1),
        end_date=YEAR_END,
        status="PLANNED",
    )
    grade1 = GradeLevel(name="Grade 1", code="G1", sequence=1)
    grade2 = GradeLevel(name="Grade 2", code="G2", sequence=2)
    db_session.add_all([term1, term2, grade1, grade2])
    await db_session.flush()

    section = ClassSection(
        grade_level_id=grade1.id,
        code="G1A",
        name="Grade 1 Blue",
        is_active=True,
    )
    db_session.add(section)
    await db_session.flush()

    student = await create_student(db_session)
    enrollment = await enroll_student(
        db_session,
        student=student,
        year=year,
        section=section,
    )

    other_year = AcademicYear(
        name=f"{TODAY.year - 1}",
        start_date=YEAR_START - timedelta(days=365),
        end_date=YEAR_END - timedelta(days=365),
        status="CLOSED",
        is_current=False,
    )
    db_session.add(other_year)
    await db_session.flush()
    other_term = AcademicTerm(
        academic_year_id=other_year.id,
        term_number=1,
        name="Term 1",
        start_date=YEAR_START - timedelta(days=365),
        end_date=YEAR_END - timedelta(days=365),
        status="CLOSED",
    )
    db_session.add(other_term)
    await db_session.flush()

    return {
        "year": year,
        "term1": term1,
        "term2": term2,
        "grade1": grade1,
        "grade2": grade2,
        "section": section,
        "student": student,
        "enrollment": enrollment,
        "other_year": other_year,
        "other_term": other_term,
    }


async def create_student(db_session: AsyncSession) -> Student:
    person = Person(first_name="Amina", last_name="Otieno")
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


async def enroll_student(
    db_session: AsyncSession,
    *,
    student: Student,
    year: AcademicYear,
    section: ClassSection,
    status: str = "ENROLLED",
) -> Enrollment:
    enrollment = Enrollment(
        student_id=student.id,
        academic_year_id=year.id,
        enrollment_date=YEAR_START,
        status=status,
    )
    db_session.add(enrollment)
    await db_session.flush()

    db_session.add(
        ClassPlacement(
            enrollment_id=enrollment.id,
            class_section_id=section.id,
            start_date=YEAR_START,
            end_date=None,
            reason="INITIAL_PLACEMENT",
        )
    )
    await db_session.flush()
    return enrollment


async def create_category(client: AsyncClient, name: str = "Tuition") -> Any:
    response = await post_json(client, "/api/v1/fee-categories", {"name": name})
    assert response.status_code == 201, response.text
    return response.json()


async def create_structure(
    client: AsyncClient,
    base: dict[str, Any],
    *,
    name: str = "Grade 1 Fees",
    grade_key: str = "grade1",
) -> Any:
    response = await post_json(
        client,
        "/api/v1/fee-structures",
        {
            "academic_year_id": str(base["year"].id),
            "grade_level_id": str(base[grade_key].id),
            "name": name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_item(
    client: AsyncClient,
    structure_id: str,
    category_id: str,
    *,
    description: str = "Tuition",
    amount: str = "10000.00",
    academic_term_id: str | None = None,
) -> Any:
    response = await post_json(
        client,
        f"/api/v1/fee-structures/{structure_id}/items",
        {
            "fee_category_id": category_id,
            "academic_term_id": academic_term_id,
            "description": description,
            "amount": amount,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_invoice(
    client: AsyncClient,
    base: dict[str, Any],
    structure_id: str,
    *,
    term_id: str | None = None,
    issue_date: date | None = None,
    due_date: date | None = None,
) -> Any:
    issue = issue_date or TODAY
    due = due_date or (issue + timedelta(days=30))
    return await post_json(
        client,
        "/api/v1/invoices",
        {
            "student_id": str(base["student"].id),
            "enrollment_id": str(base["enrollment"].id),
            "fee_structure_id": structure_id,
            "academic_term_id": term_id,
            "issue_date": issue.isoformat(),
            "due_date": due.isoformat(),
        },
    )


def money(value: Any) -> Decimal:
    return Decimal(str(value))


async def test_fee_categories_and_structures(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client, "Tuition")
    assert category["name"] == "Tuition"
    assert category["is_active"] is True

    duplicate = await post_json(client, "/api/v1/fee-categories", {"name": "tuition"})
    assert duplicate.status_code == 409

    bad_name = await post_json(client, "/api/v1/fee-categories", {"name": "  "})
    assert bad_name.status_code == 400

    structure = await create_structure(client, base)
    duplicate_structure = await post_json(
        client,
        "/api/v1/fee-structures",
        {
            "academic_year_id": str(base["year"].id),
            "grade_level_id": str(base["grade1"].id),
            "name": "grade 1 fees",
        },
    )
    assert duplicate_structure.status_code == 409

    annual = await add_item(client, structure["id"], category["id"])
    assert money(annual["amount"]) == Decimal("10000.00")
    assert annual["academic_term_id"] is None

    term_item = await add_item(
        client,
        structure["id"],
        category["id"],
        description="Term 1 Tuition",
        amount="2500.50",
        academic_term_id=str(base["term1"].id),
    )
    assert money(term_item["amount"]) == Decimal("2500.50")

    wrong_term = await post_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}/items",
        {
            "fee_category_id": category["id"],
            "academic_term_id": str(base["other_term"].id),
            "description": "Wrong term",
            "amount": "100.00",
        },
    )
    assert wrong_term.status_code == 400

    zero_amount = await post_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}/items",
        {
            "fee_category_id": category["id"],
            "description": "Free",
            "amount": "0.00",
        },
    )
    assert zero_amount.status_code == 422

    update = await patch_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}/items/{annual['id']}",
        {"amount": "12000.00"},
    )
    assert update.status_code == 200, update.text
    assert money(update.json()["amount"]) == Decimal("12000.00")

    read = await client.get(f"/api/v1/fee-structures/{structure['id']}")
    assert read.status_code == 200
    assert len(read.json()["items"]) == 2

    deleted = await delete_request(
        client,
        f"/api/v1/fee-structures/{structure['id']}/items/{term_item['id']}",
    )
    assert deleted.status_code == 204

    read = await client.get(f"/api/v1/fee-structures/{structure['id']}")
    assert len(read.json()["items"]) == 1


async def test_fee_discount_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    too_high = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "PERCENTAGE",
            "discount_value": "120.00",
            "reason": "Staff child",
        },
    )
    assert too_high.status_code == 400

    valid = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "PERCENTAGE",
            "discount_value": "10.00",
            "reason": "Staff child",
            "academic_year_id": str(base["year"].id),
        },
    )
    assert valid.status_code == 201, valid.text
    body = valid.json()
    assert body["approved_by"] is not None
    assert body["approved_at"] is not None
    assert money(body["discount_value"]) == Decimal("10.00")

    fixed = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "FIXED_AMOUNT",
            "discount_value": "750.00",
            "reason": "Bursary",
            "academic_year_id": str(base["year"].id),
            "academic_term_id": str(base["term1"].id),
        },
    )
    assert fixed.status_code == 201, fixed.text

    mismatch = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "FIXED_AMOUNT",
            "discount_value": "500.00",
            "reason": "Bursary",
            "academic_year_id": str(base["year"].id),
            "academic_term_id": str(base["other_term"].id),
        },
    )
    assert mismatch.status_code == 400

    no_reason = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "FIXED_AMOUNT",
            "discount_value": "500.00",
            "reason": "  ",
        },
    )
    assert no_reason.status_code == 400

    deactivate = await patch_json(
        client,
        f"/api/v1/fee-discounts/{body['id']}",
        {"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    active = await client.get(
        "/api/v1/fee-discounts",
        params={"student_id": str(base["student"].id), "is_active": True},
    )
    assert active.status_code == 200
    assert len(active.json()) == 1


async def test_invoice_generation_snapshots_and_discounts(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    annual = await add_item(client, structure["id"], category["id"])
    await add_item(
        client,
        structure["id"],
        category["id"],
        description="Term 1 Tuition",
        amount="2000.00",
        academic_term_id=str(base["term1"].id),
    )

    year_discount = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "PERCENTAGE",
            "discount_value": "10.00",
            "reason": "Staff child",
            "academic_year_id": str(base["year"].id),
        },
    )
    assert year_discount.status_code == 201
    term_discount = await post_json(
        client,
        "/api/v1/fee-discounts",
        {
            "student_id": str(base["student"].id),
            "discount_type": "FIXED_AMOUNT",
            "discount_value": "500.00",
            "reason": "Term bursary",
            "academic_year_id": str(base["year"].id),
            "academic_term_id": str(base["term1"].id),
        },
    )
    assert term_discount.status_code == 201

    annual_invoice = await create_invoice(client, base, structure["id"])
    assert annual_invoice.status_code == 201, annual_invoice.text
    invoice = annual_invoice.json()
    assert invoice["status"] == "DRAFT"
    assert invoice["invoice_number"].startswith(f"INV-{TODAY.year}-")
    assert len(invoice["items"]) == 1
    assert money(invoice["items"][0]["unit_amount"]) == Decimal("10000.00")
    assert len(invoice["adjustments"]) == 1
    assert invoice["adjustments"][0]["type"] == "DISCOUNT"
    assert money(invoice["adjustments"][0]["amount"]) == Decimal("1000.00")
    assert money(invoice["total_amount"]) == Decimal("9000.00")
    assert money(invoice["balance"]) == Decimal("9000.00")

    term_invoice = await create_invoice(
        client,
        base,
        structure["id"],
        term_id=str(base["term1"].id),
    )
    assert term_invoice.status_code == 201, term_invoice.text
    term_data = term_invoice.json()
    assert len(term_data["items"]) == 1
    assert money(term_data["items"][0]["unit_amount"]) == Decimal("2000.00")
    assert len(term_data["adjustments"]) == 2
    # 2000 - 10% (200) - 500 = 1300
    assert money(term_data["total_amount"]) == Decimal("1300.00")

    # Editing the fee structure does not change the saved invoice.
    changed = await patch_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}/items/{annual['id']}",
        {"amount": "9999.00"},
    )
    assert changed.status_code == 200
    read = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert read.status_code == 200
    assert money(read.json()["total_amount"]) == Decimal("9000.00")
    assert money(read.json()["items"][0]["unit_amount"]) == Decimal("10000.00")

    listed = await client.get(
        "/api/v1/invoices",
        params={"student_id": str(base["student"].id)},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 2


async def test_invoice_generation_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"])

    # No item for term 2.
    no_items = await create_invoice(
        client,
        base,
        structure["id"],
        term_id=str(base["term2"].id),
    )
    assert no_items.status_code == 400

    # Wrong grade fee structure.
    grade2_structure = await create_structure(
        client,
        base,
        name="Grade 2 Fees",
        grade_key="grade2",
    )
    await add_item(client, grade2_structure["id"], category["id"], amount="8000.00")
    wrong_grade = await create_invoice(client, base, grade2_structure["id"])
    assert wrong_grade.status_code == 400

    # Term from another year.
    other_structure = await post_json(
        client,
        "/api/v1/fee-structures",
        {
            "academic_year_id": str(base["other_year"].id),
            "grade_level_id": str(base["grade1"].id),
            "name": "Old Fees",
        },
    )
    assert other_structure.status_code == 201, other_structure.text
    wrong_year = await create_invoice(client, base, other_structure.json()["id"])
    assert wrong_year.status_code == 400

    wrong_term = await create_invoice(
        client,
        base,
        structure["id"],
        term_id=str(base["other_term"].id),
    )
    assert wrong_term.status_code == 400

    # Due date before issue date.
    bad_dates = await create_invoice(
        client,
        base,
        structure["id"],
        issue_date=TODAY,
        due_date=TODAY - timedelta(days=1),
    )
    assert bad_dates.status_code == 400

    # Inactive fee structure.
    deactivated = await patch_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}",
        {"is_active": False},
    )
    assert deactivated.status_code == 200
    inactive = await create_invoice(client, base, structure["id"])
    assert inactive.status_code == 400

    # Student does not match the enrollment.
    other_student = await create_student(db_session)
    mismatch = await post_json(
        client,
        "/api/v1/invoices",
        {
            "student_id": str(other_student.id),
            "enrollment_id": str(base["enrollment"].id),
            "fee_structure_id": structure["id"],
            "issue_date": TODAY.isoformat(),
            "due_date": (TODAY + timedelta(days=10)).isoformat(),
        },
    )
    assert mismatch.status_code == 400

    # Withdrawn enrollment.
    await patch_json(
        client,
        f"/api/v1/fee-structures/{structure['id']}",
        {"is_active": True},
    )
    enrollment = await db_session.get(Enrollment, base["enrollment"].id)
    assert enrollment is not None
    enrollment.status = "WITHDRAWN"
    await db_session.flush()
    withdrawn = await create_invoice(client, base, structure["id"])
    assert withdrawn.status_code == 400


async def test_invoice_issue_void_and_adjustments(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")

    created = await create_invoice(client, base, structure["id"])
    assert created.status_code == 201, created.text
    invoice = created.json()

    issued = await post_json(client, f"/api/v1/invoices/{invoice['id']}/issue")
    assert issued.status_code == 200, issued.text
    issued_body = issued.json()
    assert issued_body["status"] == "ISSUED"
    assert issued_body["issued_by"] is not None
    assert issued_body["issued_at"] is not None

    issued_again = await post_json(client, f"/api/v1/invoices/{invoice['id']}/issue")
    assert issued_again.status_code == 409

    charge = await post_json(
        client,
        f"/api/v1/invoices/{invoice['id']}/adjustments",
        {
            "type": "ADDITIONAL_CHARGE",
            "amount": "500.00",
            "reason": "Transport",
        },
    )
    assert charge.status_code == 201, charge.text
    assert money(charge.json()["amount"]) == Decimal("500.00")

    read = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert money(read.json()["total_amount"]) == Decimal("5500.00")
    assert len(read.json()["adjustments"]) == 1

    too_big = await post_json(
        client,
        f"/api/v1/invoices/{invoice['id']}/adjustments",
        {"type": "CREDIT", "amount": "6000.00", "reason": "Too much"},
    )
    assert too_big.status_code == 400

    credit = await post_json(
        client,
        f"/api/v1/invoices/{invoice['id']}/adjustments",
        {"type": "CREDIT", "amount": "500.00", "reason": "Correction"},
    )
    assert credit.status_code == 201, credit.text
    read = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert money(read.json()["total_amount"]) == Decimal("5000.00")

    voided = await post_json(client, f"/api/v1/invoices/{invoice['id']}/void")
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "VOID"
    assert money(voided.json()["balance"]) == Decimal("0.00")

    void_again = await post_json(client, f"/api/v1/invoices/{invoice['id']}/void")
    assert void_again.status_code == 409

    adjust_void = await post_json(
        client,
        f"/api/v1/invoices/{invoice['id']}/adjustments",
        {"type": "ADDITIONAL_CHARGE", "amount": "100.00", "reason": "Late"},
    )
    assert adjust_void.status_code == 409

    issue_void = await post_json(client, f"/api/v1/invoices/{invoice['id']}/issue")
    assert issue_void.status_code == 409


async def test_invoice_overdue_status(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="3000.00")

    created = await create_invoice(
        client,
        base,
        structure["id"],
        issue_date=TODAY - timedelta(days=10),
        due_date=TODAY - timedelta(days=5),
    )
    assert created.status_code == 201, created.text
    invoice_id = created.json()["id"]

    issued = await post_json(client, f"/api/v1/invoices/{invoice_id}/issue")
    assert issued.status_code == 200
    assert issued.json()["status"] == "ISSUED"

    read = await client.get(f"/api/v1/invoices/{invoice_id}")
    assert read.status_code == 200
    assert read.json()["status"] == "OVERDUE"
    assert money(read.json()["balance"]) == Decimal("3000.00")


async def test_finance_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"])
    created = await create_invoice(client, base, structure["id"])
    invoice_id = created.json()["id"]

    await login_role(client, db_session, email="teacher@example.com", role="TEACHER")
    for url in (
        "/api/v1/fee-categories",
        "/api/v1/fee-structures",
        "/api/v1/fee-discounts",
        "/api/v1/invoices",
    ):
        forbidden = await client.get(url)
        assert forbidden.status_code == 403, url
    forbidden_issue = await post_json(client, f"/api/v1/invoices/{invoice_id}/issue")
    assert forbidden_issue.status_code == 403

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    assert (await client.get("/api/v1/invoices")).status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    accountant_read = await client.get("/api/v1/invoices")
    assert accountant_read.status_code == 200
    accountant_category = await create_category(client, "Transport")
    assert accountant_category["name"] == "Transport"
    issued = await post_json(client, f"/api/v1/invoices/{invoice_id}/issue")
    assert issued.status_code == 200, issued.text

    assert admin.id  # keep the fixture user used
    assert base["student"].id


# --- Payments -----------------------------------------------------------


async def create_method(
    client: AsyncClient,
    *,
    name: str = "Cash",
    code: str = "CASH",
) -> Any:
    response = await post_json(
        client,
        "/api/v1/payment-methods",
        {"name": name, "code": code},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def record_payment(
    client: AsyncClient,
    base: dict[str, Any],
    method_id: str,
    *,
    amount: str = "3000.00",
    reference: str = "PAY-001",
    student_id: str | None = None,
) -> Any:
    return await post_json(
        client,
        "/api/v1/payments",
        {
            "student_id": student_id or str(base["student"].id),
            "amount": amount,
            "payment_method_id": method_id,
            "transaction_reference": "SLIP-1",
            "payment_date": TODAY.isoformat(),
            "payment_reference": reference,
        },
    )


async def issue_invoice_for(
    client: AsyncClient,
    base: dict[str, Any],
    structure_id: str,
) -> dict[str, Any]:
    created = await create_invoice(client, base, structure_id)
    assert created.status_code == 201, created.text
    invoice = created.json()
    issued = await post_json(client, f"/api/v1/invoices/{invoice['id']}/issue")
    assert issued.status_code == 200, issued.text
    return issued.json()


async def test_payment_methods_and_payment_recording(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    method = await create_method(client)
    assert method["code"] == "CASH"
    assert method["is_active"] is True

    duplicate = await post_json(
        client,
        "/api/v1/payment-methods",
        {"name": "Cash again", "code": "cash"},
    )
    assert duplicate.status_code == 409

    blank = await post_json(
        client,
        "/api/v1/payment-methods",
        {"name": "   ", "code": "CASH2"},
    )
    assert blank.status_code == 400

    inactive_method = await create_method(client, name="Bank", code="BANK")
    deactivated = await patch_json(
        client,
        f"/api/v1/payment-methods/{inactive_method['id']}",
        {"is_active": False},
    )
    assert deactivated.status_code == 200

    recorded = await record_payment(client, base, method["id"])
    assert recorded.status_code == 201, recorded.text
    payment = recorded.json()
    assert payment["status"] == "COMPLETED"
    assert payment["payment_reference"] == "PAY-001"
    assert payment["transaction_reference"] == "SLIP-1"
    assert payment["receipt_number"].startswith(f"RCP-{TODAY.year}-")
    assert payment["receipt_issued_at"] is not None
    assert payment["recorded_by"] is not None
    assert money(payment["amount"]) == Decimal("3000.00")
    assert money(payment["unallocated_amount"]) == Decimal("3000.00")
    assert payment["allocations"] == []

    duplicate_ref = await record_payment(
        client,
        base,
        method["id"],
        reference="pay-001",
    )
    assert duplicate_ref.status_code == 409

    zero = await record_payment(client, base, method["id"], amount="0.00")
    assert zero.status_code == 422

    inactive = await record_payment(
        client,
        base,
        inactive_method["id"],
        reference="PAY-002",
    )
    assert inactive.status_code == 400

    missing_student = await record_payment(
        client,
        base,
        method["id"],
        reference="PAY-003",
        student_id=str(uuid4()),
    )
    assert missing_student.status_code == 404

    transactions = (
        (await db_session.execute(select(PaymentTransaction))).scalars().all()
    )
    assert len(transactions) == 1
    assert transactions[0].provider == "MANUAL"
    assert transactions[0].payment_id is not None
    assert transactions[0].idempotency_key.startswith("manual-payment:")

    listed = await client.get(
        "/api/v1/payments",
        params={"student_id": str(base["student"].id), "status": "COMPLETED"},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    read = await client.get(f"/api/v1/payments/{payment['id']}")
    assert read.status_code == 200
    assert read.json()["receipt_number"] == payment["receipt_number"]


async def test_payment_allocations_across_invoices(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    method = await create_method(client)

    invoice_one = await issue_invoice_for(client, base, structure["id"])
    invoice_two = await issue_invoice_for(client, base, structure["id"])

    payment = await record_payment(
        client,
        base,
        method["id"],
        amount="8000.00",
        reference="PAY-ALLOC-1",
    )
    assert payment.status_code == 201, payment.text
    payment_id = payment.json()["id"]

    first = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice_one["id"], "amount": "2000.00"},
    )
    assert first.status_code == 201, first.text
    assert money(first.json()["amount_allocated"]) == Decimal("2000.00")

    read_one = await client.get(f"/api/v1/invoices/{invoice_one['id']}")
    assert read_one.json()["status"] == "PARTIALLY_PAID"
    assert money(read_one.json()["balance"]) == Decimal("3000.00")

    second = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice_one["id"], "amount": "3000.00"},
    )
    assert second.status_code == 201, second.text
    read_one = await client.get(f"/api/v1/invoices/{invoice_one['id']}")
    assert read_one.json()["status"] == "PAID"
    assert money(read_one.json()["balance"]) == Decimal("0.00")

    third = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "3000.00"},
    )
    assert third.status_code == 201, third.text
    read_two = await client.get(f"/api/v1/invoices/{invoice_two['id']}")
    assert read_two.json()["status"] == "PARTIALLY_PAID"
    assert money(read_two.json()["balance"]) == Decimal("2000.00")

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert len(read_payment.json()["allocations"]) == 3
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("0.00")

    over = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "1.00"},
    )
    assert over.status_code == 400

    payment_two = await record_payment(
        client,
        base,
        method["id"],
        amount="2000.00",
        reference="PAY-ALLOC-2",
    )
    assert payment_two.status_code == 201, payment_two.text
    final = await post_json(
        client,
        f"/api/v1/payments/{payment_two.json()['id']}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "2000.00"},
    )
    assert final.status_code == 201, final.text
    read_two = await client.get(f"/api/v1/invoices/{invoice_two['id']}")
    assert read_two.json()["status"] == "PAID"
    assert money(read_two.json()["balance"]) == Decimal("0.00")

    listed = await client.get(
        "/api/v1/payments",
        params={"student_id": str(base["student"].id)},
    )
    assert len(listed.json()) == 2


async def test_payment_allocation_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    method = await create_method(client)

    draft = await create_invoice(client, base, structure["id"])
    assert draft.status_code == 201, draft.text
    draft_id = draft.json()["id"]

    payment = await record_payment(
        client,
        base,
        method["id"],
        amount="10000.00",
        reference="PAY-VALID-1",
    )
    assert payment.status_code == 201, payment.text
    payment_id = payment.json()["id"]

    draft_alloc = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": draft_id, "amount": "1000.00"},
    )
    assert draft_alloc.status_code == 409

    issued = await post_json(client, f"/api/v1/invoices/{draft_id}/issue")
    assert issued.status_code == 200

    other_student = await create_student(db_session)
    other_payment = await record_payment(
        client,
        base,
        method["id"],
        amount="5000.00",
        reference="PAY-OTHER-1",
        student_id=str(other_student.id),
    )
    assert other_payment.status_code == 201, other_payment.text
    other_alloc = await post_json(
        client,
        f"/api/v1/payments/{other_payment.json()['id']}/allocations",
        {"invoice_id": draft_id, "amount": "1000.00"},
    )
    assert other_alloc.status_code == 400

    over_invoice = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": draft_id, "amount": "6000.00"},
    )
    assert over_invoice.status_code == 400

    invoice_two = await issue_invoice_for(client, base, structure["id"])
    small_payment = await record_payment(
        client,
        base,
        method["id"],
        amount="1000.00",
        reference="PAY-VALID-2",
    )
    assert small_payment.status_code == 201, small_payment.text
    over_payment = await post_json(
        client,
        f"/api/v1/payments/{small_payment.json()['id']}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "2000.00"},
    )
    assert over_payment.status_code == 400

    pending = await record_payment(
        client,
        base,
        method["id"],
        amount="1000.00",
        reference="PAY-VALID-3",
    )
    assert pending.status_code == 201, pending.text
    pending_row = await db_session.get(Payment, pending.json()["id"])
    assert pending_row is not None
    pending_row.status = "PENDING"
    await db_session.flush()
    pending_alloc = await post_json(
        client,
        f"/api/v1/payments/{pending_row.id}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "500.00"},
    )
    assert pending_alloc.status_code == 409

    partial = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": draft_id, "amount": "2000.00"},
    )
    assert partial.status_code == 201, partial.text

    too_much_credit = await post_json(
        client,
        f"/api/v1/invoices/{draft_id}/adjustments",
        {"type": "CREDIT", "amount": "4000.00", "reason": "Too much credit"},
    )
    assert too_much_credit.status_code == 400

    credit = await post_json(
        client,
        f"/api/v1/invoices/{draft_id}/adjustments",
        {"type": "CREDIT", "amount": "1000.00", "reason": "Valid credit"},
    )
    assert credit.status_code == 201, credit.text
    read = await client.get(f"/api/v1/invoices/{draft_id}")
    assert read.json()["status"] == "PARTIALLY_PAID"
    assert money(read.json()["total_amount"]) == Decimal("4000.00")
    assert money(read.json()["balance"]) == Decimal("2000.00")

    void_partial = await post_json(client, f"/api/v1/invoices/{draft_id}/void")
    assert void_partial.status_code == 409

    full_payment = await record_payment(
        client,
        base,
        method["id"],
        amount="5000.00",
        reference="PAY-VALID-4",
    )
    assert full_payment.status_code == 201, full_payment.text
    paid_alloc = await post_json(
        client,
        f"/api/v1/payments/{full_payment.json()['id']}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "5000.00"},
    )
    assert paid_alloc.status_code == 201, paid_alloc.text
    paid_again = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice_two["id"], "amount": "1.00"},
    )
    assert paid_again.status_code == 409
    void_paid = await post_json(client, f"/api/v1/invoices/{invoice_two['id']}/void")
    assert void_paid.status_code == 409

    void_invoice = await issue_invoice_for(client, base, structure["id"])
    voided = await post_json(
        client,
        f"/api/v1/invoices/{void_invoice['id']}/void",
    )
    assert voided.status_code == 200
    allocate_void = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": void_invoice["id"], "amount": "100.00"},
    )
    assert allocate_void.status_code == 409


async def test_payment_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="4000.00")
    invoice = await issue_invoice_for(client, base, structure["id"])
    method = await create_method(client)

    await login_role(client, db_session, email="teacher@example.com", role="TEACHER")
    for url in ("/api/v1/payment-methods", "/api/v1/payments"):
        assert (await client.get(url)).status_code == 403
    teacher_record = await record_payment(
        client,
        base,
        method["id"],
        reference="PAY-TEACHER-1",
    )
    assert teacher_record.status_code == 403

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    assert (await client.get("/api/v1/payments")).status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    accountant_method = await create_method(client, name="Mobile", code="MOBILE")
    assert accountant_method["code"] == "MOBILE"
    accountant_payment = await record_payment(
        client,
        base,
        method["id"],
        amount="1500.00",
        reference="PAY-ACC-1",
    )
    assert accountant_payment.status_code == 201, accountant_payment.text
    allocated = await post_json(
        client,
        f"/api/v1/payments/{accountant_payment.json()['id']}/allocations",
        {"invoice_id": invoice["id"], "amount": "1500.00"},
    )
    assert allocated.status_code == 201, allocated.text


# --- Refunds and reversals ----------------------------------------------


async def setup_paid_invoice(
    client: AsyncClient,
    base: dict[str, Any],
    *,
    amount: str = "5000.00",
) -> dict[str, Any]:
    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount=amount)
    invoice = await issue_invoice_for(client, base, structure["id"])
    method = await create_method(client)
    payment = await record_payment(
        client,
        base,
        method["id"],
        amount=amount,
        reference=f"PAY-{uuid4().hex[:8]}",
    )
    assert payment.status_code == 201, payment.text
    payment_id = payment.json()["id"]
    allocation = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice["id"], "amount": amount},
    )
    assert allocation.status_code == 201, allocation.text
    return {
        "invoice": invoice,
        "method": method,
        "payment_id": payment_id,
        "allocation_id": allocation.json()["id"],
    }


async def request_refund(
    client: AsyncClient,
    payment_id: str,
    *,
    amount: str,
    reason: str = "Overpayment",
) -> Any:
    return await post_json(
        client,
        f"/api/v1/payments/{payment_id}/refunds",
        {"amount": amount, "reason": reason},
    )


async def test_refund_workflow_and_limits(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)
    scenario = await setup_paid_invoice(client, base, amount="5000.00")
    payment_id = scenario["payment_id"]
    invoice_id = scenario["invoice"]["id"]

    first = await request_refund(client, payment_id, amount="2000.00")
    assert first.status_code == 201, first.text
    refund_one = first.json()
    assert refund_one["status"] == "PENDING"
    assert refund_one["refund_reference"].startswith(f"RFD-{TODAY.year}-")
    assert refund_one["approved_by"] is None
    assert refund_one["processed_by"] is None

    too_much = await request_refund(client, payment_id, amount="4000.00")
    assert too_much.status_code == 400

    second = await request_refund(client, payment_id, amount="3000.00")
    assert second.status_code == 201, second.text
    refund_two = second.json()

    no_room = await request_refund(client, payment_id, amount="1.00")
    assert no_room.status_code == 400

    own_review = await post_json(
        client,
        f"/api/v1/refunds/{refund_one['id']}/review",
        {"approve": True},
    )
    assert own_review.status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    approved = await post_json(
        client,
        f"/api/v1/refunds/{refund_one['id']}/review",
        {"approve": True},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["approved_by"] is not None

    processed = await post_json(
        client,
        f"/api/v1/refunds/{refund_one['id']}/process",
    )
    assert processed.status_code == 200, processed.text
    done = processed.json()
    assert done["status"] == "COMPLETED"
    assert done["processed_by"] is not None
    assert done["processed_at"] is not None
    assert len(done["allocations"]) == 1
    assert money(done["allocations"][0]["amount"]) == Decimal("2000.00")
    assert done["allocations"][0]["payment_allocation_id"] == scenario["allocation_id"]

    read_invoice = await client.get(f"/api/v1/invoices/{invoice_id}")
    assert read_invoice.json()["status"] == "PARTIALLY_PAID"
    assert money(read_invoice.json()["balance"]) == Decimal("2000.00")

    processed_again = await post_json(
        client,
        f"/api/v1/refunds/{refund_one['id']}/process",
    )
    assert processed_again.status_code == 409
    review_done = await post_json(
        client,
        f"/api/v1/refunds/{refund_one['id']}/review",
        {"approve": True},
    )
    assert review_done.status_code == 409

    rejected = await post_json(
        client,
        f"/api/v1/refunds/{refund_two['id']}/review",
        {"approve": False},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"
    reject_process = await post_json(
        client,
        f"/api/v1/refunds/{refund_two['id']}/process",
    )
    assert reject_process.status_code == 409

    await login_existing_admin(client)
    third = await request_refund(client, payment_id, amount="3000.00")
    assert third.status_code == 201, third.text
    refund_three = third.json()

    await login_existing_account(client, email="accountant@example.com")
    approved_three = await post_json(
        client,
        f"/api/v1/refunds/{refund_three['id']}/review",
        {"approve": True},
    )
    assert approved_three.status_code == 200, approved_three.text
    processed_three = await post_json(
        client,
        f"/api/v1/refunds/{refund_three['id']}/process",
    )
    assert processed_three.status_code == 200, processed_three.text
    assert len(processed_three.json()["allocations"]) == 1
    assert money(processed_three.json()["allocations"][0]["amount"]) == Decimal(
        "3000.00",
    )

    read_invoice = await client.get(f"/api/v1/invoices/{invoice_id}")
    assert read_invoice.json()["status"] == "ISSUED"
    assert money(read_invoice.json()["balance"]) == Decimal("5000.00")

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert len(read_payment.json()["allocations"]) == 1
    assert money(read_payment.json()["allocations"][0]["amount_allocated"]) == Decimal(
        "5000.00",
    )
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("0.00")

    completed = await client.get("/api/v1/refunds", params={"status": "COMPLETED"})
    assert completed.status_code == 200
    assert len(completed.json()) == 2
    listed = await client.get("/api/v1/refunds", params={"payment_id": payment_id})
    assert len(listed.json()) == 3


async def test_refund_unallocated_funds(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    invoice = await issue_invoice_for(client, base, structure["id"])
    method = await create_method(client)
    payment = await record_payment(
        client,
        base,
        method["id"],
        amount="5000.00",
        reference=f"PAY-{uuid4().hex[:8]}",
    )
    payment_id = payment.json()["id"]
    allocation = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice["id"], "amount": "2000.00"},
    )
    assert allocation.status_code == 201, allocation.text

    refund = await request_refund(client, payment_id, amount="4000.00")
    assert refund.status_code == 201, refund.text
    refund_id = refund.json()["id"]

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    assert (
        await post_json(
            client,
            f"/api/v1/refunds/{refund_id}/review",
            {"approve": True},
        )
    ).status_code == 200
    processed = await post_json(client, f"/api/v1/refunds/{refund_id}/process")
    assert processed.status_code == 200, processed.text
    allocations = processed.json()["allocations"]
    assert len(allocations) == 1
    assert money(allocations[0]["amount"]) == Decimal("2000.00")

    read_invoice = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert read_invoice.json()["status"] == "ISSUED"
    assert money(read_invoice.json()["balance"]) == Decimal("5000.00")

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert len(read_payment.json()["allocations"]) == 1
    assert money(read_payment.json()["allocations"][0]["amount_allocated"]) == Decimal(
        "2000.00",
    )
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("1000.00")

    await login_existing_admin(client)
    too_much = await request_refund(client, payment_id, amount="2000.00")
    assert too_much.status_code == 400
    last = await request_refund(client, payment_id, amount="1000.00")
    assert last.status_code == 201, last.text


async def test_reversal_workflow_and_limits(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)
    scenario = await setup_paid_invoice(client, base, amount="5000.00")
    payment_id = scenario["payment_id"]
    invoice_id = scenario["invoice"]["id"]
    allocation_id = scenario["allocation_id"]

    created = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Cheque bounced"},
    )
    assert created.status_code == 201, created.text
    adjustment_request = created.json()
    assert adjustment_request["status"] == "PENDING"

    duplicate = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Again"},
    )
    assert duplicate.status_code == 409

    own_review = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{adjustment_request['id']}/review",
        {"approve": True},
    )
    assert own_review.status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    approved = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{adjustment_request['id']}/review",
        {"approve": True, "review_comment": "Checked with bank"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["reviewed_by"] is not None
    assert approved.json()["reviewed_at"] is not None
    assert approved.json()["review_comment"] == "Checked with bank"

    correction = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "CORRECTION", "reason": "Fix reference"},
    )
    assert correction.status_code == 201, correction.text
    await login_existing_admin(client)
    correction_review = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{correction.json()['id']}/review",
        {"approve": True},
    )
    assert correction_review.status_code == 200, correction_review.text
    correction_reversal = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{correction.json()['id']}/reversal",
        {"amount": "100.00"},
    )
    assert correction_reversal.status_code == 400

    reversal = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{adjustment_request['id']}/reversal",
        {"amount": "2000.00"},
    )
    assert reversal.status_code == 201, reversal.text
    reversal_body = reversal.json()
    assert money(reversal_body["amount"]) == Decimal("2000.00")
    assert reversal_body["reason"] == "Cheque bounced"
    assert reversal_body["processed_by"] is not None
    assert len(reversal_body["allocations"]) == 1
    assert money(reversal_body["allocations"][0]["amount"]) == Decimal("2000.00")
    assert reversal_body["allocations"][0]["payment_allocation_id"] == allocation_id

    again = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{adjustment_request['id']}/reversal",
        {"amount": "100.00"},
    )
    assert again.status_code == 409

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert read_payment.json()["status"] == "PARTIALLY_REVERSED"
    assert len(read_payment.json()["allocations"]) == 1
    assert money(read_payment.json()["allocations"][0]["amount_allocated"]) == Decimal(
        "5000.00",
    )
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("0.00")

    read_invoice = await client.get(f"/api/v1/invoices/{invoice_id}")
    assert read_invoice.json()["status"] == "PARTIALLY_PAID"
    assert money(read_invoice.json()["balance"]) == Decimal("2000.00")

    second_request = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Second bounce"},
    )
    assert second_request.status_code == 201, second_request.text
    await login_existing_account(client, email="accountant@example.com")
    assert (
        await post_json(
            client,
            f"/api/v1/payment-adjustment-requests/{second_request.json()['id']}/review",
            {"approve": True},
        )
    ).status_code == 200
    too_much = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{second_request.json()['id']}/reversal",
        {"amount": "4000.00"},
    )
    assert too_much.status_code == 400
    final = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{second_request.json()['id']}/reversal",
        {"amount": "3000.00"},
    )
    assert final.status_code == 201, final.text

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert read_payment.json()["status"] == "REVERSED"
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("0.00")
    read_invoice = await client.get(f"/api/v1/invoices/{invoice_id}")
    assert read_invoice.json()["status"] == "ISSUED"
    assert money(read_invoice.json()["balance"]) == Decimal("5000.00")

    refund_blocked = await request_refund(client, payment_id, amount="100.00")
    assert refund_blocked.status_code == 409
    request_blocked = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "No more"},
    )
    assert request_blocked.status_code == 409


async def test_refund_and_reversal_reconcile(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    invoice = await issue_invoice_for(client, base, structure["id"])
    method = await create_method(client)
    payment = await record_payment(
        client,
        base,
        method["id"],
        amount="3000.00",
        reference=f"PAY-{uuid4().hex[:8]}",
    )
    payment_id = payment.json()["id"]
    allocation = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice["id"], "amount": "1000.00"},
    )
    assert allocation.status_code == 201, allocation.text

    refund = await request_refund(client, payment_id, amount="2000.00")
    assert refund.status_code == 201, refund.text
    refund_id = refund.json()["id"]

    reversal_request = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Bank return"},
    )
    assert reversal_request.status_code == 201, reversal_request.text
    request_id = reversal_request.json()["id"]

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    assert (
        await post_json(
            client,
            f"/api/v1/payment-adjustment-requests/{request_id}/review",
            {"approve": True},
        )
    ).status_code == 200
    over = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/reversal",
        {"amount": "1500.00"},
    )
    assert over.status_code == 400
    reversal = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/reversal",
        {"amount": "1000.00"},
    )
    assert reversal.status_code == 201, reversal.text
    reversal_body = reversal.json()
    assert len(reversal_body["allocations"]) == 1
    assert money(reversal_body["allocations"][0]["amount"]) == Decimal("1000.00")

    assert (
        await post_json(
            client,
            f"/api/v1/refunds/{refund_id}/review",
            {"approve": True},
        )
    ).status_code == 200
    processed = await post_json(client, f"/api/v1/refunds/{refund_id}/process")
    assert processed.status_code == 200, processed.text
    assert processed.json()["allocations"] == []

    read_invoice = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert read_invoice.json()["status"] == "ISSUED"
    assert money(read_invoice.json()["balance"]) == Decimal("5000.00")

    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert len(read_payment.json()["allocations"]) == 1
    assert money(read_payment.json()["allocations"][0]["amount_allocated"]) == Decimal(
        "1000.00",
    )
    assert money(read_payment.json()["unallocated_amount"]) == Decimal("0.00")


async def test_refund_and_reversal_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)
    scenario = await setup_paid_invoice(client, base, amount="4000.00")
    payment_id = scenario["payment_id"]

    await login_role(client, db_session, email="teacher@example.com", role="TEACHER")
    assert (await client.get("/api/v1/refunds")).status_code == 403
    assert (await client.get("/api/v1/payment-adjustment-requests")).status_code == 403
    teacher_refund = await request_refund(client, payment_id, amount="1000.00")
    assert teacher_refund.status_code == 403
    teacher_request = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "No"},
    )
    assert teacher_request.status_code == 403

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    assert (await client.get("/api/v1/refunds")).status_code == 403

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    refund = await request_refund(client, payment_id, amount="1000.00")
    assert refund.status_code == 201, refund.text
    refund_id = refund.json()["id"]
    own_review = await post_json(
        client,
        f"/api/v1/refunds/{refund_id}/review",
        {"approve": True},
    )
    assert own_review.status_code == 403

    await login_existing_admin(client)
    approved = await post_json(
        client,
        f"/api/v1/refunds/{refund_id}/review",
        {"approve": True},
    )
    assert approved.status_code == 200, approved.text
    processed = await post_json(client, f"/api/v1/refunds/{refund_id}/process")
    assert processed.status_code == 200, processed.text

    await login_existing_account(client, email="accountant@example.com")
    adjustment_request = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Wrong entry"},
    )
    assert adjustment_request.status_code == 201, adjustment_request.text
    request_id = adjustment_request.json()["id"]

    await login_existing_admin(client)
    reviewed = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/review",
        {"approve": True},
    )
    assert reviewed.status_code == 200, reviewed.text
    reversal = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/reversal",
        {"amount": "1000.00"},
    )
    assert reversal.status_code == 201, reversal.text


# --- Financial reports and tests ----------------------------------------


async def test_financial_reports_and_reconciliation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    base = await setup_finance_base(db_session)
    student_id = str(base["student"].id)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    invoice = await issue_invoice_for(client, base, structure["id"])

    cash = await create_method(client)
    bank = await create_method(client, name="Bank", code="BANK")

    payment_one = await record_payment(
        client,
        base,
        cash["id"],
        amount="3000.00",
        reference=f"PAY-R1-{uuid4().hex[:6]}",
    )
    assert payment_one.status_code == 201, payment_one.text
    payment_one_id = payment_one.json()["id"]
    payment_one_ref = payment_one.json()["payment_reference"]
    allocation_one = await post_json(
        client,
        f"/api/v1/payments/{payment_one_id}/allocations",
        {"invoice_id": invoice["id"], "amount": "3000.00"},
    )
    assert allocation_one.status_code == 201, allocation_one.text

    payment_two = await record_payment(
        client,
        base,
        bank["id"],
        amount="2500.00",
        reference=f"PAY-R2-{uuid4().hex[:6]}",
    )
    assert payment_two.status_code == 201, payment_two.text
    payment_two_id = payment_two.json()["id"]
    payment_two_ref = payment_two.json()["payment_reference"]
    allocation_two = await post_json(
        client,
        f"/api/v1/payments/{payment_two_id}/allocations",
        {"invoice_id": invoice["id"], "amount": "2000.00"},
    )
    assert allocation_two.status_code == 201, allocation_two.text

    refund = await request_refund(client, payment_two_id, amount="500.00")
    assert refund.status_code == 201, refund.text
    refund_id = refund.json()["id"]

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    assert (
        await post_json(
            client,
            f"/api/v1/refunds/{refund_id}/review",
            {"approve": True},
        )
    ).status_code == 200
    processed_refund = await post_json(
        client,
        f"/api/v1/refunds/{refund_id}/process",
    )
    assert processed_refund.status_code == 200, processed_refund.text

    reversal_request = await post_json(
        client,
        f"/api/v1/payments/{payment_one_id}/adjustment-requests",
        {"request_type": "REVERSAL", "reason": "Bank return"},
    )
    assert reversal_request.status_code == 201, reversal_request.text
    request_id = reversal_request.json()["id"]

    await login_existing_admin(client)
    reviewed = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/review",
        {"approve": True},
    )
    assert reviewed.status_code == 200, reviewed.text
    reversal = await post_json(
        client,
        f"/api/v1/payment-adjustment-requests/{request_id}/reversal",
        {"amount": "500.00"},
    )
    assert reversal.status_code == 201, reversal.text

    balances = await client.get(
        "/api/v1/reports/financial/student-balances",
        params={"academic_year_id": str(base["year"].id)},
    )
    assert balances.status_code == 200, balances.text
    balance_body = balances.json()
    assert balance_body["academic_year_id"] == str(base["year"].id)
    assert len(balance_body["items"]) == 1
    student_balance = balance_body["items"][0]
    assert student_balance["student_id"] == student_id
    assert student_balance["full_name"] == "Amina Otieno"
    assert student_balance["invoice_count"] == 1
    assert money(student_balance["total_invoiced"]) == Decimal("5000.00")
    assert money(student_balance["total_paid"]) == Decimal("4000.00")
    assert money(student_balance["total_balance"]) == Decimal("1000.00")
    assert money(balance_body["total_invoiced"]) == Decimal("5000.00")
    assert money(balance_body["total_paid"]) == Decimal("4000.00")
    assert money(balance_body["total_balance"]) == Decimal("1000.00")

    statements = await client.get(
        "/api/v1/reports/financial/invoice-statements",
        params={"student_id": student_id},
    )
    assert statements.status_code == 200, statements.text
    statement_items = statements.json()["items"]
    assert len(statement_items) == 1
    statement = statement_items[0]
    assert statement["student_id"] == student_id
    assert len(statement["invoices"]) == 1
    invoice_line = statement["invoices"][0]
    assert invoice_line["invoice_id"] == invoice["id"]
    assert invoice_line["status"] == "PARTIALLY_PAID"
    assert money(invoice_line["total_amount"]) == Decimal("5000.00")
    assert money(invoice_line["net_paid"]) == Decimal("4000.00")
    assert money(invoice_line["balance"]) == Decimal("1000.00")
    allocation_map = {
        row["payment_reference"]: row for row in invoice_line["allocations"]
    }
    assert len(allocation_map) == 2
    first_line = allocation_map[payment_one_ref]
    assert money(first_line["amount_allocated"]) == Decimal("3000.00")
    assert money(first_line["refunded_amount"]) == Decimal("0.00")
    assert money(first_line["reversed_amount"]) == Decimal("500.00")
    assert money(first_line["net_amount"]) == Decimal("2500.00")
    second_line = allocation_map[payment_two_ref]
    assert money(second_line["amount_allocated"]) == Decimal("2000.00")
    assert money(second_line["refunded_amount"]) == Decimal("500.00")
    assert money(second_line["reversed_amount"]) == Decimal("0.00")
    assert money(second_line["net_amount"]) == Decimal("1500.00")
    assert money(statement["total_paid"]) == Decimal("4000.00")
    assert money(statement["total_balance"]) == Decimal("1000.00")

    outstanding = await client.get(
        "/api/v1/reports/financial/outstanding-balances",
        params={"student_id": student_id},
    )
    assert outstanding.status_code == 200, outstanding.text
    outstanding_body = outstanding.json()
    assert len(outstanding_body["items"]) == 1
    outstanding_line = outstanding_body["items"][0]
    assert outstanding_line["invoice_id"] == invoice["id"]
    assert outstanding_line["student_id"] == student_id
    assert outstanding_line["admission_number"] == base["student"].admission_number
    assert outstanding_line["full_name"] == "Amina Otieno"
    assert money(outstanding_line["net_paid"]) == Decimal("4000.00")
    assert money(outstanding_line["balance"]) == Decimal("1000.00")
    assert outstanding_line["days_overdue"] >= 0
    assert money(outstanding_body["total_outstanding"]) == Decimal("1000.00")

    collections = await client.get(
        "/api/v1/reports/financial/collections",
        params={"date_from": TODAY.isoformat(), "date_to": TODAY.isoformat()},
    )
    assert collections.status_code == 200, collections.text
    collections_body = collections.json()
    assert money(collections_body["total_payments"]) == Decimal("5500.00")
    assert money(collections_body["total_refunds"]) == Decimal("500.00")
    assert money(collections_body["total_reversals"]) == Decimal("500.00")
    assert money(collections_body["net_collected"]) == Decimal("4500.00")
    methods = {row["method_code"]: row for row in collections_body["by_method"]}
    assert set(methods) == {"CASH", "BANK"}
    assert money(methods["CASH"]["total_payments"]) == Decimal("3000.00")
    assert money(methods["CASH"]["total_reversals"]) == Decimal("500.00")
    assert money(methods["CASH"]["net_collected"]) == Decimal("2500.00")
    assert money(methods["BANK"]["total_payments"]) == Decimal("2500.00")
    assert money(methods["BANK"]["total_refunds"]) == Decimal("500.00")
    assert money(methods["BANK"]["net_collected"]) == Decimal("2000.00")

    empty = await client.get(
        "/api/v1/reports/financial/collections",
        params={
            "date_from": (TODAY - timedelta(days=30)).isoformat(),
            "date_to": (TODAY - timedelta(days=20)).isoformat(),
        },
    )
    assert empty.status_code == 200, empty.text
    assert money(empty.json()["net_collected"]) == Decimal("0.00")
    assert empty.json()["by_method"] == []

    bad_range = await client.get(
        "/api/v1/reports/financial/collections",
        params={
            "date_from": TODAY.isoformat(),
            "date_to": (TODAY - timedelta(days=1)).isoformat(),
        },
    )
    assert bad_range.status_code == 400

    reconciliation = await client.get(
        "/api/v1/reports/financial/payment-reconciliation",
        params={"student_id": student_id},
    )
    assert reconciliation.status_code == 200, reconciliation.text
    rec_body = reconciliation.json()
    assert len(rec_body["items"]) == 2
    rec_map = {row["payment_reference"]: row for row in rec_body["items"]}
    rec_one = rec_map[payment_one_ref]
    assert rec_one["balanced"] is True
    assert money(rec_one["amount"]) == Decimal("3000.00")
    assert money(rec_one["total_allocated"]) == Decimal("3000.00")
    assert money(rec_one["reversal_allocations"]) == Decimal("500.00")
    assert money(rec_one["net_allocated"]) == Decimal("2500.00")
    assert money(rec_one["reversals_total"]) == Decimal("500.00")
    assert money(rec_one["unallocated_amount"]) == Decimal("0.00")
    rec_two = rec_map[payment_two_ref]
    assert rec_two["balanced"] is True
    assert money(rec_two["amount"]) == Decimal("2500.00")
    assert money(rec_two["total_allocated"]) == Decimal("2000.00")
    assert money(rec_two["refund_allocations"]) == Decimal("500.00")
    assert money(rec_two["net_allocated"]) == Decimal("1500.00")
    assert money(rec_two["refunds_total"]) == Decimal("500.00")
    assert money(rec_two["unallocated_amount"]) == Decimal("500.00")
    summary = rec_body["summary"]
    assert summary["payments_checked"] == 2
    assert summary["balanced_payments"] == 2
    assert summary["unbalanced_payments"] == 0
    assert money(summary["total_payments"]) == Decimal("5500.00")
    assert money(summary["net_allocated_total"]) == Decimal("4000.00")
    assert money(summary["refunds_total"]) == Decimal("500.00")
    assert money(summary["reversals_total"]) == Decimal("500.00")
    assert money(summary["unallocated_total"]) == Decimal("500.00")


async def test_financial_reports_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    paths = [
        "/api/v1/reports/financial/student-balances",
        "/api/v1/reports/financial/invoice-statements",
        "/api/v1/reports/financial/collections",
        "/api/v1/reports/financial/outstanding-balances",
        "/api/v1/reports/financial/payment-reconciliation",
    ]

    for role in ("TEACHER", "HEAD_TEACHER", "RECEPTIONIST"):
        await login_role(
            client,
            db_session,
            email=f"{role.lower()}@example.com",
            role=role,
        )
        for path in paths:
            response = await client.get(path)
            assert response.status_code == 403, (role, path, response.text)

    await login_role(
        client,
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    for path in paths:
        response = await client.get(path)
        assert response.status_code == 200, (path, response.text)


async def test_transaction_rollback(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)
    base = await setup_finance_base(db_session)

    category = await create_category(client)
    structure = await create_structure(client, base)
    await add_item(client, structure["id"], category["id"], amount="5000.00")
    invoice = await issue_invoice_for(client, base, structure["id"])
    method = await create_method(client)
    payment = await record_payment(
        client,
        base,
        method["id"],
        amount="3000.00",
        reference=f"PAY-RB-{uuid4().hex[:8]}",
    )
    assert payment.status_code == 201, payment.text
    payment_id = UUID(payment.json()["id"])
    invoice_id = UUID(invoice["id"])
    first = await post_json(
        client,
        f"/api/v1/payments/{payment_id}/allocations",
        {"invoice_id": invoice["id"], "amount": "2000.00"},
    )
    assert first.status_code == 201, first.text

    await finance_service.allocate_payment(
        db_session,
        payment_id,
        invoice_id=invoice_id,
        amount=Decimal("1000.00"),
        actor=admin,
    )
    await db_session.flush()
    in_transaction = list(
        (
            await db_session.execute(
                select(PaymentAllocation).where(
                    PaymentAllocation.payment_id == payment_id,
                )
            )
        ).scalars()
    )
    assert len(in_transaction) == 2

    await db_session.rollback()

    after_rollback = list(
        (
            await db_session.execute(
                select(PaymentAllocation).where(
                    PaymentAllocation.payment_id == payment_id,
                )
            )
        ).scalars()
    )
    assert len(after_rollback) == 1
    assert money(after_rollback[0].amount_allocated) == Decimal("2000.00")

    read_invoice = await client.get(f"/api/v1/invoices/{invoice['id']}")
    assert read_invoice.status_code == 200
    assert read_invoice.json()["status"] == "PARTIALLY_PAID"
    assert money(read_invoice.json()["balance"]) == Decimal("3000.00")
    read_payment = await client.get(f"/api/v1/payments/{payment_id}")
    assert len(read_payment.json()["allocations"]) == 1

    try:
        await finance_service.allocate_payment(
            db_session,
            payment_id,
            invoice_id=invoice_id,
            amount=Decimal("5000.00"),
            actor=admin,
        )
    except BadRequestError:
        await db_session.rollback()
    else:
        raise AssertionError("The over-allocation should fail.")

    still_one = list(
        (
            await db_session.execute(
                select(PaymentAllocation).where(
                    PaymentAllocation.payment_id == payment_id,
                )
            )
        ).scalars()
    )
    assert len(still_one) == 1


async def test_concurrent_allocations(test_engine: Any) -> None:
    ids: dict[str, Any] = {}
    try:
        async with AsyncSession(test_engine, expire_on_commit=False) as setup:
            await seed_identity(setup)
            user = await identity_service.create_user(
                setup,
                email=f"conc-{uuid4().hex[:8]}@example.com",
                password=PASSWORD,
                role_name="ACCOUNTANT",
            )
            year = AcademicYear(
                name=f"CONC-{uuid4().hex[:8]}",
                start_date=YEAR_START,
                end_date=YEAR_END,
                status="ACTIVE",
                is_current=False,
            )
            person = Person(first_name="Concurrent", last_name="Student")
            setup.add_all([year, person])
            await setup.flush()
            student = Student(
                person_id=person.id,
                admission_number=f"ADM-C-{uuid4().hex[:8]}",
                admission_date=YEAR_START,
                status="ACTIVE",
            )
            setup.add(student)
            await setup.flush()
            enrollment = Enrollment(
                student_id=student.id,
                academic_year_id=year.id,
                enrollment_date=YEAR_START,
                status="ENROLLED",
            )
            setup.add(enrollment)
            await setup.flush()
            invoice = Invoice(
                student_id=student.id,
                enrollment_id=enrollment.id,
                academic_year_id=year.id,
                academic_term_id=None,
                invoice_number=f"INV-C-{uuid4().hex[:10]}",
                issue_date=TODAY,
                due_date=TODAY + timedelta(days=30),
                total_amount=Decimal("5000.00"),
                status="ISSUED",
                issued_at=datetime.now(UTC),
            )
            setup.add(invoice)
            method = PaymentMethod(
                name="Concurrent Method",
                code=f"CONC-{uuid4().hex[:6]}",
            )
            setup.add(method)
            await setup.flush()
            payment = Payment(
                student_id=student.id,
                payment_reference=f"PAY-C-{uuid4().hex[:10]}",
                amount=Decimal("5000.00"),
                payment_method_id=method.id,
                payment_date=TODAY,
                recorded_by=user.id,
                status="COMPLETED",
            )
            setup.add(payment)
            await setup.commit()

            ids = {
                "year_id": year.id,
                "person_id": person.id,
                "student_id": student.id,
                "enrollment_id": enrollment.id,
                "invoice_id": invoice.id,
                "method_id": method.id,
                "payment_id": payment.id,
                "user_id": user.id,
            }

        actor = SimpleNamespace(id=ids["user_id"])

        async def attempt_allocate() -> str:
            async with AsyncSession(test_engine, expire_on_commit=False) as session:
                try:
                    await finance_service.allocate_payment(
                        session,
                        ids["payment_id"],
                        invoice_id=ids["invoice_id"],
                        amount=Decimal("5000.00"),
                        actor=actor,
                    )
                    await session.commit()
                    return "ok"
                except (BadRequestError, ConflictError):
                    await session.rollback()
                    return "rejected"

        results = await asyncio.gather(attempt_allocate(), attempt_allocate())
        assert sorted(results) == ["ok", "rejected"]

        async with AsyncSession(test_engine, expire_on_commit=False) as check:
            allocation_total = await check.scalar(
                select(
                    func.coalesce(func.sum(PaymentAllocation.amount_allocated), 0),
                ).where(PaymentAllocation.payment_id == ids["payment_id"])
            )
            assert money(allocation_total) == Decimal("5000.00")
            invoice_row = await check.get(Invoice, ids["invoice_id"])
            assert invoice_row is not None
            assert invoice_row.status == "PAID"
    finally:
        if ids:
            async with AsyncSession(test_engine, expire_on_commit=False) as cleanup:
                await cleanup.execute(
                    delete(PaymentAllocation).where(
                        PaymentAllocation.payment_id == ids["payment_id"],
                    )
                )
                await cleanup.execute(
                    delete(Payment).where(Payment.id == ids["payment_id"]),
                )
                await cleanup.execute(
                    delete(PaymentMethod).where(
                        PaymentMethod.id == ids["method_id"],
                    )
                )
                await cleanup.execute(
                    delete(Invoice).where(Invoice.id == ids["invoice_id"]),
                )
                await cleanup.execute(
                    delete(Enrollment).where(
                        Enrollment.id == ids["enrollment_id"],
                    )
                )
                await cleanup.execute(
                    delete(Student).where(Student.id == ids["student_id"]),
                )
                await cleanup.execute(
                    delete(Person).where(Person.id == ids["person_id"]),
                )
                await cleanup.execute(
                    delete(AcademicYear).where(
                        AcademicYear.id == ids["year_id"],
                    )
                )
                await cleanup.commit()
