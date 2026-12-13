"""School profile and system settings."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, require_permission
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.settings import SchoolSettings
from app.schemas.settings import (
    SchoolSettingsResponse,
    SchoolSettingsUpdate,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.services import audit_service, settings_service

router = APIRouter(prefix="/settings", tags=["settings"])

ManageSettings = Annotated[AuthContext, Depends(require_permission("settings.manage"))]


def _client_details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _school_response(row: SchoolSettings) -> SchoolSettingsResponse:
    return SchoolSettingsResponse.model_validate(row)


@router.get("/school", response_model=SchoolSettingsResponse)
async def read_school_settings(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SchoolSettingsResponse:
    """Read the school profile. Any signed-in user may read it."""

    row = await settings_service.get_school_settings(db)

    if row is None:
        raise NotFoundError("The school settings are not configured yet.")

    return _school_response(row)


@router.put("/school", response_model=SchoolSettingsResponse)
async def update_school_settings(
    payload: SchoolSettingsUpdate,
    request: Request,
    context: ManageSettings,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SchoolSettingsResponse:
    """Create or update the single school profile."""

    ip_address, user_agent = _client_details(request)

    row, previous = await settings_service.save_school_settings(
        db,
        school_name=payload.school_name,
        school_code=payload.school_code,
        address=payload.address,
        phone=payload.phone,
        email=payload.email,
        currency_code=payload.currency_code,
        timezone=payload.timezone,
    )

    await audit_service.record_event(
        db,
        action=audit_service.SETTINGS_SCHOOL_UPDATED,
        entity_type=audit_service.ENTITY_SCHOOL_SETTINGS,
        entity_id=row.id,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        before=previous,
        after=settings_service.profile_snapshot(row),
    )

    await db.commit()
    # updated_at comes from the database, so load it before the response.
    await db.refresh(row)

    return _school_response(row)


@router.get("/system", response_model=list[SystemSettingResponse])
async def list_system_settings(
    context: ManageSettings,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SystemSettingResponse]:
    """List every known setting, with the stored value or its default."""

    rows = await settings_service.list_system_settings(db)

    return [SystemSettingResponse(**row) for row in rows]


@router.put("/system/{key}", response_model=SystemSettingResponse)
async def update_system_setting(
    key: str,
    payload: SystemSettingUpdate,
    request: Request,
    context: ManageSettings,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SystemSettingResponse:
    """Store one setting value."""

    ip_address, user_agent = _client_details(request)

    row, previous = await settings_service.set_system_setting(
        db,
        key=key,
        value=payload.value,
        actor=context.user,
    )

    await audit_service.record_event(
        db,
        action=audit_service.SETTINGS_SYSTEM_UPDATED,
        entity_type=audit_service.ENTITY_SYSTEM_SETTING,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        before={"key": key, "value": previous},
        after={"key": key, "value": row.setting_value},
    )

    await db.commit()
    await db.refresh(row)

    return SystemSettingResponse(
        key=row.setting_key,
        value=row.setting_value,
        description=row.description or "",
        updated_by=row.updated_by,
        updated_at=row.updated_at,
    )


@router.delete(
    "/system/{key}",
    response_model=SystemSettingResponse,
    status_code=status.HTTP_200_OK,
)
async def reset_system_setting(
    key: str,
    request: Request,
    context: ManageSettings,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SystemSettingResponse:
    """Remove a stored value, so the default applies again."""

    definition = settings_service.setting_definition(key)
    previous = await settings_service.clear_system_setting(db, key=key)

    ip_address, user_agent = _client_details(request)

    await audit_service.record_event(
        db,
        action=audit_service.SETTINGS_SYSTEM_RESET,
        entity_type=audit_service.ENTITY_SYSTEM_SETTING,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        before={"key": key, "value": previous},
        after={"key": key, "value": definition.default},
    )

    await db.commit()

    return SystemSettingResponse(
        key=key,
        value=definition.default,
        description=definition.description,
        updated_by=None,
        updated_at=None,
    )
