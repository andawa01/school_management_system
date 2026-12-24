"""Staff announcements and audience visibility."""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.pagination import PageParams
from app.core.search import like_pattern, matches_any
from app.models.communications import (
    ANNOUNCEMENT_AUDIENCE_TYPES,
    Announcement,
    AnnouncementAudience,
)
from app.models.identity import User

STAFF_AUDIENCE_ROLES: dict[str, set[str] | None] = {
    "ALL_STAFF": None,
    "TEACHING_STAFF": {"TEACHER", "HEAD_TEACHER"},
    "ADMINISTRATIVE_STAFF": {"SCHOOL_ADMIN", "HEAD_TEACHER", "RECEPTIONIST"},
    "FINANCE_STAFF": {"SCHOOL_ADMIN", "ACCOUNTANT"},
}


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _clean_text(value: str | None, field_name: str) -> str:
    clean = (value or "").strip()
    if not clean:
        raise BadRequestError(f"{field_name} is required.")
    return clean


def matches_audience(
    audience_types: Iterable[str],
    roles: Iterable[str],
) -> bool:
    """Return True when the user's roles match one audience type."""

    role_set = set(roles)
    for audience in audience_types:
        allowed = STAFF_AUDIENCE_ROLES.get(audience)
        if allowed is None or role_set & allowed:
            return True
    return False


def _validate_window(
    publish_at: datetime | None,
    expires_at: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    publish = _aware(publish_at)
    expires = _aware(expires_at)
    if publish is not None and expires is not None and expires <= publish:
        raise BadRequestError("The expiry time must be after the publish time.")
    return publish, expires


def _audience_list(audience_types: Iterable[str]) -> list[str]:
    unique: list[str] = []
    for audience in audience_types:
        if audience not in ANNOUNCEMENT_AUDIENCE_TYPES:
            raise BadRequestError("The announcement audience is not valid.")
        if audience not in unique:
            unique.append(audience)
    if not unique:
        raise BadRequestError("At least one audience is required.")
    return unique


def announcement_payload(announcement: Announcement) -> dict[str, Any]:
    return {
        "id": announcement.id,
        "title": announcement.title,
        "message": announcement.message,
        "status": announcement.status,
        "publish_at": announcement.publish_at,
        "expires_at": announcement.expires_at,
        "created_by": announcement.created_by,
        "published_by": announcement.published_by,
        "published_at": announcement.published_at,
        "created_at": announcement.created_at,
        "updated_at": announcement.updated_at,
        "audience_types": sorted(
            {audience.audience_type for audience in announcement.audiences}
        ),
    }


async def _reload_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
) -> Announcement:
    announcement = (
        await db.execute(
            select(Announcement)
            .where(Announcement.id == announcement_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()

    if announcement is None:
        raise NotFoundError("The announcement does not exist.")

    return announcement


async def _lock_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
) -> Announcement:
    announcement = (
        await db.execute(
            select(Announcement)
            .where(Announcement.id == announcement_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if announcement is None:
        raise NotFoundError("The announcement does not exist.")

    return announcement


async def get_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
) -> Announcement:
    return await _reload_announcement(db, announcement_id)


def _is_visible(announcement: Announcement, roles: Iterable[str]) -> bool:
    if announcement.status != "PUBLISHED":
        return False

    now = datetime.now(UTC)
    publish_at = _aware(announcement.publish_at)
    expires_at = _aware(announcement.expires_at)

    if publish_at is not None and publish_at > now:
        return False
    if expires_at is not None and expires_at < now:
        return False

    return matches_audience(
        (audience.audience_type for audience in announcement.audiences),
        roles,
    )


async def list_announcements(
    db: AsyncSession,
    *,
    roles: Iterable[str],
    can_manage: bool,
    status_filter: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Announcement], int]:
    statement = select(Announcement).order_by(
        Announcement.created_at.desc(),
        Announcement.id.desc(),
    )

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                Announcement.title,
                Announcement.message,
            )
        )

    if can_manage:
        if status_filter is not None:
            statement = statement.where(Announcement.status == status_filter)
        rows = await db.execute(statement)
        announcements = list(rows.scalars())
    else:
        statement = statement.where(Announcement.status == "PUBLISHED")
        rows = await db.execute(statement)
        announcements = [
            announcement
            for announcement in rows.scalars()
            if _is_visible(announcement, roles)
        ]

    total = len(announcements)
    if page is not None:
        announcements = announcements[page.offset : page.offset + page.limit]

    return announcements, total


async def get_visible_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
    *,
    roles: Iterable[str],
    can_manage: bool,
) -> Announcement:
    announcement = await get_announcement(db, announcement_id)
    if not can_manage and not _is_visible(announcement, roles):
        raise NotFoundError("The announcement does not exist.")
    return announcement


async def create_announcement(
    db: AsyncSession,
    *,
    title: str,
    message: str,
    audience_types: Iterable[str],
    publish_at: datetime | None,
    expires_at: datetime | None,
    actor: User,
) -> Announcement:
    clean_title = _clean_text(title, "Title")[:200]
    clean_message = _clean_text(message, "Message")
    publish, expires = _validate_window(publish_at, expires_at)
    audiences = _audience_list(audience_types)

    announcement = Announcement(
        title=clean_title,
        message=clean_message,
        status="DRAFT",
        publish_at=publish,
        expires_at=expires,
        created_by=actor.id,
    )
    db.add(announcement)
    await db.flush()

    for audience in audiences:
        db.add(
            AnnouncementAudience(
                announcement_id=announcement.id,
                audience_type=audience,
            )
        )
    await db.flush()

    return await _reload_announcement(db, announcement.id)


async def update_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
    *,
    title: str | None,
    message: str | None,
    audience_types: Iterable[str] | None,
    publish_at: datetime | None,
    publish_at_given: bool,
    expires_at: datetime | None,
    expires_at_given: bool,
) -> Announcement:
    announcement = await _lock_announcement(db, announcement_id)

    if announcement.status != "DRAFT":
        raise ConflictError("Only draft announcements can be updated.")

    if title is not None:
        announcement.title = _clean_text(title, "Title")[:200]
    if message is not None:
        announcement.message = _clean_text(message, "Message")

    new_publish = _aware(publish_at) if publish_at_given else announcement.publish_at
    new_expires = _aware(expires_at) if expires_at_given else announcement.expires_at
    new_publish, new_expires = _validate_window(new_publish, new_expires)
    announcement.publish_at = new_publish
    announcement.expires_at = new_expires

    if audience_types is not None:
        audiences = _audience_list(audience_types)
        await db.execute(
            delete(AnnouncementAudience).where(
                AnnouncementAudience.announcement_id == announcement.id,
            )
        )
        for audience in audiences:
            db.add(
                AnnouncementAudience(
                    announcement_id=announcement.id,
                    audience_type=audience,
                )
            )

    await db.flush()
    return await _reload_announcement(db, announcement.id)


async def publish_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
    *,
    actor: User,
) -> Announcement:
    announcement = await _lock_announcement(db, announcement_id)

    if announcement.status != "DRAFT":
        raise ConflictError("Only draft announcements can be published.")

    announcement.status = "PUBLISHED"
    announcement.published_by = actor.id
    announcement.published_at = datetime.now(UTC)
    await db.flush()
    return await _reload_announcement(db, announcement.id)


async def archive_announcement(
    db: AsyncSession,
    announcement_id: uuid.UUID,
) -> Announcement:
    announcement = await _lock_announcement(db, announcement_id)

    if announcement.status == "ARCHIVED":
        raise ConflictError("The announcement is already archived.")

    announcement.status = "ARCHIVED"
    await db.flush()
    return await _reload_announcement(db, announcement.id)
