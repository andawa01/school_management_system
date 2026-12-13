import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.identity import Person
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.people.department import Department

STAFF_EMPLOYMENT_TYPES = ("FULL_TIME", "PART_TIME", "CONTRACT", "VOLUNTEER")
STAFF_EMPLOYMENT_STATUSES = ("ACTIVE", "ON_LEAVE", "SUSPENDED", "TERMINATED")


class Staff(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A staff record.

    Personal details live in ``people``. A staff record has no user
    account. A login account is separate and is created only by an
    authorized administrator.
    """

    __tablename__ = "staff"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    employee_number: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        unique=True,
    )

    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    job_title: Mapped[str] = mapped_column(String(100), nullable=False)

    employment_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="FULL_TIME",
        server_default="FULL_TIME",
    )

    employment_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    hire_date: Mapped[date] = mapped_column(Date, nullable=False)

    person: Mapped[Person] = relationship(lazy="joined")

    department: Mapped[Department | None] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint(
            "employment_type IN ('FULL_TIME', 'PART_TIME', 'CONTRACT', 'VOLUNTEER')",
            name="employment_type",
        ),
        CheckConstraint(
            "employment_status IN ('ACTIVE', 'ON_LEAVE', 'SUSPENDED', 'TERMINATED')",
            name="employment_status",
        ),
    )
