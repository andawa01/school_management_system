from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Index,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ACADEMIC_YEAR_STATUSES = ("PLANNED", "ACTIVE", "CLOSED")


class AcademicYear(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One school year.

    A partial unique index allows at most one row with ``is_current``.
    """

    __tablename__ = "academic_years"

    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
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

    is_current: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    __table_args__ = (
        CheckConstraint("end_date > start_date", name="date_order"),
        CheckConstraint(
            "status IN ('PLANNED', 'ACTIVE', 'CLOSED')",
            name="status",
        ),
        Index(
            "uq_academic_years_current",
            "is_current",
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )
