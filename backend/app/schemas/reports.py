"""Request and response schemas for reports, exports and dashboards."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# --- Reports ------------------------------------------------------------


class StudentReportItem(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    full_name: str
    admission_date: date
    status: str
    current_class: str | None


class StudentReportSummary(BaseModel):
    total_students: int
    active_students: int
    by_status: dict[str, int]


class StudentReportResponse(BaseModel):
    items: list[StudentReportItem]
    total: int
    summary: StudentReportSummary


class AttendanceReportItem(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    full_name: str
    present: int
    absent: int
    late: int
    excused: int
    half_day: int
    total: int
    attendance_rate: float


class AttendanceReportSummary(BaseModel):
    student_count: int
    total_records: int
    attendance_rate: float


class AttendanceReportResponse(BaseModel):
    items: list[AttendanceReportItem]
    total: int
    summary: AttendanceReportSummary


class AcademicReportItem(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    full_name: str
    assessment_count: int
    average_percentage: float
    total_points: int


class AcademicReportSummary(BaseModel):
    student_count: int
    result_count: int
    average_percentage: float


class AcademicReportResponse(BaseModel):
    items: list[AcademicReportItem]
    total: int
    summary: AcademicReportSummary


class StaffReportItem(BaseModel):
    staff_id: uuid.UUID
    employee_number: str
    full_name: str
    department: str | None
    job_title: str
    employment_type: str
    employment_status: str
    hire_date: date


class StaffReportSummary(BaseModel):
    total_staff: int
    active_staff: int
    by_status: dict[str, int]


class StaffReportResponse(BaseModel):
    items: list[StaffReportItem]
    total: int
    summary: StaffReportSummary


# --- Saved filters ------------------------------------------------------


class SavedReportFilterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    report_type: str = Field(min_length=1, max_length=50)
    filter_config: dict[str, Any] = Field(default_factory=dict)


class SavedReportFilterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    report_type: str
    filter_config: dict[str, Any]
    created_at: datetime
    updated_at: datetime


# --- Report exports -----------------------------------------------------


class ReportExportCreate(BaseModel):
    report_type: str = Field(min_length=1, max_length=50)
    file_format: Literal["PDF", "XLSX", "CSV"]
    filter_config: dict[str, Any] = Field(default_factory=dict)


class ReportExportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_type: str
    file_format: str
    generated_by: uuid.UUID
    status: str
    stored_file_id: uuid.UUID | None
    filter_config: dict[str, Any]
    error_message: str | None
    requested_at: datetime
    completed_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


# --- Dashboards ---------------------------------------------------------


class AdminDashboard(BaseModel):
    active_students: int
    active_staff: int
    active_classes: int
    total_guardians: int
    collections_this_month: Decimal
    outstanding_total: Decimal


class HeadTeacherDashboard(BaseModel):
    active_students: int
    active_staff: int
    active_classes: int
    published_assessments: int
    attendance_rate: float


class TeacherDashboard(BaseModel):
    assigned_classes: int
    assigned_students: int
    today_sessions: int


class AccountantDashboard(BaseModel):
    collections_this_month: Decimal
    outstanding_total: Decimal
    overdue_invoice_count: int
    invoice_count: int
    payments_this_month: int


class ReceptionistDashboard(BaseModel):
    active_students: int
    students_admitted_this_month: int
    total_guardians: int
    enrollments_current_year: int


class DashboardSummary(BaseModel):
    generated_at: datetime
    views: list[str]
    admin: AdminDashboard | None = None
    head_teacher: HeadTeacherDashboard | None = None
    teacher: TeacherDashboard | None = None
    accountant: AccountantDashboard | None = None
    receptionist: ReceptionistDashboard | None = None
