import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ATTENDANCE_SESSION_STATUSES = ("OPEN", "SUBMITTED", "LOCKED")
ATTENDANCE_SESSION_TYPES = ("FULL_DAY",)


class AttendanceSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One full-day attendance session for a class on a date.

    Version 1 has one session type, FULL_DAY. Only one session can exist
    for a class, date and session type. The status moves from OPEN to
    SUBMITTED and then to LOCKED.
    """

    __tablename__ = "attendance_sessions"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    academic_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    class_section_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)

    session_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="FULL_DAY",
        server_default="FULL_DAY",
    )

    taken_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPEN",
        server_default="OPEN",
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "class_section_id",
            "attendance_date",
            "session_type",
            name="uq_attendance_sessions_class_date_type",
        ),
        CheckConstraint(
            "session_type IN ('FULL_DAY')",
            name="session_type",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'SUBMITTED', 'LOCKED')",
            name="status",
        ),
    )
