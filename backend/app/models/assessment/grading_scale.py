import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

GRADING_SCALE_STATUSES = ("DRAFT", "ACTIVE", "ARCHIVED")


class GradingScale(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A versioned grading scale.

    A scale name can have many versions. Only one version of a name can be
    ACTIVE at a time. A version used by published results must not change.
    """

    __tablename__ = "grading_scales"

    name: Mapped[str] = mapped_column(String(100), nullable=False)

    version: Mapped[int] = mapped_column(Integer, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )

    levels: Mapped[list["GradingScaleLevel"]] = relationship(
        lazy="selectin",
        order_by="GradingScaleLevel.minimum_percentage",
    )

    __table_args__ = (
        UniqueConstraint(
            "name",
            "version",
            name="uq_grading_scales_name_version",
        ),
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')",
            name="status",
        ),
        Index(
            "uq_grading_scales_one_active",
            "name",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )


class GradingScaleLevel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One grade and its percentage range on a grading scale.

    The range is inclusive on both ends. Ranges on one scale must not
    overlap.
    """

    __tablename__ = "grading_scale_levels"

    grading_scale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("grading_scales.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    minimum_percentage: Mapped[int] = mapped_column(Integer, nullable=False)

    maximum_percentage: Mapped[int] = mapped_column(Integer, nullable=False)

    grade: Mapped[str] = mapped_column(String(10), nullable=False)

    points: Mapped[int] = mapped_column(Integer, nullable=False)

    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "minimum_percentage >= 0 AND minimum_percentage <= 100",
            name="minimum_percentage",
        ),
        CheckConstraint(
            "maximum_percentage >= 0 AND maximum_percentage <= 100",
            name="maximum_percentage",
        ),
        CheckConstraint(
            "minimum_percentage < maximum_percentage",
            name="range_order",
        ),
        CheckConstraint("points >= 0", name="points"),
        UniqueConstraint(
            "grading_scale_id",
            "grade",
            name="uq_grading_scale_levels_scale_grade",
        ),
    )
