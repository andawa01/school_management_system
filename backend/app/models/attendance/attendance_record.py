import uuid
from datetime import time

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ATTENDANCE_STATUSES = ("PRESENT", "ABSENT", "LATE", "EXCUSED", "HALF_DAY")


class AttendanceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One student's attendance in one session.

    A student has at most one record per session. Only students placed in
    the session's class on the attendance date can get a record.
    """

    __tablename__ = "attendance_records"

    attendance_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attendance_sessions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(String(20), nullable=False)

    arrival_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    recorded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "attendance_session_id",
            "student_id",
            name="uq_attendance_records_session_student",
        ),
        CheckConstraint(
            "status IN ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED', 'HALF_DAY')",
            name="status",
        ),
    )
