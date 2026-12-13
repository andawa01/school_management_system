import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.identity import Person
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

STUDENT_STATUSES = ("ACTIVE", "INACTIVE", "ARCHIVED")


class Student(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A student record.

    The personal details live in ``people``. A student links to exactly one
    person. The admission number is unique and is never recycled.
    """

    __tablename__ = "students"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    admission_number: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        unique=True,
    )

    admission_date: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    person: Mapped[Person] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'ARCHIVED')",
            name="status",
        ),
    )
