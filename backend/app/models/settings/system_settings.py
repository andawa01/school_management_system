import uuid
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class SystemSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One operational setting, stored as a key and a JSON value.

    Never store deployment secrets here. The API accepts only known keys.
    """

    __tablename__ = "system_settings"

    setting_key: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
    )

    setting_value: Mapped[Any] = mapped_column(
        JSONB,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
