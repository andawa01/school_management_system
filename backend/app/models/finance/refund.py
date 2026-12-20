import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

REFUND_STATUSES = ("PENDING", "APPROVED", "COMPLETED", "FAILED", "REJECTED")


class Refund(UUIDPrimaryKeyMixin, Base):
    """A request to return money from one payment.

    A refund must be requested, approved by a different user, and then
    processed. The original payment and its allocations are never changed.
    """

    __tablename__ = "refunds"

    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    refund_reference: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        unique=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    processed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    allocations: Mapped[list["RefundAllocation"]] = relationship(
        lazy="selectin",
        order_by="RefundAllocation.created_at",
    )

    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'COMPLETED', 'FAILED', 'REJECTED')",
            name="status",
        ),
    )


class RefundAllocation(UUIDPrimaryKeyMixin, Base):
    """The part of a refund that reduces an invoice payment allocation."""

    __tablename__ = "refund_allocations"

    refund_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("refunds.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    payment_allocation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_allocations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (CheckConstraint("amount > 0", name="amount"),)
