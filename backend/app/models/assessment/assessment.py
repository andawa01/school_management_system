import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ASSESSMENT_TYPES = ("CAT", "MIDTERM", "ENDTERM", "ASSIGNMENT", "PRACTICAL")
ASSESSMENT_OPERATIONAL_STATUSES = ("OPEN", "CLOSED", "CANCELLED")
ASSESSMENT_WORKFLOW_STATUSES = (
    "NOT_SUBMITTED",
    "SUBMITTED",
    "RETURNED",
    "APPROVED",
    "PUBLISHED",
)


class Assessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One assessment event for a class, subject and term.

    Operational status controls result entry (OPEN, CLOSED, CANCELLED).
    Workflow status follows the results through submission, review and
    publication (NOT_SUBMITTED, SUBMITTED, RETURNED, APPROVED, PUBLISHED).
    """

    __tablename__ = "assessments"

    academic_term_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    class_section_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    grading_scale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("grading_scales.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)

    assessment_type: Mapped[str] = mapped_column(String(20), nullable=False)

    assessment_date: Mapped[date] = mapped_column(Date, nullable=False)

    maximum_marks: Mapped[int] = mapped_column(Integer, nullable=False)

    weight_percentage: Mapped[int | None] = mapped_column(Integer, nullable=True)

    operational_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPEN",
        server_default="OPEN",
    )

    workflow_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NOT_SUBMITTED",
        server_default="NOT_SUBMITTED",
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    submitted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    returned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    published_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('CAT', 'MIDTERM', 'ENDTERM', "
            "'ASSIGNMENT', 'PRACTICAL')",
            name="assessment_type",
        ),
        CheckConstraint("maximum_marks > 0", name="maximum_marks"),
        CheckConstraint(
            "weight_percentage IS NULL OR "
            "(weight_percentage > 0 AND weight_percentage <= 100)",
            name="weight_percentage",
        ),
        CheckConstraint(
            "operational_status IN ('OPEN', 'CLOSED', 'CANCELLED')",
            name="operational_status",
        ),
        CheckConstraint(
            "workflow_status IN ('NOT_SUBMITTED', 'SUBMITTED', 'RETURNED', "
            "'APPROVED', 'PUBLISHED')",
            name="workflow_status",
        ),
    )
