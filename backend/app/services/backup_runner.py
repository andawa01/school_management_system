"""Run PostgreSQL backups and restore drills.

Commands use ``pg_dump`` and ``pg_restore`` from the PostgreSQL client
package. Files are optionally encrypted with GPG, copied to private
S3-compatible object storage, and recorded in ``backup_records`` and
``restore_test_records``.
"""

import asyncio
import hashlib
import logging
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TypedDict
from urllib.parse import urlsplit

import asyncpg
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.models.operations import BackupRecord, RestoreTestRecord
from app.services import backup_service, identity_service

logger = logging.getLogger(__name__)

_BACKUP_FILE_PREFIX = "school_management_"
_DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")


def _main_url() -> URL:
    return make_url(settings.DATABASE_URL)


class _DbParams(TypedDict):
    host: str
    port: int
    database: str
    username: str
    password: str


def _connection_params() -> _DbParams:
    url = _main_url()
    return {
        "host": url.host or "localhost",
        "port": url.port or 5432,
        "database": url.database or "",
        "username": url.username or "",
        "password": url.password or "",
    }


def _pg_dump_env() -> dict[str, str]:
    params = _connection_params()
    env = os.environ.copy()
    env.update(
        {
            "PGHOST": str(params["host"]),
            "PGPORT": str(params["port"]),
            "PGDATABASE": str(params["database"]),
            "PGUSER": settings.BACKUP_DB_USER or str(params["username"]),
            "PGPASSWORD": settings.BACKUP_DB_PASSWORD or str(params["password"]),
        }
    )
    return env


def _pg_restore_env() -> dict[str, str]:
    params = _connection_params()
    env = os.environ.copy()
    env.update(
        {
            "PGHOST": str(params["host"]),
            "PGPORT": str(params["port"]),
            "PGUSER": str(params["username"]),
            "PGPASSWORD": str(params["password"]),
        }
    )
    return env


def _gpg_env() -> dict[str, str]:
    env = os.environ.copy()

    if settings.BACKUP_GPG_HOME:
        env["GNUPGHOME"] = settings.BACKUP_GPG_HOME

    return env


async def _run_command(
    command: list[str],
    *,
    env: dict[str, str],
) -> None:
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            command,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"The command {command[0]} is not installed or not on PATH."
        ) from exc

    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(
            f"{command[0]} failed with exit code {result.returncode}: "
            f"{message[:1000]}"
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def _file_info(path: Path) -> tuple[str, int]:
    return _sha256(path), path.stat().st_size


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _s3_client():  # noqa: ANN202
    import boto3

    return boto3.client(
        "s3",
        region_name=settings.BACKUP_S3_REGION,
        endpoint_url=settings.BACKUP_S3_ENDPOINT_URL or None,
        aws_access_key_id=settings.BACKUP_S3_ACCESS_KEY_ID,
        aws_secret_access_key=settings.BACKUP_S3_SECRET_ACCESS_KEY,
    )


def _upload_to_s3(path: Path, key: str) -> str:
    bucket = settings.BACKUP_S3_BUCKET

    if not bucket:
        raise RuntimeError("BACKUP_S3_BUCKET is not configured.")

    client = _s3_client()
    client.upload_file(str(path), bucket, key)

    head = client.head_object(Bucket=bucket, Key=key)

    if int(head.get("ContentLength", -1)) != path.stat().st_size:
        raise RuntimeError("The uploaded backup size does not match the local file.")

    return f"s3://{bucket}/{key}"


def _download_from_s3(location: str, destination: Path) -> None:
    parsed = urlsplit(location)

    if parsed.scheme != "s3" or not parsed.netloc:
        raise RuntimeError("The backup location is not a valid S3 URL.")

    client = _s3_client()
    client.download_file(parsed.netloc, parsed.path.lstrip("/"), str(destination))


def _prune_old_backups() -> None:
    cutoff = datetime.now(UTC) - timedelta(days=settings.BACKUP_RETENTION_DAYS)

    local_dir = Path(settings.BACKUP_LOCAL_DIR)

    if local_dir.exists():
        for path in local_dir.iterdir():
            if not path.is_file() or not path.name.startswith(_BACKUP_FILE_PREFIX):
                continue

            modified = datetime.fromtimestamp(path.stat().st_mtime, UTC)

            if modified < cutoff:
                path.unlink(missing_ok=True)

    if settings.BACKUP_S3_BUCKET:
        client = _s3_client()
        prefix = f"{settings.BACKUP_S3_PREFIX.strip('/')}/"
        paginator = client.get_paginator("list_objects_v2")

        for page in paginator.paginate(
            Bucket=settings.BACKUP_S3_BUCKET,
            Prefix=prefix,
        ):
            for item in page.get("Contents", []):
                key = str(item["Key"])

                if not Path(key).name.startswith(_BACKUP_FILE_PREFIX):
                    continue

                last_modified = item["LastModified"]

                if last_modified < cutoff:
                    client.delete_object(
                        Bucket=settings.BACKUP_S3_BUCKET,
                        Key=key,
                    )


async def run_backup(
    db: AsyncSession,
    *,
    backup_type: str = "FULL",
) -> BackupRecord:
    """Create one encrypted backup file, store it and record the result."""

    if backup_type != "FULL":
        raise BadRequestError("Only FULL backups are supported.")

    local_dir = Path(settings.BACKUP_LOCAL_DIR)
    await asyncio.to_thread(_ensure_dir, local_dir)

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    base_name = f"{_BACKUP_FILE_PREFIX}{stamp}.dump"
    plain_path = local_dir / base_name
    encrypted_path = local_dir / f"{base_name}.gpg"
    final_path = encrypted_path if settings.BACKUP_GPG_RECIPIENT else plain_path

    record = await backup_service.create_backup_record(
        db,
        backup_type=backup_type,
        storage_location=str(final_path),
    )
    await db.commit()
    await backup_service.mark_backup_running(db, record)
    await db.commit()

    logger.info(
        "backup_started",
        extra={"backup_id": str(record.id), "backup_type": backup_type},
    )

    try:
        await _run_command(
            [
                "pg_dump",
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                "--file",
                str(plain_path),
            ],
            env=_pg_dump_env(),
        )

        if settings.BACKUP_GPG_RECIPIENT:
            await _run_command(
                [
                    "gpg",
                    "--batch",
                    "--yes",
                    "--trust-model",
                    "always",
                    "--recipient",
                    settings.BACKUP_GPG_RECIPIENT,
                    "--output",
                    str(encrypted_path),
                    "--encrypt",
                    str(plain_path),
                ],
                env=_gpg_env(),
            )
            await asyncio.to_thread(plain_path.unlink, missing_ok=True)

        checksum, file_size = await asyncio.to_thread(_file_info, final_path)

        if settings.BACKUP_S3_BUCKET:
            key = f"{settings.BACKUP_S3_PREFIX.strip('/')}/{final_path.name}"
            storage_location = await asyncio.to_thread(
                _upload_to_s3,
                final_path,
                key,
            )
        else:
            storage_location = str(final_path)

        await backup_service.mark_backup_completed(
            db,
            record,
            storage_location=storage_location,
            file_size=file_size,
            checksum=checksum,
        )
        await db.commit()

        try:
            await asyncio.to_thread(_prune_old_backups)
        except Exception:  # noqa: BLE001
            logger.exception(
                "backup_prune_failed",
                extra={"backup_id": str(record.id)},
            )

        logger.info(
            "backup_completed",
            extra={
                "backup_id": str(record.id),
                "file_size": file_size,
                "storage_location": storage_location,
            },
        )
        return record

    except Exception as exc:  # noqa: BLE001
        await asyncio.to_thread(plain_path.unlink, missing_ok=True)
        await asyncio.to_thread(encrypted_path.unlink, missing_ok=True)
        await backup_service.mark_backup_failed(db, record, reason=str(exc))
        await db.commit()
        logger.exception(
            "backup_failed",
            extra={"backup_id": str(record.id)},
        )
        raise


async def _manage_database(target_database: str, *, drop: bool) -> None:
    params = _connection_params()
    connection = await asyncpg.connect(
        user=params["username"],
        password=params["password"],
        host=params["host"],
        port=params["port"],
        database="postgres",
    )

    try:
        await connection.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = $1 AND pid <> pg_backend_pid()",
            target_database,
        )
        quoted = f'"{target_database}"'

        if drop:
            await connection.execute(f"DROP DATABASE IF EXISTS {quoted}")
        else:
            await connection.execute(f"CREATE DATABASE {quoted}")
    finally:
        await connection.close()


async def _verify_restored_database(target_database: str) -> int:
    params = _connection_params()
    connection = await asyncpg.connect(
        user=params["username"],
        password=params["password"],
        host=params["host"],
        port=params["port"],
        database=target_database,
    )

    try:
        table_count = await connection.fetchval(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        )
        if not table_count or int(table_count) < 1:
            raise RuntimeError("The restored database has no tables.")

        await connection.fetchval("SELECT 1")
        return int(table_count)
    finally:
        await connection.close()


async def restore_test(
    db: AsyncSession,
    *,
    backup_record_id: uuid.UUID,
    tested_by_email: str,
    target_database: str,
    notes: str | None = None,
) -> RestoreTestRecord:
    """Restore a backup into a temporary test database and record the result."""

    if not _DB_NAME_RE.match(target_database):
        raise BadRequestError("The target database name is not valid.")

    if not target_database.endswith("_restore_test"):
        raise BadRequestError("The target database name must end with _restore_test.")

    current_database = _connection_params()["database"]

    if target_database == current_database:
        raise BadRequestError("The restore target must not be the live database.")

    tested_by = await identity_service.find_user_by_email(db, tested_by_email)

    if tested_by is None:
        raise NotFoundError("The tested-by user does not exist.")

    backup = await db.get(BackupRecord, backup_record_id)

    if backup is None:
        raise NotFoundError("The backup record does not exist.")

    if backup.status != "COMPLETED" or not backup.checksum:
        raise BadRequestError("Only a completed backup can be restored.")

    record = await backup_service.create_restore_test_record(
        db,
        backup_record_id=backup.id,
        tested_by=tested_by,
        notes=notes,
    )
    await db.commit()

    work_dir = Path(tempfile.mkdtemp(prefix="sms-restore-"))
    target_created = False
    failure: Exception | None = None
    verified_tables = 0

    try:
        location = backup.storage_location

        if location.startswith("s3://"):
            artifact = work_dir / Path(urlsplit(location).path).name
            await asyncio.to_thread(_download_from_s3, location, artifact)
        else:
            artifact = work_dir / Path(location).name
            await asyncio.to_thread(shutil.copyfile, location, artifact)

        artifact_checksum = await asyncio.to_thread(_sha256, artifact)

        if artifact_checksum != backup.checksum:
            raise RuntimeError("The backup checksum does not match the record.")

        if artifact.name.endswith(".gpg"):
            dump_path = work_dir / artifact.name.removesuffix(".gpg")
            await _run_command(
                [
                    "gpg",
                    "--batch",
                    "--yes",
                    "--output",
                    str(dump_path),
                    "--decrypt",
                    str(artifact),
                ],
                env=_gpg_env(),
            )
        else:
            dump_path = artifact

        await _manage_database(target_database, drop=True)
        await _manage_database(target_database, drop=False)
        target_created = True

        env = _pg_restore_env()
        env["PGDATABASE"] = target_database
        await _run_command(
            [
                "pg_restore",
                "--no-owner",
                "--no-privileges",
                "--exit-on-error",
                "--dbname",
                target_database,
                str(dump_path),
            ],
            env=env,
        )

        verified_tables = await _verify_restored_database(target_database)
        logger.info(
            "restore_test_passed",
            extra={
                "backup_id": str(backup.id),
                "target_database": target_database,
                "table_count": verified_tables,
            },
        )
    except Exception as exc:  # noqa: BLE001
        failure = exc
        logger.exception(
            "restore_test_failed",
            extra={"backup_id": str(backup.id)},
        )
    finally:
        if target_created:
            try:
                await _manage_database(target_database, drop=True)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "restore_test_cleanup_failed",
                    extra={"target_database": target_database},
                )

        await asyncio.to_thread(shutil.rmtree, work_dir, True)

    if failure is not None:
        reason = notes.strip() + " " if notes and notes.strip() else ""
        reason += f"Restore failed: {failure}"
        await backup_service.mark_restore_test_finished(
            db,
            record,
            status="FAILED",
            notes=reason[:2000],
        )
        await db.commit()
        raise RuntimeError(reason) from failure

    result_notes = notes.strip() if notes and notes.strip() else None
    summary = f"Verified {verified_tables} tables in {target_database}."
    result_notes = f"{result_notes} {summary}" if result_notes else summary
    await backup_service.mark_restore_test_finished(
        db,
        record,
        status="PASSED",
        notes=result_notes,
    )
    await db.commit()
    return record
