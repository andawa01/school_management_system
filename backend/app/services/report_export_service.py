"""Report export files, saved filters and export retention."""

import csv
import hashlib
import html
import io
import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.core.storage import get_storage
from app.models.documents import StoredFile
from app.models.identity import User
from app.models.reports import ReportExport, SavedReportFilter
from app.services import report_service

logger = logging.getLogger(__name__)

EXPORT_MIME_TYPES: dict[str, str] = {
    "PDF": "application/pdf",
    "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "CSV": "text/csv",
}

EXPORT_EXTENSIONS: dict[str, str] = {
    "PDF": "pdf",
    "XLSX": "xlsx",
    "CSV": "csv",
}


def _format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _format_summary_value(value: Any) -> str:
    if isinstance(value, dict):
        return ", ".join(
            f"{key}: {item[1] if isinstance(item, list) else item}"
            for key, item in sorted(value.items())
        )
    return _format_cell(value)


def _summary_rows(summary: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {
            "label": key.replace("_", " ").title(),
            "value": _format_summary_value(value),
        }
        for key, value in summary.items()
    ]


def _table(
    *,
    title: str,
    subtitle: str | None,
    columns: list[tuple[str, str]],
    rows: list[dict[str, Any]],
    summary: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "title": title,
        "subtitle": subtitle,
        "columns": [{"key": key, "label": label} for key, label in columns],
        "rows": rows,
        "summary": summary,
    }


def _student_table(data: dict[str, Any]) -> dict[str, Any]:
    rows = [
        {
            "admission_number": item["admission_number"],
            "full_name": item["full_name"],
            "admission_date": item["admission_date"],
            "status": item["status"],
            "current_class": item["current_class"],
        }
        for item in data["items"]
    ]
    return _table(
        title="Student report",
        subtitle=None,
        columns=[
            ("admission_number", "Admission number"),
            ("full_name", "Student"),
            ("admission_date", "Admission date"),
            ("status", "Status"),
            ("current_class", "Current class"),
        ],
        rows=rows,
        summary=_summary_rows(data["summary"]),
    )


def _attendance_table(data: dict[str, Any]) -> dict[str, Any]:
    rows = [
        {
            "admission_number": item["admission_number"],
            "full_name": item["full_name"],
            "present": item["present"],
            "absent": item["absent"],
            "late": item["late"],
            "excused": item["excused"],
            "half_day": item["half_day"],
            "total": item["total"],
            "attendance_rate": item["attendance_rate"],
        }
        for item in data["items"]
    ]
    return _table(
        title="Attendance report",
        subtitle=None,
        columns=[
            ("admission_number", "Admission number"),
            ("full_name", "Student"),
            ("present", "Present"),
            ("absent", "Absent"),
            ("late", "Late"),
            ("excused", "Excused"),
            ("half_day", "Half day"),
            ("total", "Total"),
            ("attendance_rate", "Attendance rate (%)"),
        ],
        rows=rows,
        summary=_summary_rows(data["summary"]),
    )


def _academic_table(data: dict[str, Any]) -> dict[str, Any]:
    rows = [
        {
            "admission_number": item["admission_number"],
            "full_name": item["full_name"],
            "assessment_count": item["assessment_count"],
            "average_percentage": item["average_percentage"],
            "total_points": item["total_points"],
        }
        for item in data["items"]
    ]
    return _table(
        title="Academic report",
        subtitle="Published results only",
        columns=[
            ("admission_number", "Admission number"),
            ("full_name", "Student"),
            ("assessment_count", "Assessments"),
            ("average_percentage", "Average (%)"),
            ("total_points", "Total points"),
        ],
        rows=rows,
        summary=_summary_rows(data["summary"]),
    )


def _report_card_table(data: dict[str, Any]) -> dict[str, Any]:
    rows = [
        {
            "subject_code": result["subject_code"],
            "subject_name": result["subject_name"],
            "assessment_title": result["assessment_title"],
            "assessment_type": result["assessment_type"],
            "assessment_date": result["assessment_date"],
            "marks_obtained": result["marks_obtained"],
            "maximum_marks": result["maximum_marks"],
            "percentage": result["percentage"],
            "grade_snapshot": result["grade_snapshot"],
            "points_snapshot": result["points_snapshot"],
        }
        for result in data["results"]
    ]
    student_name = f"{data['first_name']} {data['last_name']}"
    return _table(
        title="Report card",
        subtitle=(
            f"{student_name} ({data['admission_number']}) - published results only"
        ),
        columns=[
            ("subject_code", "Subject code"),
            ("subject_name", "Subject"),
            ("assessment_title", "Assessment"),
            ("assessment_type", "Type"),
            ("assessment_date", "Date"),
            ("marks_obtained", "Marks"),
            ("maximum_marks", "Maximum"),
            ("percentage", "Percentage (%)"),
            ("grade_snapshot", "Grade"),
            ("points_snapshot", "Points"),
        ],
        rows=rows,
        summary=_summary_rows(
            {
                "total_points": data["total_points"],
                "average_percentage": data["average_percentage"],
            }
        ),
    )


def _financial_table(data: dict[str, Any]) -> dict[str, Any]:
    section = data["section"]
    report = data["report"]

    if section == "student_balances":
        rows = [
            {
                "admission_number": item["admission_number"],
                "full_name": item["full_name"],
                "invoice_count": item["invoice_count"],
                "total_invoiced": item["total_invoiced"],
                "total_paid": item["total_paid"],
                "total_balance": item["total_balance"],
            }
            for item in report["items"]
        ]
        return _table(
            title="Student balances",
            subtitle=None,
            columns=[
                ("admission_number", "Admission number"),
                ("full_name", "Student"),
                ("invoice_count", "Invoices"),
                ("total_invoiced", "Total invoiced"),
                ("total_paid", "Total paid"),
                ("total_balance", "Balance"),
            ],
            rows=rows,
            summary=_summary_rows(
                {
                    "total_invoiced": report["total_invoiced"],
                    "total_paid": report["total_paid"],
                    "total_balance": report["total_balance"],
                }
            ),
        )

    if section == "invoice_statements":
        rows = []
        total_invoiced = Decimal("0.00")
        total_paid = Decimal("0.00")
        total_balance = Decimal("0.00")
        for student in report["items"]:
            total_invoiced += student["total_invoiced"]
            total_paid += student["total_paid"]
            total_balance += student["total_balance"]
            for invoice in student["invoices"]:
                rows.append(
                    {
                        "admission_number": student["admission_number"],
                        "full_name": student["full_name"],
                        "invoice_number": invoice["invoice_number"],
                        "issue_date": invoice["issue_date"],
                        "due_date": invoice["due_date"],
                        "status": invoice["status"],
                        "total_amount": invoice["total_amount"],
                        "net_paid": invoice["net_paid"],
                        "balance": invoice["balance"],
                    }
                )
        return _table(
            title="Invoice statements",
            subtitle=None,
            columns=[
                ("admission_number", "Admission number"),
                ("full_name", "Student"),
                ("invoice_number", "Invoice"),
                ("issue_date", "Issue date"),
                ("due_date", "Due date"),
                ("status", "Status"),
                ("total_amount", "Total"),
                ("net_paid", "Net paid"),
                ("balance", "Balance"),
            ],
            rows=rows,
            summary=_summary_rows(
                {
                    "total_invoiced": total_invoiced,
                    "total_paid": total_paid,
                    "total_balance": total_balance,
                }
            ),
        )

    if section == "collections":
        rows = [
            {
                "method_code": item["method_code"],
                "method_name": item["method_name"],
                "total_payments": item["total_payments"],
                "total_refunds": item["total_refunds"],
                "total_reversals": item["total_reversals"],
                "net_collected": item["net_collected"],
            }
            for item in report["by_method"]
        ]
        return _table(
            title="Collections report",
            subtitle=None,
            columns=[
                ("method_code", "Method code"),
                ("method_name", "Payment method"),
                ("total_payments", "Payments"),
                ("total_refunds", "Refunds"),
                ("total_reversals", "Reversals"),
                ("net_collected", "Net collected"),
            ],
            rows=rows,
            summary=_summary_rows(
                {
                    "total_payments": report["total_payments"],
                    "total_refunds": report["total_refunds"],
                    "total_reversals": report["total_reversals"],
                    "net_collected": report["net_collected"],
                }
            ),
        )

    if section == "outstanding_balances":
        rows = [
            {
                "invoice_number": item["invoice_number"],
                "admission_number": item["admission_number"],
                "full_name": item["full_name"],
                "issue_date": item["issue_date"],
                "due_date": item["due_date"],
                "status": item["status"],
                "total_amount": item["total_amount"],
                "net_paid": item["net_paid"],
                "balance": item["balance"],
                "days_overdue": item["days_overdue"],
            }
            for item in report["items"]
        ]
        return _table(
            title="Outstanding balances",
            subtitle=None,
            columns=[
                ("invoice_number", "Invoice"),
                ("admission_number", "Admission number"),
                ("full_name", "Student"),
                ("issue_date", "Issue date"),
                ("due_date", "Due date"),
                ("status", "Status"),
                ("total_amount", "Total"),
                ("net_paid", "Net paid"),
                ("balance", "Balance"),
                ("days_overdue", "Days overdue"),
            ],
            rows=rows,
            summary=_summary_rows({"total_outstanding": report["total_outstanding"]}),
        )

    if section == "payment_reconciliation":
        rows = [
            {
                "payment_reference": item["payment_reference"],
                "payment_date": item["payment_date"],
                "amount": item["amount"],
                "status": item["status"],
                "net_allocated": item["net_allocated"],
                "refunds_total": item["refunds_total"],
                "reversals_total": item["reversals_total"],
                "unallocated_amount": item["unallocated_amount"],
                "balanced": item["balanced"],
            }
            for item in report["items"]
        ]
        return _table(
            title="Payment reconciliation",
            subtitle=None,
            columns=[
                ("payment_reference", "Payment reference"),
                ("payment_date", "Payment date"),
                ("amount", "Amount"),
                ("status", "Status"),
                ("net_allocated", "Net allocated"),
                ("refunds_total", "Refunds"),
                ("reversals_total", "Reversals"),
                ("unallocated_amount", "Unallocated"),
                ("balanced", "Balanced"),
            ],
            rows=rows,
            summary=_summary_rows(report["summary"]),
        )

    raise BadRequestError("The financial report section is not valid.")


def _staff_table(data: dict[str, Any]) -> dict[str, Any]:
    rows = [
        {
            "employee_number": item["employee_number"],
            "full_name": item["full_name"],
            "department": item["department"],
            "job_title": item["job_title"],
            "employment_type": item["employment_type"],
            "employment_status": item["employment_status"],
            "hire_date": item["hire_date"],
        }
        for item in data["items"]
    ]
    return _table(
        title="Staff report",
        subtitle=None,
        columns=[
            ("employee_number", "Employee number"),
            ("full_name", "Staff member"),
            ("department", "Department"),
            ("job_title", "Job title"),
            ("employment_type", "Employment type"),
            ("employment_status", "Employment status"),
            ("hire_date", "Hire date"),
        ],
        rows=rows,
        summary=_summary_rows(data["summary"]),
    )


def build_table(report_type: str, data: dict[str, Any]) -> dict[str, Any]:
    if report_type == "STUDENT_SUMMARY":
        return _student_table(data)
    if report_type == "ATTENDANCE_SUMMARY":
        return _attendance_table(data)
    if report_type == "ACADEMIC_SUMMARY":
        return _academic_table(data)
    if report_type == "REPORT_CARD":
        return _report_card_table(data)
    if report_type == "FINANCIAL_SUMMARY":
        return _financial_table(data)
    if report_type == "STAFF_SUMMARY":
        return _staff_table(data)
    raise BadRequestError("The report type is not valid.")


def _render_csv(table: dict[str, Any]) -> bytes:
    output = io.StringIO()
    writer = csv.writer(output)
    columns = table["columns"]
    writer.writerow([column["label"] for column in columns])
    for row in table["rows"]:
        writer.writerow([_format_cell(row.get(column["key"])) for column in columns])
    return output.getvalue().encode("utf-8")


def _xlsx_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return value


def _render_xlsx(table: dict[str, Any]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = table["title"][:31] or "Report"
    sheet.append([table["title"]])
    if table["subtitle"]:
        sheet.append([table["subtitle"]])
    sheet.append([])
    columns = table["columns"]
    sheet.append([column["label"] for column in columns])

    for row in table["rows"]:
        sheet.append([_xlsx_value(row.get(column["key"])) for column in columns])

    if table["summary"]:
        sheet.append([])
        for item in table["summary"]:
            sheet.append([item["label"], item["value"]])

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _render_pdf(table: dict[str, Any]) -> bytes:
    from weasyprint import HTML

    columns = table["columns"]
    header_html = "".join(
        f"<th>{html.escape(str(column['label']))}</th>" for column in columns
    )
    rows_html = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(_format_cell(row.get(column['key'])))}</td>"
            for column in columns
        )
        + "</tr>"
        for row in table["rows"]
    )
    summary_html = "".join(
        "<tr>"
        f"<th>{html.escape(item['label'])}</th>"
        f"<td>{html.escape(str(item['value']))}</td>"
        "</tr>"
        for item in table["summary"]
    )
    subtitle_html = (
        f'<p class="subtitle">{html.escape(table["subtitle"])}</p>'
        if table["subtitle"]
        else ""
    )

    document = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
body {{ font-family: sans-serif; font-size: 10pt; color: #111; }}
h1 {{ font-size: 18pt; margin-bottom: 4pt; }}
.subtitle {{ color: #444; margin-top: 0; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12pt; }}
th, td {{ border: 1px solid #999; padding: 4pt 6pt; text-align: left; }}
th {{ background: #eee; }}
</style>
</head>
<body>
<h1>{html.escape(table["title"])}</h1>
{subtitle_html}
<table>
<thead><tr>{header_html}</tr></thead>
<tbody>{rows_html}</tbody>
</table>
<table style="width: auto; margin-top: 12pt;">
<tbody>{summary_html}</tbody>
</table>
</body>
</html>"""
    return HTML(string=document).write_pdf()


def render_export(file_format: str, table: dict[str, Any]) -> bytes:
    if file_format == "CSV":
        return _render_csv(table)
    if file_format == "XLSX":
        return _render_xlsx(table)
    if file_format == "PDF":
        return _render_pdf(table)
    raise BadRequestError("The export file format is not valid.")


async def _complete_export(
    db: AsyncSession,
    *,
    export: ReportExport,
    table: dict[str, Any],
    user_id: uuid.UUID,
) -> None:
    file_bytes = render_export(export.file_format, table)
    extension = EXPORT_EXTENSIONS[export.file_format]
    mime_type = EXPORT_MIME_TYPES[export.file_format]
    storage_key = f"reports/{export.id}/{uuid.uuid4().hex}.{extension}"
    filename = f"{export.report_type.lower()}-{export.id}.{extension}"

    await get_storage().put(storage_key, file_bytes, mime_type)

    stored = StoredFile(
        original_filename=filename,
        storage_key=storage_key,
        mime_type=mime_type,
        file_size=len(file_bytes),
        checksum=hashlib.sha256(file_bytes).hexdigest(),
        uploaded_by=user_id,
    )
    db.add(stored)
    await db.flush()

    now = datetime.now(UTC)
    export.stored_file_id = stored.id
    export.status = "COMPLETED"
    export.completed_at = now
    export.expires_at = now + timedelta(
        hours=settings.REPORT_EXPORT_EXPIRY_HOURS,
    )
    export.error_message = None
    await db.flush()


async def request_export(
    db: AsyncSession,
    *,
    user: User,
    report_type: str,
    file_format: str,
    filter_config: dict[str, Any],
) -> ReportExport:
    if report_type not in report_service.REPORT_TYPES:
        raise BadRequestError("The report type is not valid.")
    if file_format not in EXPORT_MIME_TYPES:
        raise BadRequestError("The export file format is not valid.")

    clean_filters = dict(filter_config)
    data = await report_service.build_report(
        db,
        report_type=report_type,
        filter_config=clean_filters,
        user=user,
    )
    table = build_table(report_type, data)

    export = ReportExport(
        report_type=report_type,
        file_format=file_format,
        generated_by=user.id,
        status="PENDING",
        filter_config=clean_filters,
        requested_at=datetime.now(UTC),
    )
    db.add(export)
    await db.flush()

    if len(table["rows"]) <= settings.REPORT_EXPORT_BACKGROUND_THRESHOLD:
        await _complete_export(
            db,
            export=export,
            table=table,
            user_id=user.id,
        )

    await db.refresh(export)
    return export


async def _lock_export(
    db: AsyncSession,
    export_id: uuid.UUID,
) -> ReportExport:
    export = (
        await db.execute(
            select(ReportExport).where(ReportExport.id == export_id).with_for_update()
        )
    ).scalar_one_or_none()
    if export is None:
        raise NotFoundError("The report export does not exist.")
    return export


async def process_export(
    db: AsyncSession,
    export_id: uuid.UUID,
) -> ReportExport:
    """Generate the file for one pending export."""

    export = await _lock_export(db, export_id)
    if export.status != "PENDING":
        return export

    export.status = "PROCESSING"
    await db.flush()

    user = await db.get(User, export.generated_by)
    if user is None or not user.is_active:
        raise BadRequestError("The exporting user is not active.")

    data = await report_service.build_report(
        db,
        report_type=export.report_type,
        filter_config=export.filter_config or {},
        user=user,
    )
    table = build_table(export.report_type, data)
    await _complete_export(
        db,
        export=export,
        table=table,
        user_id=user.id,
    )
    await db.flush()
    return export


async def mark_export_failure(
    db: AsyncSession,
    export_id: uuid.UUID,
    error_message: str,
) -> ReportExport:
    export = await _lock_export(db, export_id)
    if export.status in ("COMPLETED", "EXPIRED"):
        return export
    export.status = "FAILED"
    export.error_message = (error_message or "Unknown error")[:1000]
    await db.flush()
    return export


async def list_pending_export_ids(
    db: AsyncSession,
    *,
    limit: int = 50,
) -> list[uuid.UUID]:
    rows = await db.execute(
        select(ReportExport.id)
        .where(ReportExport.status == "PENDING")
        .order_by(ReportExport.requested_at, ReportExport.created_at)
        .limit(limit)
    )
    return list(rows.scalars())


async def expire_report_exports(
    db: AsyncSession,
    *,
    now: datetime | None = None,
) -> int:
    """Mark expired exports and remove their stored files."""

    check_time = now or datetime.now(UTC)
    rows = await db.execute(
        select(ReportExport)
        .where(
            ReportExport.status == "COMPLETED",
            ReportExport.expires_at.is_not(None),
            ReportExport.expires_at <= check_time,
        )
        .with_for_update()
    )
    count = 0
    for export in rows.scalars():
        if export.stored_file_id is not None:
            stored = await db.get(StoredFile, export.stored_file_id)
            if stored is not None:
                try:
                    await get_storage().delete(stored.storage_key)
                except Exception:
                    logger.warning(
                        "report_export_storage_delete_failed",
                        extra={"export_id": str(export.id)},
                    )
                else:
                    export.stored_file_id = None
                    await db.delete(stored)
            else:
                export.stored_file_id = None
        export.status = "EXPIRED"
        count += 1
    await db.flush()
    return count


async def list_exports(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[ReportExport], int]:
    statement = (
        select(ReportExport)
        .where(ReportExport.generated_by == user_id)
        .order_by(
            ReportExport.requested_at.desc(),
            ReportExport.id.desc(),
        )
    )

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                ReportExport.report_type,
                ReportExport.file_format,
            )
        )

    return await fetch_page(db, statement, page)


async def get_export(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    export_id: uuid.UUID,
) -> ReportExport:
    export = (
        await db.execute(
            select(ReportExport).where(
                ReportExport.id == export_id,
                ReportExport.generated_by == user_id,
            )
        )
    ).scalar_one_or_none()
    if export is None:
        raise NotFoundError("The report export does not exist.")
    return export


async def download_export(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    export_id: uuid.UUID,
) -> tuple[StoredFile, bytes]:
    export = await get_export(db, user_id=user_id, export_id=export_id)

    if export.status != "COMPLETED":
        raise ConflictError("The report export is not ready.")

    now = datetime.now(UTC)
    if export.expires_at is not None and export.expires_at <= now:
        raise ConflictError("The report export has expired.")

    if export.stored_file_id is None:
        raise NotFoundError("The report file is missing.")

    stored = await db.get(StoredFile, export.stored_file_id)
    if stored is None:
        raise NotFoundError("The report file is missing.")

    try:
        data = await get_storage().get(stored.storage_key)
    except KeyError:
        raise NotFoundError("The report file is missing.") from None
    return stored, data


async def list_saved_filters(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> list[SavedReportFilter]:
    rows = await db.execute(
        select(SavedReportFilter)
        .where(SavedReportFilter.user_id == user_id)
        .order_by(SavedReportFilter.created_at.desc())
    )
    return list(rows.scalars())


async def create_saved_filter(
    db: AsyncSession,
    *,
    user: User,
    name: str,
    report_type: str,
    filter_config: dict[str, Any],
) -> SavedReportFilter:
    clean_name = name.strip()
    if not clean_name:
        raise BadRequestError("The saved filter name is required.")
    await report_service.ensure_report_access(
        db,
        report_type=report_type,
        user=user,
    )
    existing = await db.scalar(
        select(SavedReportFilter.id).where(
            SavedReportFilter.user_id == user.id,
            func.lower(SavedReportFilter.name) == clean_name.lower(),
        )
    )
    if existing is not None:
        raise ConflictError("A saved filter with this name already exists.")

    saved = SavedReportFilter(
        user_id=user.id,
        name=clean_name,
        report_type=report_type,
        filter_config=dict(filter_config),
    )
    db.add(saved)
    await db.flush()
    await db.refresh(saved)
    return saved


async def delete_saved_filter(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    filter_id: uuid.UUID,
) -> None:
    saved = (
        await db.execute(
            select(SavedReportFilter).where(
                SavedReportFilter.id == filter_id,
                SavedReportFilter.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if saved is None:
        raise NotFoundError("The saved filter does not exist.")
    await db.delete(saved)
    await db.flush()
