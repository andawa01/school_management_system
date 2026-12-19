import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

PROMOTION_DECISIONS = (
    "PROMOTE",
    "REPEAT",
    "TRANSFER",
    "WITHDRAW",
    "UNASSIGNED",
)
PROMOTION_DECISION_STATUSES = ("PROPOSED", "APPROVED", "REJECTED")


class PromotionDecision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One administrator decision about a student at the end of a year.

    A decision starts as PROPOSED. A different administrator must review
    it. Approval applies the decision: it creates the next year's
    enrollment, or closes the student's enrollment, and keeps the history.
    """

    __tablename__ = "promotion_decisions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source_academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    target_academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    decision: Mapped[str] = mapped_column(String(20), nullable=False)

    target_class_section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PROPOSED",
        server_default="PROPOSED",
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    proposed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "source_academic_year_id",
            name="uq_promotion_decisions_student_id_source_academic_year_id",
        ),
        CheckConstraint(
            "decision IN ('PROMOTE', 'REPEAT', 'TRANSFER', 'WITHDRAW', "
            "'UNASSIGNED')",
            name="decision",
        ),
        CheckConstraint(
            "status IN ('PROPOSED', 'APPROVED', 'REJECTED')",
            name="status",
        ),
    )
