import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ClassTeacherAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The class teacher of one class section in one academic year.

    A class section is reusable across years, so the class teacher belongs
    to this year-specific assignment and not to the section itself.
    ``effective_to`` is the last day. A null value means the assignment is
    still active.
    """

    __tablename__ = "class_teacher_assignments"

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
            "uq_class_teacher_assignments_one_active",
            "academic_year_id",
            "class_section_id",
            unique=True,
            postgresql_where=text("effective_to IS NULL"),
        ),
    )
