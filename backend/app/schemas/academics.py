import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

YearStatus = Literal["PLANNED", "ACTIVE", "CLOSED"]
RoomStatus = Literal["AVAILABLE", "MAINTENANCE", "CLOSED"]


class AcademicYearCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    start_date: date
    end_date: date
    status: YearStatus = "PLANNED"
    is_current: bool = False


class AcademicYearUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    status: YearStatus | None = None
    is_current: bool | None = None


class AcademicYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    status: str
    is_current: bool
    created_at: datetime
    updated_at: datetime


class AcademicTermCreate(BaseModel):
    term_number: int = Field(ge=1, le=10)
    name: str = Field(min_length=1, max_length=50)
    start_date: date
    end_date: date
    status: YearStatus = "PLANNED"


class AcademicTermUpdate(BaseModel):
    term_number: int | None = Field(default=None, ge=1, le=10)
    name: str | None = Field(default=None, min_length=1, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    status: YearStatus | None = None


class AcademicTermResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    term_number: int
    name: str
    start_date: date
    end_date: date
    status: str
    created_at: datetime
    updated_at: datetime


class GradeLevelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    code: str = Field(min_length=1, max_length=20)
    sequence: int = Field(ge=1)
    is_active: bool = True


class GradeLevelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    code: str | None = Field(default=None, min_length=1, max_length=20)
    sequence: int | None = Field(default=None, ge=1)
    is_active: bool | None = None


class GradeLevelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    sequence: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ClassSectionCreate(BaseModel):
    grade_level_id: uuid.UUID
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=50)
    capacity: int | None = Field(default=None, ge=1)
    is_active: bool = True


class ClassSectionUpdate(BaseModel):
    grade_level_id: uuid.UUID | None = None
    code: str | None = Field(default=None, min_length=1, max_length=20)
    name: str | None = Field(default=None, min_length=1, max_length=50)
    capacity: int | None = Field(default=None, ge=1)
    is_active: bool | None = None


class ClassSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    grade_level_id: uuid.UUID
    code: str
    name: str
    capacity: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SubjectCreate(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool = True


class SubjectUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=20)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class SubjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    capacity: int | None = Field(default=None, ge=1)
    status: RoomStatus = "AVAILABLE"


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    capacity: int | None = Field(default=None, ge=1)
    status: RoomStatus | None = None


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    capacity: int | None
    status: str
    created_at: datetime
    updated_at: datetime
