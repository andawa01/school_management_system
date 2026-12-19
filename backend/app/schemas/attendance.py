import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AttendanceStatus = Literal["PRESENT", "ABSENT", "LATE", "EXCUSED", "HALF_DAY"]
SessionType = Literal["FULL_DAY"]


class AttendanceSessionCreate(BaseModel):
    class_section_id: uuid.UUID
    attendance_date: date
    session_type: SessionType = "FULL_DAY"
    notes: str | None = Field(default=None, max_length=1000)


class AttendanceSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_term_id: uuid.UUID | None
    class_section_id: uuid.UUID
    attendance_date: date
    session_type: str
    taken_by: uuid.UUID
    status: str
    notes: str | None
    submitted_at: datetime | None
    locked_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AttendanceRecordEntry(BaseModel):
    student_id: uuid.UUID
    status: AttendanceStatus
    arrival_time: time | None = None
    remarks: str | None = Field(default=None, max_length=500)


class BulkAttendanceRequest(BaseModel):
    records: list[AttendanceRecordEntry] = Field(min_length=1)


class AttendanceRecordResponse(BaseModel):
    id: uuid.UUID
    attendance_session_id: uuid.UUID
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    status: str
    arrival_time: time | None
    remarks: str | None
    recorded_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class AttendanceCorrectionCreate(BaseModel):
    attendance_record_id: uuid.UUID
    proposed_status: AttendanceStatus
    proposed_arrival_time: time | None = None
    proposed_remarks: str | None = Field(default=None, max_length=500)
    reason: str = Field(min_length=1, max_length=1000)


class AttendanceCorrectionReview(BaseModel):
    approve: bool
    review_comment: str | None = Field(default=None, max_length=1000)


class AttendanceCorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    attendance_record_id: uuid.UUID
    requested_by: uuid.UUID
    old_status: str
    proposed_status: str
    old_arrival_time: time | None
    proposed_arrival_time: time | None
    old_remarks: str | None
    proposed_remarks: str | None
    reason: str
    reviewed_by: uuid.UUID | None
    review_status: str
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AttendanceSummaryResponse(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    present: int
    absent: int
    late: int
    excused: int
    half_day: int
    total: int
    attendance_rate: float
