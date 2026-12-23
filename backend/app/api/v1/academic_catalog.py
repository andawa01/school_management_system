"""Grade levels, class sections, subjects and rooms."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.schemas.academics import (
    ClassSectionCreate,
    ClassSectionResponse,
    ClassSectionUpdate,
    GradeLevelCreate,
    GradeLevelResponse,
    GradeLevelUpdate,
    RoomCreate,
    RoomResponse,
    RoomUpdate,
    SubjectCreate,
    SubjectResponse,
    SubjectUpdate,
)
from app.services import academics_service, audit_service

ManageAcademics = Annotated[
    AuthContext,
    Depends(require_permission("settings.manage")),
]

grade_levels_router = APIRouter(prefix="/grade-levels", tags=["academics"])
class_sections_router = APIRouter(prefix="/class-sections", tags=["academics"])
subjects_router = APIRouter(prefix="/subjects", tags=["academics"])
rooms_router = APIRouter(prefix="/rooms", tags=["academics"])


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


# --- Grade levels ------------------------------------------------------


@grade_levels_router.get("", response_model=list[GradeLevelResponse])
async def list_grade_levels(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[GradeLevelResponse]:
    """List grade levels in teaching order. Search by name or code."""

    rows, total = await academics_service.list_grade_levels(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [GradeLevelResponse.model_validate(row) for row in rows]


@grade_levels_router.post(
    "",
    response_model=GradeLevelResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_grade_level(
    payload: GradeLevelCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradeLevelResponse:
    """Create a grade level."""

    ip_address, user_agent = _details(request)

    grade = await academics_service.create_grade_level(
        db,
        name=payload.name,
        code=payload.code,
        sequence=payload.sequence,
        is_active=payload.is_active,
    )

    await db.refresh(grade)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADE_LEVEL,
        verb="created",
        entity_id=grade.id,
        after=academics_service.snapshot(grade),
    )

    await db.commit()

    return GradeLevelResponse.model_validate(grade)


@grade_levels_router.get("/{grade_id}", response_model=GradeLevelResponse)
async def read_grade_level(
    grade_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradeLevelResponse:
    """Read one grade level."""

    grade = await academics_service.get_grade_level(db, grade_id)
    return GradeLevelResponse.model_validate(grade)


@grade_levels_router.patch("/{grade_id}", response_model=GradeLevelResponse)
async def update_grade_level(
    grade_id: UUID,
    payload: GradeLevelUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradeLevelResponse:
    """Update a grade level."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_grade_level(db, grade_id)
    before = academics_service.snapshot(existing)

    grade = await academics_service.update_grade_level(
        db,
        grade_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(grade)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADE_LEVEL,
        verb="updated",
        entity_id=grade.id,
        before=before,
        after=academics_service.snapshot(grade),
    )

    await db.commit()

    return GradeLevelResponse.model_validate(grade)


@grade_levels_router.delete("/{grade_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_grade_level(
    grade_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a grade level that has no class sections."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_grade_level(db, grade_id)
    before = academics_service.snapshot(existing)
    await db.refresh(existing)

    await academics_service.delete_grade_level(db, grade_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADE_LEVEL,
        verb="deleted",
        entity_id=grade_id,
        before=before,
    )

    await db.commit()


# --- Class sections ----------------------------------------------------


@class_sections_router.get("", response_model=list[ClassSectionResponse])
async def list_class_sections(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    grade_level_id: UUID | None = None,
    search: str | None = Query(default=None),
) -> list[ClassSectionResponse]:
    """List class sections. Filter by grade level, search by code or name."""

    rows, total = await academics_service.list_class_sections(
        db,
        grade_level_id=grade_level_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ClassSectionResponse.model_validate(row) for row in rows]


@class_sections_router.post(
    "",
    response_model=ClassSectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_class_section(
    payload: ClassSectionCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSectionResponse:
    """Create a reusable class section."""

    ip_address, user_agent = _details(request)

    section = await academics_service.create_class_section(
        db,
        grade_level_id=payload.grade_level_id,
        code=payload.code,
        name=payload.name,
        capacity=payload.capacity,
        is_active=payload.is_active,
    )

    await db.refresh(section)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SECTION,
        verb="created",
        entity_id=section.id,
        after=academics_service.snapshot(section),
    )

    await db.commit()

    return ClassSectionResponse.model_validate(section)


@class_sections_router.get("/{section_id}", response_model=ClassSectionResponse)
async def read_class_section(
    section_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSectionResponse:
    """Read one class section."""

    section = await academics_service.get_class_section(db, section_id)
    return ClassSectionResponse.model_validate(section)


@class_sections_router.patch("/{section_id}", response_model=ClassSectionResponse)
async def update_class_section(
    section_id: UUID,
    payload: ClassSectionUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSectionResponse:
    """Update a class section."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_class_section(db, section_id)
    before = academics_service.snapshot(existing)

    section = await academics_service.update_class_section(
        db,
        section_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(section)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SECTION,
        verb="updated",
        entity_id=section.id,
        before=before,
        after=academics_service.snapshot(section),
    )

    await db.commit()

    return ClassSectionResponse.model_validate(section)


@class_sections_router.delete(
    "/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_class_section(
    section_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a class section."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_class_section(db, section_id)
    before = academics_service.snapshot(existing)
    await db.refresh(existing)

    await academics_service.delete_class_section(db, section_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SECTION,
        verb="deleted",
        entity_id=section_id,
        before=before,
    )

    await db.commit()


# --- Subjects ----------------------------------------------------------


@subjects_router.get("", response_model=list[SubjectResponse])
async def list_subjects(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[SubjectResponse]:
    """List the subjects, in code order. Search by code, name or description."""

    rows, total = await academics_service.list_subjects(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [SubjectResponse.model_validate(row) for row in rows]


@subjects_router.post(
    "",
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_subject(
    payload: SubjectCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SubjectResponse:
    """Create a subject."""

    ip_address, user_agent = _details(request)

    subject = await academics_service.create_subject(
        db,
        code=payload.code,
        name=payload.name,
        description=payload.description,
        is_active=payload.is_active,
    )

    await db.refresh(subject)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_SUBJECT,
        verb="created",
        entity_id=subject.id,
        after=academics_service.snapshot(subject),
    )

    await db.commit()

    return SubjectResponse.model_validate(subject)


@subjects_router.get("/{subject_id}", response_model=SubjectResponse)
async def read_subject(
    subject_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SubjectResponse:
    """Read one subject."""

    subject = await academics_service.get_subject(db, subject_id)
    return SubjectResponse.model_validate(subject)


@subjects_router.patch("/{subject_id}", response_model=SubjectResponse)
async def update_subject(
    subject_id: UUID,
    payload: SubjectUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SubjectResponse:
    """Update a subject."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_subject(db, subject_id)
    before = academics_service.snapshot(existing)

    subject = await academics_service.update_subject(
        db,
        subject_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(subject)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_SUBJECT,
        verb="updated",
        entity_id=subject.id,
        before=before,
        after=academics_service.snapshot(subject),
    )

    await db.commit()

    return SubjectResponse.model_validate(subject)


@subjects_router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(
    subject_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a subject."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_subject(db, subject_id)
    before = academics_service.snapshot(existing)
    await db.refresh(existing)

    await academics_service.delete_subject(db, subject_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_SUBJECT,
        verb="deleted",
        entity_id=subject_id,
        before=before,
    )

    await db.commit()


# --- Rooms -------------------------------------------------------------


@rooms_router.get("", response_model=list[RoomResponse])
async def list_rooms(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[RoomResponse]:
    """List the rooms. Search by name."""

    rows, total = await academics_service.list_rooms(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [RoomResponse.model_validate(row) for row in rows]


@rooms_router.post(
    "",
    response_model=RoomResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_room(
    payload: RoomCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RoomResponse:
    """Create a room."""

    ip_address, user_agent = _details(request)

    room = await academics_service.create_room(
        db,
        name=payload.name,
        capacity=payload.capacity,
        status=payload.status,
    )

    await db.refresh(room)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ROOM,
        verb="created",
        entity_id=room.id,
        after=academics_service.snapshot(room),
    )

    await db.commit()

    return RoomResponse.model_validate(room)


@rooms_router.get("/{room_id}", response_model=RoomResponse)
async def read_room(
    room_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RoomResponse:
    """Read one room."""

    room = await academics_service.get_room(db, room_id)
    return RoomResponse.model_validate(room)


@rooms_router.patch("/{room_id}", response_model=RoomResponse)
async def update_room(
    room_id: UUID,
    payload: RoomUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RoomResponse:
    """Update a room."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_room(db, room_id)
    before = academics_service.snapshot(existing)

    room = await academics_service.update_room(
        db,
        room_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(room)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ROOM,
        verb="updated",
        entity_id=room.id,
        before=before,
        after=academics_service.snapshot(room),
    )

    await db.commit()

    return RoomResponse.model_validate(room)


@rooms_router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room(
    room_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a room."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_room(db, room_id)
    before = academics_service.snapshot(existing)
    await db.refresh(existing)

    await academics_service.delete_room(db, room_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ROOM,
        verb="deleted",
        entity_id=room_id,
        before=before,
    )

    await db.commit()
