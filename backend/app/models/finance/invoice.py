import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

INVOICE_STATUSES = (
    "DRAFT",
    "ISSUED",
    "PARTIALLY_PAID",
    "PAID",
    "OVERDUE",
    "VOID",
)

INVOICE_ADJUSTMENT_TYPES = ("DISCOUNT", "CREDIT", "ADDITIONAL_CHARGE")


class Invoice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A fee invoice for one student enrollment.

    An invoice with no term is an annual invoice. A term-specific invoice
    must use a term in the same academic year.
    """

    __tablename__ = "invoices"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    enrollment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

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

    invoice_number: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        unique=True,
    )

    issue_date: Mapped[date] = mapped_column(Date, nullable=False)

    due_date: Mapped[date] = mapped_column(Date, nullable=False)

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )

    issued_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    items: Mapped[list["InvoiceItem"]] = relationship(
        lazy="selectin",
        order_by="InvoiceItem.created_at",
    )

    adjustments: Mapped[list["InvoiceAdjustment"]] = relationship(
        lazy="selectin",
        order_by="InvoiceAdjustment.created_at",
    )

    __table_args__ = (
        CheckConstraint("due_date >= issue_date", name="date_order"),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        CheckConstraint(
            "status IN ('DRAFT', 'ISSUED', 'PARTIALLY_PAID', 'PAID', "
            "'OVERDUE', 'VOID')",
            name="status",
        ),
    )


class InvoiceItem(UUIDPrimaryKeyMixin, Base):
    """One snapshot line on an invoice.

    The description and amounts copy the fee structure at generation time,
    so later fee structure edits do not change issued invoices.
    """

    __tablename__ = "invoice_items"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    fee_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("fee_categories.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    description: Mapped[str] = mapped_column(String(255), nullable=False)

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("1.00"),
        server_default="1",
    )

    unit_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_amount >= 0", name="unit_amount"),
        CheckConstraint("total_amount >= 0", name="total_amount"),
    )


class InvoiceAdjustment(UUIDPrimaryKeyMixin, Base):
    """A discount, credit or extra charge added to an invoice."""

    __tablename__ = "invoice_adjustments"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    type: Mapped[str] = mapped_column(String(20), nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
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
            "type IN ('DISCOUNT', 'CREDIT', 'ADDITIONAL_CHARGE')",
            name="type",
        ),
        CheckConstraint("amount > 0", name="amount"),
    )
