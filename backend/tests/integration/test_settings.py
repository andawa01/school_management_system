import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings as app_settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.models.security import AuditLog
from app.models.settings import SchoolSettings
from app.services import identity_service, mfa_service

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
TEACHER_EMAIL = "teacher@example.com"
CSRF_HEADER = app_settings.CSRF_HEADER_NAME

PROFILE = {
    "school_name": "Green Hill School",
    "school_code": "GHS-01",
    "address": "12 Hill Road",
    "phone": "+1000000000",
    "email": "office@greenhill.example",
    "currency_code": "USD",
    "timezone": "Africa/Nairobi",
}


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


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies.get(app_settings.CSRF_COOKIE_NAME) or ""}


async def login_admin(client: AsyncClient, db_session: AsyncSession) -> User:
    admin = await create_account(
        db_session,
        email=ADMIN_EMAIL,
        role="SCHOOL_ADMIN",
    )
    enrollment = await mfa_service.start_enrollment(db_session, admin)
    await mfa_service.confirm_enrollment(
        db_session,
        admin,
        mfa_core.current_totp(enrollment.secret),
    )
    await db_session.commit()

    body = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": PASSWORD},
        )
    ).json()
    assert body["status"] == "mfa_required"

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(enrollment.secret),
        },
    )
    assert verify.status_code == 200, verify.text

    return admin


async def login_teacher(client: AsyncClient, db_session: AsyncSession) -> User:
    teacher = await create_account(
        db_session,
        email=TEACHER_EMAIL,
        role="TEACHER",
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": TEACHER_EMAIL, "password": PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "authenticated"

    return teacher


async def test_school_settings_need_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/settings/school")

    assert response.status_code == 401


async def test_profile_starts_empty_and_then_is_created(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    missing = await client.get("/api/v1/settings/school")
    assert missing.status_code == 404

    created = await client.put(
        "/api/v1/settings/school",
        json=PROFILE,
        headers=csrf_headers(client),
    )
    assert created.status_code == 200, created.text
    assert created.json()["school_name"] == "Green Hill School"
    assert created.json()["currency_code"] == "USD"

    read = await client.get("/api/v1/settings/school")
    assert read.status_code == 200
    assert read.json()["timezone"] == "Africa/Nairobi"


async def test_the_profile_stays_a_single_record(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    await client.put(
        "/api/v1/settings/school",
        json=PROFILE,
        headers=csrf_headers(client),
    )
    updated = await client.put(
        "/api/v1/settings/school",
        json={**PROFILE, "school_name": "Green Hill Academy"},
        headers=csrf_headers(client),
    )

    assert updated.status_code == 200
    assert updated.json()["school_name"] == "Green Hill Academy"

    count = await db_session.scalar(select(func.count()).select_from(SchoolSettings))
    assert count == 1


async def test_a_second_profile_row_is_rejected_by_the_database(
    db_session: AsyncSession,
) -> None:
    db_session.add(SchoolSettings(singleton=True, **PROFILE))
    await db_session.commit()

    db_session.add(SchoolSettings(singleton=True, **PROFILE))

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()


async def test_invalid_timezone_and_currency_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    bad_timezone = await client.put(
        "/api/v1/settings/school",
        json={**PROFILE, "timezone": "Mars/Olympus"},
        headers=csrf_headers(client),
    )
    assert bad_timezone.status_code == 400

    bad_currency = await client.put(
        "/api/v1/settings/school",
        json={**PROFILE, "currency_code": "U$D"},
        headers=csrf_headers(client),
    )
    assert bad_currency.status_code == 400


async def test_settings_need_the_manage_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_teacher(client, db_session)

    write = await client.put(
        "/api/v1/settings/school",
        json=PROFILE,
        headers=csrf_headers(client),
    )
    read_system = await client.get("/api/v1/settings/system")

    assert write.status_code == 403
    assert read_system.status_code == 403


async def test_system_settings_show_defaults(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    response = await client.get("/api/v1/settings/system")

    assert response.status_code == 200
    values = {row["key"]: row["value"] for row in response.json()}
    assert values["admission_number_format"] == "ADM-{year}-{sequence:04d}"
    assert values["login_attempt_retention_days"] == 90


async def test_system_setting_update_and_reset(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    updated = await client.put(
        "/api/v1/settings/system/login_attempt_retention_days",
        json={"value": 30},
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200
    assert updated.json()["value"] == 30

    listed = await client.get("/api/v1/settings/system")
    values = {row["key"]: row["value"] for row in listed.json()}
    assert values["login_attempt_retention_days"] == 30

    reset = await client.delete(
        "/api/v1/settings/system/login_attempt_retention_days",
        headers=csrf_headers(client),
    )
    assert reset.status_code == 200
    assert reset.json()["value"] == 90


async def test_bad_setting_values_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    wrong_type = await client.put(
        "/api/v1/settings/system/login_attempt_retention_days",
        json={"value": "many"},
        headers=csrf_headers(client),
    )
    assert wrong_type.status_code == 400

    unknown_key = await client.put(
        "/api/v1/settings/system/database_password",
        json={"value": "hunter2"},
        headers=csrf_headers(client),
    )
    assert unknown_key.status_code == 400

    bad_format = await client.put(
        "/api/v1/settings/system/admission_number_format",
        json={"value": "ADM-{sequence}"},
        headers=csrf_headers(client),
    )
    assert bad_format.status_code == 400

    padded_format = await client.put(
        "/api/v1/settings/system/admission_number_format",
        json={"value": "PCA-{year}-{sequence:04d}"},
        headers=csrf_headers(client),
    )
    assert padded_format.status_code == 200
    assert padded_format.json()["value"] == "PCA-{year}-{sequence:04d}"


async def test_setting_changes_are_audited(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    await client.put(
        "/api/v1/settings/school",
        json=PROFILE,
        headers=csrf_headers(client),
    )
    await client.put(
        "/api/v1/settings/system/login_attempt_retention_days",
        json={"value": 30},
        headers=csrf_headers(client),
    )

    await db_session.commit()
    actions = list(
        (
            await db_session.execute(
                select(AuditLog.action).order_by(AuditLog.created_at)
            )
        ).scalars()
    )

    assert "settings.school_updated" in actions
    assert "settings.system_updated" in actions
