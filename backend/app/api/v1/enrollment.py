"""Enrollments, class placements, transfers and annual promotion."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.schemas.enrollment import (
    ClassPlacementResponse,
    ClassTeacherAssignmentCreate,
    ClassTeacherAssignmentResponse,
    ClassTeacherAssignmentUpdate,
    EnrollmentCreate,
    EnrollmentResponse,
    EnrollmentUpdate,
    PlacementCreate,
    PromotionDecisionCreate,
    PromotionDecisionResponse,
    PromotionReview,
    RosterEntryResponse,
    TransferCreate,
)
from app.services import academics_service, audit_service, enrollment_service

enrollments_router = APIRouter(prefix="/enrollments", tags=["enrollment"])
class_roster_router = APIRouter(prefix="/class-sections", tags=["enrollment"])
class_teachers_router = APIRouter(
    prefix="/class-teacher-assignments",
    tags=["enrollment"],
)
promotions_router = APIRouter(prefix="/promotions", tags=["enrollment"])

ReadEnrollments = Annotated[
    AuthContext,
    Depends(require_permission("enrollments.read")),
]
ManageEnrollments = Annotated[
    AuthContext,
    Depends(require_permission("enrollments.manage")),
]
PromoteEnrollments = Annotated[
    AuthContext,
    Depends(require_permission("enrollments.promote")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


# --- Enrollments -------------------------------------------------------


@enrollments_router.get("", response_model=list[EnrollmentResponse])
async def list_enrollments(
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[EnrollmentResponse]:
    """List enrollments. Filter by year, student, status or active class.

    Search by student name or admission number.
    """

    rows, total = await enrollment_service.list_enrollments(
        db,
        academic_year_id=academic_year_id,
        student_id=student_id,
        status=status_filter,
        class_section_id=class_section_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [EnrollmentResponse.model_validate(row) for row in rows]


@enrollments_router.post(
    "",
    response_model=EnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_enrollment(
    payload: EnrollmentCreate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrollmentResponse:
    """Enroll a student for an academic year. A class placement is optional."""

    ip_address, user_agent = _details(request)

    enrollment = await enrollment_service.create_enrollment(
        db,
        student_id=payload.student_id,
        academic_year_id=payload.academic_year_id,
        enrollment_date=payload.enrollment_date,
        notes=payload.notes,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ENROLLMENT,
        verb="created",
        entity_id=enrollment.id,
        after=academics_service.snapshot(enrollment),
    )

    await db.commit()

    return EnrollmentResponse.model_validate(enrollment)


@enrollments_router.get("/{enrollment_id}", response_model=EnrollmentResponse)
async def read_enrollment(
    enrollment_id: UUID,
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrollmentResponse:
    """Read one enrollment."""

    enrollment = await enrollment_service.get_enrollment(db, enrollment_id)
    return EnrollmentResponse.model_validate(enrollment)


@enrollments_router.patch("/{enrollment_id}", response_model=EnrollmentResponse)
async def update_enrollment(
    enrollment_id: UUID,
    payload: EnrollmentUpdate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrollmentResponse:
    """Update the enrollment status or notes."""

    ip_address, user_agent = _details(request)
    existing = await enrollment_service.get_enrollment(db, enrollment_id)
    before = academics_service.snapshot(existing)

    data = payload.model_dump(exclude_unset=True)

    enrollment = await enrollment_service.update_enrollment(
        db,
        enrollment_id,
        status=data.get("status"),
        notes=data.get("notes"),
        notes_given="notes" in data,
    )
    await db.refresh(enrollment)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ENROLLMENT,
        verb="updated",
        entity_id=enrollment.id,
        before=before,
        after=academics_service.snapshot(enrollment),
    )

    await db.commit()

    return EnrollmentResponse.model_validate(enrollment)


# --- Placements --------------------------------------------------------


@enrollments_router.get(
    "/{enrollment_id}/placements",
    response_model=list[ClassPlacementResponse],
)
async def list_placements(
    enrollment_id: UUID,
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ClassPlacementResponse]:
    """List all placements for one enrollment, oldest first."""

    rows = await enrollment_service.list_placements(db, enrollment_id)
    return [ClassPlacementResponse.model_validate(row) for row in rows]


@enrollments_router.post(
    "/{enrollment_id}/placements",
    response_model=ClassPlacementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_placement(
    enrollment_id: UUID,
    payload: PlacementCreate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassPlacementResponse:
    """Place a student in a class. The class capacity is checked in the lock."""

    ip_address, user_agent = _details(request)

    placement = await enrollment_service.add_placement(
        db,
        enrollment_id,
        class_section_id=payload.class_section_id,
        start_date=payload.start_date,
        reason=payload.reason,
        notes=payload.notes,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_PLACEMENT,
        verb="created",
        entity_id=placement.id,
        after=academics_service.snapshot(placement),
    )

    await db.commit()

    return ClassPlacementResponse.model_validate(placement)


@enrollments_router.post(
    "/{enrollment_id}/transfers",
    response_model=ClassPlacementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def transfer_student(
    enrollment_id: UUID,
    payload: TransferCreate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassPlacementResponse:
    """Move a student to another class. The old placement stays in history."""

    ip_address, user_agent = _details(request)

    placements = await enrollment_service.list_placements(db, enrollment_id)
    previous = next((row for row in placements if row.end_date is None), None)
    previous_before = (
        academics_service.snapshot(previous) if previous is not None else None
    )

    placement = await enrollment_service.transfer_student(
        db,
        enrollment_id,
        class_section_id=payload.class_section_id,
        effective_date=payload.effective_date,
        notes=payload.notes,
    )

    if previous is not None:
        # The service changed and flushed this row, so reload its values.
        await db.refresh(previous)

        await audit_service.record_structure_change(
            db,
            actor=context.user,
            ip_address=ip_address,
            user_agent=user_agent,
            entity_type=audit_service.ENTITY_CLASS_PLACEMENT,
            verb="updated",
            entity_id=previous.id,
            before=previous_before,
            after=academics_service.snapshot(previous),
        )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_PLACEMENT,
        verb="created",
        entity_id=placement.id,
        after=academics_service.snapshot(placement),
    )

    await db.commit()

    return ClassPlacementResponse.model_validate(placement)


# --- Class roster ------------------------------------------------------


@class_roster_router.get(
    "/{section_id}/roster",
    response_model=list[RosterEntryResponse],
)
async def read_class_roster(
    section_id: UUID,
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
    academic_year_id: Annotated[UUID, Query()],
) -> list[RosterEntryResponse]:
    """List the students placed in this class for one academic year."""

    rows = await enrollment_service.get_class_roster(
        db,
        class_section_id=section_id,
        academic_year_id=academic_year_id,
    )
    return [RosterEntryResponse(**row) for row in rows]


# --- Class teacher assignments -----------------------------------------


@class_teachers_router.get(
    "",
    response_model=list[ClassTeacherAssignmentResponse],
)
async def list_class_teacher_assignments(
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    staff_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[ClassTeacherAssignmentResponse]:
    """List class-teacher assignments. Search by teacher or class."""

    rows, total = await enrollment_service.list_class_teacher_assignments(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        staff_id=staff_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ClassTeacherAssignmentResponse.model_validate(row) for row in rows]


@class_teachers_router.post(
    "",
    response_model=ClassTeacherAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_class_teacher_assignment(
    payload: ClassTeacherAssignmentCreate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassTeacherAssignmentResponse:
    """Assign a class teacher to a class for an academic year."""

    ip_address, user_agent = _details(request)

    assignment = await enrollment_service.create_class_teacher_assignment(
        db,
        academic_year_id=payload.academic_year_id,
        class_section_id=payload.class_section_id,
        staff_id=payload.staff_id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_TEACHER_ASSIGNMENT,
        verb="created",
        entity_id=assignment.id,
        after=academics_service.snapshot(assignment),
    )

    await db.commit()

    return ClassTeacherAssignmentResponse.model_validate(assignment)


@class_teachers_router.patch(
    "/{assignment_id}",
    response_model=ClassTeacherAssignmentResponse,
)
async def update_class_teacher_assignment(
    assignment_id: UUID,
    payload: ClassTeacherAssignmentUpdate,
    request: Request,
    context: ManageEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ClassTeacherAssignmentResponse:
    """Update the end date of a class-teacher assignment."""

    ip_address, user_agent = _details(request)
    existing = await enrollment_service.get_class_teacher_assignment(
        db,
        assignment_id,
    )
    before = academics_service.snapshot(existing)

    assignment = await enrollment_service.update_class_teacher_assignment(
        db,
        assignment_id,
        effective_to=payload.effective_to,
    )
    await db.refresh(assignment)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_CLASS_TEACHER_ASSIGNMENT,
        verb="updated",
        entity_id=assignment.id,
        before=before,
        after=academics_service.snapshot(assignment),
    )

    await db.commit()

    return ClassTeacherAssignmentResponse.model_validate(assignment)


# --- Promotion decisions -----------------------------------------------


@promotions_router.get("", response_model=list[PromotionDecisionResponse])
async def list_promotion_decisions(
    context: ReadEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    source_academic_year_id: Annotated[UUID | None, Query()] = None,
    target_academic_year_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PromotionDecisionResponse]:
    """List promotion decisions. Search by student name or admission number."""

    rows, total = await enrollment_service.list_promotion_decisions(
        db,
        source_academic_year_id=source_academic_year_id,
        target_academic_year_id=target_academic_year_id,
        student_id=student_id,
        status=status_filter,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [PromotionDecisionResponse.model_validate(row) for row in rows]


@promotions_router.post(
    "",
    response_model=PromotionDecisionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def propose_promotion_decision(
    payload: PromotionDecisionCreate,
    request: Request,
    context: PromoteEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PromotionDecisionResponse:
    """Propose a promotion decision. Another administrator must review it."""

    ip_address, user_agent = _details(request)

    decision = await enrollment_service.propose_promotion_decision(
        db,
        student_id=payload.student_id,
        source_academic_year_id=payload.source_academic_year_id,
        target_academic_year_id=payload.target_academic_year_id,
        decision=payload.decision,
        target_class_section_id=payload.target_class_section_id,
        notes=payload.notes,
        proposed_by_user=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PROMOTION_DECISION,
        verb="proposed",
        entity_id=decision.id,
        after=academics_service.snapshot(decision),
    )

    await db.commit()

    return PromotionDecisionResponse.model_validate(decision)


@promotions_router.post(
    "/{decision_id}/review",
    response_model=PromotionDecisionResponse,
)
async def review_promotion_decision(
    decision_id: UUID,
    payload: PromotionReview,
    request: Request,
    context: PromoteEnrollments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PromotionDecisionResponse:
    """Approve or reject a decision. The reviewer must differ from the author."""

    ip_address, user_agent = _details(request)
    existing = await enrollment_service.get_promotion_decision(db, decision_id)
    before = academics_service.snapshot(existing)

    decision = await enrollment_service.review_promotion_decision(
        db,
        decision_id,
        reviewer=context.user,
        approve=payload.approve,
        review_notes=payload.review_notes,
    )
    await db.refresh(decision)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_PROMOTION_DECISION,
        verb="approved" if payload.approve else "rejected",
        entity_id=decision.id,
        before=before,
        after=academics_service.snapshot(decision),
    )

    await db.commit()

    return PromotionDecisionResponse.model_validate(decision)
