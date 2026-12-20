import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

TEMPLATE_CHANNELS = ("IN_APP", "SMS", "EMAIL")
NOTIFICATION_CHANNELS = ("IN_APP", "SMS", "EMAIL")
NOTIFICATION_DELIVERY_STATUSES = ("PENDING", "SENT", "DELIVERED", "FAILED")


class NotificationTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A reusable message for one channel."""

    __tablename__ = "notification_templates"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    channel: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="IN_APP",
        server_default="IN_APP",
    )

    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)

    body: Mapped[str] = mapped_column(Text, nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    __table_args__ = (
        CheckConstraint(
            "channel IN ('IN_APP', 'SMS', 'EMAIL')",
            name="channel",
        ),
    )


class Notification(UUIDPrimaryKeyMixin, Base):
    """One in-app message for one staff user."""

    __tablename__ = "notifications"

    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notification_templates.id", ondelete="SET NULL"),
        nullable=True,
    )

    outbox_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notification_outbox.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)

    message: Mapped[str] = mapped_column(Text, nullable=False)

    channel: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="IN_APP",
        server_default="IN_APP",
    )

    delivery_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    related_entity_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    attempts: Mapped[list["NotificationDeliveryAttempt"]] = relationship(
        lazy="selectin",
        order_by="NotificationDeliveryAttempt.attempt_number",
    )

    __table_args__ = (
        UniqueConstraint(
            "outbox_event_id",
            "recipient_user_id",
            "channel",
            name="uq_notifications_outbox_event_id_recipient_user_id_channel",
        ),
        CheckConstraint(
            "channel IN ('IN_APP', 'SMS', 'EMAIL')",
            name="channel",
        ),
        CheckConstraint(
            "delivery_status IN ('PENDING', 'SENT', 'DELIVERED', 'FAILED')",
            name="delivery_status",
        ),
    )


class NotificationPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Whether one user wants notifications on one channel."""

    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    channel: Mapped[str] = mapped_column(String(20), nullable=False)

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "channel",
            name="uq_notification_preferences_user_id_channel",
        ),
        CheckConstraint(
            "channel IN ('IN_APP', 'SMS', 'EMAIL')",
            name="channel",
        ),
    )


class NotificationDeliveryAttempt(UUIDPrimaryKeyMixin, Base):
    """One try to deliver or create a notification."""

    __tablename__ = "notification_delivery_attempts"

    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    provider_reference: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(String(20), nullable=False)

    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "notification_id",
            "attempt_number",
            name="uq_notification_delivery_attempts_notification_attempt",
        ),
        CheckConstraint("attempt_number >= 1", name="attempt_number"),
        CheckConstraint(
            "status IN ('PENDING', 'SENT', 'DELIVERED', 'FAILED')",
            name="status",
        ),
    )
