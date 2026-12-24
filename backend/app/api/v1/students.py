"""Student records and admission numbers."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.models.people import Student
from app.schemas.students import (
    StudentCreate,
    StudentResponse,
    StudentUpdate,
)
from app.services import audit_service, students_service

router = APIRouter(prefix="/students", tags=["students"])

ReadStudents = Annotated[AuthContext, Depends(require_permission("students.read"))]
CreateStudents = Annotated[
    AuthContext,
    Depends(require_permission("students.create")),
]
UpdateStudents = Annotated[
    AuthContext,
    Depends(require_permission("students.update")),
]
ArchiveStudents = Annotated[
    AuthContext,
    Depends(require_permission("students.archive")),
]

PERSON_FIELDS = (
    "first_name",
    "middle_name",
    "last_name",
    "date_of_birth",
    "gender",
    "phone",
    "email",
    "address",
)


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _snapshot(student: Student) -> dict[str, Any]:
    person = student.person
    return {
        "admission_number": student.admission_number,
        "admission_date": student.admission_date,
        "status": student.status,
        "first_name": person.first_name,
        "middle_name": person.middle_name,
        "last_name": person.last_name,
        "date_of_birth": person.date_of_birth,
        "gender": person.gender,
        "phone": person.phone,
        "email": person.email,
        "address": person.address,
    }


@router.get("", response_model=list[StudentResponse])
async def list_students(
    context: ReadStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
) -> list[StudentResponse]:
    """List students. Filter by status, and search by name or number.

    Send page and page_size for one page. Omit both for the full list.
    The X-Total-Count header is the number of matching students.
    """

    rows, total = await students_service.list_students(
        db,
        status=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [StudentResponse.model_validate(row) for row in rows]


@router.post(
    "",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_student(
    payload: StudentCreate,
    request: Request,
    context: CreateStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentResponse:
    """Create a person and a student. Generates an admission number if empty."""

    ip_address, user_agent = _details(request)
    data = payload.model_dump()
    person_fields = {key: data[key] for key in PERSON_FIELDS}

    student = await students_service.create_student(
        db,
        person_fields=person_fields,
        admission_number=data["admission_number"],
        admission_date=data["admission_date"],
        status=data["status"],
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT,
        verb="created",
        entity_id=student.id,
        after=_snapshot(student),
    )

    await db.commit()

    return StudentResponse.model_validate(student)


@router.get("/{student_id}", response_model=StudentResponse)
async def read_student(
    student_id: UUID,
    context: ReadStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentResponse:
    """Read one student."""

    student = await students_service.get_student(db, student_id)
    return StudentResponse.model_validate(student)


@router.patch("/{student_id}", response_model=StudentResponse)
async def update_student(
    student_id: UUID,
    payload: StudentUpdate,
    request: Request,
    context: UpdateStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentResponse:
    """Update a student and the linked person."""

    ip_address, user_agent = _details(request)
    existing = await students_service.get_student(db, student_id)
    before = _snapshot(existing)

    data = payload.model_dump(exclude_unset=True)
    person_fields = {key: data[key] for key in PERSON_FIELDS if key in data}

    student = await students_service.update_student(
        db,
        student_id,
        person_fields=person_fields,
        admission_date=data.get("admission_date"),
        status=data.get("status"),
    )
    await db.refresh(student)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT,
        verb="updated",
        entity_id=student.id,
        before=before,
        after=_snapshot(student),
    )

    await db.commit()

    return StudentResponse.model_validate(student)


@router.post("/{student_id}/archive", response_model=StudentResponse)
async def archive_student(
    student_id: UUID,
    request: Request,
    context: ArchiveStudents,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentResponse:
    """Archive a student. The record and its number are kept."""

    ip_address, user_agent = _details(request)
    existing = await students_service.get_student(db, student_id)
    before = _snapshot(existing)

    student = await students_service.archive_student(db, student_id)
    await db.refresh(student)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT,
        verb="archived",
        entity_id=student.id,
        before=before,
        after=_snapshot(student),
    )

    await db.commit()

    return StudentResponse.model_validate(student)
