import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ClassSubjectAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A subject taught by a staff member to a class in one academic year.

    ``effective_to`` is the last day. A null value means the assignment is
    still active. The same class and subject cannot have two overlapping
    assignments in one academic year.
    """

    __tablename__ = "class_subject_assignments"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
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

    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    effective_from: Mapped[date] = mapped_column(Date, nullable=False)

    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name="date_order",
        ),
        Index(
            "uq_class_subject_assignments_one_active",
            "academic_year_id",
            "class_section_id",
            "subject_id",
            unique=True,
            postgresql_where=text("effective_to IS NULL"),
        ),
    )
