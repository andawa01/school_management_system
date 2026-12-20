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

ADJUSTMENT_REQUEST_TYPES = ("REVERSAL", "CORRECTION")
ADJUSTMENT_REQUEST_STATUSES = ("PENDING", "APPROVED", "REJECTED")


class PaymentAdjustmentRequest(UUIDPrimaryKeyMixin, Base):
    """A request to reverse or correct a payment.

    The request is reviewed by a different user. An approved REVERSAL
    request can then be processed, which creates a payment reversal.
    """

    __tablename__ = "payment_adjustment_requests"

    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    request_type: Mapped[str] = mapped_column(String(20), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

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

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "request_type IN ('REVERSAL', 'CORRECTION')",
            name="request_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="status",
        ),
    )


class PaymentReversal(UUIDPrimaryKeyMixin, Base):
    """An approved and processed reduction of a payment."""

    __tablename__ = "payment_reversals"

    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    payment_adjustment_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_adjustment_requests.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    processed_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    allocations: Mapped[list["PaymentReversalAllocation"]] = relationship(
        lazy="selectin",
        order_by="PaymentReversalAllocation.created_at",
    )

    __table_args__ = (CheckConstraint("amount > 0", name="amount"),)


class PaymentReversalAllocation(UUIDPrimaryKeyMixin, Base):
    """The part of a reversal that reduces an invoice payment allocation."""

    __tablename__ = "payment_reversal_allocations"

    payment_reversal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_reversals.id", ondelete="RESTRICT"),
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
