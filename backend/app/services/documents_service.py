"""Private student and staff documents.

Metadata is stored in PostgreSQL. The bytes go to object storage. Every
download goes through this service, so the API can authorize it.
"""

import hashlib
import io
import uuid
import zipfile
from pathlib import Path
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.core.storage import get_storage
from app.models.documents import StaffDocument, StoredFile, StudentDocument
from app.models.people import Staff, Student

ALLOWED_EXTENSION_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789")


def _safe_extension(filename: str) -> str:
    suffix = Path(filename).suffix.lower()

    if not suffix or len(suffix) > 10:
        return ""

    if not set(suffix[1:]) <= ALLOWED_EXTENSION_CHARS:
        return ""

    return suffix


def _content_matches_type(mime: str, data: bytes) -> bool:
    """Check basic file signatures so a renamed file cannot pass as PDF/image."""

    if mime == "application/pdf":
        return data.startswith(b"%PDF-")

    if mime == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")

    if mime == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")

    docx_mime = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    if mime == docx_mime:
        if not data.startswith(b"PK\x03\x04"):
            return False

        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile:
            return False

        return "[Content_Types].xml" in names and any(
            name.startswith("word/") for name in names
        )

    return False


def validate_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
) -> tuple[str, str]:
    """Check a file and return its safe name and mime type."""

    name = (filename or "").strip()

    if not name:
        raise BadRequestError("The file name is required.")

    mime = (content_type or "").split(";")[0].strip().lower()

    if mime not in settings.storage_allowed_mime_types:
        allowed = ", ".join(sorted(settings.storage_allowed_mime_types))
        raise BadRequestError(f"The file type is not allowed. Allowed: {allowed}.")

    if not data:
        raise BadRequestError("The file is empty.")

    if len(data) > settings.STORAGE_MAX_FILE_SIZE_BYTES:
        limit_mb = settings.STORAGE_MAX_FILE_SIZE_BYTES // (1024 * 1024)
        raise BadRequestError(f"The file is too large. The limit is {limit_mb} MB.")

    if not _content_matches_type(mime, data):
        raise BadRequestError("The file content does not match its type.")

    return name, mime


def _storage_key(owner: str, owner_id: uuid.UUID, filename: str) -> str:
    return f"{owner}/{owner_id}/{uuid.uuid4().hex}{_safe_extension(filename)}"


async def _store(
    db: AsyncSession,
    *,
    owner: str,
    owner_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    filename: str,
    mime: str,
    data: bytes,
) -> StoredFile:
    key = _storage_key(owner, owner_id, filename)

    await get_storage().put(key, data, mime)

    stored = StoredFile(
        original_filename=filename,
        storage_key=key,
        mime_type=mime,
        file_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(),
        uploaded_by=uploaded_by,
    )
    db.add(stored)
    await db.flush()

    return stored


async def _ensure_student(db: AsyncSession, student_id: uuid.UUID) -> Student:
    student = await db.get(Student, student_id)

    if student is None:
        raise NotFoundError("The student does not exist.")

    return student


async def _ensure_staff(db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    member = await db.get(Staff, staff_id)

    if member is None:
        raise NotFoundError("The staff record does not exist.")

    return member


async def create_student_document(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    document_type: str,
    description: str | None,
) -> StudentDocument:
    await _ensure_student(db, student_id)
    name, mime = validate_upload(
        filename=filename,
        content_type=content_type,
        data=data,
    )

    stored = await _store(
        db,
        owner="students",
        owner_id=student_id,
        uploaded_by=uploaded_by,
        filename=name,
        mime=mime,
        data=data,
    )

    document = StudentDocument(
        student_id=student_id,
        stored_file=stored,
        document_type=document_type.strip(),
        description=(
            description.strip() if description and description.strip() else None
        ),
        uploaded_by=uploaded_by,
    )
    db.add(document)
    await db.flush()

    return document


async def create_staff_document(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    document_type: str,
    description: str | None,
) -> StaffDocument:
    await _ensure_staff(db, staff_id)
    name, mime = validate_upload(
        filename=filename,
        content_type=content_type,
        data=data,
    )

    stored = await _store(
        db,
        owner="staff",
        owner_id=staff_id,
        uploaded_by=uploaded_by,
        filename=name,
        mime=mime,
        data=data,
    )

    document = StaffDocument(
        staff_id=staff_id,
        stored_file=stored,
        document_type=document_type.strip(),
        description=(
            description.strip() if description and description.strip() else None
        ),
        uploaded_by=uploaded_by,
    )
    db.add(document)
    await db.flush()

    return document


async def list_student_documents(
    db: AsyncSession,
    student_id: uuid.UUID,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[StudentDocument], int]:
    await _ensure_student(db, student_id)

    statement = (
        select(StudentDocument)
        .where(StudentDocument.student_id == student_id)
        .order_by(StudentDocument.created_at.desc())
    )

    if search:
        pattern = like_pattern(search)
        matching_files = select(StoredFile.id).where(
            func.lower(StoredFile.original_filename).like(pattern)
        )
        statement = statement.where(
            or_(
                matches_any(
                    pattern,
                    StudentDocument.document_type,
                    StudentDocument.description,
                ),
                StudentDocument.stored_file_id.in_(matching_files),
            )
        )

    return await fetch_page(db, statement, page)


async def list_staff_documents(
    db: AsyncSession,
    staff_id: uuid.UUID,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[StaffDocument], int]:
    await _ensure_staff(db, staff_id)

    statement = (
        select(StaffDocument)
        .where(StaffDocument.staff_id == staff_id)
        .order_by(StaffDocument.created_at.desc())
    )

    if search:
        pattern = like_pattern(search)
        matching_files = select(StoredFile.id).where(
            func.lower(StoredFile.original_filename).like(pattern)
        )
        statement = statement.where(
            or_(
                matches_any(
                    pattern,
                    StaffDocument.document_type,
                    StaffDocument.description,
                ),
                StaffDocument.stored_file_id.in_(matching_files),
            )
        )

    return await fetch_page(db, statement, page)


async def get_student_document(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    document_id: uuid.UUID,
) -> StudentDocument:
    document = await db.get(StudentDocument, document_id)

    if document is None or document.student_id != student_id:
        raise NotFoundError("The document does not exist.")

    return document


async def get_staff_document(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    document_id: uuid.UUID,
) -> StaffDocument:
    document = await db.get(StaffDocument, document_id)

    if document is None or document.staff_id != staff_id:
        raise NotFoundError("The document does not exist.")

    return document


async def read_content(stored: StoredFile) -> bytes:
    try:
        return await get_storage().get(stored.storage_key)
    except KeyError:
        raise NotFoundError("The stored file is missing.") from None


async def _still_referenced(db: AsyncSession, stored_file_id: uuid.UUID) -> bool:
    student_refs = await db.scalar(
        select(func.count())
        .select_from(StudentDocument)
        .where(StudentDocument.stored_file_id == stored_file_id)
    )
    staff_refs = await db.scalar(
        select(func.count())
        .select_from(StaffDocument)
        .where(StaffDocument.stored_file_id == stored_file_id)
    )
    return bool(student_refs or staff_refs)


async def _remove_unreferenced_file(
    db: AsyncSession,
    stored: StoredFile,
) -> None:
    if await _still_referenced(db, stored.id):
        return

    await get_storage().delete(stored.storage_key)
    await db.delete(stored)
    await db.flush()


async def delete_student_document(
    db: AsyncSession,
    document: StudentDocument,
) -> None:
    stored = document.stored_file
    await db.delete(document)
    await db.flush()
    await _remove_unreferenced_file(db, stored)


async def delete_staff_document(
    db: AsyncSession,
    document: StaffDocument,
) -> None:
    stored = document.stored_file
    await db.delete(document)
    await db.flush()
    await _remove_unreferenced_file(db, stored)


def _file_fields(stored: StoredFile) -> dict[str, Any]:
    return {
        "original_filename": stored.original_filename,
        "mime_type": stored.mime_type,
        "file_size": stored.file_size,
        "checksum": stored.checksum,
    }


def student_document_snapshot(document: StudentDocument) -> dict[str, Any]:
    return {
        "student_id": document.student_id,
        "document_type": document.document_type,
        "description": document.description,
        **_file_fields(document.stored_file),
    }


def staff_document_snapshot(document: StaffDocument) -> dict[str, Any]:
    return {
        "staff_id": document.staff_id,
        "document_type": document.document_type,
        "description": document.description,
        **_file_fields(document.stored_file),
    }
