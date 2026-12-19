import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

PAYMENT_STATUSES = (
    "PENDING",
    "COMPLETED",
    "PARTIALLY_REVERSED",
    "REVERSED",
    "FAILED",
)


class PaymentMethod(UUIDPrimaryKeyMixin, Base):
    """A way a payment arrives, such as cash or bank transfer."""

    __tablename__ = "payment_methods"

    name: Mapped[str] = mapped_column(String(100), nullable=False)

    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One manual payment from a student.

    Payments are never deleted or silently overwritten. Allocations to
    invoices and later corrections are separate records.
    """

    __tablename__ = "payments"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    payment_reference: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        unique=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    payment_method_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    transaction_reference: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    payment_date: Mapped[date] = mapped_column(Date, nullable=False)

    recorded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(25),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    receipt_number: Mapped[str | None] = mapped_column(
        String(40),
        nullable=True,
        unique=True,
    )

    receipt_issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    allocations: Mapped[list["PaymentAllocation"]] = relationship(
        lazy="selectin",
        order_by="PaymentAllocation.created_at",
    )

    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(
            "status IN ('PENDING', 'COMPLETED', 'PARTIALLY_REVERSED', "
            "'REVERSED', 'FAILED')",
            name="status",
        ),
    )


class PaymentAllocation(UUIDPrimaryKeyMixin, Base):
    """The part of a payment applied to one invoice."""

    __tablename__ = "payment_allocations"

    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    amount_allocated: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (CheckConstraint("amount_allocated > 0", name="amount_allocated"),)


class PaymentTransaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A provider or manual transaction event for a payment.

    Idempotency keys and provider references are unique, so an event
    cannot be processed twice.
    """

    __tablename__ = "payment_transactions"

    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    provider: Mapped[str] = mapped_column(String(40), nullable=False)

    provider_reference: Mapped[str] = mapped_column(String(120), nullable=False)

    external_transaction_id: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        unique=True,
    )

    transaction_status: Mapped[str] = mapped_column(String(30), nullable=False)

    response_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_reference",
            name="uq_payment_transactions_provider_reference",
        ),
    )
