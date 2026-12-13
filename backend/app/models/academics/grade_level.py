from sqlalchemy import (
    Boolean,
    CheckConstraint,
    SmallInteger,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class GradeLevel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A grade, such as Grade 1 or Form 2."""

    __tablename__ = "grade_levels"

    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
    )

    code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
    )

    sequence: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        unique=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    __table_args__ = (CheckConstraint("sequence >= 1", name="sequence"),)
