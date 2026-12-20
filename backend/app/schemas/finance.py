import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DiscountType = Literal["PERCENTAGE", "FIXED_AMOUNT"]
InvoiceStatus = Literal["DRAFT", "ISSUED", "PARTIALLY_PAID", "PAID", "OVERDUE", "VOID"]
InvoiceAdjustmentType = Literal["DISCOUNT", "CREDIT", "ADDITIONAL_CHARGE"]


# --- Fee categories ----------------------------------------------------


class FeeCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    is_active: bool = True


class FeeCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    is_active: bool | None = None


class FeeCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Fee structures ----------------------------------------------------


class FeeStructureItemCreate(BaseModel):
    fee_category_id: uuid.UUID
    academic_term_id: uuid.UUID | None = None
    description: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class FeeStructureItemUpdate(BaseModel):
    fee_category_id: uuid.UUID | None = None
    academic_term_id: uuid.UUID | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2,
    )


class FeeStructureItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fee_structure_id: uuid.UUID
    fee_category_id: uuid.UUID
    academic_term_id: uuid.UUID | None
    description: str
    amount: Decimal
    created_at: datetime
    updated_at: datetime


class FeeStructureCreate(BaseModel):
    academic_year_id: uuid.UUID
    grade_level_id: uuid.UUID
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    is_active: bool = True


class FeeStructureUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    is_active: bool | None = None


class FeeStructureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    grade_level_id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    created_by: uuid.UUID
    items: list[FeeStructureItemResponse]
    created_at: datetime
    updated_at: datetime


# --- Fee discounts -----------------------------------------------------


class FeeDiscountCreate(BaseModel):
    student_id: uuid.UUID
    discount_type: DiscountType
    discount_value: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=1, max_length=1000)
    academic_year_id: uuid.UUID | None = None
    academic_term_id: uuid.UUID | None = None
    is_active: bool = True


class FeeDiscountUpdate(BaseModel):
    is_active: bool


class FeeDiscountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    discount_type: str
    discount_value: Decimal
    reason: str
    academic_year_id: uuid.UUID | None
    academic_term_id: uuid.UUID | None
    approved_by: uuid.UUID
    approved_at: datetime
    is_active: bool
    created_at: datetime


# --- Invoices ----------------------------------------------------------


class InvoiceCreate(BaseModel):
    student_id: uuid.UUID
    enrollment_id: uuid.UUID
    fee_structure_id: uuid.UUID
    academic_term_id: uuid.UUID | None = None
    issue_date: date
    due_date: date


class InvoiceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_id: uuid.UUID
    fee_category_id: uuid.UUID | None
    description: str
    quantity: Decimal
    unit_amount: Decimal
    total_amount: Decimal
    created_at: datetime


class InvoiceAdjustmentCreate(BaseModel):
    type: InvoiceAdjustmentType
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=1, max_length=1000)


class InvoiceAdjustmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_id: uuid.UUID
    type: str
    amount: Decimal
    reason: str
    requested_by: uuid.UUID
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    created_at: datetime


class InvoiceResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    enrollment_id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_term_id: uuid.UUID | None
    invoice_number: str
    issue_date: date
    due_date: date
    total_amount: Decimal
    balance: Decimal
    status: str
    issued_by: uuid.UUID | None
    issued_at: datetime | None
    items: list[InvoiceItemResponse]
    adjustments: list[InvoiceAdjustmentResponse]
    created_at: datetime
    updated_at: datetime


# --- Payments ----------------------------------------------------------

PaymentStatus = Literal[
    "PENDING",
    "COMPLETED",
    "PARTIALLY_REVERSED",
    "REVERSED",
    "FAILED",
]


class PaymentMethodCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=40)
    is_active: bool = True


class PaymentMethodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=40)
    is_active: bool | None = None


class PaymentMethodResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    is_active: bool


class PaymentAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    invoice_id: uuid.UUID
    amount_allocated: Decimal
    created_at: datetime


class PaymentCreate(BaseModel):
    student_id: uuid.UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    payment_method_id: uuid.UUID
    transaction_reference: str | None = Field(default=None, max_length=120)
    payment_date: date
    payment_reference: str = Field(min_length=1, max_length=80)


class PaymentResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    payment_reference: str
    amount: Decimal
    payment_method_id: uuid.UUID
    transaction_reference: str | None
    payment_date: date
    recorded_by: uuid.UUID
    status: str
    receipt_number: str | None
    receipt_issued_at: datetime | None
    unallocated_amount: Decimal
    allocations: list[PaymentAllocationResponse]
    created_at: datetime
    updated_at: datetime


class PaymentAllocationCreate(BaseModel):
    invoice_id: uuid.UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


# --- Refunds and reversals ----------------------------------------------

RefundStatus = Literal["PENDING", "APPROVED", "COMPLETED", "FAILED", "REJECTED"]
AdjustmentRequestType = Literal["REVERSAL", "CORRECTION"]
AdjustmentRequestStatus = Literal["PENDING", "APPROVED", "REJECTED"]


class RefundCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=1, max_length=1000)


class RefundReview(BaseModel):
    approve: bool


class RefundAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    refund_id: uuid.UUID
    payment_allocation_id: uuid.UUID
    amount: Decimal
    created_at: datetime


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    amount: Decimal
    reason: str
    refund_reference: str
    status: str
    requested_by: uuid.UUID
    approved_by: uuid.UUID | None
    processed_by: uuid.UUID | None
    processed_at: datetime | None
    created_at: datetime
    allocations: list[RefundAllocationResponse]


class PaymentAdjustmentRequestCreate(BaseModel):
    request_type: AdjustmentRequestType
    reason: str = Field(min_length=1, max_length=1000)


class PaymentAdjustmentRequestReview(BaseModel):
    approve: bool
    review_comment: str | None = Field(default=None, max_length=1000)


class PaymentAdjustmentRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    request_type: str
    reason: str
    requested_by: uuid.UUID
    status: str
    reviewed_by: uuid.UUID | None
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime


class PaymentReversalCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class PaymentReversalAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_reversal_id: uuid.UUID
    payment_allocation_id: uuid.UUID
    amount: Decimal
    created_at: datetime


class PaymentReversalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    payment_adjustment_request_id: uuid.UUID
    amount: Decimal
    reason: str
    processed_by: uuid.UUID
    processed_at: datetime
    created_at: datetime
    allocations: list[PaymentReversalAllocationResponse]
