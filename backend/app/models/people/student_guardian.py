import uuid

from sqlalchemy import Boolean, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import relationship as orm_relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.people.guardian import Guardian


class StudentGuardian(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A link between one student and one guardian.

    A student may have several guardians, and a guardian may be linked to
    several students. Only one guardian per student may be primary.
    """

    __tablename__ = "student_guardians"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    guardian_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("guardians.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    relationship: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    is_emergency_contact: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    can_receive_notifications: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    guardian: Mapped[Guardian] = orm_relationship(lazy="joined")

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "guardian_id",
            name="uq_student_guardians_student_id_guardian_id",
        ),
        Index(
            "uq_student_guardians_one_primary",
            "student_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
    )
