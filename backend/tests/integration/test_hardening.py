import json
import logging
import uuid

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.exceptions import BadRequestError
from app.core.logging import JsonFormatter
from app.db.seed import seed_identity
from app.models.identity import User
from app.models.operations import BackupRecord, RestoreTestRecord
from app.services import backup_runner, backup_service, identity_service

PASSWORD = "correct-horse-battery"
EMAIL = "teacher@example.com"
ADMIN_EMAIL = "admin@example.com"
CSRF_HEADER = settings.CSRF_HEADER_NAME


async def create_account(
    db_session: AsyncSession,
    *,
    email: str = EMAIL,
    role: str = "TEACHER",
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


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


async def test_security_headers_and_request_id_are_returned(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/health",
        headers={"X-Request-ID": "test-request-123"},
    )

    assert response.status_code == 200
    assert response.headers["x-request-id"] == "test-request-123"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["content-security-policy"] == (
        "default-src 'none'; frame-ancestors 'none'"
    )


async def test_invalid_request_id_is_replaced(client: AsyncClient) -> None:
    response = await client.get(
        "/health",
        headers={"X-Request-ID": "bad value with spaces"},
    )

    assert response.status_code == 200
    assert response.headers["x-request-id"] != "bad value with spaces"
    assert len(response.headers["x-request-id"]) >= 32


async def test_csrf_origin_validation_rejects_other_origins(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200

    headers = csrf_headers(client)
    headers["Origin"] = "https://evil.example.com"

    rejected = await client.post("/api/v1/auth/logout", headers=headers)
    assert rejected.status_code == 403
    assert "origin" in rejected.json()["detail"].lower()

    headers["Origin"] = settings.cors_origin_list[0]
    accepted = await client.post("/api/v1/auth/logout", headers=headers)
    assert accepted.status_code == 204


async def test_log_formatter_redacts_sensitive_fields() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="event",
        args=(),
        exc_info=None,
    )
    record.token = "secret-token"
    record.nested = {"password": "secret", "user_id": "123"}

    payload = json.loads(formatter.format(record))

    assert payload["token"] == "[REDACTED]"
    assert payload["nested"]["password"] == "[REDACTED]"
    assert payload["nested"]["user_id"] == "123"


async def test_login_throttles_by_ip_across_emails(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_account(db_session)
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILED_ATTEMPTS_PER_IP", 2)

    for email in ("first@example.com", "second@example.com"):
        failed = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
        )
        assert failed.status_code == 401

    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert blocked.status_code == 429


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "APP_ENV": "production",
        "DEBUG": False,
        "COOKIE_SECURE": True,
        "CORS_ORIGINS": "https://school.example.com",
        "FRONTEND_URL": "https://school.example.com",
        "RESEND_API_KEY": "re_test_key",
        "EMAIL_FROM": "Pinecrest Academy <no-reply@school.example.com>",
        "DATABASE_URL": "postgresql+asyncpg://user:pass@postgres:5432/school",
        "JWT_SECRET_KEY": "x" * 64,
        "MFA_SECRET_ENCRYPTION_KEY": "FernetKeyValueNotPlaceholder==",
        "STORAGE_BACKEND": "s3",
        "S3_BUCKET": "documents",
        "S3_ACCESS_KEY_ID": "key",
        "S3_SECRET_ACCESS_KEY": "secret",
        "BACKUP_GPG_RECIPIENT": "backup@example.com",
        "BACKUP_S3_BUCKET": "backups",
        "BACKUP_DB_USER": "backup_user",
        "BACKUP_DB_PASSWORD": "backup-password",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_production_settings_require_safe_values() -> None:
    valid = _production_settings()
    assert valid.is_production is True

    with pytest.raises(ValidationError, match="DEBUG must be false"):
        _production_settings(DEBUG=True)

    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        _production_settings(CORS_ORIGINS="http://localhost:5173")

    with pytest.raises(ValidationError, match="BACKUP_GPG_RECIPIENT"):
        _production_settings(BACKUP_GPG_RECIPIENT=None)

    with pytest.raises(ValidationError, match="S3 storage"):
        _production_settings(STORAGE_BACKEND="memory")

    with pytest.raises(ValidationError, match="FRONTEND_URL"):
        _production_settings(FRONTEND_URL="http://localhost:5173")

    with pytest.raises(ValidationError, match="RESEND_API_KEY"):
        _production_settings(RESEND_API_KEY=None)

    with pytest.raises(ValidationError, match="EMAIL_FROM"):
        _production_settings(EMAIL_FROM="Pinecrest Academy <onboarding@resend.dev>")


async def test_backup_and_restore_records_lifecycle(
    db_session: AsyncSession,
) -> None:
    admin = await create_account(
        db_session,
        email=ADMIN_EMAIL,
        role="SCHOOL_ADMIN",
    )

    backup = await backup_service.create_backup_record(
        db_session,
        storage_location="s3://backups/postgres/test.dump.gpg",
    )
    assert backup.status == "PENDING"
    assert isinstance(backup, BackupRecord)

    await backup_service.mark_backup_running(db_session, backup)
    assert backup.status == "RUNNING"
    assert backup.started_at is not None

    await backup_service.mark_backup_completed(
        db_session,
        backup,
        storage_location="s3://backups/postgres/test.dump.gpg",
        file_size=1234,
        checksum="a" * 64,
    )
    assert backup.status == "COMPLETED"
    assert backup.verified_at is not None

    restore = await backup_service.create_restore_test_record(
        db_session,
        backup_record_id=backup.id,
        tested_by=admin,
        notes="Quarterly drill",
    )
    assert isinstance(restore, RestoreTestRecord)

    await backup_service.mark_restore_test_finished(
        db_session,
        restore,
        status="PASSED",
        notes="Verified 10 tables.",
    )
    assert restore.status == "PASSED"
    assert restore.tested_at is not None

    await db_session.commit()
    backups = await backup_service.list_backup_records(db_session)
    restores = await backup_service.list_restore_test_records(db_session)

    assert [row.id for row in backups] == [backup.id]
    assert [row.id for row in restores] == [restore.id]


async def test_restore_target_must_be_a_test_database(
    db_session: AsyncSession,
) -> None:
    with pytest.raises(BadRequestError, match="_restore_test"):
        await backup_runner.restore_test(
            db_session,
            backup_record_id=uuid.uuid4(),
            tested_by_email=EMAIL,
            target_database="school_management",
        )
