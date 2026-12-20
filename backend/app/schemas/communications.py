"""Request and response schemas for communications."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

AudienceType = Literal[
    "ALL_STAFF",
    "TEACHING_STAFF",
    "ADMINISTRATIVE_STAFF",
    "FINANCE_STAFF",
]
AnnouncementStatus = Literal["DRAFT", "PUBLISHED", "ARCHIVED"]
NotificationChannel = Literal["IN_APP", "SMS", "EMAIL"]
NotificationDeliveryStatus = Literal["PENDING", "SENT", "DELIVERED", "FAILED"]
OutboxStatus = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]
AcademicEventType = Literal[
    "TERM_START",
    "TERM_END",
    "EXAM",
    "MEETING",
    "HOLIDAY",
    "ACTIVITY",
    "OTHER",
]
AcademicEventStatus = Literal["DRAFT", "PUBLISHED", "CANCELLED"]


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# --- Notifications ------------------------------------------------------


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_user_id: uuid.UUID
    template_id: uuid.UUID | None
    outbox_event_id: uuid.UUID | None
    title: str
    message: str
    channel: str
    delivery_status: str
    related_entity_type: str | None
    related_entity_id: uuid.UUID | None
    sent_at: datetime | None
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int


class NotificationReadAllResponse(BaseModel):
    updated: int


class NotificationPreferenceUpdate(BaseModel):
    channel: NotificationChannel
    is_enabled: bool


class NotificationPreferencesUpdate(BaseModel):
    preferences: list[NotificationPreferenceUpdate] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_channels(self) -> "NotificationPreferencesUpdate":
        channels = [item.channel for item in self.preferences]
        if len(channels) != len(set(channels)):
            raise ValueError("Each channel can appear only once.")
        return self


class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    channel: str
    is_enabled: bool


class DeliveryAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_number: int
    status: str
    provider_reference: str | None
    error_message: str | None
    attempted_at: datetime


class OutboxNotificationResponse(BaseModel):
    id: uuid.UUID
    recipient_user_id: uuid.UUID
    recipient_email: str | None
    title: str
    channel: str
    delivery_status: str
    read_at: datetime | None
    sent_at: datetime | None
    created_at: datetime
    attempts: list[DeliveryAttemptResponse]


class OutboxEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    event_id: uuid.UUID | None
    idempotency_key: str
    payload: dict[str, Any]
    status: str
    attempts: int
    available_at: datetime
    processed_at: datetime | None
    last_error: str | None
    created_at: datetime
    notifications: list[OutboxNotificationResponse]


# --- Announcements ------------------------------------------------------


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=10000)
    audience_types: list[AudienceType] = Field(min_length=1)
    publish_at: datetime | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def check_window(self) -> "AnnouncementCreate":
        if self.publish_at is not None:
            self.publish_at = _aware(self.publish_at)
        if self.expires_at is not None:
            self.expires_at = _aware(self.expires_at)
        if (
            self.publish_at is not None
            and self.expires_at is not None
            and self.expires_at <= self.publish_at
        ):
            raise ValueError("expires_at must be after publish_at.")
        return self


class AnnouncementUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    message: str | None = Field(default=None, min_length=1, max_length=10000)
    audience_types: list[AudienceType] | None = Field(default=None, min_length=1)
    publish_at: datetime | None = None
    expires_at: datetime | None = None


class AnnouncementResponse(BaseModel):
    id: uuid.UUID
    title: str
    message: str
    status: str
    publish_at: datetime | None
    expires_at: datetime | None
    created_by: uuid.UUID
    published_by: uuid.UUID | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    audience_types: list[str]


# --- Academic events ----------------------------------------------------


class AcademicEventCreate(BaseModel):
    academic_term_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    event_type: AcademicEventType
    start_at: datetime
    end_at: datetime
    is_all_day: bool = False
    location: str | None = Field(default=None, max_length=255)
    audience: AudienceType = "ALL_STAFF"

    @model_validator(mode="after")
    def check_times(self) -> "AcademicEventCreate":
        self.start_at = _aware(self.start_at)
        self.end_at = _aware(self.end_at)
        if self.end_at < self.start_at:
            raise ValueError("end_at must not be before start_at.")
        return self


class AcademicEventUpdate(BaseModel):
    academic_term_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    event_type: AcademicEventType | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    is_all_day: bool | None = None
    location: str | None = Field(default=None, max_length=255)
    audience: AudienceType | None = None


class AcademicEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_term_id: uuid.UUID | None
    title: str
    description: str | None
    event_type: str
    start_at: datetime
    end_at: datetime
    is_all_day: bool
    location: str | None
    audience: str
    status: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
