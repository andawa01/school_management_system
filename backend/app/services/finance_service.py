"""Fee configuration, discounts and invoice generation.

The caller commits the transaction. Invoice rows are locked for state
changes, so two requests cannot issue, void or adjust an invoice at the
same time. All money values use decimal arithmetic with two places.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.models.academics import (
    AcademicTerm,
    AcademicYear,
    ClassSection,
    GradeLevel,
)
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.finance import (
    FeeCategory,
    FeeDiscount,
    FeeStructure,
    FeeStructureItem,
    Invoice,
    InvoiceAdjustment,
    InvoiceItem,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentTransaction,
)
from app.models.identity import User
from app.models.people import Student

MONEY = Decimal("0.01")
ONE = Decimal("1.00")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")
MAX_MONEY = Decimal("10000000000")


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def _validate_money(value: Decimal, field_name: str = "Amount") -> Decimal:
    if value <= 0:
        raise BadRequestError(f"{field_name} must be greater than zero.")

    if value != _money(value):
        raise BadRequestError(f"{field_name} can have at most two decimal places.")

    if value >= MAX_MONEY:
        raise BadRequestError(f"{field_name} is too large.")

    return _money(value)


# --- Fee categories -----------------------------------------------------


async def get_fee_category(db: AsyncSession, category_id: uuid.UUID) -> FeeCategory:
    category = await db.get(FeeCategory, category_id)

    if category is None:
        raise NotFoundError("The fee category does not exist.")

    return category


async def list_fee_categories(
    db: AsyncSession,
    *,
    is_active: bool | None = None,
) -> list[FeeCategory]:
    statement = select(FeeCategory)

    if is_active is not None:
        statement = statement.where(FeeCategory.is_active == is_active)

    statement = statement.order_by(FeeCategory.name)
    rows = await db.execute(statement)
    return list(rows.scalars())


async def _duplicate_category_name(
    db: AsyncSession,
    *,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(FeeCategory.id).where(
        func.lower(FeeCategory.name) == name.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(FeeCategory.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def create_fee_category(
    db: AsyncSession,
    *,
    name: str,
    description: str | None,
    is_active: bool,
) -> FeeCategory:
    clean_name = name.strip()
    if not clean_name:
        raise BadRequestError("The fee category name is required.")

    if await _duplicate_category_name(db, name=clean_name):
        raise ConflictError("A fee category with this name already exists.")

    category = FeeCategory(
        name=clean_name,
        description=_clean_text(description),
        is_active=is_active,
    )
    db.add(category)
    await db.flush()
    await db.refresh(category)
    return category


async def update_fee_category(
    db: AsyncSession,
    category_id: uuid.UUID,
    *,
    name: str | None = None,
    description: str | None = None,
    description_given: bool = False,
    is_active: bool | None = None,
) -> FeeCategory:
    category = await get_fee_category(db, category_id)

    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise BadRequestError("The fee category name is required.")
        if await _duplicate_category_name(
            db,
            name=clean_name,
            exclude_id=category_id,
        ):
            raise ConflictError("A fee category with this name already exists.")
        category.name = clean_name

    if description_given:
        category.description = _clean_text(description)

    if is_active is not None:
        category.is_active = is_active

    await db.flush()
    await db.refresh(category)
    return category


# --- Fee structures -----------------------------------------------------


async def _get_academic_year(db: AsyncSession, year_id: uuid.UUID) -> AcademicYear:
    year = await db.get(AcademicYear, year_id)

    if year is None:
        raise NotFoundError("The academic year does not exist.")

    return year


async def _get_grade_level(db: AsyncSession, grade_id: uuid.UUID) -> GradeLevel:
    grade = await db.get(GradeLevel, grade_id)

    if grade is None:
        raise NotFoundError("The grade level does not exist.")

    return grade


async def _get_term(db: AsyncSession, term_id: uuid.UUID) -> AcademicTerm:
    term = await db.get(AcademicTerm, term_id)

    if term is None:
        raise NotFoundError("The academic term does not exist.")

    return term


async def get_fee_structure(db: AsyncSession, structure_id: uuid.UUID) -> FeeStructure:
    result = await db.execute(
        select(FeeStructure)
        .options(selectinload(FeeStructure.items))
        .where(FeeStructure.id == structure_id)
    )
    structure = result.scalar_one_or_none()

    if structure is None:
        raise NotFoundError("The fee structure does not exist.")

    return structure


async def list_fee_structures(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    grade_level_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> list[FeeStructure]:
    statement = select(FeeStructure).options(selectinload(FeeStructure.items))

    if academic_year_id is not None:
        statement = statement.where(FeeStructure.academic_year_id == academic_year_id)

    if grade_level_id is not None:
        statement = statement.where(FeeStructure.grade_level_id == grade_level_id)

    if is_active is not None:
        statement = statement.where(FeeStructure.is_active == is_active)

    statement = statement.order_by(FeeStructure.name)
    rows = await db.execute(statement)
    return list(rows.scalars())


async def _duplicate_structure_name(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    grade_level_id: uuid.UUID,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(FeeStructure.id).where(
        FeeStructure.academic_year_id == academic_year_id,
        FeeStructure.grade_level_id == grade_level_id,
        func.lower(FeeStructure.name) == name.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(FeeStructure.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def create_fee_structure(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID,
    grade_level_id: uuid.UUID,
    name: str,
    description: str | None,
    is_active: bool,
    created_by: User,
) -> FeeStructure:
    await _get_academic_year(db, academic_year_id)
    grade = await _get_grade_level(db, grade_level_id)

    if not grade.is_active:
        raise BadRequestError("The grade level is not active.")

    clean_name = name.strip()
    if not clean_name:
        raise BadRequestError("The fee structure name is required.")

    if await _duplicate_structure_name(
        db,
        academic_year_id=academic_year_id,
        grade_level_id=grade_level_id,
        name=clean_name,
    ):
        raise ConflictError(
            "A fee structure with this name already exists for this year and grade.",
        )

    structure = FeeStructure(
        academic_year_id=academic_year_id,
        grade_level_id=grade_level_id,
        name=clean_name,
        description=_clean_text(description),
        is_active=is_active,
        created_by=created_by.id,
    )
    db.add(structure)
    await db.flush()
    return await get_fee_structure(db, structure.id)


async def update_fee_structure(
    db: AsyncSession,
    structure_id: uuid.UUID,
    *,
    name: str | None = None,
    description: str | None = None,
    description_given: bool = False,
    is_active: bool | None = None,
) -> FeeStructure:
    structure = await get_fee_structure(db, structure_id)

    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise BadRequestError("The fee structure name is required.")
        if await _duplicate_structure_name(
            db,
            academic_year_id=structure.academic_year_id,
            grade_level_id=structure.grade_level_id,
            name=clean_name,
            exclude_id=structure_id,
        ):
            raise ConflictError(
                "A fee structure with this name already exists for this year "
                "and grade.",
            )
        structure.name = clean_name

    if description_given:
        structure.description = _clean_text(description)

    if is_active is not None:
        structure.is_active = is_active

    await db.flush()
    return await get_fee_structure(db, structure.id)


async def get_fee_structure_item(
    db: AsyncSession,
    *,
    structure_id: uuid.UUID,
    item_id: uuid.UUID,
) -> FeeStructureItem:
    result = await db.execute(
        select(FeeStructureItem).where(
            FeeStructureItem.id == item_id,
            FeeStructureItem.fee_structure_id == structure_id,
        )
    )
    item = result.scalar_one_or_none()

    if item is None:
        raise NotFoundError("The fee structure item does not exist.")

    return item


async def _validate_structure_item(
    db: AsyncSession,
    *,
    structure: FeeStructure,
    fee_category_id: uuid.UUID,
    academic_term_id: uuid.UUID | None,
    amount: Decimal,
) -> tuple[FeeCategory, Decimal]:
    category = await get_fee_category(db, fee_category_id)

    if not category.is_active:
        raise BadRequestError("The fee category is not active.")

    if academic_term_id is not None:
        term = await _get_term(db, academic_term_id)
        if term.academic_year_id != structure.academic_year_id:
            raise BadRequestError(
                "The academic term must belong to the fee structure academic year.",
            )

    return category, _validate_money(amount)


async def create_fee_structure_item(
    db: AsyncSession,
    *,
    structure_id: uuid.UUID,
    fee_category_id: uuid.UUID,
    academic_term_id: uuid.UUID | None,
    description: str,
    amount: Decimal,
) -> FeeStructureItem:
    structure = await get_fee_structure(db, structure_id)

    await _validate_structure_item(
        db,
        structure=structure,
        fee_category_id=fee_category_id,
        academic_term_id=academic_term_id,
        amount=amount,
    )

    clean_description = description.strip()
    if not clean_description:
        raise BadRequestError("The fee item description is required.")

    item = FeeStructureItem(
        fee_structure_id=structure_id,
        fee_category_id=fee_category_id,
        academic_term_id=academic_term_id,
        description=clean_description,
        amount=_validate_money(amount),
    )
    db.add(item)
    await db.flush()
    await db.refresh(item)
    return item


async def update_fee_structure_item(
    db: AsyncSession,
    *,
    structure_id: uuid.UUID,
    item_id: uuid.UUID,
    fee_category_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    academic_term_given: bool = False,
    description: str | None = None,
    amount: Decimal | None = None,
) -> FeeStructureItem:
    structure = await get_fee_structure(db, structure_id)
    item = await get_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
    )

    new_category_id = (
        fee_category_id if fee_category_id is not None else item.fee_category_id
    )
    new_term_id = academic_term_id if academic_term_given else item.academic_term_id
    new_amount = amount if amount is not None else item.amount

    await _validate_structure_item(
        db,
        structure=structure,
        fee_category_id=new_category_id,
        academic_term_id=new_term_id,
        amount=new_amount,
    )

    new_description = item.description
    if description is not None:
        new_description = description.strip()
        if not new_description:
            raise BadRequestError("The fee item description is required.")

    item.fee_category_id = new_category_id
    item.academic_term_id = new_term_id
    item.description = new_description
    item.amount = _validate_money(new_amount)
    await db.flush()
    await db.refresh(item)
    return item


async def delete_fee_structure_item(
    db: AsyncSession,
    *,
    structure_id: uuid.UUID,
    item_id: uuid.UUID,
) -> None:
    await get_fee_structure(db, structure_id)
    item = await get_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
    )
    await db.delete(item)
    await db.flush()


# --- Fee discounts ------------------------------------------------------


async def get_fee_discount(db: AsyncSession, discount_id: uuid.UUID) -> FeeDiscount:
    discount = await db.get(FeeDiscount, discount_id)

    if discount is None:
        raise NotFoundError("The fee discount does not exist.")

    return discount


async def list_fee_discounts(
    db: AsyncSession,
    *,
    student_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> list[FeeDiscount]:
    statement = select(FeeDiscount)

    if student_id is not None:
        statement = statement.where(FeeDiscount.student_id == student_id)

    if academic_year_id is not None:
        statement = statement.where(FeeDiscount.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(FeeDiscount.academic_term_id == academic_term_id)

    if is_active is not None:
        statement = statement.where(FeeDiscount.is_active == is_active)

    statement = statement.order_by(FeeDiscount.created_at.desc())
    rows = await db.execute(statement)
    return list(rows.scalars())


async def create_fee_discount(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    discount_type: str,
    discount_value: Decimal,
    reason: str,
    academic_year_id: uuid.UUID | None,
    academic_term_id: uuid.UUID | None,
    is_active: bool,
    approved_by: User,
) -> FeeDiscount:
    student = await db.get(Student, student_id)
    if student is None:
        raise NotFoundError("The student does not exist.")

    value = _validate_money(discount_value, "Discount value")

    if discount_type == "PERCENTAGE" and value > HUNDRED:
        raise BadRequestError("A percentage discount must be between 0 and 100.")

    clean_reason = _clean_text(reason)
    if clean_reason is None:
        raise BadRequestError("The discount reason is required.")

    if academic_year_id is not None:
        await _get_academic_year(db, academic_year_id)

    if academic_term_id is not None:
        term = await _get_term(db, academic_term_id)
        if academic_year_id is not None and term.academic_year_id != academic_year_id:
            raise BadRequestError(
                "The academic term must belong to the academic year.",
            )

    discount = FeeDiscount(
        student_id=student_id,
        discount_type=discount_type,
        discount_value=value,
        reason=clean_reason,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        approved_by=approved_by.id,
        approved_at=datetime.now(UTC),
        is_active=is_active,
    )
    db.add(discount)
    await db.flush()
    await db.refresh(discount)
    return discount


async def update_fee_discount(
    db: AsyncSession,
    discount_id: uuid.UUID,
    *,
    is_active: bool,
) -> FeeDiscount:
    discount = await get_fee_discount(db, discount_id)
    discount.is_active = is_active
    await db.flush()
    await db.refresh(discount)
    return discount


# --- Invoices -----------------------------------------------------------


async def _next_number(
    db: AsyncSession,
    *,
    kind: str,
    year: int,
    prefix: str,
) -> str:
    result = await db.execute(
        text(
            """
            INSERT INTO finance_counters (kind, year, last_value)
            VALUES (:kind, :year, 1)
            ON CONFLICT (kind, year)
            DO UPDATE SET last_value = finance_counters.last_value + 1
            RETURNING last_value
            """
        ),
        {"kind": kind, "year": year},
    )
    sequence = int(result.scalar_one())
    return f"{prefix}-{year}-{sequence:06d}"


async def _reload_invoice(db: AsyncSession, invoice_id: uuid.UUID) -> Invoice:
    result = await db.execute(
        select(Invoice)
        .options(
            selectinload(Invoice.items),
            selectinload(Invoice.adjustments),
        )
        .where(Invoice.id == invoice_id)
    )
    invoice = result.scalar_one_or_none()

    if invoice is None:
        raise NotFoundError("The invoice does not exist.")

    return invoice


async def _lock_invoice(db: AsyncSession, invoice_id: uuid.UUID) -> Invoice:
    result = await db.execute(
        select(Invoice)
        .options(
            selectinload(Invoice.items),
            selectinload(Invoice.adjustments),
        )
        .where(Invoice.id == invoice_id)
        .with_for_update()
    )
    invoice = result.scalar_one_or_none()

    if invoice is None:
        raise NotFoundError("The invoice does not exist.")

    return invoice


async def get_invoice(db: AsyncSession, invoice_id: uuid.UUID) -> Invoice:
    invoice = await _reload_invoice(db, invoice_id)

    if _mark_overdue(invoice):
        await db.flush()
        invoice = await _reload_invoice(db, invoice_id)

    return invoice


def _mark_overdue(invoice: Invoice) -> bool:
    if invoice.status == "ISSUED" and invoice.due_date < date.today():
        invoice.status = "OVERDUE"
        return True
    return False


async def list_invoices(
    db: AsyncSession,
    *,
    student_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    status: str | None = None,
) -> list[Invoice]:
    statement = select(Invoice).options(
        selectinload(Invoice.items),
        selectinload(Invoice.adjustments),
    )

    if student_id is not None:
        statement = statement.where(Invoice.student_id == student_id)

    if academic_year_id is not None:
        statement = statement.where(Invoice.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(Invoice.academic_term_id == academic_term_id)

    if status is not None:
        statement = statement.where(Invoice.status == status)

    statement = statement.order_by(Invoice.created_at.desc())
    rows = await db.execute(statement)
    invoices = list(rows.scalars())

    changed = False
    for invoice in invoices:
        changed = _mark_overdue(invoice) or changed
    if changed:
        await db.flush()

    return invoices


async def _student_grade_level_id(
    db: AsyncSession,
    *,
    enrollment_id: uuid.UUID,
) -> uuid.UUID | None:
    statement = (
        select(ClassSection.grade_level_id)
        .join(ClassPlacement, ClassPlacement.class_section_id == ClassSection.id)
        .where(ClassPlacement.enrollment_id == enrollment_id)
        .order_by(ClassPlacement.start_date.desc(), ClassPlacement.created_at.desc())
        .limit(1)
    )
    return (await db.execute(statement)).scalar_one_or_none()


async def _apply_discounts(
    db: AsyncSession,
    *,
    invoice: Invoice,
    subtotal: Decimal,
    academic_year_id: uuid.UUID,
    academic_term_id: uuid.UUID | None,
    actor: User,
) -> Decimal:
    term_filter = (
        or_(
            FeeDiscount.academic_term_id.is_(None),
            FeeDiscount.academic_term_id == academic_term_id,
        )
        if academic_term_id is not None
        else FeeDiscount.academic_term_id.is_(None)
    )
    statement = (
        select(FeeDiscount)
        .where(
            FeeDiscount.student_id == invoice.student_id,
            FeeDiscount.is_active.is_(True),
            or_(
                FeeDiscount.academic_year_id.is_(None),
                FeeDiscount.academic_year_id == academic_year_id,
            ),
            term_filter,
        )
        .order_by(FeeDiscount.created_at)
    )
    discounts = list((await db.execute(statement)).scalars())

    now = datetime.now(UTC)
    remaining = subtotal
    for discount in discounts:
        if discount.discount_type == "PERCENTAGE":
            amount = _money(subtotal * discount.discount_value / HUNDRED)
        else:
            amount = _money(discount.discount_value)

        amount = min(amount, remaining)
        if amount <= ZERO:
            continue

        db.add(
            InvoiceAdjustment(
                invoice_id=invoice.id,
                type="DISCOUNT",
                amount=amount,
                reason=discount.reason,
                requested_by=actor.id,
                approved_by=actor.id,
                approved_at=now,
            )
        )
        remaining -= amount

    return subtotal - remaining


async def create_invoice(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    enrollment_id: uuid.UUID,
    fee_structure_id: uuid.UUID,
    academic_term_id: uuid.UUID | None,
    issue_date: date,
    due_date: date,
    actor: User,
) -> Invoice:
    student = await db.get(Student, student_id)
    if student is None:
        raise NotFoundError("The student does not exist.")
    if student.status != "ACTIVE":
        raise BadRequestError("The student is not active.")

    structure = await get_fee_structure(db, fee_structure_id)
    if not structure.is_active:
        raise BadRequestError("The fee structure is not active.")

    enrollment = await db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise NotFoundError("The enrollment does not exist.")
    if enrollment.student_id != student_id:
        raise BadRequestError("The enrollment does not belong to this student.")
    if enrollment.academic_year_id != structure.academic_year_id:
        raise BadRequestError(
            "The enrollment academic year does not match the fee structure.",
        )
    if enrollment.status != "ENROLLED":
        raise BadRequestError("The enrollment is not active.")

    if academic_term_id is not None:
        term = await _get_term(db, academic_term_id)
        if term.academic_year_id != structure.academic_year_id:
            raise BadRequestError(
                "The academic term must belong to the fee structure academic year.",
            )

    if due_date < issue_date:
        raise BadRequestError("The due date must be on or after the issue date.")

    grade_level_id = await _student_grade_level_id(
        db,
        enrollment_id=enrollment_id,
    )
    if grade_level_id is None:
        raise BadRequestError(
            "The student has no class placement for this enrollment.",
        )
    if grade_level_id != structure.grade_level_id:
        raise BadRequestError(
            "The fee structure does not match the student's grade level.",
        )

    matching_items = [
        item for item in structure.items if item.academic_term_id == academic_term_id
    ]
    if not matching_items:
        raise BadRequestError("The fee structure has no items for this invoice.")

    invoice = Invoice(
        student_id=student_id,
        enrollment_id=enrollment_id,
        academic_year_id=structure.academic_year_id,
        academic_term_id=academic_term_id,
        invoice_number=await _next_number(
            db,
            kind="invoice",
            year=issue_date.year,
            prefix="INV",
        ),
        issue_date=issue_date,
        due_date=due_date,
        total_amount=ZERO,
        status="DRAFT",
    )
    db.add(invoice)
    await db.flush()

    subtotal = ZERO
    for item in matching_items:
        amount = _money(item.amount)
        subtotal += amount
        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                fee_category_id=item.fee_category_id,
                description=item.description,
                quantity=ONE,
                unit_amount=amount,
                total_amount=amount,
            )
        )

    discount_total = await _apply_discounts(
        db,
        invoice=invoice,
        subtotal=subtotal,
        academic_year_id=structure.academic_year_id,
        academic_term_id=academic_term_id,
        actor=actor,
    )
    invoice.total_amount = _money(subtotal - discount_total)

    await db.flush()
    return await _reload_invoice(db, invoice.id)


async def invoice_balance(db: AsyncSession, invoice: Invoice) -> Decimal:
    """The unpaid balance of an invoice.

    A void invoice has no balance. The balance is the invoice total less
    the valid payments credited to it.
    """

    if invoice.status == "VOID":
        return ZERO

    paid = await _invoice_net_paid(db, invoice.id)
    balance = _money(invoice.total_amount - paid)
    return balance if balance > ZERO else ZERO


async def _invoice_net_paid(db: AsyncSession, invoice_id: uuid.UUID) -> Decimal:
    """Valid money credited to an invoice.

    Refunds and reversals will reduce this value in the next finance PR.
    """

    total = await db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount_allocated), 0)).where(
            PaymentAllocation.invoice_id == invoice_id,
        )
    )
    return _money(Decimal(str(total or 0)))


async def issue_invoice(
    db: AsyncSession,
    invoice_id: uuid.UUID,
    *,
    actor: User,
) -> Invoice:
    invoice = await _lock_invoice(db, invoice_id)

    if invoice.status != "DRAFT":
        raise ConflictError("Only draft invoices can be issued.")

    invoice.status = "ISSUED"
    invoice.issued_by = actor.id
    invoice.issued_at = datetime.now(UTC)
    await db.flush()
    return await _reload_invoice(db, invoice.id)


async def void_invoice(
    db: AsyncSession,
    invoice_id: uuid.UUID,
) -> Invoice:
    invoice = await _lock_invoice(db, invoice_id)

    if invoice.status not in ("DRAFT", "ISSUED", "OVERDUE"):
        raise ConflictError("Only unpaid draft or issued invoices can be voided.")

    if await _invoice_net_paid(db, invoice_id) > ZERO:
        raise ConflictError("An invoice with payments cannot be voided.")

    invoice.status = "VOID"
    await db.flush()
    return await _reload_invoice(db, invoice.id)


async def add_invoice_adjustment(
    db: AsyncSession,
    invoice_id: uuid.UUID,
    *,
    adjustment_type: str,
    amount: Decimal,
    reason: str,
    actor: User,
) -> InvoiceAdjustment:
    invoice = await _lock_invoice(db, invoice_id)

    if invoice.status not in ("DRAFT", "ISSUED", "OVERDUE", "PARTIALLY_PAID"):
        raise ConflictError("Adjustments are not allowed for this invoice status.")

    clean_amount = _validate_money(amount)

    clean_reason = _clean_text(reason)
    if clean_reason is None:
        raise BadRequestError("The adjustment reason is required.")

    paid = await _invoice_net_paid(db, invoice_id)

    if adjustment_type == "ADDITIONAL_CHARGE":
        new_total = _money(invoice.total_amount + clean_amount)
    else:
        new_total = _money(invoice.total_amount - clean_amount)

    if new_total < ZERO:
        raise BadRequestError("The adjustment would make the invoice total negative.")

    if new_total < paid:
        raise BadRequestError(
            "The adjustment would make the invoice total lower than the amount "
            "already paid.",
        )

    adjustment = InvoiceAdjustment(
        invoice_id=invoice_id,
        type=adjustment_type,
        amount=clean_amount,
        reason=clean_reason,
        requested_by=actor.id,
        approved_by=actor.id,
        approved_at=datetime.now(UTC),
    )
    db.add(adjustment)
    invoice.total_amount = new_total

    if paid > ZERO:
        invoice.status = "PAID" if paid >= new_total else "PARTIALLY_PAID"

    await db.flush()
    await db.refresh(adjustment)
    return adjustment


def invoice_payload(
    invoice: Invoice,
    balance: Decimal,
) -> dict[str, Any]:
    """Invoice columns plus the derived balance, for response validation."""

    return {
        "id": invoice.id,
        "student_id": invoice.student_id,
        "enrollment_id": invoice.enrollment_id,
        "academic_year_id": invoice.academic_year_id,
        "academic_term_id": invoice.academic_term_id,
        "invoice_number": invoice.invoice_number,
        "issue_date": invoice.issue_date,
        "due_date": invoice.due_date,
        "total_amount": invoice.total_amount,
        "balance": balance,
        "status": invoice.status,
        "issued_by": invoice.issued_by,
        "issued_at": invoice.issued_at,
        "items": invoice.items,
        "adjustments": invoice.adjustments,
        "created_at": invoice.created_at,
        "updated_at": invoice.updated_at,
    }


# --- Payment methods ----------------------------------------------------


async def get_payment_method(
    db: AsyncSession,
    method_id: uuid.UUID,
) -> PaymentMethod:
    method = await db.get(PaymentMethod, method_id)

    if method is None:
        raise NotFoundError("The payment method does not exist.")

    return method


async def list_payment_methods(
    db: AsyncSession,
    *,
    is_active: bool | None = None,
) -> list[PaymentMethod]:
    statement = select(PaymentMethod)

    if is_active is not None:
        statement = statement.where(PaymentMethod.is_active == is_active)

    statement = statement.order_by(PaymentMethod.name)
    rows = await db.execute(statement)
    return list(rows.scalars())


async def _duplicate_method_code(
    db: AsyncSession,
    *,
    code: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(PaymentMethod.id).where(
        func.lower(PaymentMethod.code) == code.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(PaymentMethod.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def create_payment_method(
    db: AsyncSession,
    *,
    name: str,
    code: str,
    is_active: bool,
) -> PaymentMethod:
    clean_name = name.strip()
    clean_code = code.strip()
    if not clean_name:
        raise BadRequestError("The payment method name is required.")
    if not clean_code:
        raise BadRequestError("The payment method code is required.")

    if await _duplicate_method_code(db, code=clean_code):
        raise ConflictError("A payment method with this code already exists.")

    method = PaymentMethod(
        name=clean_name,
        code=clean_code,
        is_active=is_active,
    )
    db.add(method)
    await db.flush()
    await db.refresh(method)
    return method


async def update_payment_method(
    db: AsyncSession,
    method_id: uuid.UUID,
    *,
    name: str | None = None,
    code: str | None = None,
    is_active: bool | None = None,
) -> PaymentMethod:
    method = await get_payment_method(db, method_id)

    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise BadRequestError("The payment method name is required.")
        method.name = clean_name

    if code is not None:
        clean_code = code.strip()
        if not clean_code:
            raise BadRequestError("The payment method code is required.")
        if await _duplicate_method_code(db, code=clean_code, exclude_id=method_id):
            raise ConflictError("A payment method with this code already exists.")
        method.code = clean_code

    if is_active is not None:
        method.is_active = is_active

    await db.flush()
    await db.refresh(method)
    return method


# --- Payments -----------------------------------------------------------


async def _reload_payment(db: AsyncSession, payment_id: uuid.UUID) -> Payment:
    result = await db.execute(
        select(Payment)
        .options(selectinload(Payment.allocations))
        .where(Payment.id == payment_id)
    )
    payment = result.scalar_one_or_none()

    if payment is None:
        raise NotFoundError("The payment does not exist.")

    return payment


async def get_payment(db: AsyncSession, payment_id: uuid.UUID) -> Payment:
    return await _reload_payment(db, payment_id)


async def _lock_payment(db: AsyncSession, payment_id: uuid.UUID) -> Payment:
    result = await db.execute(
        select(Payment)
        .options(selectinload(Payment.allocations))
        .where(Payment.id == payment_id)
        .with_for_update()
    )
    payment = result.scalar_one_or_none()

    if payment is None:
        raise NotFoundError("The payment does not exist.")

    return payment


async def list_payments(
    db: AsyncSession,
    *,
    student_id: uuid.UUID | None = None,
    status: str | None = None,
    payment_method_id: uuid.UUID | None = None,
) -> list[Payment]:
    statement = select(Payment).options(selectinload(Payment.allocations))

    if student_id is not None:
        statement = statement.where(Payment.student_id == student_id)

    if status is not None:
        statement = statement.where(Payment.status == status)

    if payment_method_id is not None:
        statement = statement.where(
            Payment.payment_method_id == payment_method_id,
        )

    statement = statement.order_by(Payment.created_at.desc())
    rows = await db.execute(statement)
    return list(rows.scalars())


async def _duplicate_payment_reference(
    db: AsyncSession,
    *,
    reference: str,
) -> bool:
    statement = select(Payment.id).where(
        func.lower(Payment.payment_reference) == reference.lower(),
    )
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def create_payment(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    amount: Decimal,
    payment_method_id: uuid.UUID,
    transaction_reference: str | None,
    payment_date: date,
    payment_reference: str,
    actor: User,
) -> Payment:
    student = await db.get(Student, student_id)
    if student is None:
        raise NotFoundError("The student does not exist.")

    method = await get_payment_method(db, payment_method_id)
    if not method.is_active:
        raise BadRequestError("The payment method is not active.")

    clean_amount = _validate_money(amount)

    clean_reference = payment_reference.strip()
    if not clean_reference:
        raise BadRequestError("The payment reference is required.")

    if await _duplicate_payment_reference(db, reference=clean_reference):
        raise ConflictError("This payment reference is already used.")

    now = datetime.now(UTC)
    receipt_number = await _next_number(
        db,
        kind="receipt",
        year=payment_date.year,
        prefix="RCP",
    )

    payment = Payment(
        student_id=student_id,
        payment_reference=clean_reference,
        amount=clean_amount,
        payment_method_id=payment_method_id,
        transaction_reference=_clean_text(transaction_reference),
        payment_date=payment_date,
        recorded_by=actor.id,
        status="COMPLETED",
        receipt_number=receipt_number,
        receipt_issued_at=now,
    )
    db.add(payment)
    await db.flush()

    db.add(
        PaymentTransaction(
            payment_id=payment.id,
            provider="MANUAL",
            provider_reference=clean_reference,
            idempotency_key=f"manual-payment:{payment.id}",
            transaction_status="COMPLETED",
            response_metadata={"source": "manual"},
        )
    )
    await db.flush()
    return await _reload_payment(db, payment.id)


async def _payment_allocated_total(
    db: AsyncSession,
    payment_id: uuid.UUID,
) -> Decimal:
    """Money already allocated from a payment."""

    total = await db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount_allocated), 0)).where(
            PaymentAllocation.payment_id == payment_id,
        )
    )
    return _money(Decimal(str(total or 0)))


async def payment_unallocated_amount(
    db: AsyncSession,
    payment: Payment,
) -> Decimal:
    """The part of a payment that is not allocated to an invoice."""

    allocated = await _payment_allocated_total(db, payment.id)
    available = _money(payment.amount - allocated)
    return available if available > ZERO else ZERO


async def allocate_payment(
    db: AsyncSession,
    payment_id: uuid.UUID,
    *,
    invoice_id: uuid.UUID,
    amount: Decimal,
    actor: User,
) -> PaymentAllocation:
    payment = await _lock_payment(db, payment_id)

    if payment.status != "COMPLETED":
        raise ConflictError("Only a completed payment can be allocated.")

    result = await db.execute(
        select(Invoice).where(Invoice.id == invoice_id).with_for_update()
    )
    invoice = result.scalar_one_or_none()
    if invoice is None:
        raise NotFoundError("The invoice does not exist.")

    if payment.student_id != invoice.student_id:
        raise BadRequestError(
            "The payment and invoice must belong to the same student.",
        )

    if invoice.status not in ("ISSUED", "PARTIALLY_PAID", "OVERDUE"):
        raise ConflictError(
            "The invoice cannot receive allocations in its current status.",
        )

    clean_amount = _validate_money(amount)

    available = await payment_unallocated_amount(db, payment)
    if clean_amount > available:
        raise BadRequestError(
            "The allocation exceeds the payment's remaining available amount.",
        )

    paid = await _invoice_net_paid(db, invoice.id)
    invoice_balance_amount = _money(invoice.total_amount - paid)
    if clean_amount > invoice_balance_amount:
        raise BadRequestError("The allocation exceeds the invoice balance.")

    allocation = PaymentAllocation(
        payment_id=payment_id,
        invoice_id=invoice_id,
        amount_allocated=clean_amount,
    )
    db.add(allocation)

    new_paid = _money(paid + clean_amount)
    invoice.status = "PAID" if new_paid >= invoice.total_amount else "PARTIALLY_PAID"

    await db.flush()
    await db.refresh(allocation)
    return allocation


def payment_payload(
    payment: Payment,
    unallocated_amount: Decimal,
) -> dict[str, Any]:
    """Payment columns plus the derived available amount, for responses."""

    return {
        "id": payment.id,
        "student_id": payment.student_id,
        "payment_reference": payment.payment_reference,
        "amount": payment.amount,
        "payment_method_id": payment.payment_method_id,
        "transaction_reference": payment.transaction_reference,
        "payment_date": payment.payment_date,
        "recorded_by": payment.recorded_by,
        "status": payment.status,
        "receipt_number": payment.receipt_number,
        "receipt_issued_at": payment.receipt_issued_at,
        "unallocated_amount": unallocated_amount,
        "allocations": payment.allocations,
        "created_at": payment.created_at,
        "updated_at": payment.updated_at,
    }
