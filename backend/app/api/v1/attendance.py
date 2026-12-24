"""Full-day attendance sessions, corrections and summaries."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.pagination import Page, set_total_header
from app.models.attendance import AttendanceSession
from app.models.people import Staff
from app.schemas.attendance import (
    AttendanceCorrectionCreate,
    AttendanceCorrectionResponse,
    AttendanceCorrectionReview,
    AttendanceRecordResponse,
    AttendanceSessionCreate,
    AttendanceSessionResponse,
    AttendanceSummaryResponse,
    BulkAttendanceRequest,
)
from app.services import academics_service, attendance_service, audit_service

router = APIRouter(prefix="/attendance", tags=["attendance"])

ReadAttendance = Annotated[
    AuthContext,
    Depends(require_permission("attendance.read")),
]
MarkAttendance = Annotated[
    AuthContext,
    Depends(require_permission("attendance.mark")),
]
SubmitAttendance = Annotated[
    AuthContext,
    Depends(require_permission("attendance.submit")),
]
RequestCorrection = Annotated[
    AuthContext,
    Depends(require_permission("attendance.correct.request")),
]
ApproveCorrection = Annotated[
    AuthContext,
    Depends(require_permission("attendance.correct.approve")),
]

REVIEWER_ROLES = {"SCHOOL_ADMIN", "HEAD_TEACHER"}
VIEW_ALL_ROLES = {"SCHOOL_ADMIN", "HEAD_TEACHER"}


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _is_school_admin(context: AuthContext) -> bool:
    return "SCHOOL_ADMIN" in context.roles


def _can_view_all(context: AuthContext) -> bool:
    return bool(set(context.roles) & VIEW_ALL_ROLES)


def _require_reviewer(context: AuthContext) -> None:
    if not (set(context.roles) & REVIEWER_ROLES):
        raise ForbiddenError(
            "Only a school administrator or head teacher can do this.",
        )


async def _teacher_staff(db: AsyncSession, context: AuthContext) -> Staff:
    staff = await attendance_service.get_staff_for_user(db, context.user)

    if staff is None:
        raise ForbiddenError("No staff record is linked to this account.")

    return staff


async def _require_class_access(
    db: AsyncSession,
    context: AuthContext,
    *,
    session: AttendanceSession,
) -> None:
    if _is_school_admin(context):
        return

    staff = await _teacher_staff(db, context)
    allowed = await attendance_service.teacher_can_take_attendance(
        db,
        staff_id=staff.id,
        class_section_id=session.class_section_id,
        academic_year_id=session.academic_year_id,
        attendance_date=session.attendance_date,
    )

    if not allowed:
        raise ForbiddenError(
            "You can only take attendance for your assigned classes.",
        )


async def _require_class_date_access(
    db: AsyncSession,
    context: AuthContext,
    *,
    class_section_id: UUID,
    attendance_date: date,
) -> None:
    year = await attendance_service.get_year_for_date(db, attendance_date)

    if _is_school_admin(context):
        return

    staff = await _teacher_staff(db, context)
    allowed = await attendance_service.teacher_can_take_attendance(
        db,
        staff_id=staff.id,
        class_section_id=class_section_id,
        academic_year_id=year.id,
        attendance_date=attendance_date,
    )

    if not allowed:
        raise ForbiddenError(
            "You can only take attendance for your assigned classes.",
        )


async def _require_read_access(
    db: AsyncSession,
    context: AuthContext,
    *,
    session: AttendanceSession,
) -> None:
    if _can_view_all(context):
        return

    staff = await _teacher_staff(db, context)
    allowed = await attendance_service.teacher_class_ids(
        db,
        staff_id=staff.id,
        academic_year_id=session.academic_year_id,
    )

    if session.class_section_id not in allowed:
        raise ForbiddenError(
            "You can only view attendance for your assigned classes.",
        )


# --- Sessions ----------------------------------------------------------


@router.get("/sessions", response_model=list[AttendanceSessionResponse])
async def list_sessions(
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    attendance_date: Annotated[date | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
    status_filter: Annotated[
        Literal["OPEN", "SUBMITTED", "LOCKED"] | None,
        Query(alias="status"),
    ] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AttendanceSessionResponse]:
    """List attendance sessions, newest first. Search by class code or name."""

    allowed_class_ids: set[UUID] | None = None

    if not _can_view_all(context):
        staff = await _teacher_staff(db, context)
        allowed = await attendance_service.teacher_class_ids(
            db,
            staff_id=staff.id,
            academic_year_id=academic_year_id,
        )

        if class_section_id is not None and class_section_id not in allowed:
            raise ForbiddenError(
                "You can only view attendance for your assigned classes.",
            )

        allowed_class_ids = allowed

    rows, total = await attendance_service.list_sessions(
        db,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        attendance_date=attendance_date,
        from_date=from_date,
        to_date=to_date,
        status=status_filter,
        search=search,
        allowed_class_ids=allowed_class_ids,
        page=page,
    )
    set_total_header(response, total)
    return [AttendanceSessionResponse.model_validate(row) for row in rows]


@router.post(
    "/sessions",
    response_model=AttendanceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    payload: AttendanceSessionCreate,
    request: Request,
    context: MarkAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceSessionResponse:
    """Open a full-day attendance session for a class and date."""

    ip_address, user_agent = _details(request)
    await _require_class_date_access(
        db,
        context,
        class_section_id=payload.class_section_id,
        attendance_date=payload.attendance_date,
    )

    session = await attendance_service.create_session(
        db,
        class_section_id=payload.class_section_id,
        attendance_date=payload.attendance_date,
        session_type=payload.session_type,
        notes=payload.notes,
        taken_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_SESSION,
        verb="created",
        entity_id=session.id,
        after=academics_service.snapshot(session),
    )

    await db.commit()

    return AttendanceSessionResponse.model_validate(session)


@router.get(
    "/sessions/{session_id}",
    response_model=AttendanceSessionResponse,
)
async def read_session(
    session_id: UUID,
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceSessionResponse:
    """Read one attendance session."""

    session = await attendance_service.get_session(db, session_id)
    await _require_read_access(db, context, session=session)
    return AttendanceSessionResponse.model_validate(session)


@router.post(
    "/sessions/{session_id}/submit",
    response_model=AttendanceSessionResponse,
)
async def submit_session(
    session_id: UUID,
    request: Request,
    context: SubmitAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceSessionResponse:
    """Submit an open session. Ordinary edits stop after submission."""

    ip_address, user_agent = _details(request)
    existing = await attendance_service.get_session(db, session_id)
    await _require_class_access(db, context, session=existing)
    before = academics_service.snapshot(existing)

    session = await attendance_service.submit_session(db, session_id)
    await db.refresh(session)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_SESSION,
        verb="submitted",
        entity_id=session.id,
        before=before,
        after=academics_service.snapshot(session),
    )

    await db.commit()

    return AttendanceSessionResponse.model_validate(session)


@router.post(
    "/sessions/{session_id}/lock",
    response_model=AttendanceSessionResponse,
)
async def lock_session(
    session_id: UUID,
    request: Request,
    context: ApproveCorrection,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceSessionResponse:
    """Lock a submitted session. No edits or corrections are allowed after."""

    _require_reviewer(context)
    ip_address, user_agent = _details(request)
    existing = await attendance_service.get_session(db, session_id)
    before = academics_service.snapshot(existing)

    session = await attendance_service.lock_session(db, session_id)
    await db.refresh(session)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_SESSION,
        verb="locked",
        entity_id=session.id,
        before=before,
        after=academics_service.snapshot(session),
    )

    await db.commit()

    return AttendanceSessionResponse.model_validate(session)


# --- Attendance records ------------------------------------------------


@router.get(
    "/sessions/{session_id}/records",
    response_model=list[AttendanceRecordResponse],
)
async def list_session_records(
    session_id: UUID,
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AttendanceRecordResponse]:
    """List the attendance records of one session with student names."""

    session = await attendance_service.get_session(db, session_id)
    await _require_read_access(db, context, session=session)
    rows = await attendance_service.list_session_records(db, session_id)
    return [AttendanceRecordResponse(**row) for row in rows]


@router.put(
    "/sessions/{session_id}/records",
    response_model=list[AttendanceRecordResponse],
)
async def record_attendance(
    session_id: UUID,
    payload: BulkAttendanceRequest,
    request: Request,
    context: MarkAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AttendanceRecordResponse]:
    """Save a bulk set of attendance records while the session is open."""

    ip_address, user_agent = _details(request)
    session = await attendance_service.get_session(db, session_id)
    await _require_class_access(db, context, session=session)

    records = [entry.model_dump() for entry in payload.records]
    rows = await attendance_service.bulk_record_attendance(
        db,
        session_id,
        records=records,
        user=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_SESSION,
        verb="recorded",
        entity_id=session.id,
        after={"records": rows},
    )

    await db.commit()

    return [AttendanceRecordResponse(**row) for row in rows]


# --- Correction requests -----------------------------------------------


@router.get(
    "/corrections",
    response_model=list[AttendanceCorrectionResponse],
)
async def list_correction_requests(
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: Annotated[
        Literal["PENDING", "APPROVED", "REJECTED"] | None,
        Query(alias="status"),
    ] = None,
    attendance_record_id: Annotated[UUID | None, Query()] = None,
    session_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AttendanceCorrectionResponse]:
    """List correction requests. Teachers only see their own requests.

    Search the reason and the proposed remarks.
    """

    requested_by_user_id: UUID | None = None

    if not _can_view_all(context):
        requested_by_user_id = context.user.id

    rows, total = await attendance_service.list_correction_requests(
        db,
        status=status_filter,
        attendance_record_id=attendance_record_id,
        session_id=session_id,
        requested_by_user_id=requested_by_user_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [AttendanceCorrectionResponse.model_validate(row) for row in rows]


@router.post(
    "/corrections",
    response_model=AttendanceCorrectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_correction_request(
    payload: AttendanceCorrectionCreate,
    request: Request,
    context: RequestCorrection,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceCorrectionResponse:
    """Request a change to a submitted attendance record."""

    ip_address, user_agent = _details(request)
    record = await attendance_service.get_attendance_record(
        db,
        payload.attendance_record_id,
    )
    session = await attendance_service.get_session(
        db,
        record.attendance_session_id,
    )
    await _require_class_access(db, context, session=session)

    data = payload.model_dump(exclude_unset=True)

    correction = await attendance_service.create_correction_request(
        db,
        attendance_record_id=payload.attendance_record_id,
        proposed_status=payload.proposed_status,
        proposed_arrival_time=payload.proposed_arrival_time,
        proposed_arrival_time_given="proposed_arrival_time" in data,
        proposed_remarks=payload.proposed_remarks,
        proposed_remarks_given="proposed_remarks" in data,
        reason=payload.reason,
        requested_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_CORRECTION,
        verb="created",
        entity_id=correction.id,
        after=academics_service.snapshot(correction),
    )

    await db.commit()

    return AttendanceCorrectionResponse.model_validate(correction)


@router.get(
    "/corrections/{correction_id}",
    response_model=AttendanceCorrectionResponse,
)
async def read_correction_request(
    correction_id: UUID,
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceCorrectionResponse:
    """Read one correction request."""

    correction = await attendance_service.get_correction_request(
        db,
        correction_id,
    )

    if not _can_view_all(context) and correction.requested_by != context.user.id:
        raise ForbiddenError("You can only view your own correction requests.")

    return AttendanceCorrectionResponse.model_validate(correction)


@router.post(
    "/corrections/{correction_id}/review",
    response_model=AttendanceCorrectionResponse,
)
async def review_correction_request(
    correction_id: UUID,
    payload: AttendanceCorrectionReview,
    request: Request,
    context: ApproveCorrection,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AttendanceCorrectionResponse:
    """Approve or reject a correction request."""

    _require_reviewer(context)
    ip_address, user_agent = _details(request)
    existing = await attendance_service.get_correction_request(
        db,
        correction_id,
    )
    before = academics_service.snapshot(existing)

    correction = await attendance_service.review_correction_request(
        db,
        correction_id,
        reviewer=context.user,
        approve=payload.approve,
        review_comment=payload.review_comment,
    )
    await db.refresh(correction)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ATTENDANCE_CORRECTION,
        verb="approved" if payload.approve else "rejected",
        entity_id=correction.id,
        before=before,
        after=academics_service.snapshot(correction),
    )

    await db.commit()

    return AttendanceCorrectionResponse.model_validate(correction)


# --- Summary -----------------------------------------------------------


@router.get("/summary", response_model=list[AttendanceSummaryResponse])
async def read_attendance_summary(
    context: ReadAttendance,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID, Query()],
    class_section_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AttendanceSummaryResponse]:
    """Attendance counts and rate per student.

    The rate is the share of attended records: PRESENT, LATE and HALF_DAY
    count as attended. Search by student name or admission number.
    """

    allowed_class_ids: set[UUID] | None = None

    if not _can_view_all(context):
        staff = await _teacher_staff(db, context)
        allowed = await attendance_service.teacher_class_ids(
            db,
            staff_id=staff.id,
            academic_year_id=academic_year_id,
        )

        if class_section_id is not None and class_section_id not in allowed:
            raise ForbiddenError(
                "You can only view attendance for your assigned classes.",
            )

        allowed_class_ids = allowed

    rows, total = await attendance_service.list_attendance_summary(
        db,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        academic_term_id=academic_term_id,
        student_id=student_id,
        from_date=from_date,
        to_date=to_date,
        search=search,
        allowed_class_ids=allowed_class_ids,
        page=page,
    )
    set_total_header(response, total)
    return [AttendanceSummaryResponse(**row) for row in rows]
