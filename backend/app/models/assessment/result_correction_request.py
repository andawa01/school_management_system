import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

RESULT_CORRECTION_STATUSES = ("PENDING", "APPROVED", "REJECTED")


class ResultCorrectionRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A request to change marks on an approved or published result.

    A result can have one pending request at a time. Approval changes the
    result through the revision history.
    """

    __tablename__ = "result_correction_requests"

    exam_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exam_results.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    original_marks: Mapped[int] = mapped_column(Integer, nullable=False)

    proposed_marks: Mapped[int] = mapped_column(Integer, nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint("original_marks >= 0", name="original_marks"),
        CheckConstraint("proposed_marks >= 0", name="proposed_marks"),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="status",
        ),
        Index(
            "uq_result_correction_requests_one_pending",
            "exam_result_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )
