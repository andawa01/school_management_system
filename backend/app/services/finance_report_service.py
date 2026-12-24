"""Financial reports derived from invoices, payments and returns.

All values are derived from the finance records. No report stores its own
balance. Money uses decimal arithmetic with two places.
"""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError
from app.core.pagination import PageParams
from app.models.finance import (
    Invoice,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentReversal,
    PaymentReversalAllocation,
    Refund,
    RefundAllocation,
)
from app.models.identity import Person
from app.models.people import Student
from app.services.finance_service import (
    ZERO,
    _invoice_net_paid,
    _money,
    _payment_refund_committed_total,
    _payment_reversed_total,
    payment_unallocated_amount,
)

ACTIVE_PAYMENT_STATUSES = ("COMPLETED", "PARTIALLY_REVERSED", "REVERSED")
OPEN_INVOICE_STATUSES = ("ISSUED", "PARTIALLY_PAID", "OVERDUE")


def _student_name(person: Person) -> str:
    parts = [person.first_name, person.middle_name, person.last_name]
    return " ".join(part for part in parts if part)


async def _scalar_sum(
    db: AsyncSession,
    column: Any,
    *conditions: Any,
) -> Decimal:
    statement = select(func.coalesce(func.sum(column), 0)).where(*conditions)
    value = await db.scalar(statement)
    return _money(Decimal(str(value or 0)))


def _validate_date_range(date_from: date | None, date_to: date | None) -> None:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise BadRequestError("The start date must not be after the end date.")


def _page_items(items: list[Any], page: PageParams | None) -> list[Any]:
    if page is None:
        return items
    return items[page.offset : page.offset + page.limit]


async def student_balances(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    statement = (
        select(Invoice, Student, Person)
        .join(Student, Invoice.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(Invoice.status != "VOID")
    )

    if academic_year_id is not None:
        statement = statement.where(Invoice.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(Invoice.academic_term_id == academic_term_id)

    statement = statement.order_by(
        Student.admission_number,
        Invoice.issue_date,
        Invoice.invoice_number,
    )
    rows = (await db.execute(statement)).all()

    grouped: dict[uuid.UUID, dict[str, Any]] = {}
    for invoice, student, person in rows:
        net_paid = await _invoice_net_paid(db, invoice.id)
        total = _money(invoice.total_amount)
        balance = _money(total - net_paid)
        if balance < ZERO:
            balance = ZERO

        entry = grouped.get(student.id)
        if entry is None:
            entry = {
                "student_id": student.id,
                "admission_number": student.admission_number,
                "full_name": _student_name(person),
                "invoice_count": 0,
                "total_invoiced": ZERO,
                "total_paid": ZERO,
                "total_balance": ZERO,
            }
            grouped[student.id] = entry

        entry["invoice_count"] += 1
        entry["total_invoiced"] = _money(entry["total_invoiced"] + total)
        entry["total_paid"] = _money(entry["total_paid"] + net_paid)
        entry["total_balance"] = _money(entry["total_balance"] + balance)

    items = list(grouped.values())
    total_invoiced = ZERO
    total_paid = ZERO
    total_balance = ZERO
    for item in items:
        total_invoiced = _money(total_invoiced + item["total_invoiced"])
        total_paid = _money(total_paid + item["total_paid"])
        total_balance = _money(total_balance + item["total_balance"])

    return {
        "academic_year_id": academic_year_id,
        "academic_term_id": academic_term_id,
        "items": _page_items(items, page),
        "total": len(items),
        "total_invoiced": total_invoiced,
        "total_paid": total_paid,
        "total_balance": total_balance,
    }


async def invoice_statements(
    db: AsyncSession,
    *,
    student_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    statement = (
        select(Invoice, Student, Person)
        .join(Student, Invoice.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(Invoice.status != "VOID")
    )

    if student_id is not None:
        statement = statement.where(Invoice.student_id == student_id)

    if academic_year_id is not None:
        statement = statement.where(Invoice.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(Invoice.academic_term_id == academic_term_id)

    statement = statement.order_by(
        Student.admission_number,
        Invoice.issue_date,
        Invoice.invoice_number,
    )
    rows = (await db.execute(statement)).all()

    statements: dict[uuid.UUID, dict[str, Any]] = {}
    for invoice, student, person in rows:
        net_paid = await _invoice_net_paid(db, invoice.id)
        total = _money(invoice.total_amount)
        balance = _money(total - net_paid)
        if balance < ZERO:
            balance = ZERO

        allocation_rows = (
            await db.execute(
                select(PaymentAllocation, Payment)
                .join(Payment, PaymentAllocation.payment_id == Payment.id)
                .where(PaymentAllocation.invoice_id == invoice.id)
                .order_by(PaymentAllocation.created_at, PaymentAllocation.id)
            )
        ).all()

        allocation_items: list[dict[str, Any]] = []
        for allocation, payment in allocation_rows:
            refunded = await _scalar_sum(
                db,
                RefundAllocation.amount,
                RefundAllocation.payment_allocation_id == allocation.id,
            )
            reversed_amount = await _scalar_sum(
                db,
                PaymentReversalAllocation.amount,
                PaymentReversalAllocation.payment_allocation_id == allocation.id,
            )
            allocated = _money(allocation.amount_allocated)
            net = _money(allocated - refunded - reversed_amount)
            if net < ZERO:
                net = ZERO

            allocation_items.append(
                {
                    "payment_id": payment.id,
                    "payment_reference": payment.payment_reference,
                    "payment_date": payment.payment_date,
                    "amount_allocated": allocated,
                    "refunded_amount": refunded,
                    "reversed_amount": reversed_amount,
                    "net_amount": net,
                }
            )

        entry = statements.get(student.id)
        if entry is None:
            entry = {
                "student_id": student.id,
                "admission_number": student.admission_number,
                "full_name": _student_name(person),
                "invoices": [],
                "total_invoiced": ZERO,
                "total_paid": ZERO,
                "total_balance": ZERO,
            }
            statements[student.id] = entry

        entry["invoices"].append(
            {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "academic_year_id": invoice.academic_year_id,
                "academic_term_id": invoice.academic_term_id,
                "issue_date": invoice.issue_date,
                "due_date": invoice.due_date,
                "status": invoice.status,
                "total_amount": total,
                "net_paid": net_paid,
                "balance": balance,
                "allocations": allocation_items,
            }
        )
        entry["total_invoiced"] = _money(entry["total_invoiced"] + total)
        entry["total_paid"] = _money(entry["total_paid"] + net_paid)
        entry["total_balance"] = _money(entry["total_balance"] + balance)

    items = list(statements.values())
    return {
        "academic_year_id": academic_year_id,
        "academic_term_id": academic_term_id,
        "items": _page_items(items, page),
        "total": len(items),
    }


def _collection_bucket(method: PaymentMethod) -> dict[str, Any]:
    return {
        "payment_method_id": method.id,
        "method_name": method.name,
        "method_code": method.code,
        "total_payments": ZERO,
        "total_refunds": ZERO,
        "total_reversals": ZERO,
    }


async def collections_report(
    db: AsyncSession,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    _validate_date_range(date_from, date_to)

    buckets: dict[uuid.UUID, dict[str, Any]] = {}

    payment_filters: list[Any] = [Payment.status.in_(ACTIVE_PAYMENT_STATUSES)]
    if date_from is not None:
        payment_filters.append(Payment.payment_date >= date_from)
    if date_to is not None:
        payment_filters.append(Payment.payment_date <= date_to)

    payment_rows = (
        await db.execute(
            select(Payment, PaymentMethod)
            .join(PaymentMethod, Payment.payment_method_id == PaymentMethod.id)
            .where(*payment_filters)
        )
    ).all()
    for payment, method in payment_rows:
        bucket = buckets.get(method.id)
        if bucket is None:
            bucket = _collection_bucket(method)
            buckets[method.id] = bucket
        bucket["total_payments"] = _money(
            bucket["total_payments"] + _money(payment.amount),
        )

    refund_filters = [Refund.status == "COMPLETED"]
    if date_from is not None:
        refund_filters.append(
            Refund.processed_at >= datetime.combine(date_from, time.min, tzinfo=UTC),
        )
    if date_to is not None:
        refund_filters.append(
            Refund.processed_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC),
        )

    refund_rows = (
        await db.execute(
            select(Refund, PaymentMethod)
            .join(Payment, Refund.payment_id == Payment.id)
            .join(PaymentMethod, Payment.payment_method_id == PaymentMethod.id)
            .where(*refund_filters)
        )
    ).all()
    for refund, method in refund_rows:
        bucket = buckets.get(method.id)
        if bucket is None:
            bucket = _collection_bucket(method)
            buckets[method.id] = bucket
        bucket["total_refunds"] = _money(
            bucket["total_refunds"] + _money(refund.amount),
        )

    reversal_statement = (
        select(PaymentReversal, PaymentMethod)
        .join(Payment, PaymentReversal.payment_id == Payment.id)
        .join(PaymentMethod, Payment.payment_method_id == PaymentMethod.id)
    )
    if date_from is not None:
        reversal_statement = reversal_statement.where(
            PaymentReversal.processed_at
            >= datetime.combine(date_from, time.min, tzinfo=UTC),
        )
    if date_to is not None:
        reversal_statement = reversal_statement.where(
            PaymentReversal.processed_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC),
        )

    reversal_rows = (await db.execute(reversal_statement)).all()
    for reversal, method in reversal_rows:
        bucket = buckets.get(method.id)
        if bucket is None:
            bucket = _collection_bucket(method)
            buckets[method.id] = bucket
        bucket["total_reversals"] = _money(
            bucket["total_reversals"] + _money(reversal.amount),
        )

    total_payments = ZERO
    total_refunds = ZERO
    total_reversals = ZERO
    items: list[dict[str, Any]] = []
    for bucket in buckets.values():
        bucket["net_collected"] = _money(
            bucket["total_payments"]
            - bucket["total_refunds"]
            - bucket["total_reversals"],
        )
        total_payments = _money(total_payments + bucket["total_payments"])
        total_refunds = _money(total_refunds + bucket["total_refunds"])
        total_reversals = _money(total_reversals + bucket["total_reversals"])
        items.append(bucket)

    items.sort(key=lambda item: item["method_name"])

    return {
        "date_from": date_from,
        "date_to": date_to,
        "total_payments": total_payments,
        "total_refunds": total_refunds,
        "total_reversals": total_reversals,
        "net_collected": _money(
            total_payments - total_refunds - total_reversals,
        ),
        "by_method": items,
    }


async def outstanding_balances(
    db: AsyncSession,
    *,
    student_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    statement = (
        select(Invoice, Student, Person)
        .join(Student, Invoice.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(Invoice.status.in_(OPEN_INVOICE_STATUSES))
    )

    if student_id is not None:
        statement = statement.where(Invoice.student_id == student_id)

    if academic_year_id is not None:
        statement = statement.where(Invoice.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(Invoice.academic_term_id == academic_term_id)

    statement = statement.order_by(Invoice.due_date, Invoice.invoice_number)
    rows = (await db.execute(statement)).all()

    today = date.today()
    items: list[dict[str, Any]] = []
    total_outstanding = ZERO

    for invoice, student, person in rows:
        net_paid = await _invoice_net_paid(db, invoice.id)
        total = _money(invoice.total_amount)
        balance = _money(total - net_paid)
        if balance <= ZERO:
            continue

        days_overdue = max((today - invoice.due_date).days, 0)
        items.append(
            {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "student_id": student.id,
                "admission_number": student.admission_number,
                "full_name": _student_name(person),
                "academic_year_id": invoice.academic_year_id,
                "academic_term_id": invoice.academic_term_id,
                "issue_date": invoice.issue_date,
                "due_date": invoice.due_date,
                "status": invoice.status,
                "total_amount": total,
                "net_paid": net_paid,
                "balance": balance,
                "days_overdue": days_overdue,
            }
        )
        total_outstanding = _money(total_outstanding + balance)

    return {
        "items": _page_items(items, page),
        "total": len(items),
        "total_outstanding": total_outstanding,
    }


async def payment_reconciliation(
    db: AsyncSession,
    *,
    payment_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageParams | None = None,
) -> dict[str, Any]:
    _validate_date_range(date_from, date_to)

    statement = select(Payment).where(Payment.status.in_(ACTIVE_PAYMENT_STATUSES))

    if payment_id is not None:
        statement = statement.where(Payment.id == payment_id)

    if student_id is not None:
        statement = statement.where(Payment.student_id == student_id)

    if date_from is not None:
        statement = statement.where(Payment.payment_date >= date_from)

    if date_to is not None:
        statement = statement.where(Payment.payment_date <= date_to)

    statement = statement.order_by(Payment.payment_date, Payment.payment_reference)
    payments = list((await db.execute(statement)).scalars())

    items: list[dict[str, Any]] = []
    balanced_payments = 0
    total_payments = ZERO
    net_allocated_total = ZERO
    refunds_total_sum = ZERO
    reversals_total_sum = ZERO
    unallocated_total = ZERO

    for payment in payments:
        allocations = list(
            (
                await db.execute(
                    select(PaymentAllocation).where(
                        PaymentAllocation.payment_id == payment.id,
                    )
                )
            ).scalars()
        )

        total_allocated = ZERO
        refund_allocations = ZERO
        reversal_allocations = ZERO
        allocations_ok = True
        for allocation in allocations:
            allocated = _money(allocation.amount_allocated)
            refunded = await _scalar_sum(
                db,
                RefundAllocation.amount,
                RefundAllocation.payment_allocation_id == allocation.id,
            )
            reversed_amount = await _scalar_sum(
                db,
                PaymentReversalAllocation.amount,
                PaymentReversalAllocation.payment_allocation_id == allocation.id,
            )
            if refunded + reversed_amount > allocated:
                allocations_ok = False
            total_allocated = _money(total_allocated + allocated)
            refund_allocations = _money(refund_allocations + refunded)
            reversal_allocations = _money(reversal_allocations + reversed_amount)

        net_allocated_raw = _money(
            total_allocated - refund_allocations - reversal_allocations,
        )
        net_allocated = net_allocated_raw if net_allocated_raw > ZERO else ZERO
        refunds_total = await _payment_refund_committed_total(db, payment.id)
        reversals_total = await _payment_reversed_total(db, payment.id)
        unallocated = await payment_unallocated_amount(db, payment)
        amount = _money(payment.amount)

        balanced = (
            allocations_ok
            and net_allocated_raw >= ZERO
            and _money(refunds_total + reversals_total) <= amount
            and _money(
                net_allocated_raw + refunds_total + reversals_total + unallocated,
            )
            == amount
        )
        if balanced:
            balanced_payments += 1

        items.append(
            {
                "payment_id": payment.id,
                "payment_reference": payment.payment_reference,
                "student_id": payment.student_id,
                "payment_date": payment.payment_date,
                "amount": amount,
                "status": payment.status,
                "total_allocated": total_allocated,
                "refund_allocations": refund_allocations,
                "reversal_allocations": reversal_allocations,
                "net_allocated": net_allocated,
                "refunds_total": refunds_total,
                "reversals_total": reversals_total,
                "unallocated_amount": unallocated,
                "balanced": balanced,
            }
        )

        total_payments = _money(total_payments + amount)
        net_allocated_total = _money(net_allocated_total + net_allocated)
        refunds_total_sum = _money(refunds_total_sum + refunds_total)
        reversals_total_sum = _money(reversals_total_sum + reversals_total)
        unallocated_total = _money(unallocated_total + unallocated)

    return {
        "items": _page_items(items, page),
        "total": len(items),
        "summary": {
            "payments_checked": len(items),
            "balanced_payments": balanced_payments,
            "unbalanced_payments": len(items) - balanced_payments,
            "total_payments": total_payments,
            "net_allocated_total": net_allocated_total,
            "refunds_total": refunds_total_sum,
            "reversals_total": reversals_total_sum,
            "unallocated_total": unallocated_total,
        },
    }
