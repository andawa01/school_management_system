import uuid
from datetime import date, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    SmallInteger,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

# ISO weekday numbers: Monday is 1 and Sunday is 7.
MIN_DAY_OF_WEEK = 1
MAX_DAY_OF_WEEK = 7


class TimetableSlot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One weekly recurring lesson in a class subject assignment.

    ``effective_from`` and ``effective_to`` limit the dates on which the
    weekly lesson applies. A null ``effective_to`` means the lesson stays
    in the timetable until it is ended. Ended slots stay in the database
    as timetable history.
    """

    __tablename__ = "timetable_slots"

    class_subject_assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_subject_assignments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    start_time: Mapped[time] = mapped_column(Time, nullable=False)

    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    effective_from: Mapped[date] = mapped_column(Date, nullable=False)

    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "day_of_week BETWEEN 1 AND 7",
            name="day_of_week",
        ),
        CheckConstraint("end_time > start_time", name="time_order"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name="date_order",
        ),
    )
