"""Subject assignments, timetable slots and weekly timetable views."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.pagination import Page, set_total_header
from app.models.people import Staff
from app.schemas.timetable import (
    ClassSubjectAssignmentCreate,
    ClassSubjectAssignmentResponse,
    ClassSubjectAssignmentUpdate,
    TimetableSlotCreate,
    TimetableSlotResponse,
    TimetableSlotUpdate,
    TimetableSlotView,
)
from app.services import academics_service, audit_service, timetable_service

router = APIRouter(prefix="/timetable", tags=["timetable"])

ReadTimetable = Annotated[
    AuthContext,
    Depends(require_permission("timetable.read")),
]
ManageTimetable = Annotated[
    AuthContext,
    Depends(require_permission("timetable.manage")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _can_view_all(context: AuthContext) -> bool:
    return "timetable.manage" in context.permissions


async def _viewer_staff(
    db: AsyncSession,
    context: AuthContext,
) -> Staff:
    staff = await timetable_service.get_staff_for_user(db, context.user)

    if staff is None:
        raise ForbiddenError("No staff record is linked to this account.")

    return staff


async def _restrict_to_own_staff(
    db: AsyncSession,
    context: AuthContext,
    staff_id: UUID | None,
) -> UUID | None:
    """Teachers can only see their own timetable."""

    if _can_view_all(context):
        return staff_id

    staff = await _viewer_staff(db, context)

    if staff_id is not None and staff_id != staff.id:
        raise ForbiddenError("Teachers can only view their own timetable.")

    return staff.id


# --- Class subject assignments -----------------------------------------


@router.get(
    "/assignments",
    response_model=list[ClassSubjectAssignmentResponse],
)
async def list_class_subject_assignments(
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    subject_id: Annotated[UUID | None, Query()] = None,
    staff_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[ClassSubjectAssignmentResponse]:
    """List class subject assignments. Search by class, subject or teacher."""

    rows, total = await timetable_service.list_class_subject_assignments(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        staff_id=staff_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ClassSubjectAssignmentResponse.model_validate(row) for row in rows]


@router.post(
    "/assignments",
    response_model=ClassSubjectAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_class_subject_assignment(
    payload: ClassSubjectAssignmentCreate,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSubjectAssignmentResponse:
    """Assign a subject and a teacher to a class for an academic year."""

    ip_address, user_agent = _details(request)

    assignment = await timetable_service.create_class_subject_assignment(
        db,
        academic_year_id=payload.academic_year_id,
        class_section_id=payload.class_section_id,
        subject_id=payload.subject_id,
        staff_id=payload.staff_id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SUBJECT_ASSIGNMENT,
        verb="created",
        entity_id=assignment.id,
        after=academics_service.snapshot(assignment),
    )

    await db.commit()

    return ClassSubjectAssignmentResponse.model_validate(assignment)


@router.get(
    "/assignments/{assignment_id}",
    response_model=ClassSubjectAssignmentResponse,
)
async def read_class_subject_assignment(
    assignment_id: UUID,
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSubjectAssignmentResponse:
    """Read one class subject assignment."""

    assignment = await timetable_service.get_class_subject_assignment(
        db,
        assignment_id,
    )
    return ClassSubjectAssignmentResponse.model_validate(assignment)


@router.patch(
    "/assignments/{assignment_id}",
    response_model=ClassSubjectAssignmentResponse,
)
async def update_class_subject_assignment(
    assignment_id: UUID,
    payload: ClassSubjectAssignmentUpdate,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassSubjectAssignmentResponse:
    """Update the teacher or dates of a class subject assignment."""

    ip_address, user_agent = _details(request)
    existing = await timetable_service.get_class_subject_assignment(
        db,
        assignment_id,
    )
    before = academics_service.snapshot(existing)

    data = payload.model_dump(exclude_unset=True)

    assignment = await timetable_service.update_class_subject_assignment(
        db,
        assignment_id,
        staff_id=data.get("staff_id"),
        effective_from=data.get("effective_from"),
        effective_to=data.get("effective_to"),
        effective_to_given="effective_to" in data,
    )
    await db.refresh(assignment)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SUBJECT_ASSIGNMENT,
        verb="updated",
        entity_id=assignment.id,
        before=before,
        after=academics_service.snapshot(assignment),
    )

    await db.commit()

    return ClassSubjectAssignmentResponse.model_validate(assignment)


@router.delete(
    "/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_class_subject_assignment(
    assignment_id: UUID,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete an assignment that has no timetable slots."""

    ip_address, user_agent = _details(request)
    existing = await timetable_service.get_class_subject_assignment(
        db,
        assignment_id,
    )
    before = academics_service.snapshot(existing)

    await timetable_service.delete_class_subject_assignment(db, assignment_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_SUBJECT_ASSIGNMENT,
        verb="deleted",
        entity_id=assignment_id,
        before=before,
    )

    await db.commit()


# --- Timetable slots ---------------------------------------------------


@router.get("/slots", response_model=list[TimetableSlotResponse])
async def list_timetable_slots(
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    staff_id: Annotated[UUID | None, Query()] = None,
    room_id: Annotated[UUID | None, Query()] = None,
    day_of_week: Annotated[int | None, Query(ge=1, le=7)] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[TimetableSlotResponse]:
    """List timetable slots, including ended slots for history."""

    safe_staff_id = await _restrict_to_own_staff(db, context, staff_id)

    rows, total = await timetable_service.list_timetable_slots(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        staff_id=safe_staff_id,
        room_id=room_id,
        day_of_week=day_of_week,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [TimetableSlotResponse.model_validate(row) for row in rows]


@router.post(
    "/slots",
    response_model=TimetableSlotResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_timetable_slot(
    payload: TimetableSlotCreate,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TimetableSlotResponse:
    """Create a weekly lesson. Conflicts with teacher, class or room fail."""

    ip_address, user_agent = _details(request)

    slot = await timetable_service.create_timetable_slot(
        db,
        class_subject_assignment_id=payload.class_subject_assignment_id,
        room_id=payload.room_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_TIMETABLE_SLOT,
        verb="created",
        entity_id=slot.id,
        after=academics_service.snapshot(slot),
    )

    await db.commit()

    return TimetableSlotResponse.model_validate(slot)


@router.get("/slots/{slot_id}", response_model=TimetableSlotResponse)
async def read_timetable_slot(
    slot_id: UUID,
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TimetableSlotResponse:
    """Read one timetable slot."""

    slot = await timetable_service.get_timetable_slot(db, slot_id)

    if not _can_view_all(context):
        staff = await _viewer_staff(db, context)
        assignment = await timetable_service.get_class_subject_assignment(
            db,
            slot.class_subject_assignment_id,
        )

        if assignment.staff_id != staff.id:
            raise ForbiddenError("Teachers can only view their own timetable.")

    return TimetableSlotResponse.model_validate(slot)


@router.patch("/slots/{slot_id}", response_model=TimetableSlotResponse)
async def update_timetable_slot(
    slot_id: UUID,
    payload: TimetableSlotUpdate,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TimetableSlotResponse:
    """Update a slot. History slots in the past cannot be changed."""

    ip_address, user_agent = _details(request)
    existing = await timetable_service.get_timetable_slot(db, slot_id)
    before = academics_service.snapshot(existing)

    data = payload.model_dump(exclude_unset=True)

    slot = await timetable_service.update_timetable_slot(
        db,
        slot_id,
        room_id=data.get("room_id"),
        room_id_given="room_id" in data,
        day_of_week=data.get("day_of_week"),
        start_time=data.get("start_time"),
        end_time=data.get("end_time"),
        effective_from=data.get("effective_from"),
        effective_to=data.get("effective_to"),
        effective_to_given="effective_to" in data,
    )
    await db.refresh(slot)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_TIMETABLE_SLOT,
        verb="updated",
        entity_id=slot.id,
        before=before,
        after=academics_service.snapshot(slot),
    )

    await db.commit()

    return TimetableSlotResponse.model_validate(slot)


@router.delete("/slots/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_timetable_slot(
    slot_id: UUID,
    request: Request,
    context: ManageTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a future slot. Started slots must be ended with an end date."""

    ip_address, user_agent = _details(request)
    existing = await timetable_service.get_timetable_slot(db, slot_id)
    before = academics_service.snapshot(existing)

    await timetable_service.delete_timetable_slot(db, slot_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_TIMETABLE_SLOT,
        verb="deleted",
        entity_id=slot_id,
        before=before,
    )

    await db.commit()


# --- Weekly views ------------------------------------------------------


@router.get("/classes/{section_id}", response_model=list[TimetableSlotView])
async def read_class_timetable(
    section_id: UUID,
    academic_year_id: UUID,
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
    on_date: Annotated[date | None, Query()] = None,
) -> list[TimetableSlotView]:
    """Show the weekly timetable of one class on a date."""

    as_of = on_date if on_date is not None else date.today()

    if not _can_view_all(context):
        staff = await _viewer_staff(db, context)
        teaches = await timetable_service.teacher_has_class_assignment(
            db,
            staff_id=staff.id,
            class_section_id=section_id,
            academic_year_id=academic_year_id,
        )

        if not teaches:
            raise ForbiddenError("You can only view classes you teach.")

    entries = await timetable_service.get_class_timetable(
        db,
        class_section_id=section_id,
        academic_year_id=academic_year_id,
        on_date=as_of,
    )
    return [TimetableSlotView(**entry) for entry in entries]


@router.get("/teachers/{staff_id}", response_model=list[TimetableSlotView])
async def read_teacher_timetable(
    staff_id: UUID,
    academic_year_id: UUID,
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
    on_date: Annotated[date | None, Query()] = None,
) -> list[TimetableSlotView]:
    """Show the weekly timetable of one teacher on a date."""

    as_of = on_date if on_date is not None else date.today()

    if not _can_view_all(context):
        staff = await _viewer_staff(db, context)

        if staff.id != staff_id:
            raise ForbiddenError("Teachers can only view their own timetable.")

    entries = await timetable_service.get_teacher_timetable(
        db,
        staff_id=staff_id,
        academic_year_id=academic_year_id,
        on_date=as_of,
    )
    return [TimetableSlotView(**entry) for entry in entries]


@router.get("", response_model=list[TimetableSlotView])
async def list_timetable(
    context: ReadTimetable,
    db: Annotated[AsyncSession, Depends(get_db)],
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    staff_id: Annotated[UUID | None, Query()] = None,
    room_id: Annotated[UUID | None, Query()] = None,
    day_of_week: Annotated[int | None, Query(ge=1, le=7)] = None,
    on_date: Annotated[date | None, Query()] = None,
) -> list[TimetableSlotView]:
    """List timetable entries. Filter by year, class, teacher, room or date."""

    safe_staff_id = await _restrict_to_own_staff(db, context, staff_id)

    entries = await timetable_service.list_timetable_entries(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        staff_id=safe_staff_id,
        room_id=room_id,
        day_of_week=day_of_week,
        on_date=on_date,
    )
    return [TimetableSlotView(**entry) for entry in entries]
