"""Private student and staff documents."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.schemas.documents import StaffDocumentResponse, StudentDocumentResponse
from app.services import audit_service, documents_service

student_docs_router = APIRouter(prefix="/students", tags=["documents"])
staff_docs_router = APIRouter(prefix="/staff", tags=["documents"])

ReadStudents = Annotated[AuthContext, Depends(require_permission("students.read"))]
UpdateStudents = Annotated[AuthContext, Depends(require_permission("students.update"))]
ManageStaff = Annotated[AuthContext, Depends(require_permission("staff.manage"))]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _download_headers(filename: str, mime: str) -> dict[str, str]:
    safe = filename.replace('"', "").replace("\n", "").replace("\r", "")
    return {
        "Content-Disposition": f'attachment; filename="{safe}"',
        "Content-Type": mime,
    }


# --- Student documents -------------------------------------------------


@student_docs_router.get(
    "/{student_id}/documents",
    response_model=list[StudentDocumentResponse],
)
async def list_student_documents(
    student_id: UUID,
    context: ReadStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: Annotated[str | None, Query()] = None,
) -> list[StudentDocumentResponse]:
    """List the documents of one student. Search by type, file name or note."""

    rows, total = await documents_service.list_student_documents(
        db,
        student_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [StudentDocumentResponse.model_validate(row) for row in rows]


@student_docs_router.post(
    "/{student_id}/documents",
    response_model=StudentDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_student_document(
    student_id: UUID,
    request: Request,
    context: UpdateStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    document_type: Annotated[str, Form(min_length=1, max_length=50)],
    description: Annotated[str | None, Form(max_length=500)] = None,
) -> StudentDocumentResponse:
    """Upload a private document for a student."""

    ip_address, user_agent = _details(request)
    data = await file.read()

    document = await documents_service.create_student_document(
        db,
        student_id=student_id,
        uploaded_by=context.user.id,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
        document_type=document_type,
        description=description,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_DOCUMENT,
        verb="created",
        entity_id=document.id,
        after=documents_service.student_document_snapshot(document),
    )

    await db.commit()

    return StudentDocumentResponse.model_validate(document)


@student_docs_router.get("/{student_id}/documents/{document_id}/download")
async def download_student_document(
    student_id: UUID,
    document_id: UUID,
    request: Request,
    context: ReadStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Download a student document after an authorization check."""

    ip_address, user_agent = _details(request)
    document = await documents_service.get_student_document(
        db,
        student_id=student_id,
        document_id=document_id,
    )
    stored = document.stored_file
    content = await documents_service.read_content(stored)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_DOCUMENT,
        verb="downloaded",
        entity_id=document.id,
        after={"filename": stored.original_filename},
    )
    await db.commit()

    return Response(
        content=content,
        headers=_download_headers(stored.original_filename, stored.mime_type),
    )


@student_docs_router.delete(
    "/{student_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_student_document(
    student_id: UUID,
    document_id: UUID,
    request: Request,
    context: UpdateStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a student document and its unreferenced file."""

    ip_address, user_agent = _details(request)
    document = await documents_service.get_student_document(
        db,
        student_id=student_id,
        document_id=document_id,
    )
    before = documents_service.student_document_snapshot(document)

    await documents_service.delete_student_document(db, document)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_DOCUMENT,
        verb="deleted",
        entity_id=document_id,
        before=before,
    )

    await db.commit()


# --- Staff documents ---------------------------------------------------


@staff_docs_router.get(
    "/{staff_id}/documents",
    response_model=list[StaffDocumentResponse],
)
async def list_staff_documents(
    staff_id: UUID,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: Annotated[str | None, Query()] = None,
) -> list[StaffDocumentResponse]:
    """List the documents of one staff member. Search by type, name or note."""

    rows, total = await documents_service.list_staff_documents(
        db,
        staff_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [StaffDocumentResponse.model_validate(row) for row in rows]


@staff_docs_router.post(
    "/{staff_id}/documents",
    response_model=StaffDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_staff_document(
    staff_id: UUID,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    document_type: Annotated[str, Form(min_length=1, max_length=50)],
    description: Annotated[str | None, Form(max_length=500)] = None,
) -> StaffDocumentResponse:
    """Upload a private document for a staff member."""

    ip_address, user_agent = _details(request)
    data = await file.read()

    document = await documents_service.create_staff_document(
        db,
        staff_id=staff_id,
        uploaded_by=context.user.id,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
        document_type=document_type,
        description=description,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STAFF_DOCUMENT,
        verb="created",
        entity_id=document.id,
        after=documents_service.staff_document_snapshot(document),
    )

    await db.commit()

    return StaffDocumentResponse.model_validate(document)


@staff_docs_router.get("/{staff_id}/documents/{document_id}/download")
async def download_staff_document(
    staff_id: UUID,
    document_id: UUID,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Download a staff document after an authorization check."""

    ip_address, user_agent = _details(request)
    document = await documents_service.get_staff_document(
        db,
        staff_id=staff_id,
        document_id=document_id,
    )
    stored = document.stored_file
    content = await documents_service.read_content(stored)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STAFF_DOCUMENT,
        verb="downloaded",
        entity_id=document.id,
        after={"filename": stored.original_filename},
    )
    await db.commit()

    return Response(
        content=content,
        headers=_download_headers(stored.original_filename, stored.mime_type),
    )


@staff_docs_router.delete(
    "/{staff_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_staff_document(
    staff_id: UUID,
    document_id: UUID,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a staff document and its unreferenced file."""

    ip_address, user_agent = _details(request)
    document = await documents_service.get_staff_document(
        db,
        staff_id=staff_id,
        document_id=document_id,
    )
    before = documents_service.staff_document_snapshot(document)

    await documents_service.delete_staff_document(db, document)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STAFF_DOCUMENT,
        verb="deleted",
        entity_id=document_id,
        before=before,
    )

    await db.commit()
