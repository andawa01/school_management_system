import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ExamResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One student's marks in one assessment.

    The grade and points are snapshots calculated on the server from the
    assessment grading scale.
    """

    __tablename__ = "exam_results"

    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    marks_obtained: Mapped[int] = mapped_column(Integer, nullable=False)

    grade_snapshot: Mapped[str | None] = mapped_column(String(10), nullable=True)

    points_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)

    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    entered_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "assessment_id",
            "student_id",
            name="uq_exam_results_assessment_student",
        ),
        CheckConstraint("marks_obtained >= 0", name="marks_obtained"),
    )
