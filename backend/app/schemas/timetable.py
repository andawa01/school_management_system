import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

# --- Class subject assignments -----------------------------------------


class ClassSubjectAssignmentCreate(BaseModel):
    academic_year_id: uuid.UUID
    class_section_id: uuid.UUID
    subject_id: uuid.UUID
    staff_id: uuid.UUID
    effective_from: date
    effective_to: date | None = None


class ClassSubjectAssignmentUpdate(BaseModel):
    staff_id: uuid.UUID | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class ClassSubjectAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    class_section_id: uuid.UUID
    subject_id: uuid.UUID
    staff_id: uuid.UUID
    effective_from: date
    effective_to: date | None
    created_at: datetime
    updated_at: datetime


# --- Timetable slots ---------------------------------------------------


class TimetableSlotCreate(BaseModel):
    """Create a weekly lesson. Monday is 1 and Sunday is 7."""

    class_subject_assignment_id: uuid.UUID
    room_id: uuid.UUID | None = None
    day_of_week: int = Field(ge=1, le=7)
    start_time: time
    end_time: time
    effective_from: date
    effective_to: date | None = None


class TimetableSlotUpdate(BaseModel):
    room_id: uuid.UUID | None = None
    day_of_week: int | None = Field(default=None, ge=1, le=7)
    start_time: time | None = None
    end_time: time | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class TimetableSlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    class_subject_assignment_id: uuid.UUID
    room_id: uuid.UUID | None
    day_of_week: int
    start_time: time
    end_time: time
    effective_from: date
    effective_to: date | None
    created_at: datetime
    updated_at: datetime


class TimetableSlotView(BaseModel):
    """A timetable slot with the names needed by class and teacher views."""

    slot_id: uuid.UUID
    assignment_id: uuid.UUID
    academic_year_id: uuid.UUID
    class_section_id: uuid.UUID
    class_section_name: str
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    staff_id: uuid.UUID
    staff_name: str
    room_id: uuid.UUID | None
    room_name: str | None
    day_of_week: int
    start_time: time
    end_time: time
    effective_from: date
    effective_to: date | None
