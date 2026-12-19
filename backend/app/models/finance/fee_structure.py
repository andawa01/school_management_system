import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class FeeStructure(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The charges for one grade level in one academic year."""

    __tablename__ = "fee_structures"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    grade_level_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("grade_levels.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    items: Mapped[list["FeeStructureItem"]] = relationship(
        lazy="selectin",
        order_by="FeeStructureItem.created_at",
    )

    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "grade_level_id",
            "name",
            name="uq_fee_structures_year_grade_name",
        ),
    )


class FeeStructureItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One charge line in a fee structure.

    An item with no term is an annual charge. An item with a term is a
    term-specific charge for the same academic year as its structure.
    """

    __tablename__ = "fee_structure_items"

    fee_structure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    fee_category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fee_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    academic_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    description: Mapped[str] = mapped_column(String(255), nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    __table_args__ = (CheckConstraint("amount > 0", name="amount"),)
