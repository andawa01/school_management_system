"""Response schemas for financial reports."""

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class StudentBalanceItem(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    full_name: str
    invoice_count: int
    total_invoiced: Decimal
    total_paid: Decimal
    total_balance: Decimal


class StudentBalancesReport(BaseModel):
    academic_year_id: uuid.UUID | None
    academic_term_id: uuid.UUID | None
    items: list[StudentBalanceItem]
    total: int
    total_invoiced: Decimal
    total_paid: Decimal
    total_balance: Decimal


class InvoiceStatementAllocation(BaseModel):
    payment_id: uuid.UUID
    payment_reference: str
    payment_date: date
    amount_allocated: Decimal
    refunded_amount: Decimal
    reversed_amount: Decimal
    net_amount: Decimal


class InvoiceStatementItem(BaseModel):
    invoice_id: uuid.UUID
    invoice_number: str
    academic_year_id: uuid.UUID
    academic_term_id: uuid.UUID | None
    issue_date: date
    due_date: date
    status: str
    total_amount: Decimal
    net_paid: Decimal
    balance: Decimal
    allocations: list[InvoiceStatementAllocation]


class StudentInvoiceStatement(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    full_name: str
    invoices: list[InvoiceStatementItem]
    total_invoiced: Decimal
    total_paid: Decimal
    total_balance: Decimal


class InvoiceStatementsReport(BaseModel):
    academic_year_id: uuid.UUID | None
    academic_term_id: uuid.UUID | None
    items: list[StudentInvoiceStatement]
    total: int


class CollectionMethodSummary(BaseModel):
    payment_method_id: uuid.UUID
    method_name: str
    method_code: str
    total_payments: Decimal
    total_refunds: Decimal
    total_reversals: Decimal
    net_collected: Decimal


class CollectionsReport(BaseModel):
    date_from: date | None
    date_to: date | None
    total_payments: Decimal
    total_refunds: Decimal
    total_reversals: Decimal
    net_collected: Decimal
    by_method: list[CollectionMethodSummary]


class OutstandingInvoiceItem(BaseModel):
    invoice_id: uuid.UUID
    invoice_number: str
    student_id: uuid.UUID
    admission_number: str
    full_name: str
    academic_year_id: uuid.UUID
    academic_term_id: uuid.UUID | None
    issue_date: date
    due_date: date
    status: str
    total_amount: Decimal
    net_paid: Decimal
    balance: Decimal
    days_overdue: int


class OutstandingBalancesReport(BaseModel):
    items: list[OutstandingInvoiceItem]
    total: int
    total_outstanding: Decimal


class PaymentReconciliationItem(BaseModel):
    payment_id: uuid.UUID
    payment_reference: str
    student_id: uuid.UUID
    payment_date: date
    amount: Decimal
    status: str
    total_allocated: Decimal
    refund_allocations: Decimal
    reversal_allocations: Decimal
    net_allocated: Decimal
    refunds_total: Decimal
    reversals_total: Decimal
    unallocated_amount: Decimal
    balanced: bool


class PaymentReconciliationSummary(BaseModel):
    payments_checked: int
    balanced_payments: int
    unbalanced_payments: int
    total_payments: Decimal
    net_allocated_total: Decimal
    refunds_total: Decimal
    reversals_total: Decimal
    unallocated_total: Decimal


class PaymentReconciliationReport(BaseModel):
    items: list[PaymentReconciliationItem]
    total: int
    summary: PaymentReconciliationSummary
