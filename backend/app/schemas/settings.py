import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SchoolSettingsUpdate(BaseModel):
    school_name: str = Field(min_length=1, max_length=200)
    school_code: str = Field(min_length=1, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    currency_code: str = Field(min_length=3, max_length=3)
    timezone: str = Field(min_length=1, max_length=64)


class SchoolSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    school_name: str
    school_code: str
    address: str | None
    phone: str | None
    email: str | None
    currency_code: str
    timezone: str
    created_at: datetime
    updated_at: datetime


class SystemSettingUpdate(BaseModel):
    value: Any = Field(description="The new value for this setting.")


class SystemSettingResponse(BaseModel):
    key: str
    value: Any
    description: str
    updated_by: uuid.UUID | None
    updated_at: datetime | None
