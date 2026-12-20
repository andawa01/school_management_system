"""ARQ worker for notification outbox events.

Run with:
    arq app.worker.WorkerSettings

A cron job finds due outbox events and enqueues one job per event. The
job processes the event, or records the failure and schedules a retry.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.services import notifications_service, report_export_service

logger = logging.getLogger(__name__)


async def process_notification(
    ctx: dict[str, Any],
    outbox_event_id: str,
) -> None:
    """Turn one outbox event into notifications."""

    event_id = uuid.UUID(outbox_event_id)

    try:
        async with AsyncSessionLocal() as db:
            await notifications_service.process_outbox_event(db, event_id)
            await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "notification_outbox_processing_failed",
            extra={"outbox_event_id": outbox_event_id},
        )
        async with AsyncSessionLocal() as db:
            await notifications_service.record_outbox_failure(
                db,
                event_id,
                str(exc),
            )
            await db.commit()


async def enqueue_pending_notifications(ctx: dict[str, Any]) -> int:
    """Enqueue jobs for pending outbox events that are due."""

    async with AsyncSessionLocal() as db:
        event_ids = await notifications_service.list_pending_outbox_ids(db)

    redis = ctx["redis"]
    now = datetime.now(UTC)
    bucket = int(now.timestamp() // 30)
    enqueued = 0

    for event_id in event_ids:
        job_id = f"notification-outbox:{event_id}:{bucket}"
        job = await redis.enqueue_job(
            "process_notification",
            str(event_id),
            _job_id=job_id,
        )
        if job is not None:
            enqueued += 1

    return enqueued


async def generate_report_export(
    ctx: dict[str, Any],
    export_id: str,
) -> None:
    """Generate one pending report export file."""

    target_id = uuid.UUID(export_id)

    try:
        async with AsyncSessionLocal() as db:
            await report_export_service.process_export(db, target_id)
            await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "report_export_generation_failed",
            extra={"export_id": export_id},
        )
        async with AsyncSessionLocal() as db:
            await report_export_service.mark_export_failure(
                db,
                target_id,
                str(exc),
            )
            await db.commit()


async def enqueue_pending_report_exports(ctx: dict[str, Any]) -> int:
    """Enqueue jobs for pending report exports."""

    async with AsyncSessionLocal() as db:
        export_ids = await report_export_service.list_pending_export_ids(db)

    redis = ctx["redis"]
    now = datetime.now(UTC)
    bucket = int(now.timestamp() // 30)
    enqueued = 0

    for export_id in export_ids:
        job_id = f"report-export:{export_id}:{bucket}"
        job = await redis.enqueue_job(
            "generate_report_export",
            str(export_id),
            _job_id=job_id,
        )
        if job is not None:
            enqueued += 1

    return enqueued


async def expire_report_exports_job(ctx: dict[str, Any]) -> int:
    """Mark expired report exports and remove their files."""

    async with AsyncSessionLocal() as db:
        count = await report_export_service.expire_report_exports(db)
        await db.commit()
    return count


async def startup(ctx: dict[str, Any]) -> None:
    logger.info("worker_startup")


async def shutdown(ctx: dict[str, Any]) -> None:
    await engine.dispose()
    logger.info("worker_shutdown")


class WorkerSettings:
    functions = [process_notification, generate_report_export]
    cron_jobs = [
        cron(
            enqueue_pending_notifications,
            second={0, 10, 20, 30, 40, 50},
            unique=True,
        ),
        cron(
            enqueue_pending_report_exports,
            second={5, 15, 25, 35, 45, 55},
            unique=True,
        ),
        cron(
            expire_report_exports_job,
            hour=0,
            minute=15,
            unique=True,
        ),
    ]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
    job_timeout = 60
    max_tries = 1
    keep_result = 0
