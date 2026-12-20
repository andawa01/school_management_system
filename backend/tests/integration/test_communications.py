from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.core.exceptions import BadRequestError, ConflictError
from app.db.seed import seed_identity, seed_notification_templates
from app.models.academics import AcademicTerm, AcademicYear
from app.models.communications import (
    Notification,
    NotificationDeliveryAttempt,
    NotificationOutbox,
    NotificationTemplate,
)
from app.models.identity import User
from app.services import identity_service, mfa_service, notifications_service
from app.worker import WorkerSettings, process_notification

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME
ADMIN_TOTP_SECRET: str | None = None

TODAY = date.today()
UTC_NOW = datetime.now(UTC)


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(app_settings.CSRF_COOKIE_NAME) or ""}


async def post_json(
    client: AsyncClient,
    url: str,
    payload: Any | None = None,
) -> Any:
    return await client.post(url, json=payload, headers=csrf_headers(client))


async def patch_json(client: AsyncClient, url: str, payload: Any) -> Any:
    return await client.patch(url, json=payload, headers=csrf_headers(client))


async def create_account(
    db_session: AsyncSession,
    *,
    email: str,
    role: str,
) -> User:
    await seed_identity(db_session)
    user = await identity_service.create_user(
        db_session,
        email=email,
        password=PASSWORD,
        role_name=role,
    )
    await db_session.commit()
    return user


async def login_admin(client: AsyncClient, db_session: AsyncSession) -> User:
    admin = await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")
    enrollment = await mfa_service.start_enrollment(db_session, admin)
    await mfa_service.confirm_enrollment(
        db_session,
        admin,
        mfa_core.current_totp(enrollment.secret),
    )
    await db_session.commit()

    global ADMIN_TOTP_SECRET
    ADMIN_TOTP_SECRET = enrollment.secret

    body = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": PASSWORD},
        )
    ).json()

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(enrollment.secret),
        },
    )
    assert verify.status_code == 200, verify.text
    return admin


async def login_existing_admin(client: AsyncClient) -> None:
    assert ADMIN_TOTP_SECRET is not None
    body = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": PASSWORD},
        )
    ).json()
    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(ADMIN_TOTP_SECRET),
        },
    )
    assert verify.status_code == 200, verify.text


async def login_existing_account(client: AsyncClient, *, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authenticated", response.text


async def login_role(
    client: AsyncClient,
    db_session: AsyncSession,
    *,
    email: str,
    role: str,
) -> User:
    user = await create_account(db_session, email=email, role=role)
    await login_existing_account(client, email=email)
    return user


async def create_student(client: AsyncClient) -> dict[str, Any]:
    response = await post_json(
        client,
        "/api/v1/students",
        {
            "first_name": "Amina",
            "last_name": "Otieno",
            "admission_date": "2026-01-10",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_payment_method(client: AsyncClient) -> dict[str, Any]:
    response = await post_json(
        client,
        "/api/v1/payment-methods",
        {"name": "Cash", "code": "CASH"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_payment_event_creates_notifications_once(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)
    accountant = await create_account(
        db_session,
        email="accountant@example.com",
        role="ACCOUNTANT",
    )
    student = await create_student(client)
    method = await create_payment_method(client)

    payment = await post_json(
        client,
        "/api/v1/payments",
        {
            "student_id": student["id"],
            "amount": "1500.00",
            "payment_method_id": method["id"],
            "payment_date": TODAY.isoformat(),
            "payment_reference": f"PAY-COMMS-{uuid4().hex[:6]}",
        },
    )
    assert payment.status_code == 201, payment.text

    events = list(
        (
            await db_session.execute(
                select(NotificationOutbox).where(
                    NotificationOutbox.event_type == "payment.recorded",
                )
            )
        ).scalars()
    )
    assert len(events) == 1
    event = events[0]
    assert event.event_id is not None
    assert str(event.event_id) == payment.json()["id"]
    assert event.status == "PENDING"
    assert event.attempts == 0

    await notifications_service.process_outbox_event(db_session, event.id)
    await db_session.commit()

    rows = list(
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.outbox_event_id == event.id,
                )
            )
        ).scalars()
    )
    assert len(rows) == 2
    assert {row.recipient_user_id for row in rows} == {admin.id, accountant.id}
    assert all(row.delivery_status == "SENT" for row in rows)
    assert all(row.title == "Payment recorded" for row in rows)
    assert all(row.attempts[0].attempt_number == 1 for row in rows)

    refreshed = await db_session.get(NotificationOutbox, event.id)
    assert refreshed is not None
    assert refreshed.status == "COMPLETED"
    assert refreshed.processed_at is not None

    # Running the same event again must not create duplicates.
    await notifications_service.process_outbox_event(db_session, event.id)
    await db_session.commit()

    count = len(
        list(
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.outbox_event_id == event.id,
                    )
                )
            ).scalars()
        )
    )
    assert count == 2

    attempts = list(
        (
            await db_session.execute(
                select(NotificationDeliveryAttempt).where(
                    NotificationDeliveryAttempt.notification_id.in_(
                        [row.id for row in rows]
                    )
                )
            )
        ).scalars()
    )
    assert len(attempts) == 2

    await login_existing_account(client, email="accountant@example.com")
    listed = await client.get("/api/v1/notifications")
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert body["total"] == 1
    assert body["unread_count"] == 1
    assert body["items"][0]["title"] == "Payment recorded"
    assert str(body["items"][0]["recipient_user_id"]) == str(accountant.id)


async def test_notification_read_status_and_preferences(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    teacher = await create_account(
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )

    for index in range(2):
        event = await notifications_service.enqueue_event(
            db_session,
            event_type="test.notice",
            event_id=None,
            idempotency_key=f"test.notice:{uuid4()}",
            payload={
                "title": f"Notice {index}",
                "message": "Please read this notice.",
                "recipient_user_ids": [str(teacher.id)],
            },
        )
        await db_session.commit()
        await notifications_service.process_outbox_event(db_session, event.id)
        await db_session.commit()

    await login_existing_account(client, email="teacher@example.com")

    unread = await client.get("/api/v1/notifications", params={"unread_only": True})
    assert unread.status_code == 200, unread.text
    assert unread.json()["total"] == 2
    assert unread.json()["unread_count"] == 2

    first_id = unread.json()["items"][0]["id"]
    read = await post_json(client, f"/api/v1/notifications/{first_id}/read")
    assert read.status_code == 200, read.text
    assert read.json()["read_at"] is not None

    after_one = (await client.get("/api/v1/notifications")).json()
    assert after_one["unread_count"] == 1

    read_all = await post_json(client, "/api/v1/notifications/read-all")
    assert read_all.status_code == 200, read_all.text
    assert read_all.json()["updated"] == 1

    after_all = (await client.get("/api/v1/notifications")).json()
    assert after_all["unread_count"] == 0

    preferences = await client.get("/api/v1/notifications/preferences")
    assert preferences.status_code == 200, preferences.text
    by_channel = {row["channel"]: row["is_enabled"] for row in preferences.json()}
    assert by_channel == {"IN_APP": True, "SMS": False, "EMAIL": False}

    updated = await client.put(
        "/api/v1/notifications/preferences",
        json={"preferences": [{"channel": "IN_APP", "is_enabled": False}]},
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200, updated.text
    updated_map = {row["channel"]: row["is_enabled"] for row in updated.json()}
    assert updated_map["IN_APP"] is False

    event = await notifications_service.enqueue_event(
        db_session,
        event_type="test.notice",
        event_id=None,
        idempotency_key=f"test.notice:{uuid4()}",
        payload={
            "title": "Blocked notice",
            "message": "This message must not arrive.",
            "recipient_user_ids": [str(teacher.id)],
        },
    )
    await db_session.commit()
    await notifications_service.process_outbox_event(db_session, event.id)
    await db_session.commit()

    final = (await client.get("/api/v1/notifications")).json()
    assert final["total"] == 2
    assert final["unread_count"] == 0


async def test_outbox_retry_and_failure_handling(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    event = await notifications_service.enqueue_event(
        db_session,
        event_type="test.broken",
        event_id=None,
        idempotency_key=f"test.broken:{uuid4()}",
        payload={"template_name": "missing_template"},
    )
    await db_session.commit()

    pending = await notifications_service.list_pending_outbox_ids(db_session)
    assert event.id in pending

    try:
        await notifications_service.process_outbox_event(db_session, event.id)
        raise AssertionError("Processing should fail without content.")
    except BadRequestError:
        pass

    await notifications_service.record_outbox_failure(
        db_session,
        event.id,
        "The notification event has no content.",
    )
    await db_session.commit()

    assert event.attempts == 1
    assert event.status == "PENDING"
    assert event.last_error is not None
    assert event.available_at > datetime.now(UTC)

    pending = await notifications_service.list_pending_outbox_ids(db_session)
    assert event.id not in pending

    event.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()
    pending = await notifications_service.list_pending_outbox_ids(db_session)
    assert event.id in pending

    while event.attempts < app_settings.OUTBOX_MAX_ATTEMPTS:
        try:
            await notifications_service.process_outbox_event(db_session, event.id)
            raise AssertionError("Processing should fail without content.")
        except BadRequestError:
            pass
        await notifications_service.record_outbox_failure(
            db_session,
            event.id,
            "The notification event has no content.",
        )
        await db_session.commit()

    assert event.status == "FAILED"
    assert event.processed_at is not None
    assert event.attempts == app_settings.OUTBOX_MAX_ATTEMPTS

    pending = await notifications_service.list_pending_outbox_ids(db_session)
    assert event.id not in pending

    try:
        await notifications_service.process_outbox_event(db_session, event.id)
        raise AssertionError("A failed event must not be processed.")
    except ConflictError:
        pass


async def test_notification_templates_seed_and_delivery_view(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)
    await seed_notification_templates(db_session)
    await seed_notification_templates(db_session)
    await db_session.commit()

    templates = list((await db_session.execute(select(NotificationTemplate))).scalars())
    assert {"payment_recorded", "assessment_published"} <= {
        template.name for template in templates
    }

    teacher = await create_account(
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    event = await notifications_service.enqueue_event(
        db_session,
        event_type="test.template",
        event_id=None,
        idempotency_key=f"test.template:{uuid4()}",
        payload={
            "template_name": "payment_recorded",
            "title": "Payment recorded",
            "message": "A payment was recorded.",
            "recipient_user_ids": [str(teacher.id)],
        },
    )
    await db_session.commit()
    await notifications_service.process_outbox_event(db_session, event.id)
    await db_session.commit()

    outbox = await client.get("/api/v1/notifications/outbox")
    assert outbox.status_code == 200, outbox.text
    match = [row for row in outbox.json() if row["id"] == str(event.id)]
    assert len(match) == 1
    body = match[0]
    assert body["status"] == "COMPLETED"
    assert len(body["notifications"]) == 1
    notification = body["notifications"][0]
    assert notification["recipient_email"] == "teacher@example.com"
    assert notification["delivery_status"] == "SENT"
    assert len(notification["attempts"]) == 1
    assert notification["attempts"][0]["status"] == "SENT"

    filtered = await client.get(
        "/api/v1/notifications/outbox",
        params={"status": "FAILED"},
    )
    assert filtered.status_code == 200, filtered.text
    assert str(event.id) not in {row["id"] for row in filtered.json()}

    single = await client.get(f"/api/v1/notifications/outbox/{event.id}")
    assert single.status_code == 200, single.text
    assert single.json()["event_type"] == "test.template"


async def test_announcements_lifecycle_and_audiences(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await login_admin(client, db_session)

    created = await post_json(
        client,
        "/api/v1/announcements",
        {
            "title": "Fee collection",
            "message": "Please submit fees by Friday.",
            "audience_types": ["FINANCE_STAFF", "FINANCE_STAFF"],
        },
    )
    assert created.status_code == 201, created.text
    announcement = created.json()
    assert announcement["status"] == "DRAFT"
    assert announcement["audience_types"] == ["FINANCE_STAFF"]
    assert str(announcement["created_by"]) == str(admin.id)

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    hidden = await client.get("/api/v1/announcements")
    assert hidden.status_code == 200, hidden.text
    assert hidden.json() == []
    hidden_one = await client.get(f"/api/v1/announcements/{announcement['id']}")
    assert hidden_one.status_code == 404
    forbidden = await post_json(
        client,
        "/api/v1/announcements",
        {
            "title": "Blocked",
            "message": "This must not be allowed.",
            "audience_types": ["ALL_STAFF"],
        },
    )
    assert forbidden.status_code == 403

    await login_existing_admin(client)
    draft_update = await patch_json(
        client,
        f"/api/v1/announcements/{announcement['id']}",
        {
            "title": "Fee collection update",
            "audience_types": ["TEACHING_STAFF"],
        },
    )
    assert draft_update.status_code == 200, draft_update.text
    assert draft_update.json()["title"] == "Fee collection update"
    assert draft_update.json()["audience_types"] == ["TEACHING_STAFF"]

    published = await post_json(
        client,
        f"/api/v1/announcements/{announcement['id']}/publish",
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "PUBLISHED"
    assert published.json()["published_by"] is not None
    assert published.json()["published_at"] is not None

    await login_existing_account(client, email="teacher@example.com")
    visible = await client.get("/api/v1/announcements")
    assert visible.status_code == 200, visible.text
    assert [row["id"] for row in visible.json()] == [announcement["id"]]

    await login_existing_admin(client)
    future = await post_json(
        client,
        "/api/v1/announcements",
        {
            "title": "Scheduled notice",
            "message": "This starts tomorrow.",
            "audience_types": ["ALL_STAFF"],
            "publish_at": (UTC_NOW + timedelta(days=1)).isoformat(),
        },
    )
    assert future.status_code == 201, future.text
    future_published = await post_json(
        client,
        f"/api/v1/announcements/{future.json()['id']}/publish",
    )
    assert future_published.status_code == 200, future_published.text

    expired = await post_json(
        client,
        "/api/v1/announcements",
        {
            "title": "Old notice",
            "message": "This has expired.",
            "audience_types": ["ALL_STAFF"],
            "publish_at": (UTC_NOW - timedelta(days=2)).isoformat(),
            "expires_at": (UTC_NOW - timedelta(days=1)).isoformat(),
        },
    )
    assert expired.status_code == 201, expired.text
    expired_published = await post_json(
        client,
        f"/api/v1/announcements/{expired.json()['id']}/publish",
    )
    assert expired_published.status_code == 200, expired_published.text

    await login_existing_account(client, email="teacher@example.com")
    still_visible = await client.get("/api/v1/announcements")
    assert [row["id"] for row in still_visible.json()] == [announcement["id"]]

    await login_existing_admin(client)
    archived = await post_json(
        client,
        f"/api/v1/announcements/{announcement['id']}/archive",
    )
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "ARCHIVED"

    await login_existing_account(client, email="teacher@example.com")
    after_archive = await client.get("/api/v1/announcements")
    assert after_archive.json() == []


async def test_academic_events_lifecycle_and_visibility(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    year = AcademicYear(
        name="2026",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        status="ACTIVE",
        is_current=True,
    )
    db_session.add(year)
    await db_session.flush()
    term = AcademicTerm(
        academic_year_id=year.id,
        term_number=1,
        name="Term 1",
        start_date=date(2026, 1, 10),
        end_date=date(2026, 4, 10),
        status="ACTIVE",
    )
    db_session.add(term)
    await db_session.commit()

    start_at = UTC_NOW + timedelta(days=5)
    end_at = start_at + timedelta(hours=2)

    bad = await post_json(
        client,
        "/api/v1/academic-events",
        {
            "title": "Bad event",
            "event_type": "EXAM",
            "start_at": end_at.isoformat(),
            "end_at": start_at.isoformat(),
            "audience": "ALL_STAFF",
        },
    )
    assert bad.status_code == 422

    missing_term = await post_json(
        client,
        "/api/v1/academic-events",
        {
            "academic_term_id": str(uuid4()),
            "title": "Missing term",
            "event_type": "EXAM",
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
            "audience": "ALL_STAFF",
        },
    )
    assert missing_term.status_code == 404

    created = await post_json(
        client,
        "/api/v1/academic-events",
        {
            "academic_term_id": str(term.id),
            "title": "Midterm exams",
            "description": "Written papers",
            "event_type": "EXAM",
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
            "is_all_day": False,
            "location": "Main hall",
            "audience": "TEACHING_STAFF",
        },
    )
    assert created.status_code == 201, created.text
    event = created.json()
    assert event["status"] == "DRAFT"
    assert event["academic_term_id"] == str(term.id)

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    assert (await client.get("/api/v1/academic-events")).json() == []
    forbidden = await post_json(
        client,
        "/api/v1/academic-events",
        {
            "title": "Blocked event",
            "event_type": "MEETING",
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
            "audience": "ALL_STAFF",
        },
    )
    assert forbidden.status_code == 403

    await login_existing_admin(client)
    updated = await patch_json(
        client,
        f"/api/v1/academic-events/{event['id']}",
        {
            "title": "Midterm exams revised",
            "location": None,
            "description": None,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Midterm exams revised"
    assert updated.json()["location"] is None
    assert updated.json()["description"] is None

    published = await post_json(
        client,
        f"/api/v1/academic-events/{event['id']}/publish",
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "PUBLISHED"

    await login_existing_account(client, email="teacher@example.com")
    visible = await client.get("/api/v1/academic-events")
    assert visible.status_code == 200, visible.text
    assert [row["id"] for row in visible.json()] == [event["id"]]

    await login_existing_admin(client)
    filtered = await client.get(
        "/api/v1/academic-events",
        params={"academic_term_id": str(term.id)},
    )
    assert filtered.status_code == 200, filtered.text
    assert [row["id"] for row in filtered.json()] == [event["id"]]

    cancelled = await post_json(
        client,
        f"/api/v1/academic-events/{event['id']}/cancel",
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"

    await login_existing_account(client, email="teacher@example.com")
    assert (await client.get("/api/v1/academic-events")).json() == []


async def test_communications_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    await login_role(
        client,
        db_session,
        email="teacher@example.com",
        role="TEACHER",
    )
    assert (await client.get("/api/v1/notifications")).status_code == 200
    assert (await client.get("/api/v1/notifications/outbox")).status_code == 403
    assert (
        await post_json(
            client,
            "/api/v1/announcements",
            {
                "title": "Nope",
                "message": "Not allowed.",
                "audience_types": ["ALL_STAFF"],
            },
        )
    ).status_code == 403
    assert (
        await post_json(
            client,
            "/api/v1/academic-events",
            {
                "title": "Nope",
                "event_type": "MEETING",
                "start_at": UTC_NOW.isoformat(),
                "end_at": (UTC_NOW + timedelta(hours=1)).isoformat(),
                "audience": "ALL_STAFF",
            },
        )
    ).status_code == 403

    await login_role(
        client,
        db_session,
        email="headteacher@example.com",
        role="HEAD_TEACHER",
    )
    created = await post_json(
        client,
        "/api/v1/announcements",
        {
            "title": "Staff meeting",
            "message": "Meeting in the library.",
            "audience_types": ["ALL_STAFF"],
        },
    )
    assert created.status_code == 201, created.text
    assert (await client.get("/api/v1/notifications/outbox")).status_code == 403

    await login_role(
        client,
        db_session,
        email="receptionist@example.com",
        role="RECEPTIONIST",
    )
    assert (await client.get("/api/v1/announcements")).status_code == 200
    assert (await client.get("/api/v1/academic-events")).status_code == 200
    assert (await client.get("/api/v1/notifications")).status_code == 200

    await login_existing_admin(client)
    assert (await client.get("/api/v1/notifications/outbox")).status_code == 200


def test_worker_settings_are_wired() -> None:
    assert process_notification in WorkerSettings.functions
    assert len(WorkerSettings.cron_jobs) == 1
