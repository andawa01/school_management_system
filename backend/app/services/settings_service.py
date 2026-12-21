"""School profile and system settings.

The school profile is one row. System settings are key/value records with
a known key list: no secrets, and no free-form keys.
"""

import re
from dataclasses import dataclass
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.identity import User
from app.models.settings import SchoolSettings, SystemSetting

CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
ADMISSION_FORMAT_PLACEHOLDERS = {
    "year": re.compile(r"\{year(?::[^}]*)?\}"),
    "sequence": re.compile(r"\{sequence(?::[^}]*)?\}"),
}


@dataclass(frozen=True)
class SystemSettingDefinition:
    description: str
    default: Any
    kind: str  # "string" or "integer"


SYSTEM_SETTING_DEFINITIONS: dict[str, SystemSettingDefinition] = {
    "admission_number_format": SystemSettingDefinition(
        description=("Admission number format. Must contain {year} and {sequence}."),
        default="ADM-{year}-{sequence:04d}",
        kind="string",
    ),
    "login_attempt_retention_days": SystemSettingDefinition(
        description="Days to keep login attempt history.",
        default=90,
        kind="integer",
    ),
    "audit_retention_days": SystemSettingDefinition(
        description="Days to keep audit log rows.",
        default=2555,
        kind="integer",
    ),
}


class InvalidTimezoneError(BadRequestError):
    title = "Invalid Timezone"


def validate_school_profile(
    *,
    currency_code: str,
    timezone: str,
    email: str | None,
) -> tuple[str, str, str | None]:
    """Normalize and check the school profile values."""

    normalized_currency = currency_code.strip().upper()

    if not CURRENCY_PATTERN.match(normalized_currency):
        raise BadRequestError(
            "The currency code must be three letters, for example USD.",
        )

    normalized_timezone = timezone.strip()

    try:
        ZoneInfo(normalized_timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        raise InvalidTimezoneError(
            f"The timezone {normalized_timezone} is not known.",
        ) from None

    if email is not None and email.strip():
        normalized_email = email.strip().lower()

        if "@" not in normalized_email or normalized_email.startswith("@"):
            raise BadRequestError("The school email address is not valid.")
    else:
        normalized_email = None

    return normalized_currency, normalized_timezone, normalized_email


async def get_school_settings(db: AsyncSession) -> SchoolSettings | None:
    return await db.scalar(select(SchoolSettings).limit(1))


async def save_school_settings(
    db: AsyncSession,
    *,
    school_name: str,
    school_code: str,
    address: str | None,
    phone: str | None,
    email: str | None,
    currency_code: str,
    timezone: str,
) -> tuple[SchoolSettings, dict[str, Any] | None]:
    """Create or update the profile. Returns the row and its old state.

    The caller commits the transaction.
    """

    currency, zone, normalized_email = validate_school_profile(
        currency_code=currency_code,
        timezone=timezone,
        email=email,
    )

    name = school_name.strip()
    code = school_code.strip()

    if not name:
        raise BadRequestError("The school name is required.")

    if not code:
        raise BadRequestError("The school code is required.")

    current = await get_school_settings(db)
    previous: dict[str, Any] | None = None

    if current is None:
        current = SchoolSettings(singleton=True)
        db.add(current)
    else:
        previous = profile_snapshot(current)

    current.school_name = name
    current.school_code = code
    current.address = address.strip() if address and address.strip() else None
    current.phone = phone.strip() if phone and phone.strip() else None
    current.email = normalized_email
    current.currency_code = currency
    current.timezone = zone

    await db.flush()

    return current, previous


def profile_snapshot(settings_row: SchoolSettings) -> dict[str, Any]:
    return {
        "school_name": settings_row.school_name,
        "school_code": settings_row.school_code,
        "address": settings_row.address,
        "phone": settings_row.phone,
        "email": settings_row.email,
        "currency_code": settings_row.currency_code,
        "timezone": settings_row.timezone,
    }


def setting_definition(key: str) -> SystemSettingDefinition:
    definition = SYSTEM_SETTING_DEFINITIONS.get(key)

    if definition is None:
        known = ", ".join(sorted(SYSTEM_SETTING_DEFINITIONS))
        raise BadRequestError(f"Unknown setting key. Known keys: {known}.")

    return definition


def validate_setting_value(key: str, value: Any) -> Any:
    """Check one value against its definition and return it."""

    definition = setting_definition(key)

    if definition.kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise BadRequestError(f"The setting {key} must be an integer.")

        if value < 1:
            raise BadRequestError(f"The setting {key} must be at least 1.")

        return value

    if not isinstance(value, str) or not value.strip():
        raise BadRequestError(f"The setting {key} must be a non-empty string.")

    normalized = value.strip()

    if key == "admission_number_format" and not all(
        pattern.search(normalized) for pattern in ADMISSION_FORMAT_PLACEHOLDERS.values()
    ):
        raise BadRequestError(
            "The admission number format must contain {year} and {sequence}.",
        )

    return normalized


async def list_system_settings(db: AsyncSession) -> list[dict[str, Any]]:
    """Every known key, with the stored value or the default."""

    rows = {
        row.setting_key: row
        for row in (await db.execute(select(SystemSetting))).scalars()
    }

    result: list[dict[str, Any]] = []

    for key, definition in sorted(SYSTEM_SETTING_DEFINITIONS.items()):
        stored = rows.get(key)
        value = stored.setting_value if stored is not None else definition.default

        result.append(
            {
                "key": key,
                "value": value,
                "description": definition.description,
                "updated_by": stored.updated_by if stored is not None else None,
                "updated_at": stored.updated_at if stored is not None else None,
            }
        )

    return result


async def set_system_setting(
    db: AsyncSession,
    *,
    key: str,
    value: Any,
    actor: User,
) -> tuple[SystemSetting, Any | None]:
    """Store one setting. Returns the row and the old value."""

    definition = setting_definition(key)
    normalized = validate_setting_value(key, value)

    row = await db.scalar(select(SystemSetting).where(SystemSetting.setting_key == key))
    previous = row.setting_value if row is not None else None

    if row is None:
        row = SystemSetting(
            setting_key=key,
            setting_value=normalized,
            description=definition.description,
            updated_by=actor.id,
        )
        db.add(row)
    else:
        row.setting_value = normalized
        row.updated_by = actor.id

    await db.flush()

    return row, previous


async def clear_system_setting(
    db: AsyncSession,
    *,
    key: str,
) -> Any:
    """Remove one stored value and return it, so the default applies."""

    setting_definition(key)

    row = await db.scalar(select(SystemSetting).where(SystemSetting.setting_key == key))

    if row is None:
        raise NotFoundError(f"The setting {key} has no stored value.")

    previous = row.setting_value

    await db.delete(row)
    await db.flush()

    return previous
