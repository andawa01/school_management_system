"""One-time academic calendar events."""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams
from app.core.search import like_pattern, matches_any
from app.models.academics import AcademicTerm
from app.models.communications import (
    ACADEMIC_EVENT_AUDIENCES,
    ACADEMIC_EVENT_TYPES,
    AcademicEvent,
)
from app.models.identity import User
from app.services.announcements_service import matches_audience


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def _clean_required(value: str | None, field_name: str) -> str:
    clean = _clean_text(value)
    if clean is None:
        raise BadRequestError(f"{field_name} is required.")
    return clean


def _validate_event_type(value: str) -> str:
    if value not in ACADEMIC_EVENT_TYPES:
        raise BadRequestError("The event type is not valid.")
    return value


def _validate_audience(value: str) -> str:
    if value not in ACADEMIC_EVENT_AUDIENCES:
        raise BadRequestError("The audience is not valid.")
    return value


def _validate_times(
    start_at: datetime,
    end_at: datetime,
) -> tuple[datetime, datetime]:
    start = _aware(start_at)
    end = _aware(end_at)
    if end < start:
        raise BadRequestError("The end time must not be before the start time.")
    return start, end


async def _validate_term(
    db: AsyncSession,
    academic_term_id: uuid.UUID | None,
) -> None:
    if academic_term_id is None:
        return
    if await db.get(AcademicTerm, academic_term_id) is None:
        raise NotFoundError("The academic term does not exist.")


async def _reload_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> AcademicEvent:
    event = (
        await db.execute(
            select(AcademicEvent)
            .where(AcademicEvent.id == event_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()

    if event is None:
        raise NotFoundError("The academic event does not exist.")

    return event


async def _lock_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> AcademicEvent:
    event = (
        await db.execute(
            select(AcademicEvent).where(AcademicEvent.id == event_id).with_for_update()
        )
    ).scalar_one_or_none()

    if event is None:
        raise NotFoundError("The academic event does not exist.")

    return event


async def get_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> AcademicEvent:
    return await _reload_event(db, event_id)


def _is_visible(event: AcademicEvent, roles: Iterable[str]) -> bool:
    return event.status == "PUBLISHED" and matches_audience(
        [event.audience],
        roles,
    )


async def list_events(
    db: AsyncSession,
    *,
    roles: Iterable[str],
    can_manage: bool,
    academic_term_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[AcademicEvent], int]:
    statement = select(AcademicEvent).order_by(
        AcademicEvent.start_at,
        AcademicEvent.created_at,
    )

    if academic_term_id is not None:
        statement = statement.where(
            AcademicEvent.academic_term_id == academic_term_id,
        )

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                AcademicEvent.title,
                AcademicEvent.description,
                AcademicEvent.location,
            )
        )

    if can_manage:
        if status_filter is not None:
            statement = statement.where(AcademicEvent.status == status_filter)
        rows = await db.execute(statement)
        events = list(rows.scalars())
    else:
        statement = statement.where(AcademicEvent.status == "PUBLISHED")
        rows = await db.execute(statement)
        events = [event for event in rows.scalars() if _is_visible(event, roles)]

    total = len(events)
    if page is not None:
        events = events[page.offset : page.offset + page.limit]

    return events, total


async def get_visible_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    *,
    roles: Iterable[str],
    can_manage: bool,
) -> AcademicEvent:
    event = await get_event(db, event_id)
    if not can_manage and not _is_visible(event, roles):
        raise NotFoundError("The academic event does not exist.")
    return event


async def create_event(
    db: AsyncSession,
    *,
    academic_term_id: uuid.UUID | None,
    title: str,
    description: str | None,
    event_type: str,
    start_at: datetime,
    end_at: datetime,
    is_all_day: bool,
    location: str | None,
    audience: str,
    actor: User,
) -> AcademicEvent:
    await _validate_term(db, academic_term_id)
    clean_title = _clean_required(title, "Title")[:200]
    start, end = _validate_times(start_at, end_at)

    event = AcademicEvent(
        academic_term_id=academic_term_id,
        title=clean_title,
        description=_clean_text(description),
        event_type=_validate_event_type(event_type),
        start_at=start,
        end_at=end,
        is_all_day=is_all_day,
        location=_clean_text(location),
        audience=_validate_audience(audience),
        status="DRAFT",
        created_by=actor.id,
    )
    db.add(event)
    await db.flush()
    return await _reload_event(db, event.id)


async def update_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    *,
    academic_term_id: uuid.UUID | None,
    academic_term_id_given: bool,
    title: str | None,
    description: str | None,
    description_given: bool,
    event_type: str | None,
    start_at: datetime | None,
    end_at: datetime | None,
    is_all_day: bool | None,
    location: str | None,
    location_given: bool,
    audience: str | None,
) -> AcademicEvent:
    event = await _lock_event(db, event_id)

    if event.status != "DRAFT":
        raise ConflictError("Only draft academic events can be updated.")

    if academic_term_id_given:
        await _validate_term(db, academic_term_id)
        event.academic_term_id = academic_term_id

    if title is not None:
        event.title = _clean_required(title, "Title")[:200]
    if description_given:
        event.description = _clean_text(description)
    if event_type is not None:
        event.event_type = _validate_event_type(event_type)
    if is_all_day is not None:
        event.is_all_day = is_all_day
    if location_given:
        event.location = _clean_text(location)
    if audience is not None:
        event.audience = _validate_audience(audience)

    new_start = start_at if start_at is not None else event.start_at
    new_end = end_at if end_at is not None else event.end_at
    event.start_at, event.end_at = _validate_times(new_start, new_end)

    await db.flush()
    return await _reload_event(db, event.id)


async def publish_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> AcademicEvent:
    event = await _lock_event(db, event_id)

    if event.status != "DRAFT":
        raise ConflictError("Only draft academic events can be published.")

    event.status = "PUBLISHED"
    await db.flush()
    return await _reload_event(db, event.id)


async def cancel_event(
    db: AsyncSession,
    event_id: uuid.UUID,
) -> AcademicEvent:
    event = await _lock_event(db, event_id)

    if event.status == "CANCELLED":
        raise ConflictError("The academic event is already cancelled.")

    event.status = "CANCELLED"
    await db.flush()
    return await _reload_event(db, event.id)
