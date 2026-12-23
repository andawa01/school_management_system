"""In-app notifications backed by a transactional outbox.

Business operations call ``enqueue_event`` in the same transaction as the
change they describe. The caller commits. A worker later calls
``process_outbox_event`` to create the notifications.

Retries are safe: the outbox row is locked, an event is completed once,
and one notification per recipient and channel is allowed per event.
"""

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.models.communications import (
    NOTIFICATION_CHANNELS,
    Notification,
    NotificationDeliveryAttempt,
    NotificationOutbox,
    NotificationPreference,
    NotificationTemplate,
)
from app.models.identity import Role, User, UserRoleAssignment

DEFAULT_PREFERENCES: dict[str, bool] = {
    "IN_APP": True,
    "SMS": False,
    "EMAIL": False,
}


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    clean = str(value).strip()
    return clean or None


def _parse_uuid(value: Any, field_name: str) -> uuid.UUID | None:
    if value is None:
        return None
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        raise BadRequestError(
            f"The outbox payload has an invalid {field_name}.",
        ) from None


async def enqueue_event(
    db: AsyncSession,
    *,
    event_type: str,
    event_id: uuid.UUID | None,
    idempotency_key: str,
    payload: dict[str, Any],
    available_at: datetime | None = None,
) -> NotificationOutbox:
    """Add one outbox event. Return the existing event for the same key."""

    existing = (
        await db.execute(
            select(NotificationOutbox).where(
                NotificationOutbox.idempotency_key == idempotency_key,
            )
        )
    ).scalar_one_or_none()

    if existing is not None:
        return existing

    event = NotificationOutbox(
        event_type=event_type,
        event_id=event_id,
        idempotency_key=idempotency_key,
        payload=payload,
        status="PENDING",
        attempts=0,
        available_at=available_at or datetime.now(UTC),
    )
    db.add(event)
    await db.flush()
    return event


async def _lock_outbox_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> NotificationOutbox:
    event = (
        await db.execute(
            select(NotificationOutbox)
            .where(NotificationOutbox.id == event_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if event is None:
        raise NotFoundError("The notification event does not exist.")

    return event


async def _recipient_ids(
    db: AsyncSession,
    *,
    user_ids: list[Any] | None,
    roles: list[str] | None,
) -> set[uuid.UUID]:
    recipients: set[uuid.UUID] = set()

    if user_ids:
        parsed = {
            recipient
            for raw in user_ids
            if (recipient := _parse_uuid(raw, "recipient user id")) is not None
        }
        if parsed:
            rows = await db.execute(
                select(User.id).where(
                    User.id.in_(parsed),
                    User.is_active.is_(True),
                )
            )
            recipients.update(rows.scalars())

    if roles:
        rows = await db.execute(
            select(User.id)
            .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(
                Role.name.in_(roles),
                User.is_active.is_(True),
            )
        )
        recipients.update(rows.scalars())

    return recipients


def _notification_content(
    payload: dict[str, Any],
    template: NotificationTemplate | None,
) -> tuple[str, str]:
    title = _clean_text(payload.get("title"))
    message = _clean_text(payload.get("message"))

    if template is not None and template.is_active:
        title = title or _clean_text(template.subject)
        message = message or _clean_text(template.body)

    if not title or not message:
        raise BadRequestError("The notification event has no content.")

    return title, message


async def process_outbox_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> NotificationOutbox:
    """Turn one outbox event into in-app notifications.

    The caller commits. Calling this again for a completed event does
    nothing, so retries cannot create duplicate notifications.
    """

    event = await _lock_outbox_event(db, event_id)

    if event.status == "COMPLETED":
        return event

    if event.status == "FAILED":
        raise ConflictError("The notification event has failed.")

    event.status = "PROCESSING"
    await db.flush()

    payload = event.payload or {}
    template_name = _clean_text(payload.get("template_name"))
    template: NotificationTemplate | None = None

    if template_name:
        template = (
            await db.execute(
                select(NotificationTemplate).where(
                    NotificationTemplate.name == template_name,
                )
            )
        ).scalar_one_or_none()

    title, message = _notification_content(payload, template)
    related_type = _clean_text(payload.get("related_entity_type"))
    related_id = _parse_uuid(
        payload.get("related_entity_id"),
        "related entity id",
    )

    user_ids = payload.get("recipient_user_ids")
    roles = payload.get("recipient_roles")
    if user_ids is not None and not isinstance(user_ids, list):
        raise BadRequestError("recipient_user_ids must be a list.")
    if roles is not None and not isinstance(roles, list):
        raise BadRequestError("recipient_roles must be a list.")

    recipients = await _recipient_ids(
        db,
        user_ids=user_ids,
        roles=roles,
    )

    if not recipients:
        event.status = "COMPLETED"
        event.processed_at = datetime.now(UTC)
        event.last_error = None
        await db.flush()
        return event

    disabled = set(
        (
            await db.execute(
                select(NotificationPreference.user_id).where(
                    NotificationPreference.user_id.in_(recipients),
                    NotificationPreference.channel == "IN_APP",
                    NotificationPreference.is_enabled.is_(False),
                )
            )
        ).scalars()
    )

    existing = set(
        (
            await db.execute(
                select(Notification.recipient_user_id).where(
                    Notification.outbox_event_id == event.id,
                    Notification.channel == "IN_APP",
                )
            )
        ).scalars()
    )

    now = datetime.now(UTC)

    for recipient_id in sorted(recipients - disabled - existing, key=str):
        notification = Notification(
            recipient_user_id=recipient_id,
            template_id=template.id if template is not None else None,
            outbox_event_id=event.id,
            title=title,
            message=message,
            channel="IN_APP",
            delivery_status="SENT",
            related_entity_type=related_type,
            related_entity_id=related_id,
            sent_at=now,
        )
        db.add(notification)
        await db.flush()

        db.add(
            NotificationDeliveryAttempt(
                notification_id=notification.id,
                provider_reference=f"in-app:{notification.id}",
                status="SENT",
                attempt_number=1,
                attempted_at=now,
            )
        )

    event.status = "COMPLETED"
    event.processed_at = now
    event.last_error = None
    await db.flush()
    return event


async def record_outbox_failure(
    db: AsyncSession,
    event_id: uuid.UUID,
    error_message: str,
) -> NotificationOutbox:
    """Record a failed try and schedule a retry or mark the event failed."""

    event = await _lock_outbox_event(db, event_id)

    if event.status == "COMPLETED":
        return event

    event.attempts += 1
    event.last_error = (error_message or "Unknown error")[:1000]
    now = datetime.now(UTC)

    if event.attempts >= settings.OUTBOX_MAX_ATTEMPTS:
        event.status = "FAILED"
        event.processed_at = now
    else:
        delay = settings.OUTBOX_RETRY_BACKOFF_SECONDS * (2 ** (event.attempts - 1))
        event.status = "PENDING"
        event.available_at = now + timedelta(seconds=delay)

    await db.flush()
    return event


async def list_pending_outbox_ids(
    db: AsyncSession,
    *,
    limit: int = 50,
) -> list[uuid.UUID]:
    """Return pending event IDs that are due for processing."""

    now = datetime.now(UTC)
    rows = await db.execute(
        select(NotificationOutbox.id)
        .where(
            NotificationOutbox.status == "PENDING",
            NotificationOutbox.available_at <= now,
        )
        .order_by(
            NotificationOutbox.available_at,
            NotificationOutbox.created_at,
        )
        .limit(limit)
    )
    return list(rows.scalars())


async def _outbox_payloads(
    db: AsyncSession,
    events: list[NotificationOutbox],
) -> list[dict[str, Any]]:
    if not events:
        return []

    event_ids = [event.id for event in events]
    notifications = list(
        (
            await db.execute(
                select(Notification)
                .where(Notification.outbox_event_id.in_(event_ids))
                .order_by(Notification.created_at)
            )
        ).scalars()
    )

    user_ids = {row.recipient_user_id for row in notifications}
    emails: dict[uuid.UUID, str] = {}
    if user_ids:
        rows = await db.execute(
            select(User.id, User.email).where(User.id.in_(user_ids))
        )
        emails = dict(rows.all())

    by_event: dict[uuid.UUID, list[Notification]] = defaultdict(list)
    for notification in notifications:
        if notification.outbox_event_id is not None:
            by_event[notification.outbox_event_id].append(notification)

    result: list[dict[str, Any]] = []
    for event in events:
        result.append(
            {
                "id": event.id,
                "event_type": event.event_type,
                "event_id": event.event_id,
                "idempotency_key": event.idempotency_key,
                "payload": event.payload,
                "status": event.status,
                "attempts": event.attempts,
                "available_at": event.available_at,
                "processed_at": event.processed_at,
                "last_error": event.last_error,
                "created_at": event.created_at,
                "notifications": [
                    {
                        "id": notification.id,
                        "recipient_user_id": notification.recipient_user_id,
                        "recipient_email": emails.get(
                            notification.recipient_user_id,
                        ),
                        "title": notification.title,
                        "channel": notification.channel,
                        "delivery_status": notification.delivery_status,
                        "read_at": notification.read_at,
                        "sent_at": notification.sent_at,
                        "created_at": notification.created_at,
                        "attempts": [
                            {
                                "attempt_number": attempt.attempt_number,
                                "status": attempt.status,
                                "provider_reference": attempt.provider_reference,
                                "error_message": attempt.error_message,
                                "attempted_at": attempt.attempted_at,
                            }
                            for attempt in notification.attempts
                        ],
                    }
                    for notification in by_event.get(event.id, [])
                ],
            }
        )
    return result


async def list_outbox_events(
    db: AsyncSession,
    *,
    status_filter: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[dict[str, Any]], int]:
    statement = select(NotificationOutbox).order_by(
        NotificationOutbox.created_at.desc(),
        NotificationOutbox.id.desc(),
    )

    if status_filter is not None:
        statement = statement.where(NotificationOutbox.status == status_filter)

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                NotificationOutbox.event_type,
                NotificationOutbox.idempotency_key,
            )
        )

    events, total = await fetch_page(db, statement, page)
    payloads = await _outbox_payloads(db, events)
    return payloads, total


async def get_outbox_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> dict[str, Any]:
    event = await db.get(NotificationOutbox, event_id)
    if event is None:
        raise NotFoundError("The notification event does not exist.")
    rows = await _outbox_payloads(db, [event])
    return rows[0]


async def list_notifications(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    unread_only: bool,
    limit: int,
    offset: int,
) -> tuple[list[Notification], int, int]:
    base = select(Notification).where(Notification.recipient_user_id == user_id)
    if unread_only:
        base = base.where(Notification.read_at.is_(None))

    total = int(
        await db.scalar(
            select(func.count()).select_from(base.subquery()),
        )
        or 0
    )
    unread_count = int(
        await db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_user_id == user_id,
                Notification.read_at.is_(None),
            )
        )
        or 0
    )

    rows = await db.execute(
        base.order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return list(rows.scalars()), total, unread_count


async def mark_notification_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> Notification:
    notification = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.recipient_user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if notification is None:
        raise NotFoundError("The notification does not exist.")

    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        await db.flush()

    return notification


async def mark_all_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    rows = await db.execute(
        update(Notification)
        .where(
            Notification.recipient_user_id == user_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
        .returning(Notification.id)
    )
    updated = len(rows.scalars().all())
    await db.flush()
    return updated


async def get_preferences(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> list[dict[str, Any]]:
    stored = {
        row.channel: row
        for row in (
            await db.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user_id,
                )
            )
        ).scalars()
    }

    return [
        {
            "channel": channel,
            "is_enabled": (
                stored[channel].is_enabled
                if channel in stored
                else DEFAULT_PREFERENCES[channel]
            ),
        }
        for channel in NOTIFICATION_CHANNELS
    ]


async def update_preferences(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    preferences: list[tuple[str, bool]],
) -> list[dict[str, Any]]:
    stored = {
        row.channel: row
        for row in (
            await db.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user_id,
                )
            )
        ).scalars()
    }

    for channel, is_enabled in preferences:
        if channel not in NOTIFICATION_CHANNELS:
            raise BadRequestError("The notification channel is not valid.")
        row = stored.get(channel)
        if row is None:
            row = NotificationPreference(
                user_id=user_id,
                channel=channel,
                is_enabled=is_enabled,
            )
            db.add(row)
            stored[channel] = row
        else:
            row.is_enabled = is_enabled

    await db.flush()
    return await get_preferences(db, user_id=user_id)
