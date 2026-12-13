import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PersonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    middle_name: str | None
    last_name: str
    date_of_birth: date | None
    gender: str | None
    phone: str | None
    email: str | None
    address: str | None


class GuardianCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    occupation: str | None = Field(default=None, max_length=100)


class GuardianUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    occupation: str | None = Field(default=None, max_length=100)


class GuardianResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occupation: str | None
    person: PersonResponse
    created_at: datetime
    updated_at: datetime


class StudentGuardianCreate(BaseModel):
    guardian_id: uuid.UUID
    relationship: str = Field(min_length=1, max_length=50)
    is_primary: bool = False
    is_emergency_contact: bool = False
    can_receive_notifications: bool = True


class StudentGuardianUpdate(BaseModel):
    relationship: str | None = Field(default=None, min_length=1, max_length=50)
    is_primary: bool | None = None
    is_emergency_contact: bool | None = None
    can_receive_notifications: bool | None = None


class StudentGuardianResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    guardian_id: uuid.UUID
    relationship: str
    is_primary: bool
    is_emergency_contact: bool
    can_receive_notifications: bool
    guardian: GuardianResponse
    created_at: datetime
    updated_at: datetime
