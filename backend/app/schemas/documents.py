import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StoredFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size: int
    checksum: str | None
    created_at: datetime


class StudentDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    document_type: str
    description: str | None
    stored_file: StoredFileResponse
    created_at: datetime
    updated_at: datetime


class StaffDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    staff_id: uuid.UUID
    document_type: str
    description: str | None
    stored_file: StoredFileResponse
    created_at: datetime
    updated_at: datetime
