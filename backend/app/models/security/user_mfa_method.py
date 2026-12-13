import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class UserMfaMethod(UUIDPrimaryKeyMixin, Base):
    """One multi-factor method of a user.

    The TOTP secret is stored encrypted. A method is enabled only after
    the user confirms one valid code.
    """

    __tablename__ = "user_mfa_methods"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    method_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="TOTP",
    )

    secret_encrypted: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "method_type",
            name="uq_user_mfa_methods_user_id_method_type",
        ),
    )
