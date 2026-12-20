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
from app.services import notifications_service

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


async def startup(ctx: dict[str, Any]) -> None:
    logger.info("worker_startup")


async def shutdown(ctx: dict[str, Any]) -> None:
    await engine.dispose()
    logger.info("worker_shutdown")


class WorkerSettings:
    functions = [process_notification]
    cron_jobs = [
        cron(
            enqueue_pending_notifications,
            second={0, 10, 20, 30, 40, 50},
            unique=True,
        ),
    ]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
    job_timeout = 60
    max_tries = 1
    keep_result = 0
