"""Financial reports derived from finance records."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page
from app.schemas.finance_reports import (
    CollectionsReport,
    InvoiceStatementsReport,
    OutstandingBalancesReport,
    PaymentReconciliationReport,
    StudentBalancesReport,
)
from app.services import finance_report_service

router = APIRouter(prefix="/reports/financial", tags=["reports"])

FinancialReports = Annotated[
    AuthContext,
    Depends(require_permission("reports.financial.read")),
]


@router.get("/student-balances", response_model=StudentBalancesReport)
async def student_balances(
    context: FinancialReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
) -> StudentBalancesReport:
    report = await finance_report_service.student_balances(
        db,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        page=page,
    )
    return StudentBalancesReport.model_validate(report)


@router.get("/invoice-statements", response_model=InvoiceStatementsReport)
async def invoice_statements(
    context: FinancialReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    student_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
) -> InvoiceStatementsReport:
    report = await finance_report_service.invoice_statements(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        page=page,
    )
    return InvoiceStatementsReport.model_validate(report)


@router.get("/collections", response_model=CollectionsReport)
async def collections_report(
    context: FinancialReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> CollectionsReport:
    report = await finance_report_service.collections_report(
        db,
        date_from=date_from,
        date_to=date_to,
    )
    return CollectionsReport.model_validate(report)


@router.get("/outstanding-balances", response_model=OutstandingBalancesReport)
async def outstanding_balances(
    context: FinancialReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    student_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
) -> OutstandingBalancesReport:
    report = await finance_report_service.outstanding_balances(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        page=page,
    )
    return OutstandingBalancesReport.model_validate(report)


@router.get("/payment-reconciliation", response_model=PaymentReconciliationReport)
async def payment_reconciliation(
    context: FinancialReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    payment_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> PaymentReconciliationReport:
    report = await finance_report_service.payment_reconciliation(
        db,
        payment_id=payment_id,
        student_id=student_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return PaymentReconciliationReport.model_validate(report)
