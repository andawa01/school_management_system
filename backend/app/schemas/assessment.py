import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

GradingScaleStatus = Literal["DRAFT", "ACTIVE", "ARCHIVED"]
AssessmentType = Literal["CAT", "MIDTERM", "ENDTERM", "ASSIGNMENT", "PRACTICAL"]
AssessmentOperationalStatus = Literal["OPEN", "CLOSED", "CANCELLED"]
AssessmentWorkflowStatus = Literal[
    "NOT_SUBMITTED",
    "SUBMITTED",
    "RETURNED",
    "APPROVED",
    "PUBLISHED",
]
ResultCorrectionStatus = Literal["PENDING", "APPROVED", "REJECTED"]


# --- Grading scales ----------------------------------------------------


class GradingScaleLevelCreate(BaseModel):
    minimum_percentage: int = Field(ge=0, le=100)
    maximum_percentage: int = Field(ge=0, le=100)
    grade: str = Field(min_length=1, max_length=10)
    points: int = Field(ge=0)
    description: str | None = Field(default=None, max_length=500)


class GradingScaleLevelUpdate(BaseModel):
    minimum_percentage: int | None = Field(default=None, ge=0, le=100)
    maximum_percentage: int | None = Field(default=None, ge=0, le=100)
    grade: str | None = Field(default=None, min_length=1, max_length=10)
    points: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=500)


class GradingScaleLevelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    grading_scale_id: uuid.UUID
    minimum_percentage: int
    maximum_percentage: int
    grade: str
    points: int
    description: str | None
    created_at: datetime
    updated_at: datetime


class GradingScaleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)
    status: GradingScaleStatus = "DRAFT"


class GradingScaleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    version: int | None = Field(default=None, ge=1)
    status: GradingScaleStatus | None = None


class GradingScaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    version: int
    status: str
    levels: list[GradingScaleLevelResponse]
    created_at: datetime
    updated_at: datetime


# --- Assessments -------------------------------------------------------


class AssessmentCreate(BaseModel):
    academic_term_id: uuid.UUID
    class_section_id: uuid.UUID
    subject_id: uuid.UUID
    grading_scale_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    assessment_type: AssessmentType
    assessment_date: date
    maximum_marks: int = Field(gt=0)
    weight_percentage: int | None = Field(default=None, ge=1, le=100)
    operational_status: AssessmentOperationalStatus = "OPEN"


class AssessmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    assessment_type: AssessmentType | None = None
    assessment_date: date | None = None
    maximum_marks: int | None = Field(default=None, gt=0)
    weight_percentage: int | None = Field(default=None, ge=1, le=100)
    grading_scale_id: uuid.UUID | None = None
    operational_status: AssessmentOperationalStatus | None = None


class AssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_term_id: uuid.UUID
    class_section_id: uuid.UUID
    subject_id: uuid.UUID
    grading_scale_id: uuid.UUID
    title: str
    assessment_type: str
    assessment_date: date
    maximum_marks: int
    weight_percentage: int | None
    operational_status: str
    workflow_status: str
    created_by: uuid.UUID
    submitted_by: uuid.UUID | None
    submitted_at: datetime | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    review_comment: str | None
    returned_at: datetime | None
    published_by: uuid.UUID | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AssessmentReview(BaseModel):
    decision: Literal["APPROVE", "RETURN"]
    review_comment: str | None = Field(default=None, max_length=1000)


# --- Results -----------------------------------------------------------


class ResultEntry(BaseModel):
    student_id: uuid.UUID
    marks_obtained: int = Field(ge=0)
    remarks: str | None = Field(default=None, max_length=500)


class BulkResultsRequest(BaseModel):
    results: list[ResultEntry] = Field(min_length=1)


class ExamResultResponse(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    marks_obtained: int
    grade_snapshot: str | None
    points_snapshot: int | None
    remarks: str | None
    entered_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ResultCorrectionCreate(BaseModel):
    exam_result_id: uuid.UUID
    proposed_marks: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=1000)


class ResultCorrectionReview(BaseModel):
    approve: bool
    review_comment: str | None = Field(default=None, max_length=1000)


class ResultCorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_result_id: uuid.UUID
    requested_by: uuid.UUID
    original_marks: int
    proposed_marks: int
    reason: str
    status: str
    reviewed_by: uuid.UUID | None
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ResultRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_result_id: uuid.UUID
    previous_marks: int
    new_marks: int
    previous_grade: str | None
    new_grade: str | None
    previous_points: int | None
    new_points: int | None
    reason: str
    authorized_by: uuid.UUID
    created_at: datetime


class PublishedResultResponse(BaseModel):
    result_id: uuid.UUID
    assessment_id: uuid.UUID
    academic_term_id: uuid.UUID
    assessment_title: str
    assessment_type: str
    assessment_date: date
    maximum_marks: int
    class_section_id: uuid.UUID
    class_section_name: str
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    marks_obtained: int
    grade_snapshot: str | None
    points_snapshot: int | None
    percentage: float
    published_at: datetime | None


class ReportCardResponse(BaseModel):
    student_id: uuid.UUID
    admission_number: str
    first_name: str
    last_name: str
    academic_term_id: uuid.UUID
    results: list[PublishedResultResponse]
    total_points: int
    average_percentage: float
