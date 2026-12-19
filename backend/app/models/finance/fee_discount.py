import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

DISCOUNT_TYPES = ("PERCENTAGE", "FIXED_AMOUNT")


class FeeDiscount(UUIDPrimaryKeyMixin, Base):
    """An approved discount for one student.

    The discount settings are used when an invoice is generated. Each
    applied discount is stored as an invoice adjustment, so old invoices
    do not change when a discount is edited or deactivated.
    """

    __tablename__ = "fee_discounts"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)

    discount_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    academic_year_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    academic_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    approved_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "discount_type IN ('PERCENTAGE', 'FIXED_AMOUNT')",
            name="discount_type",
        ),
        CheckConstraint(
            "(discount_type = 'PERCENTAGE' AND discount_value > 0 "
            "AND discount_value <= 100) OR "
            "(discount_type = 'FIXED_AMOUNT' AND discount_value > 0)",
            name="discount_value",
        ),
    )
