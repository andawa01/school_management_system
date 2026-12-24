"""Reports, report exports, saved filters and dashboards."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.schemas.assessment import ReportCardResponse
from app.schemas.reports import (
    AcademicReportResponse,
    AttendanceReportResponse,
    DashboardSummary,
    ReportExportCreate,
    ReportExportResponse,
    SavedReportFilterCreate,
    SavedReportFilterResponse,
    StaffReportResponse,
    StudentReportResponse,
)
from app.services import (
    audit_service,
    dashboard_service,
    report_export_service,
    report_service,
)

reports_router = APIRouter(prefix="/reports", tags=["reports"])
report_exports_router = APIRouter(prefix="/report-exports", tags=["reports"])
dashboard_router = APIRouter(prefix="/dashboard", tags=["reports"])

ReadStudents = Annotated[AuthContext, Depends(require_permission("students.read"))]
ReadAttendance = Annotated[
    AuthContext,
    Depends(require_permission("attendance.read")),
]
ReadAcademicReports = Annotated[
    AuthContext,
    Depends(require_permission("reports.academic.read")),
]
ManageStaff = Annotated[AuthContext, Depends(require_permission("staff.manage"))]
ExportReports = Annotated[
    AuthContext,
    Depends(require_permission("reports.export")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _download_headers(filename: str, mime: str) -> dict[str, str]:
    safe = filename.replace('"', "").replace("\n", "").replace("\r", "")
    return {
        "Content-Disposition": f'attachment; filename="{safe}"',
        "Content-Type": mime,
    }


# --- Report data --------------------------------------------------------


@reports_router.get("/students", response_model=StudentReportResponse)
async def student_report(
    context: ReadStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
) -> StudentReportResponse:
    """Student summary report. Send page and page_size to page the items."""

    data = await report_service.student_report(
        db,
        user=context.user,
        status=status_filter,
        search=search,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        page=page,
    )
    return StudentReportResponse.model_validate(data)


@reports_router.get("/attendance", response_model=AttendanceReportResponse)
async def attendance_report(
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    academic_year_id: Annotated[UUID, Query()],
    academic_term_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> AttendanceReportResponse:
    """Attendance summary report. Search by student name or number."""

    data = await report_service.attendance_report(
        db,
        user=context.user,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        student_id=student_id,
        from_date=from_date,
        to_date=to_date,
        search=search,
        page=page,
    )
    return AttendanceReportResponse.model_validate(data)


@reports_router.get("/academic", response_model=AcademicReportResponse)
async def academic_report(
    context: ReadAcademicReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    subject_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> AcademicReportResponse:
    """Academic summary report. Search by student, subject, class or title."""

    data = await report_service.academic_report(
        db,
        user=context.user,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        student_id=student_id,
        search=search,
        page=page,
    )
    return AcademicReportResponse.model_validate(data)


@reports_router.get("/report-cards", response_model=ReportCardResponse)
async def report_card(
    context: ReadAcademicReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    student_id: Annotated[UUID, Query()],
    academic_term_id: Annotated[UUID, Query()],
) -> ReportCardResponse:
    data = await report_service.report_card_report(
        db,
        user=context.user,
        student_id=student_id,
        academic_term_id=academic_term_id,
    )
    return ReportCardResponse.model_validate(data)


@reports_router.get("/staff", response_model=StaffReportResponse)
async def staff_report(
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Page,
    department_id: Annotated[UUID | None, Query()] = None,
    employment_status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> StaffReportResponse:
    """Staff summary report. Search by name or employee number."""

    data = await report_service.staff_report(
        db,
        user=context.user,
        department_id=department_id,
        employment_status=employment_status,
        search=search,
        page=page,
    )
    return StaffReportResponse.model_validate(data)


# --- Saved filters ------------------------------------------------------


@reports_router.get(
    "/filters",
    response_model=list[SavedReportFilterResponse],
)
async def list_saved_filters(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SavedReportFilterResponse]:
    rows = await report_export_service.list_saved_filters(
        db,
        user_id=context.user.id,
    )
    return [SavedReportFilterResponse.model_validate(row) for row in rows]


@reports_router.post(
    "/filters",
    response_model=SavedReportFilterResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_saved_filter(
    payload: SavedReportFilterCreate,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SavedReportFilterResponse:
    saved = await report_export_service.create_saved_filter(
        db,
        user=context.user,
        name=payload.name,
        report_type=payload.report_type,
        filter_config=payload.filter_config,
    )
    await db.commit()
    return SavedReportFilterResponse.model_validate(saved)


@reports_router.delete(
    "/filters/{filter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_saved_filter(
    filter_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    await report_export_service.delete_saved_filter(
        db,
        user_id=context.user.id,
        filter_id=filter_id,
    )
    await db.commit()


# --- Report exports -----------------------------------------------------


@report_exports_router.post(
    "",
    response_model=ReportExportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_report_export(
    payload: ReportExportCreate,
    request: Request,
    context: ExportReports,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReportExportResponse:
    ip_address, user_agent = _details(request)
    export = await report_export_service.request_export(
        db,
        user=context.user,
        report_type=payload.report_type,
        file_format=payload.file_format,
        filter_config=payload.filter_config,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_REPORT_EXPORT,
        verb="created",
        entity_id=export.id,
        after={
            "report_type": export.report_type,
            "file_format": export.file_format,
            "status": export.status,
            "filter_config": export.filter_config,
        },
    )
    await db.commit()
    await db.refresh(export)
    return ReportExportResponse.model_validate(export)


@report_exports_router.get("", response_model=list[ReportExportResponse])
async def list_report_exports(
    context: ExportReports,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: Annotated[str | None, Query()] = None,
) -> list[ReportExportResponse]:
    """List your report exports. Search the report type or file format."""

    rows, total = await report_export_service.list_exports(
        db,
        user_id=context.user.id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ReportExportResponse.model_validate(row) for row in rows]


@report_exports_router.get(
    "/{export_id}",
    response_model=ReportExportResponse,
)
async def read_report_export(
    export_id: UUID,
    context: ExportReports,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReportExportResponse:
    export = await report_export_service.get_export(
        db,
        user_id=context.user.id,
        export_id=export_id,
    )
    return ReportExportResponse.model_validate(export)


@report_exports_router.get("/{export_id}/download")
async def download_report_export(
    export_id: UUID,
    request: Request,
    context: ExportReports,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    ip_address, user_agent = _details(request)
    stored, data = await report_export_service.download_export(
        db,
        user_id=context.user.id,
        export_id=export_id,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_REPORT_EXPORT,
        verb="downloaded",
        entity_id=export_id,
        after={"filename": stored.original_filename},
    )
    await db.commit()

    return Response(
        content=data,
        headers=_download_headers(stored.original_filename, stored.mime_type),
    )


# --- Dashboard ----------------------------------------------------------


@dashboard_router.get("", response_model=DashboardSummary)
async def read_dashboard(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DashboardSummary:
    data = await dashboard_service.get_dashboard(
        db,
        user=context.user,
        roles=context.roles,
    )
    return DashboardSummary.model_validate(data)
