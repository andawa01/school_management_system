import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EditableEnrollmentStatus = Literal[
    "ENROLLED",
    "COMPLETED",
    "WITHDRAWN",
    "TRANSFERRED",
]
PlacementReason = Literal[
    "INITIAL_PLACEMENT",
    "ADMINISTRATIVE_CHANGE",
]
PromotionDecisionType = Literal[
    "PROMOTE",
    "REPEAT",
    "TRANSFER",
    "WITHDRAW",
    "UNASSIGNED",
]


# --- Enrollments -------------------------------------------------------


class EnrollmentCreate(BaseModel):
    student_id: uuid.UUID
    academic_year_id: uuid.UUID
    enrollment_date: date
    notes: str | None = Field(default=None, max_length=1000)


class EnrollmentUpdate(BaseModel):
    status: EditableEnrollmentStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class EnrollmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    academic_year_id: uuid.UUID
    enrollment_date: date
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


# --- Placements --------------------------------------------------------


class PlacementCreate(BaseModel):
    class_section_id: uuid.UUID
    start_date: date
    reason: PlacementReason = "INITIAL_PLACEMENT"
    notes: str | None = Field(default=None, max_length=1000)


class TransferCreate(BaseModel):
    class_section_id: uuid.UUID
    effective_date: date
    notes: str | None = Field(default=None, max_length=1000)


class ClassPlacementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    enrollment_id: uuid.UUID
    class_section_id: uuid.UUID
    start_date: date
    end_date: date | None
    reason: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


class RosterEntryResponse(BaseModel):
    enrollment_id: uuid.UUID
    placement_id: uuid.UUID
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    placement_start_date: date


# --- Class teacher assignments -----------------------------------------


class ClassTeacherAssignmentCreate(BaseModel):
    academic_year_id: uuid.UUID
    class_section_id: uuid.UUID
    staff_id: uuid.UUID
    effective_from: date
    effective_to: date | None = None


class ClassTeacherAssignmentUpdate(BaseModel):
    effective_to: date


class ClassTeacherAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    class_section_id: uuid.UUID
    staff_id: uuid.UUID
    effective_from: date
    effective_to: date | None
    created_at: datetime
    updated_at: datetime


# --- Promotion decisions -----------------------------------------------


class PromotionDecisionCreate(BaseModel):
    student_id: uuid.UUID
    source_academic_year_id: uuid.UUID
    target_academic_year_id: uuid.UUID
    decision: PromotionDecisionType
    target_class_section_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PromotionReview(BaseModel):
    approve: bool
    review_notes: str | None = Field(default=None, max_length=1000)


class PromotionDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    source_academic_year_id: uuid.UUID
    target_academic_year_id: uuid.UUID
    decision: str
    target_class_section_id: uuid.UUID | None
    status: str
    notes: str | None
    proposed_by_user_id: uuid.UUID
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_notes: str | None
    created_at: datetime
    updated_at: datetime
