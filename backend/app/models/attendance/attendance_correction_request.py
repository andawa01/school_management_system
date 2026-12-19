import uuid
from datetime import datetime, time

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ATTENDANCE_REVIEW_STATUSES = ("PENDING", "APPROVED", "REJECTED")


class AttendanceCorrectionRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A request to change a submitted attendance record.

    The row keeps the old and proposed values, so the correction history
    stays complete. An authorized reviewer approves or rejects each
    request.
    """

    __tablename__ = "attendance_correction_requests"

    attendance_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attendance_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    old_status: Mapped[str] = mapped_column(String(20), nullable=False)

    proposed_status: Mapped[str] = mapped_column(String(20), nullable=False)

    old_arrival_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    proposed_arrival_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    old_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    proposed_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    review_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "old_status IN ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED', 'HALF_DAY')",
            name="old_status",
        ),
        CheckConstraint(
            "proposed_status IN ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED', "
            "'HALF_DAY')",
            name="proposed_status",
        ),
        CheckConstraint(
            "review_status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="review_status",
        ),
    )
