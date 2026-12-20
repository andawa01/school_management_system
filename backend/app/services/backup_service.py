"""Backup and restore-test records.

These helpers only manage the operational rows. The backup runner in
``app.services.backup_runner`` creates and restores the actual files.
"""

import uuid
from datetime import UTC, datetime

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.identity import User
from app.models.operations import BackupRecord, RestoreTestRecord
from app.services import audit_service


def backup_snapshot(record: BackupRecord) -> dict[str, object]:
    return {
        "backup_type": record.backup_type,
        "storage_location": record.storage_location,
        "status": record.status,
        "file_size": record.file_size,
        "checksum": record.checksum,
        "started_at": record.started_at,
        "completed_at": record.completed_at,
        "verified_at": record.verified_at,
    }


def restore_test_snapshot(record: RestoreTestRecord) -> dict[str, object]:
    return {
        "backup_record_id": record.backup_record_id,
        "tested_by": record.tested_by,
        "status": record.status,
        "tested_at": record.tested_at,
        "notes": record.notes,
    }


async def create_backup_record(
    db: AsyncSession,
    *,
    backup_type: str = "FULL",
    storage_location: str,
) -> BackupRecord:
    record = BackupRecord(
        backup_type=backup_type,
        storage_location=storage_location,
        status="PENDING",
    )
    db.add(record)
    await db.flush()

    await audit_service.record_event(
        db,
        action=audit_service.structure_action(
            audit_service.ENTITY_BACKUP_RECORD,
            "created",
        ),
        entity_type=audit_service.ENTITY_BACKUP_RECORD,
        entity_id=record.id,
        actor_source="backup",
        after=backup_snapshot(record),
    )
    return record


async def mark_backup_running(db: AsyncSession, record: BackupRecord) -> None:
    record.status = "RUNNING"
    record.started_at = datetime.now(UTC)
    await db.flush()


async def mark_backup_completed(
    db: AsyncSession,
    record: BackupRecord,
    *,
    storage_location: str,
    file_size: int,
    checksum: str,
) -> None:
    now = datetime.now(UTC)
    record.status = "COMPLETED"
    record.storage_location = storage_location
    record.file_size = file_size
    record.checksum = checksum
    record.completed_at = now
    record.verified_at = now
    await db.flush()

    await audit_service.record_event(
        db,
        action=audit_service.structure_action(
            audit_service.ENTITY_BACKUP_RECORD,
            "completed",
        ),
        entity_type=audit_service.ENTITY_BACKUP_RECORD,
        entity_id=record.id,
        actor_source="backup",
        after=backup_snapshot(record),
    )


async def mark_backup_failed(
    db: AsyncSession,
    record: BackupRecord,
    *,
    reason: str,
) -> None:
    record.status = "FAILED"
    record.completed_at = datetime.now(UTC)
    await db.flush()

    await audit_service.record_event(
        db,
        action=audit_service.structure_action(
            audit_service.ENTITY_BACKUP_RECORD,
            "failed",
        ),
        entity_type=audit_service.ENTITY_BACKUP_RECORD,
        entity_id=record.id,
        actor_source="backup",
        after={"status": "FAILED", "reason": reason[:1000]},
    )


async def create_restore_test_record(
    db: AsyncSession,
    *,
    backup_record_id: uuid.UUID,
    tested_by: User,
    notes: str | None = None,
) -> RestoreTestRecord:
    backup = await db.get(BackupRecord, backup_record_id)

    if backup is None:
        raise NotFoundError("The backup record does not exist.")

    record = RestoreTestRecord(
        backup_record_id=backup.id,
        tested_by=tested_by.id,
        status="PENDING",
        notes=notes,
    )
    db.add(record)
    await db.flush()
    return record


async def mark_restore_test_finished(
    db: AsyncSession,
    record: RestoreTestRecord,
    *,
    status: str,
    notes: str | None = None,
) -> None:
    now = datetime.now(UTC)
    record.status = status
    record.tested_at = now

    if notes is not None:
        record.notes = notes

    await db.flush()

    await audit_service.record_event(
        db,
        action=audit_service.structure_action(
            audit_service.ENTITY_RESTORE_TEST_RECORD,
            status.lower(),
        ),
        entity_type=audit_service.ENTITY_RESTORE_TEST_RECORD,
        entity_id=record.id,
        actor_source="backup",
        after=jsonable_encoder(restore_test_snapshot(record)),
    )


async def list_backup_records(
    db: AsyncSession,
    *,
    limit: int = 50,
) -> list[BackupRecord]:
    rows = await db.execute(
        select(BackupRecord).order_by(BackupRecord.created_at.desc()).limit(limit)
    )
    return list(rows.scalars())


async def list_restore_test_records(
    db: AsyncSession,
    *,
    limit: int = 50,
) -> list[RestoreTestRecord]:
    rows = await db.execute(
        select(RestoreTestRecord)
        .order_by(RestoreTestRecord.created_at.desc())
        .limit(limit)
    )
    return list(rows.scalars())
