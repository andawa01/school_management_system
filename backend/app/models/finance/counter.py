from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class FinanceCounter(Base):
    """One row per finance document type and year.

    Holds the last sequence used. The generator increments this row with
    an atomic upsert, so two requests cannot get the same number. The
    counter only moves up, so a number is never recycled.
    """

    __tablename__ = "finance_counters"

    kind: Mapped[str] = mapped_column(String(30), primary_key=True)

    year: Mapped[int] = mapped_column(Integer, primary_key=True)

    last_value: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
