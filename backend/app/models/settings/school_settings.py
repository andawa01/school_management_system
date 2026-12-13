from sqlalchemy import (
    Boolean,
    CheckConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class SchoolSettings(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The one school profile record.

    The ``singleton`` column is always true. Its unique constraint makes a
    second row impossible. The API never shows it.
    """

    __tablename__ = "school_settings"

    singleton: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    school_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    school_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    address: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    phone: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    currency_code: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint("singleton", name="singleton"),
        UniqueConstraint("singleton", name="uq_school_settings_singleton"),
    )
