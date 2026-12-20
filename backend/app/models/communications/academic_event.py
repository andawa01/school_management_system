import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ACADEMIC_EVENT_STATUSES = ("DRAFT", "PUBLISHED", "CANCELLED")
ACADEMIC_EVENT_TYPES = (
    "TERM_START",
    "TERM_END",
    "EXAM",
    "MEETING",
    "HOLIDAY",
    "ACTIVITY",
    "OTHER",
)
ACADEMIC_EVENT_AUDIENCES = (
    "ALL_STAFF",
    "TEACHING_STAFF",
    "ADMINISTRATIVE_STAFF",
    "FINANCE_STAFF",
)


class AcademicEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One-time academic calendar event.

    Recurring events are not supported in Version 1.
    """

    __tablename__ = "academic_events"

    academic_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)

    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    event_type: Mapped[str] = mapped_column(String(30), nullable=False)

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    is_all_day: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    location: Mapped[str | None] = mapped_column(String(255), nullable=True)

    audience: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="ALL_STAFF",
        server_default="ALL_STAFF",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('TERM_START', 'TERM_END', 'EXAM', "
            "'MEETING', 'HOLIDAY', 'ACTIVITY', 'OTHER')",
            name="event_type",
        ),
        CheckConstraint(
            "audience IN ('ALL_STAFF', 'TEACHING_STAFF', "
            "'ADMINISTRATIVE_STAFF', 'FINANCE_STAFF')",
            name="audience",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'PUBLISHED', 'CANCELLED')",
            name="status",
        ),
        CheckConstraint("end_at >= start_at", name="date_order"),
    )
