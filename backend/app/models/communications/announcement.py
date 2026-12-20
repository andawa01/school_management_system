import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

ANNOUNCEMENT_STATUSES = ("DRAFT", "PUBLISHED", "ARCHIVED")
ANNOUNCEMENT_AUDIENCE_TYPES = (
    "ALL_STAFF",
    "TEACHING_STAFF",
    "ADMINISTRATIVE_STAFF",
    "FINANCE_STAFF",
)


class Announcement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A staff announcement. Staff see it when it is published and active."""

    __tablename__ = "announcements"

    title: Mapped[str] = mapped_column(String(200), nullable=False)

    message: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )

    publish_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    published_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    audiences: Mapped[list["AnnouncementAudience"]] = relationship(
        lazy="selectin",
        order_by="AnnouncementAudience.created_at",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')",
            name="status",
        ),
        CheckConstraint(
            "expires_at IS NULL OR publish_at IS NULL OR expires_at > publish_at",
            name="publish_window",
        ),
    )


class AnnouncementAudience(UUIDPrimaryKeyMixin, Base):
    """One staff group that can see an announcement."""

    __tablename__ = "announcement_audiences"

    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    audience_type: Mapped[str] = mapped_column(String(50), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "announcement_id",
            "audience_type",
            name="uq_announcement_audiences_announcement_id_audience_type",
        ),
        CheckConstraint(
            "audience_type IN ('ALL_STAFF', 'TEACHING_STAFF', "
            "'ADMINISTRATIVE_STAFF', 'FINANCE_STAFF')",
            name="audience_type",
        ),
    )
