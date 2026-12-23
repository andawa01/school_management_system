"""Staff notifications, announcements and academic calendar events."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.models.communications import Announcement
from app.schemas.communications import (
    AcademicEventCreate,
    AcademicEventResponse,
    AcademicEventStatus,
    AcademicEventUpdate,
    AnnouncementCreate,
    AnnouncementResponse,
    AnnouncementStatus,
    AnnouncementUpdate,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferencesUpdate,
    NotificationReadAllResponse,
    NotificationResponse,
    OutboxEventResponse,
    OutboxStatus,
)
from app.services import (
    academic_events_service,
    academics_service,
    announcements_service,
    audit_service,
    notifications_service,
)

notifications_router = APIRouter(prefix="/notifications", tags=["communications"])
announcements_router = APIRouter(prefix="/announcements", tags=["communications"])
academic_events_router = APIRouter(
    prefix="/academic-events",
    tags=["communications"],
)

ReadNotifications = Annotated[
    AuthContext,
    Depends(require_permission("notifications.read")),
]
ManageNotifications = Annotated[
    AuthContext,
    Depends(require_permission("notifications.manage")),
]
ReadAnnouncements = Annotated[
    AuthContext,
    Depends(require_permission("announcements.read")),
]
ManageAnnouncements = Annotated[
    AuthContext,
    Depends(require_permission("announcements.manage")),
]
ReadAcademicEvents = Annotated[
    AuthContext,
    Depends(require_permission("academic_events.read")),
]
ManageAcademicEvents = Annotated[
    AuthContext,
    Depends(require_permission("academic_events.manage")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _announcement_out(announcement: Announcement) -> AnnouncementResponse:
    return AnnouncementResponse.model_validate(
        announcements_service.announcement_payload(announcement)
    )


# --- Notifications ------------------------------------------------------


@notifications_router.get("", response_model=NotificationListResponse)
async def list_notifications(
    context: ReadNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> NotificationListResponse:
    """List the signed-in user's in-app notifications."""

    items, total, unread_count = await notifications_service.list_notifications(
        db,
        user_id=context.user.id,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
    )


@notifications_router.get(
    "/preferences",
    response_model=list[NotificationPreferenceResponse],
)
async def read_notification_preferences(
    context: ReadNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[NotificationPreferenceResponse]:
    rows = await notifications_service.get_preferences(
        db,
        user_id=context.user.id,
    )
    return [NotificationPreferenceResponse.model_validate(row) for row in rows]


@notifications_router.put(
    "/preferences",
    response_model=list[NotificationPreferenceResponse],
)
async def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    context: ReadNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[NotificationPreferenceResponse]:
    rows = await notifications_service.update_preferences(
        db,
        user_id=context.user.id,
        preferences=[(item.channel, item.is_enabled) for item in payload.preferences],
    )
    await db.commit()
    return [NotificationPreferenceResponse.model_validate(row) for row in rows]


@notifications_router.post("/read-all", response_model=NotificationReadAllResponse)
async def read_all_notifications(
    context: ReadNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationReadAllResponse:
    updated = await notifications_service.mark_all_read(
        db,
        user_id=context.user.id,
    )
    await db.commit()
    return NotificationReadAllResponse(updated=updated)


@notifications_router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
)
async def read_notification(
    notification_id: UUID,
    context: ReadNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationResponse:
    notification = await notifications_service.mark_notification_read(
        db,
        user_id=context.user.id,
        notification_id=notification_id,
    )
    await db.commit()
    return NotificationResponse.model_validate(notification)


@notifications_router.get("/outbox", response_model=list[OutboxEventResponse])
async def list_outbox_events(
    context: ManageNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: Annotated[OutboxStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[OutboxEventResponse]:
    """Show notification outbox status for authorized administrators.

    Search the event type or idempotency key.
    """

    rows, total = await notifications_service.list_outbox_events(
        db,
        status_filter=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [OutboxEventResponse.model_validate(row) for row in rows]


@notifications_router.get(
    "/outbox/{outbox_id}",
    response_model=OutboxEventResponse,
)
async def read_outbox_event(
    outbox_id: UUID,
    context: ManageNotifications,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OutboxEventResponse:
    row = await notifications_service.get_outbox_event(db, outbox_id)
    return OutboxEventResponse.model_validate(row)


# --- Announcements ------------------------------------------------------


@announcements_router.get("", response_model=list[AnnouncementResponse])
async def list_announcements(
    context: ReadAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: Annotated[
        AnnouncementStatus | None,
        Query(alias="status"),
    ] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AnnouncementResponse]:
    """List announcements. Search the title or message."""

    rows, total = await announcements_service.list_announcements(
        db,
        roles=context.roles,
        can_manage="announcements.manage" in context.permissions,
        status_filter=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [_announcement_out(row) for row in rows]


@announcements_router.post(
    "",
    response_model=AnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_announcement(
    payload: AnnouncementCreate,
    request: Request,
    context: ManageAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementResponse:
    ip_address, user_agent = _details(request)
    announcement = await announcements_service.create_announcement(
        db,
        title=payload.title,
        message=payload.message,
        audience_types=payload.audience_types,
        publish_at=payload.publish_at,
        expires_at=payload.expires_at,
        actor=context.user,
    )
    data = announcements_service.announcement_payload(announcement)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ANNOUNCEMENT,
        verb="created",
        entity_id=announcement.id,
        after=data,
    )
    await db.commit()
    return AnnouncementResponse.model_validate(data)


@announcements_router.get(
    "/{announcement_id}",
    response_model=AnnouncementResponse,
)
async def read_announcement(
    announcement_id: UUID,
    context: ReadAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementResponse:
    announcement = await announcements_service.get_visible_announcement(
        db,
        announcement_id,
        roles=context.roles,
        can_manage="announcements.manage" in context.permissions,
    )
    return _announcement_out(announcement)


@announcements_router.patch(
    "/{announcement_id}",
    response_model=AnnouncementResponse,
)
async def update_announcement(
    announcement_id: UUID,
    payload: AnnouncementUpdate,
    request: Request,
    context: ManageAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementResponse:
    ip_address, user_agent = _details(request)
    before = await announcements_service.get_announcement(db, announcement_id)
    before_data = announcements_service.announcement_payload(before)

    announcement = await announcements_service.update_announcement(
        db,
        announcement_id,
        title=payload.title,
        message=payload.message,
        audience_types=payload.audience_types,
        publish_at=payload.publish_at,
        publish_at_given="publish_at" in payload.model_fields_set,
        expires_at=payload.expires_at,
        expires_at_given="expires_at" in payload.model_fields_set,
    )
    after_data = announcements_service.announcement_payload(announcement)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ANNOUNCEMENT,
        verb="updated",
        entity_id=announcement.id,
        before=before_data,
        after=after_data,
    )
    await db.commit()
    return AnnouncementResponse.model_validate(after_data)


@announcements_router.post(
    "/{announcement_id}/publish",
    response_model=AnnouncementResponse,
)
async def publish_announcement(
    announcement_id: UUID,
    request: Request,
    context: ManageAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementResponse:
    ip_address, user_agent = _details(request)
    before = await announcements_service.get_announcement(db, announcement_id)
    before_data = announcements_service.announcement_payload(before)

    announcement = await announcements_service.publish_announcement(
        db,
        announcement_id,
        actor=context.user,
    )
    after_data = announcements_service.announcement_payload(announcement)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ANNOUNCEMENT,
        verb="published",
        entity_id=announcement.id,
        before=before_data,
        after=after_data,
    )
    await db.commit()
    return AnnouncementResponse.model_validate(after_data)


@announcements_router.post(
    "/{announcement_id}/archive",
    response_model=AnnouncementResponse,
)
async def archive_announcement(
    announcement_id: UUID,
    request: Request,
    context: ManageAnnouncements,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementResponse:
    ip_address, user_agent = _details(request)
    before = await announcements_service.get_announcement(db, announcement_id)
    before_data = announcements_service.announcement_payload(before)

    announcement = await announcements_service.archive_announcement(
        db,
        announcement_id,
    )
    after_data = announcements_service.announcement_payload(announcement)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ANNOUNCEMENT,
        verb="archived",
        entity_id=announcement.id,
        before=before_data,
        after=after_data,
    )
    await db.commit()
    return AnnouncementResponse.model_validate(after_data)


# --- Academic events ----------------------------------------------------


@academic_events_router.get("", response_model=list[AcademicEventResponse])
async def list_academic_events(
    context: ReadAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[
        AcademicEventStatus | None,
        Query(alias="status"),
    ] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AcademicEventResponse]:
    """List academic events. Search the title, description or location."""

    rows, total = await academic_events_service.list_events(
        db,
        roles=context.roles,
        can_manage="academic_events.manage" in context.permissions,
        academic_term_id=academic_term_id,
        status_filter=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [AcademicEventResponse.model_validate(row) for row in rows]


@academic_events_router.post(
    "",
    response_model=AcademicEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_academic_event(
    payload: AcademicEventCreate,
    request: Request,
    context: ManageAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicEventResponse:
    ip_address, user_agent = _details(request)
    event = await academic_events_service.create_event(
        db,
        academic_term_id=payload.academic_term_id,
        title=payload.title,
        description=payload.description,
        event_type=payload.event_type,
        start_at=payload.start_at,
        end_at=payload.end_at,
        is_all_day=payload.is_all_day,
        location=payload.location,
        audience=payload.audience,
        actor=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_EVENT,
        verb="created",
        entity_id=event.id,
        after=academics_service.snapshot(event),
    )
    await db.commit()
    return AcademicEventResponse.model_validate(event)


@academic_events_router.get(
    "/{event_id}",
    response_model=AcademicEventResponse,
)
async def read_academic_event(
    event_id: UUID,
    context: ReadAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicEventResponse:
    event = await academic_events_service.get_visible_event(
        db,
        event_id,
        roles=context.roles,
        can_manage="academic_events.manage" in context.permissions,
    )
    return AcademicEventResponse.model_validate(event)


@academic_events_router.patch(
    "/{event_id}",
    response_model=AcademicEventResponse,
)
async def update_academic_event(
    event_id: UUID,
    payload: AcademicEventUpdate,
    request: Request,
    context: ManageAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicEventResponse:
    ip_address, user_agent = _details(request)
    before = await academic_events_service.get_event(db, event_id)
    before_data = academics_service.snapshot(before)

    event = await academic_events_service.update_event(
        db,
        event_id,
        academic_term_id=payload.academic_term_id,
        academic_term_id_given="academic_term_id" in payload.model_fields_set,
        title=payload.title,
        description=payload.description,
        description_given="description" in payload.model_fields_set,
        event_type=payload.event_type,
        start_at=payload.start_at,
        end_at=payload.end_at,
        is_all_day=payload.is_all_day,
        location=payload.location,
        location_given="location" in payload.model_fields_set,
        audience=payload.audience,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_EVENT,
        verb="updated",
        entity_id=event.id,
        before=before_data,
        after=academics_service.snapshot(event),
    )
    await db.commit()
    return AcademicEventResponse.model_validate(event)


@academic_events_router.post(
    "/{event_id}/publish",
    response_model=AcademicEventResponse,
)
async def publish_academic_event(
    event_id: UUID,
    request: Request,
    context: ManageAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicEventResponse:
    ip_address, user_agent = _details(request)
    before = await academic_events_service.get_event(db, event_id)
    before_data = academics_service.snapshot(before)

    event = await academic_events_service.publish_event(db, event_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_EVENT,
        verb="published",
        entity_id=event.id,
        before=before_data,
        after=academics_service.snapshot(event),
    )
    await db.commit()
    return AcademicEventResponse.model_validate(event)


@academic_events_router.post(
    "/{event_id}/cancel",
    response_model=AcademicEventResponse,
)
async def cancel_academic_event(
    event_id: UUID,
    request: Request,
    context: ManageAcademicEvents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicEventResponse:
    ip_address, user_agent = _details(request)
    before = await academic_events_service.get_event(db, event_id)
    before_data = academics_service.snapshot(before)

    event = await academic_events_service.cancel_event(db, event_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_EVENT,
        verb="cancelled",
        entity_id=event.id,
        before=before_data,
        after=academics_service.snapshot(event),
    )
    await db.commit()
    return AcademicEventResponse.model_validate(event)
