import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class AcademicTerm(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One term inside an academic year.

    Term dates must stay inside the year and must not overlap. The API
    checks that, because the rule spans several rows.
    """

    __tablename__ = "academic_terms"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    term_number: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PLANNED",
        server_default="PLANNED",
    )

    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "term_number",
            name="uq_academic_terms_academic_year_id_term_number",
        ),
        CheckConstraint("end_date > start_date", name="date_order"),
        CheckConstraint("term_number >= 1", name="term_number"),
        CheckConstraint(
            "status IN ('PLANNED', 'ACTIVE', 'CLOSED')",
            name="status",
        ),
    )
