"""Guardians and student-guardian links."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.models.people import Guardian
from app.schemas.guardians import (
    GuardianCreate,
    GuardianResponse,
    GuardianUpdate,
    StudentGuardianCreate,
    StudentGuardianResponse,
    StudentGuardianUpdate,
)
from app.services import audit_service, guardians_service

guardians_router = APIRouter(prefix="/guardians", tags=["guardians"])
links_router = APIRouter(tags=["guardians"])

ReadPeople = Annotated[AuthContext, Depends(require_permission("students.read"))]
CreatePeople = Annotated[AuthContext, Depends(require_permission("students.create"))]
UpdatePeople = Annotated[AuthContext, Depends(require_permission("students.update"))]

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


def _guardian_snapshot(guardian: Guardian) -> dict[str, Any]:
    return guardians_service.guardian_snapshot(guardian)


# --- Guardians ---------------------------------------------------------


@guardians_router.get("", response_model=list[GuardianResponse])
async def list_guardians(
    context: ReadPeople,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[GuardianResponse]:
    """List guardians. Search by name or phone.

    Send page and page_size for one page. Omit both for the full list.
    The X-Total-Count header is the number of matching guardians.
    """

    rows, total = await guardians_service.list_guardians(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [GuardianResponse.model_validate(row) for row in rows]


@guardians_router.post(
    "",
    response_model=GuardianResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_guardian(
    payload: GuardianCreate,
    request: Request,
    context: CreatePeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GuardianResponse:
    """Create a person and a guardian."""

    ip_address, user_agent = _details(request)
    data = payload.model_dump(exclude_unset=True)
    person_fields = {key: data[key] for key in PERSON_FIELDS if key in data}

    guardian = await guardians_service.create_guardian(
        db,
        person_fields=person_fields,
        occupation=data.get("occupation"),
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GUARDIAN,
        verb="created",
        entity_id=guardian.id,
        after=_guardian_snapshot(guardian),
    )

    await db.commit()

    return GuardianResponse.model_validate(guardian)


@guardians_router.get("/{guardian_id}", response_model=GuardianResponse)
async def read_guardian(
    guardian_id: UUID,
    context: ReadPeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GuardianResponse:
    """Read one guardian."""

    guardian = await guardians_service.get_guardian(db, guardian_id)
    return GuardianResponse.model_validate(guardian)


@guardians_router.patch("/{guardian_id}", response_model=GuardianResponse)
async def update_guardian(
    guardian_id: UUID,
    payload: GuardianUpdate,
    request: Request,
    context: UpdatePeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GuardianResponse:
    """Update a guardian and the linked person."""

    ip_address, user_agent = _details(request)
    existing = await guardians_service.get_guardian(db, guardian_id)
    before = _guardian_snapshot(existing)

    data = payload.model_dump(exclude_unset=True)
    person_fields = {key: data[key] for key in PERSON_FIELDS if key in data}

    guardian = await guardians_service.update_guardian(
        db,
        guardian_id,
        person_fields=person_fields,
        occupation=data.get("occupation"),
        occupation_set="occupation" in data,
    )
    await db.refresh(guardian)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GUARDIAN,
        verb="updated",
        entity_id=guardian.id,
        before=before,
        after=_guardian_snapshot(guardian),
    )

    await db.commit()

    return GuardianResponse.model_validate(guardian)


@guardians_router.get(
    "/{guardian_id}/students",
    response_model=list[StudentGuardianResponse],
)
async def list_guardian_students(
    guardian_id: UUID,
    context: ReadPeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StudentGuardianResponse]:
    """List the students linked to one guardian."""

    rows = await guardians_service.links_for_guardian(db, guardian_id)
    return [StudentGuardianResponse.model_validate(row) for row in rows]


# --- Student-guardian links -------------------------------------------


@links_router.get(
    "/students/{student_id}/guardians",
    response_model=list[StudentGuardianResponse],
)
async def list_student_guardians(
    student_id: UUID,
    context: ReadPeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StudentGuardianResponse]:
    """List the guardians of one student. The primary one comes first."""

    rows = await guardians_service.links_for_student(db, student_id)
    return [StudentGuardianResponse.model_validate(row) for row in rows]


@links_router.post(
    "/students/{student_id}/guardians",
    response_model=StudentGuardianResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_student_guardian(
    student_id: UUID,
    payload: StudentGuardianCreate,
    request: Request,
    context: UpdatePeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentGuardianResponse:
    """Link a guardian to a student."""

    ip_address, user_agent = _details(request)

    link = await guardians_service.add_link(
        db,
        student_id=student_id,
        guardian_id=payload.guardian_id,
        relationship=payload.relationship,
        is_primary=payload.is_primary,
        is_emergency_contact=payload.is_emergency_contact,
        can_receive_notifications=payload.can_receive_notifications,
    )
    await db.refresh(link, ["guardian"])

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_GUARDIAN,
        verb="created",
        entity_id=link.id,
        after=guardians_service.link_snapshot(link),
    )

    await db.commit()

    return StudentGuardianResponse.model_validate(link)


@links_router.patch(
    "/student-guardians/{link_id}",
    response_model=StudentGuardianResponse,
)
async def update_student_guardian(
    link_id: UUID,
    payload: StudentGuardianUpdate,
    request: Request,
    context: UpdatePeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StudentGuardianResponse:
    """Update one student-guardian link."""

    ip_address, user_agent = _details(request)
    existing = await guardians_service.get_link(db, link_id)
    before = guardians_service.link_snapshot(existing)

    link = await guardians_service.update_link(
        db,
        link_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(link)
    await db.refresh(link, ["guardian"])

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_GUARDIAN,
        verb="updated",
        entity_id=link.id,
        before=before,
        after=guardians_service.link_snapshot(link),
    )

    await db.commit()

    return StudentGuardianResponse.model_validate(link)


@links_router.delete(
    "/student-guardians/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_student_guardian(
    link_id: UUID,
    request: Request,
    context: UpdatePeople,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Remove one student-guardian link."""

    ip_address, user_agent = _details(request)
    existing = await guardians_service.get_link(db, link_id)
    before = guardians_service.link_snapshot(existing)

    await guardians_service.remove_link(db, link_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STUDENT_GUARDIAN,
        verb="deleted",
        entity_id=link_id,
        before=before,
    )

    await db.commit()
