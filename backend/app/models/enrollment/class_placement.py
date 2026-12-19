import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

PLACEMENT_REASONS = (
    "INITIAL_PLACEMENT",
    "PROMOTION",
    "TRANSFER",
    "ADMINISTRATIVE_CHANGE",
)


class ClassPlacement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A stretch of time that a student spends in one class.

    ``end_date`` is the last day in the class. A null ``end_date`` means the
    placement is active. The partial unique index allows only one active
    placement per enrollment. Closed placements form the history.
    """

    __tablename__ = "class_placements"

    enrollment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    class_section_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)

    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    reason: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="INITIAL_PLACEMENT",
        server_default="INITIAL_PLACEMENT",
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="date_order",
        ),
        CheckConstraint(
            "reason IN ('INITIAL_PLACEMENT', 'PROMOTION', 'TRANSFER', "
            "'ADMINISTRATIVE_CHANGE')",
            name="reason",
        ),
        Index(
            "uq_class_placements_one_active",
            "enrollment_id",
            unique=True,
            postgresql_where=text("end_date IS NULL"),
        ),
    )
