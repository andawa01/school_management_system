import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mfa as mfa_core
from app.core.config import settings
from app.db.seed import seed_identity
from app.models.identity import User
from app.models.security import AuditLog, LoginAttempt
from app.services import identity_service, mfa_service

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


async def login(
    client: AsyncClient,
    *,
    email: str = EMAIL,
    password: str = PASSWORD,
) -> dict:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def enroll_mfa(db_session: AsyncSession, user: User) -> str:
    enrollment = await mfa_service.start_enrollment(db_session, user)
    await mfa_service.confirm_enrollment(
        db_session,
        user,
        mfa_core.current_totp(enrollment.secret),
    )
    await db_session.commit()
    return enrollment.secret


async def login_admin(client: AsyncClient, db_session: AsyncSession) -> User:
    admin = await create_account(db_session, email=ADMIN_EMAIL, role="SCHOOL_ADMIN")
    secret = await enroll_mfa(db_session, admin)

    body = await login(client, email=ADMIN_EMAIL)
    assert body["status"] == "mfa_required"

    verify = await client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_token": body["challenge_token"],
            "code": mfa_core.current_totp(secret),
        },
    )
    assert verify.status_code == 200, verify.text

    return admin


async def audit_rows(db_session: AsyncSession) -> list[AuditLog]:
    await db_session.commit()
    rows = await db_session.execute(select(AuditLog).order_by(AuditLog.created_at))
    return list(rows.scalars())


async def test_login_success_is_recorded(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_account(db_session)
    await login(client)

    rows = await audit_rows(db_session)

    actions = [row.action for row in rows]
    assert "auth.login_succeeded" in actions

    row = next(row for row in rows if row.action == "auth.login_succeeded")
    assert row.actor_user_id == user.id
    assert row.actor_type == "USER"
    assert row.actor_source == "api"
    assert row.entity_type == "user"
    assert row.after_data == {"status": "authenticated"}
    assert row.ip_address is not None


async def test_failed_login_is_recorded_and_the_attempt_is_kept(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": "wrong-password"},
    )
    assert response.status_code == 401

    rows = await audit_rows(db_session)
    failed = [row for row in rows if row.action == "auth.login_failed"]

    assert len(failed) == 1
    assert failed[0].actor_type == "SYSTEM"
    assert failed[0].after_data == {"email": EMAIL}

    # The row behind the login throttle must survive the 401.
    attempts = await db_session.scalar(
        select(LoginAttempt).where(LoginAttempt.email == EMAIL)
    )
    assert attempts is not None
    assert attempts.successful is False


async def test_logout_is_recorded(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.post(
        "/api/v1/auth/logout",
        headers=csrf_headers(client),
    )
    assert response.status_code == 204

    actions = [row.action for row in await audit_rows(db_session)]
    assert "auth.logout" in actions


async def test_administrator_changes_are_recorded(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    created = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={"email": EMAIL, "password": PASSWORD, "role": "TEACHER"},
    )
    assert created.status_code == 201
    teacher_id = created.json()["id"]

    revoked = await client.delete(
        f"/api/v1/users/{teacher_id}/sessions",
        headers=csrf_headers(client),
    )
    assert revoked.status_code == 204

    deactivated = await client.patch(
        f"/api/v1/users/{teacher_id}/deactivate",
        headers=csrf_headers(client),
    )
    assert deactivated.status_code == 200

    rows = await audit_rows(db_session)
    actions = [row.action for row in rows]

    assert "user.created" in actions
    assert "user.sessions_revoked" in actions
    assert "user.deactivated" in actions

    deactivation = next(row for row in rows if row.action == "user.deactivated")
    assert deactivation.before_data == {"is_active": True}
    assert deactivation.after_data["is_active"] is False
    assert str(deactivation.entity_id) == teacher_id


async def test_audit_read_needs_the_permission(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)

    response = await client.get("/api/v1/audit-logs")

    assert response.status_code == 403


async def test_audit_rows_can_be_filtered(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await login_admin(client, db_session)

    created = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={"email": EMAIL, "password": PASSWORD, "role": "TEACHER"},
    )
    assert created.status_code == 201

    response = await client.get(
        "/api/v1/audit-logs",
        params={"action": "user.created"},
    )

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["action"] == "user.created"
    assert rows[0]["actor_type"] == "USER"


async def test_audit_rows_cannot_be_updated(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    await audit_rows(db_session)

    with pytest.raises(DBAPIError):
        await db_session.execute(text("UPDATE audit_logs SET action = 'changed'"))

    await db_session.rollback()


async def test_audit_rows_cannot_be_deleted(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_account(db_session)
    await login(client)
    await audit_rows(db_session)

    with pytest.raises(DBAPIError):
        await db_session.execute(text("DELETE FROM audit_logs"))

    await db_session.rollback()
