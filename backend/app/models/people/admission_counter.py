from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AdmissionNumberCounter(Base):
    """One row per admission year. Holds the last sequence used.

    The generator increments this row with an atomic upsert, so two
    concurrent admissions cannot get the same number. The counter only
    moves up, so a number is never recycled.
    """

    __tablename__ = "admission_number_counters"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)

    last_value: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
