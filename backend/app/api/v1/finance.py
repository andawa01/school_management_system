"""Fee configuration, discounts and invoices."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.models.finance import Invoice, Payment
from app.schemas.finance import (
    AdjustmentRequestStatus,
    AdjustmentRequestType,
    FeeCategoryCreate,
    FeeCategoryResponse,
    FeeCategoryUpdate,
    FeeDiscountCreate,
    FeeDiscountResponse,
    FeeDiscountUpdate,
    FeeStructureCreate,
    FeeStructureItemCreate,
    FeeStructureItemResponse,
    FeeStructureItemUpdate,
    FeeStructureResponse,
    FeeStructureUpdate,
    InvoiceAdjustmentCreate,
    InvoiceAdjustmentResponse,
    InvoiceCreate,
    InvoiceResponse,
    InvoiceStatus,
    PaymentAdjustmentRequestCreate,
    PaymentAdjustmentRequestResponse,
    PaymentAdjustmentRequestReview,
    PaymentAllocationCreate,
    PaymentAllocationResponse,
    PaymentCreate,
    PaymentMethodCreate,
    PaymentMethodResponse,
    PaymentMethodUpdate,
    PaymentResponse,
    PaymentReversalCreate,
    PaymentReversalResponse,
    PaymentStatus,
    RefundCreate,
    RefundResponse,
    RefundReview,
    RefundStatus,
)
from app.services import academics_service, audit_service, finance_service

fee_categories_router = APIRouter(prefix="/fee-categories", tags=["finance"])
fee_structures_router = APIRouter(prefix="/fee-structures", tags=["finance"])
fee_discounts_router = APIRouter(prefix="/fee-discounts", tags=["finance"])
invoices_router = APIRouter(prefix="/invoices", tags=["finance"])
payment_methods_router = APIRouter(prefix="/payment-methods", tags=["finance"])
payments_router = APIRouter(prefix="/payments", tags=["finance"])
refunds_router = APIRouter(prefix="/refunds", tags=["finance"])
adjustment_requests_router = APIRouter(
    prefix="/payment-adjustment-requests",
    tags=["finance"],
)

ReadFinance = Annotated[
    AuthContext,
    Depends(require_permission("finance.read")),
]
ManageFees = Annotated[
    AuthContext,
    Depends(require_permission("finance.fees.manage")),
]
CreateInvoices = Annotated[
    AuthContext,
    Depends(require_permission("finance.invoice.create")),
]
RecordPayments = Annotated[
    AuthContext,
    Depends(require_permission("finance.payment.record")),
]
AllocatePayments = Annotated[
    AuthContext,
    Depends(require_permission("finance.payment.allocate")),
]
RequestRefunds = Annotated[
    AuthContext,
    Depends(require_permission("finance.refund.request")),
]
ApproveRefunds = Annotated[
    AuthContext,
    Depends(require_permission("finance.refund.approve")),
]
ApproveReversals = Annotated[
    AuthContext,
    Depends(require_permission("finance.reversal.approve")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


async def _invoice_out(
    db: AsyncSession,
    invoice: Invoice,
) -> InvoiceResponse:
    balance = await finance_service.invoice_balance(db, invoice)
    payload = finance_service.invoice_payload(invoice, balance)
    return InvoiceResponse.model_validate(payload)


async def _payment_out(
    db: AsyncSession,
    payment: Payment,
) -> PaymentResponse:
    unallocated = await finance_service.payment_unallocated_amount(db, payment)
    payload = finance_service.payment_payload(payment, unallocated)
    return PaymentResponse.model_validate(payload)


# --- Fee categories -----------------------------------------------------


@fee_categories_router.get("", response_model=list[FeeCategoryResponse])
async def list_fee_categories(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    is_active: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[FeeCategoryResponse]:
    """List fee categories. Search by name or description."""

    categories, total = await finance_service.list_fee_categories(
        db,
        is_active=is_active,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [FeeCategoryResponse.model_validate(item) for item in categories]


@fee_categories_router.post(
    "",
    response_model=FeeCategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_category(
    payload: FeeCategoryCreate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeCategoryResponse:
    ip_address, user_agent = _details(request)
    category = await finance_service.create_fee_category(
        db,
        name=payload.name,
        description=payload.description,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_CATEGORY,
        verb="created",
        entity_id=category.id,
        after=academics_service.snapshot(category),
    )

    await db.commit()
    return FeeCategoryResponse.model_validate(category)


@fee_categories_router.get("/{category_id}", response_model=FeeCategoryResponse)
async def read_fee_category(
    category_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeCategoryResponse:
    category = await finance_service.get_fee_category(db, category_id)
    return FeeCategoryResponse.model_validate(category)


@fee_categories_router.patch("/{category_id}", response_model=FeeCategoryResponse)
async def update_fee_category(
    category_id: UUID,
    payload: FeeCategoryUpdate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeCategoryResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_fee_category(db, category_id)
    before_data = academics_service.snapshot(before)

    category = await finance_service.update_fee_category(
        db,
        category_id,
        name=payload.name,
        description=payload.description,
        description_given="description" in payload.model_fields_set,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_CATEGORY,
        verb="updated",
        entity_id=category.id,
        before=before_data,
        after=academics_service.snapshot(category),
    )

    await db.commit()
    return FeeCategoryResponse.model_validate(category)


# --- Fee structures -----------------------------------------------------


@fee_structures_router.get("", response_model=list[FeeStructureResponse])
async def list_fee_structures(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    grade_level_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[FeeStructureResponse]:
    """List fee structures. Search by name or description."""

    structures, total = await finance_service.list_fee_structures(
        db,
        academic_year_id=academic_year_id,
        grade_level_id=grade_level_id,
        is_active=is_active,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [FeeStructureResponse.model_validate(item) for item in structures]


@fee_structures_router.post(
    "",
    response_model=FeeStructureResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_structure(
    payload: FeeStructureCreate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeStructureResponse:
    ip_address, user_agent = _details(request)
    structure = await finance_service.create_fee_structure(
        db,
        academic_year_id=payload.academic_year_id,
        grade_level_id=payload.grade_level_id,
        name=payload.name,
        description=payload.description,
        is_active=payload.is_active,
        created_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_STRUCTURE,
        verb="created",
        entity_id=structure.id,
        after=academics_service.snapshot(structure),
    )

    await db.commit()
    return FeeStructureResponse.model_validate(structure)


@fee_structures_router.get("/{structure_id}", response_model=FeeStructureResponse)
async def read_fee_structure(
    structure_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeStructureResponse:
    structure = await finance_service.get_fee_structure(db, structure_id)
    return FeeStructureResponse.model_validate(structure)


@fee_structures_router.patch("/{structure_id}", response_model=FeeStructureResponse)
async def update_fee_structure(
    structure_id: UUID,
    payload: FeeStructureUpdate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeStructureResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_fee_structure(db, structure_id)
    before_data = academics_service.snapshot(before)

    structure = await finance_service.update_fee_structure(
        db,
        structure_id,
        name=payload.name,
        description=payload.description,
        description_given="description" in payload.model_fields_set,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_STRUCTURE,
        verb="updated",
        entity_id=structure.id,
        before=before_data,
        after=academics_service.snapshot(structure),
    )

    await db.commit()
    return FeeStructureResponse.model_validate(structure)


@fee_structures_router.post(
    "/{structure_id}/items",
    response_model=FeeStructureItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_structure_item(
    structure_id: UUID,
    payload: FeeStructureItemCreate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeStructureItemResponse:
    ip_address, user_agent = _details(request)
    item = await finance_service.create_fee_structure_item(
        db,
        structure_id=structure_id,
        fee_category_id=payload.fee_category_id,
        academic_term_id=payload.academic_term_id,
        description=payload.description,
        amount=payload.amount,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_STRUCTURE_ITEM,
        verb="created",
        entity_id=item.id,
        after=academics_service.snapshot(item),
    )

    await db.commit()
    return FeeStructureItemResponse.model_validate(item)


@fee_structures_router.patch(
    "/{structure_id}/items/{item_id}",
    response_model=FeeStructureItemResponse,
)
async def update_fee_structure_item(
    structure_id: UUID,
    item_id: UUID,
    payload: FeeStructureItemUpdate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeStructureItemResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
    )
    before_data = academics_service.snapshot(before)

    item = await finance_service.update_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
        fee_category_id=payload.fee_category_id,
        academic_term_id=payload.academic_term_id,
        academic_term_given="academic_term_id" in payload.model_fields_set,
        description=payload.description,
        amount=payload.amount,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_STRUCTURE_ITEM,
        verb="updated",
        entity_id=item.id,
        before=before_data,
        after=academics_service.snapshot(item),
    )

    await db.commit()
    return FeeStructureItemResponse.model_validate(item)


@fee_structures_router.delete(
    "/{structure_id}/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_fee_structure_item(
    structure_id: UUID,
    item_id: UUID,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    ip_address, user_agent = _details(request)
    item = await finance_service.get_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
    )
    before_data = academics_service.snapshot(item)

    await finance_service.delete_fee_structure_item(
        db,
        structure_id=structure_id,
        item_id=item_id,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_STRUCTURE_ITEM,
        verb="deleted",
        entity_id=item_id,
        before=before_data,
    )
    await db.commit()


# --- Fee discounts ------------------------------------------------------


@fee_discounts_router.get("", response_model=list[FeeDiscountResponse])
async def list_fee_discounts(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    student_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[FeeDiscountResponse]:
    """List fee discounts. Search by reason or student name or number."""

    discounts, total = await finance_service.list_fee_discounts(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        is_active=is_active,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [FeeDiscountResponse.model_validate(item) for item in discounts]


@fee_discounts_router.post(
    "",
    response_model=FeeDiscountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_discount(
    payload: FeeDiscountCreate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeDiscountResponse:
    ip_address, user_agent = _details(request)
    discount = await finance_service.create_fee_discount(
        db,
        student_id=payload.student_id,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        reason=payload.reason,
        academic_year_id=payload.academic_year_id,
        academic_term_id=payload.academic_term_id,
        is_active=payload.is_active,
        approved_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_DISCOUNT,
        verb="created",
        entity_id=discount.id,
        after=academics_service.snapshot(discount),
    )

    await db.commit()
    return FeeDiscountResponse.model_validate(discount)


@fee_discounts_router.get("/{discount_id}", response_model=FeeDiscountResponse)
async def read_fee_discount(
    discount_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeDiscountResponse:
    discount = await finance_service.get_fee_discount(db, discount_id)
    return FeeDiscountResponse.model_validate(discount)


@fee_discounts_router.patch("/{discount_id}", response_model=FeeDiscountResponse)
async def update_fee_discount(
    discount_id: UUID,
    payload: FeeDiscountUpdate,
    request: Request,
    context: ManageFees,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FeeDiscountResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_fee_discount(db, discount_id)
    before_data = academics_service.snapshot(before)

    discount = await finance_service.update_fee_discount(
        db,
        discount_id,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_FEE_DISCOUNT,
        verb="updated",
        entity_id=discount.id,
        before=before_data,
        after=academics_service.snapshot(discount),
    )

    await db.commit()
    return FeeDiscountResponse.model_validate(discount)


# --- Invoices -----------------------------------------------------------


@invoices_router.get("", response_model=list[InvoiceResponse])
async def list_invoices(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    student_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[InvoiceResponse]:
    """List invoices. Search by invoice number or student name or number."""

    invoices, total = await finance_service.list_invoices(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        status=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    responses = [await _invoice_out(db, invoice) for invoice in invoices]
    await db.commit()
    return responses


@invoices_router.post(
    "",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invoice(
    payload: InvoiceCreate,
    request: Request,
    context: CreateInvoices,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InvoiceResponse:
    ip_address, user_agent = _details(request)
    invoice = await finance_service.create_invoice(
        db,
        student_id=payload.student_id,
        enrollment_id=payload.enrollment_id,
        fee_structure_id=payload.fee_structure_id,
        academic_term_id=payload.academic_term_id,
        issue_date=payload.issue_date,
        due_date=payload.due_date,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_INVOICE,
        verb="created",
        entity_id=invoice.id,
        after=academics_service.snapshot(invoice),
    )

    await db.commit()
    return await _invoice_out(db, invoice)


@invoices_router.get("/{invoice_id}", response_model=InvoiceResponse)
async def read_invoice(
    invoice_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InvoiceResponse:
    invoice = await finance_service.get_invoice(db, invoice_id)
    response = await _invoice_out(db, invoice)
    await db.commit()
    return response


@invoices_router.post("/{invoice_id}/issue", response_model=InvoiceResponse)
async def issue_invoice(
    invoice_id: UUID,
    request: Request,
    context: CreateInvoices,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InvoiceResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_invoice(db, invoice_id)
    before_data = academics_service.snapshot(before)

    invoice = await finance_service.issue_invoice(
        db,
        invoice_id,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_INVOICE,
        verb="issued",
        entity_id=invoice.id,
        before=before_data,
        after=academics_service.snapshot(invoice),
    )

    await db.commit()
    return await _invoice_out(db, invoice)


@invoices_router.post("/{invoice_id}/void", response_model=InvoiceResponse)
async def void_invoice(
    invoice_id: UUID,
    request: Request,
    context: CreateInvoices,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InvoiceResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_invoice(db, invoice_id)
    before_data = academics_service.snapshot(before)

    invoice = await finance_service.void_invoice(db, invoice_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_INVOICE,
        verb="voided",
        entity_id=invoice.id,
        before=before_data,
        after=academics_service.snapshot(invoice),
    )

    await db.commit()
    return await _invoice_out(db, invoice)


@invoices_router.post(
    "/{invoice_id}/adjustments",
    response_model=InvoiceAdjustmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_invoice_adjustment(
    invoice_id: UUID,
    payload: InvoiceAdjustmentCreate,
    request: Request,
    context: CreateInvoices,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InvoiceAdjustmentResponse:
    ip_address, user_agent = _details(request)
    adjustment = await finance_service.add_invoice_adjustment(
        db,
        invoice_id,
        adjustment_type=payload.type,
        amount=payload.amount,
        reason=payload.reason,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_INVOICE_ADJUSTMENT,
        verb="created",
        entity_id=adjustment.id,
        after=academics_service.snapshot(adjustment),
    )

    await db.commit()
    return InvoiceAdjustmentResponse.model_validate(adjustment)


# --- Payment methods ----------------------------------------------------


@payment_methods_router.get("", response_model=list[PaymentMethodResponse])
async def list_payment_methods(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    is_active: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PaymentMethodResponse]:
    """List payment methods. Search by name or code."""

    methods, total = await finance_service.list_payment_methods(
        db,
        is_active=is_active,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [PaymentMethodResponse.model_validate(item) for item in methods]


@payment_methods_router.post(
    "",
    response_model=PaymentMethodResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_payment_method(
    payload: PaymentMethodCreate,
    request: Request,
    context: RecordPayments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentMethodResponse:
    ip_address, user_agent = _details(request)
    method = await finance_service.create_payment_method(
        db,
        name=payload.name,
        code=payload.code,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_METHOD,
        verb="created",
        entity_id=method.id,
        after=academics_service.snapshot(method),
    )

    await db.commit()
    return PaymentMethodResponse.model_validate(method)


@payment_methods_router.get("/{method_id}", response_model=PaymentMethodResponse)
async def read_payment_method(
    method_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentMethodResponse:
    method = await finance_service.get_payment_method(db, method_id)
    return PaymentMethodResponse.model_validate(method)


@payment_methods_router.patch("/{method_id}", response_model=PaymentMethodResponse)
async def update_payment_method(
    method_id: UUID,
    payload: PaymentMethodUpdate,
    request: Request,
    context: RecordPayments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentMethodResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_payment_method(db, method_id)
    before_data = academics_service.snapshot(before)

    method = await finance_service.update_payment_method(
        db,
        method_id,
        name=payload.name,
        code=payload.code,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_METHOD,
        verb="updated",
        entity_id=method.id,
        before=before_data,
        after=academics_service.snapshot(method),
    )

    await db.commit()
    return PaymentMethodResponse.model_validate(method)


# --- Payments -----------------------------------------------------------


@payments_router.get("", response_model=list[PaymentResponse])
async def list_payments(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    student_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[PaymentStatus | None, Query(alias="status")] = None,
    payment_method_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PaymentResponse]:
    """List payments. Search by reference, receipt or student."""

    payments, total = await finance_service.list_payments(
        db,
        student_id=student_id,
        status=status_filter,
        payment_method_id=payment_method_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [await _payment_out(db, payment) for payment in payments]


@payments_router.post(
    "",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_payment(
    payload: PaymentCreate,
    request: Request,
    context: RecordPayments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentResponse:
    ip_address, user_agent = _details(request)
    payment = await finance_service.create_payment(
        db,
        student_id=payload.student_id,
        amount=payload.amount,
        payment_method_id=payload.payment_method_id,
        transaction_reference=payload.transaction_reference,
        payment_date=payload.payment_date,
        payment_reference=payload.payment_reference,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT,
        verb="created",
        entity_id=payment.id,
        after=academics_service.snapshot(payment),
    )

    await db.commit()
    return await _payment_out(db, payment)


@payments_router.get("/{payment_id}", response_model=PaymentResponse)
async def read_payment(
    payment_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentResponse:
    payment = await finance_service.get_payment(db, payment_id)
    return await _payment_out(db, payment)


@payments_router.post(
    "/{payment_id}/allocations",
    response_model=PaymentAllocationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def allocate_payment(
    payment_id: UUID,
    payload: PaymentAllocationCreate,
    request: Request,
    context: AllocatePayments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentAllocationResponse:
    ip_address, user_agent = _details(request)
    allocation = await finance_service.allocate_payment(
        db,
        payment_id,
        invoice_id=payload.invoice_id,
        amount=payload.amount,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_ALLOCATION,
        verb="created",
        entity_id=allocation.id,
        after=academics_service.snapshot(allocation),
    )

    await db.commit()
    return PaymentAllocationResponse.model_validate(allocation)


# --- Refunds ------------------------------------------------------------


@payments_router.post(
    "/{payment_id}/refunds",
    response_model=RefundResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_refund(
    payment_id: UUID,
    payload: RefundCreate,
    request: Request,
    context: RequestRefunds,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RefundResponse:
    ip_address, user_agent = _details(request)
    refund = await finance_service.create_refund(
        db,
        payment_id,
        amount=payload.amount,
        reason=payload.reason,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_REFUND,
        verb="created",
        entity_id=refund.id,
        after=academics_service.snapshot(refund),
    )

    await db.commit()
    return RefundResponse.model_validate(refund)


@refunds_router.get("", response_model=list[RefundResponse])
async def list_refunds(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    payment_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[RefundStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[RefundResponse]:
    """List refunds. Search by refund reference or reason."""

    refunds, total = await finance_service.list_refunds(
        db,
        payment_id=payment_id,
        status=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [RefundResponse.model_validate(item) for item in refunds]


@refunds_router.get("/{refund_id}", response_model=RefundResponse)
async def read_refund(
    refund_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RefundResponse:
    refund = await finance_service.get_refund(db, refund_id)
    return RefundResponse.model_validate(refund)


@refunds_router.post("/{refund_id}/review", response_model=RefundResponse)
async def review_refund(
    refund_id: UUID,
    payload: RefundReview,
    request: Request,
    context: ApproveRefunds,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RefundResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_refund(db, refund_id)
    before_data = academics_service.snapshot(before)

    refund = await finance_service.review_refund(
        db,
        refund_id,
        reviewer=context.user,
        approve=payload.approve,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_REFUND,
        verb="approved" if payload.approve else "rejected",
        entity_id=refund.id,
        before=before_data,
        after=academics_service.snapshot(refund),
    )

    await db.commit()
    return RefundResponse.model_validate(refund)


@refunds_router.post("/{refund_id}/process", response_model=RefundResponse)
async def process_refund(
    refund_id: UUID,
    request: Request,
    context: ApproveRefunds,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RefundResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_refund(db, refund_id)
    before_data = academics_service.snapshot(before)

    refund = await finance_service.process_refund(
        db,
        refund_id,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_REFUND,
        verb="processed",
        entity_id=refund.id,
        before=before_data,
        after=academics_service.snapshot(refund),
    )

    await db.commit()
    return RefundResponse.model_validate(refund)


# --- Payment adjustment requests and reversals --------------------------


@payments_router.post(
    "/{payment_id}/adjustment-requests",
    response_model=PaymentAdjustmentRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_adjustment_request(
    payment_id: UUID,
    payload: PaymentAdjustmentRequestCreate,
    request: Request,
    context: RequestRefunds,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentAdjustmentRequestResponse:
    ip_address, user_agent = _details(request)
    adjustment_request = await finance_service.create_adjustment_request(
        db,
        payment_id,
        request_type=payload.request_type,
        reason=payload.reason,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_ADJUSTMENT_REQUEST,
        verb="created",
        entity_id=adjustment_request.id,
        after=academics_service.snapshot(adjustment_request),
    )

    await db.commit()
    return PaymentAdjustmentRequestResponse.model_validate(adjustment_request)


@adjustment_requests_router.get(
    "",
    response_model=list[PaymentAdjustmentRequestResponse],
)
async def list_adjustment_requests(
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    payment_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[
        AdjustmentRequestStatus | None,
        Query(alias="status"),
    ] = None,
    request_type: Annotated[AdjustmentRequestType | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PaymentAdjustmentRequestResponse]:
    """List payment adjustment requests. Search the reason."""

    requests, total = await finance_service.list_adjustment_requests(
        db,
        payment_id=payment_id,
        status=status_filter,
        request_type=request_type,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [PaymentAdjustmentRequestResponse.model_validate(item) for item in requests]


@adjustment_requests_router.get(
    "/{request_id}",
    response_model=PaymentAdjustmentRequestResponse,
)
async def read_adjustment_request(
    request_id: UUID,
    context: ReadFinance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentAdjustmentRequestResponse:
    adjustment_request = await finance_service.get_adjustment_request(
        db,
        request_id,
    )
    return PaymentAdjustmentRequestResponse.model_validate(adjustment_request)


@adjustment_requests_router.post(
    "/{request_id}/review",
    response_model=PaymentAdjustmentRequestResponse,
)
async def review_adjustment_request(
    request_id: UUID,
    payload: PaymentAdjustmentRequestReview,
    request: Request,
    context: ApproveReversals,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentAdjustmentRequestResponse:
    ip_address, user_agent = _details(request)
    before = await finance_service.get_adjustment_request(db, request_id)
    before_data = academics_service.snapshot(before)

    adjustment_request = await finance_service.review_adjustment_request(
        db,
        request_id,
        reviewer=context.user,
        approve=payload.approve,
        review_comment=payload.review_comment,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_ADJUSTMENT_REQUEST,
        verb="approved" if payload.approve else "rejected",
        entity_id=adjustment_request.id,
        before=before_data,
        after=academics_service.snapshot(adjustment_request),
    )

    await db.commit()
    return PaymentAdjustmentRequestResponse.model_validate(adjustment_request)


@adjustment_requests_router.post(
    "/{request_id}/reversal",
    response_model=PaymentReversalResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_reversal(
    request_id: UUID,
    payload: PaymentReversalCreate,
    request: Request,
    context: ApproveReversals,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentReversalResponse:
    ip_address, user_agent = _details(request)
    reversal = await finance_service.create_reversal(
        db,
        request_id,
        amount=payload.amount,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PAYMENT_REVERSAL,
        verb="created",
        entity_id=reversal.id,
        after=academics_service.snapshot(reversal),
    )

    await db.commit()
    return PaymentReversalResponse.model_validate(reversal)
