import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ENROLLMENT_STATUSES = ("ENROLLED", "COMPLETED", "WITHDRAWN", "TRANSFERRED")


class Enrollment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One student in one academic year.

    A student has at most one enrollment per academic year. An enrollment
    can exist without a class placement. Class placements are separate
    rows, so a student keeps a history of classes.
    """

    __tablename__ = "enrollments"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    enrollment_date: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ENROLLED",
        server_default="ENROLLED",
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "academic_year_id",
            name="uq_enrollments_student_id_academic_year_id",
        ),
        CheckConstraint(
            "status IN ('ENROLLED', 'COMPLETED', 'WITHDRAWN', 'TRANSFERRED')",
            name="status",
        ),
    )
