"""Grading scales, assessments, results, workflow and corrections."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, require_permission
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.pagination import Page, set_total_header
from app.models.academics import AcademicTerm
from app.models.assessment import Assessment
from app.models.people import Staff
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentOperationalStatus,
    AssessmentResponse,
    AssessmentReview,
    AssessmentUpdate,
    AssessmentWorkflowStatus,
    BulkResultsRequest,
    ExamResultResponse,
    GradingScaleCreate,
    GradingScaleLevelCreate,
    GradingScaleLevelResponse,
    GradingScaleLevelUpdate,
    GradingScaleResponse,
    GradingScaleStatus,
    GradingScaleUpdate,
    PublishedResultResponse,
    ReportCardResponse,
    ResultCorrectionCreate,
    ResultCorrectionResponse,
    ResultCorrectionReview,
    ResultCorrectionStatus,
    ResultRevisionResponse,
)
from app.services import academics_service, assessment_service, audit_service

grading_scales_router = APIRouter(prefix="/grading-scales", tags=["assessments"])
assessments_router = APIRouter(prefix="/assessments", tags=["assessments"])
results_router = APIRouter(prefix="/results", tags=["assessments"])

ReadScales = Annotated[
    AuthContext,
    Depends(require_permission("assessments.create")),
]
ManageScales = Annotated[
    AuthContext,
    Depends(require_permission("settings.manage")),
]
ReadAssessments = Annotated[
    AuthContext,
    Depends(require_permission("assessments.create")),
]
CreateAssessments = Annotated[
    AuthContext,
    Depends(require_permission("assessments.create")),
]
SubmitResults = Annotated[
    AuthContext,
    Depends(require_permission("results.submit")),
]
ReviewResults = Annotated[
    AuthContext,
    Depends(require_permission("results.review")),
]
PublishResults = Annotated[
    AuthContext,
    Depends(require_permission("results.publish")),
]
EnterResults = Annotated[
    AuthContext,
    Depends(require_permission("results.enter")),
]
RequestCorrection = Annotated[
    AuthContext,
    Depends(require_permission("results.correct.request")),
]
ApproveCorrection = Annotated[
    AuthContext,
    Depends(require_permission("results.correct.approve")),
]
ReadPublished = Annotated[
    AuthContext,
    Depends(require_permission("reports.academic.read")),
]
ReadRevisions = Annotated[
    AuthContext,
    Depends(require_permission("results.review")),
]


async def _require_results_read(context: CurrentAuth) -> AuthContext:
    allowed = {
        "results.enter",
        "results.review",
        "results.correct.request",
        "results.correct.approve",
    }
    if not (set(context.permissions) & allowed):
        raise ForbiddenError("A results permission is required.")
    return context


ReadResults = Annotated[AuthContext, Depends(_require_results_read)]

REVIEWER_ROLES = {"SCHOOL_ADMIN", "HEAD_TEACHER"}
MANAGER_ROLES = {"SCHOOL_ADMIN", "HEAD_TEACHER"}


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


def _is_manager(context: AuthContext) -> bool:
    return bool(set(context.roles) & MANAGER_ROLES)


def _require_reviewer(context: AuthContext) -> None:
    if not (set(context.roles) & REVIEWER_ROLES):
        raise ForbiddenError(
            "Only a school administrator or head teacher can do this.",
        )


async def _teacher_staff(db: AsyncSession, context: AuthContext) -> Staff:
    staff = await assessment_service.get_staff_for_user(db, context.user)

    if staff is None:
        raise ForbiddenError("No staff record is linked to this account.")

    return staff


async def _require_assessment_access(
    db: AsyncSession,
    context: AuthContext,
    *,
    assessment: Assessment,
) -> None:
    if _is_manager(context):
        return

    staff = await _teacher_staff(db, context)
    year_id = await assessment_service.assessment_academic_year_id(db, assessment)
    allowed = await assessment_service.teacher_has_subject_assignment(
        db,
        staff_id=staff.id,
        class_section_id=assessment.class_section_id,
        subject_id=assessment.subject_id,
        academic_year_id=year_id,
        assessment_date=assessment.assessment_date,
    )

    if not allowed:
        raise ForbiddenError(
            "You can only access assessments for your assigned classes and subjects.",
        )


async def _require_create_access(
    db: AsyncSession,
    context: AuthContext,
    *,
    class_section_id: UUID,
    subject_id: UUID,
    academic_term_id: UUID,
    assessment_date: date,
) -> None:
    if _is_manager(context):
        return

    staff = await _teacher_staff(db, context)
    term = await db.get(AcademicTerm, academic_term_id)

    if term is None:
        raise NotFoundError("The academic term does not exist.")

    allowed = await assessment_service.teacher_has_subject_assignment(
        db,
        staff_id=staff.id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        academic_year_id=term.academic_year_id,
        assessment_date=assessment_date,
    )

    if not allowed:
        raise ForbiddenError(
            "You can only create assessments for your assigned classes and subjects.",
        )


# --- Grading scales -----------------------------------------------------


@grading_scales_router.get("", response_model=list[GradingScaleResponse])
async def list_grading_scales(
    context: ReadScales,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: Annotated[GradingScaleStatus | None, Query(alias="status")] = None,
    name: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[GradingScaleResponse]:
    scales, total = await assessment_service.list_grading_scales(
        db,
        status=status_filter,
        name=name,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [GradingScaleResponse.model_validate(scale) for scale in scales]


@grading_scales_router.post(
    "",
    response_model=GradingScaleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_grading_scale(
    payload: GradingScaleCreate,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradingScaleResponse:
    ip_address, user_agent = _details(request)
    scale = await assessment_service.create_grading_scale(
        db,
        name=payload.name,
        version=payload.version,
        status=payload.status,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE,
        verb="created",
        entity_id=scale.id,
        after=academics_service.snapshot(scale),
    )

    await db.commit()
    return GradingScaleResponse.model_validate(scale)


@grading_scales_router.get("/{scale_id}", response_model=GradingScaleResponse)
async def read_grading_scale(
    scale_id: UUID,
    context: ReadScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradingScaleResponse:
    scale = await assessment_service.get_grading_scale(db, scale_id)
    return GradingScaleResponse.model_validate(scale)


@grading_scales_router.patch("/{scale_id}", response_model=GradingScaleResponse)
async def update_grading_scale(
    scale_id: UUID,
    payload: GradingScaleUpdate,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradingScaleResponse:
    ip_address, user_agent = _details(request)
    before = await assessment_service.get_grading_scale(db, scale_id)

    scale = await assessment_service.update_grading_scale(
        db,
        scale_id,
        name=payload.name,
        version=payload.version,
        status=payload.status,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE,
        verb="updated",
        entity_id=scale.id,
        before=academics_service.snapshot(before),
        after=academics_service.snapshot(scale),
    )

    await db.commit()
    return GradingScaleResponse.model_validate(scale)


@grading_scales_router.delete(
    "/{scale_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_grading_scale(
    scale_id: UUID,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    ip_address, user_agent = _details(request)
    scale = await assessment_service.get_grading_scale(db, scale_id)
    before = academics_service.snapshot(scale)

    await assessment_service.delete_grading_scale(db, scale_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE,
        verb="deleted",
        entity_id=scale_id,
        before=before,
    )
    await db.commit()


@grading_scales_router.post(
    "/{scale_id}/levels",
    response_model=GradingScaleLevelResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_grading_scale_level(
    scale_id: UUID,
    payload: GradingScaleLevelCreate,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradingScaleLevelResponse:
    ip_address, user_agent = _details(request)
    level = await assessment_service.create_grading_scale_level(
        db,
        scale_id,
        minimum_percentage=payload.minimum_percentage,
        maximum_percentage=payload.maximum_percentage,
        grade=payload.grade,
        points=payload.points,
        description=payload.description,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE_LEVEL,
        verb="created",
        entity_id=level.id,
        after=academics_service.snapshot(level),
    )

    await db.commit()
    return GradingScaleLevelResponse.model_validate(level)


@grading_scales_router.patch(
    "/{scale_id}/levels/{level_id}",
    response_model=GradingScaleLevelResponse,
)
async def update_grading_scale_level(
    scale_id: UUID,
    level_id: UUID,
    payload: GradingScaleLevelUpdate,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GradingScaleLevelResponse:
    ip_address, user_agent = _details(request)
    before = await assessment_service.get_grading_scale_level(
        db,
        scale_id=scale_id,
        level_id=level_id,
    )

    level = await assessment_service.update_grading_scale_level(
        db,
        scale_id=scale_id,
        level_id=level_id,
        minimum_percentage=payload.minimum_percentage,
        maximum_percentage=payload.maximum_percentage,
        grade=payload.grade,
        points=payload.points,
        description=payload.description,
        description_given="description" in payload.model_fields_set,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE_LEVEL,
        verb="updated",
        entity_id=level.id,
        before=academics_service.snapshot(before),
        after=academics_service.snapshot(level),
    )

    await db.commit()
    return GradingScaleLevelResponse.model_validate(level)


@grading_scales_router.delete(
    "/{scale_id}/levels/{level_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_grading_scale_level(
    scale_id: UUID,
    level_id: UUID,
    request: Request,
    context: ManageScales,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    ip_address, user_agent = _details(request)
    level = await assessment_service.get_grading_scale_level(
        db,
        scale_id=scale_id,
        level_id=level_id,
    )
    before = academics_service.snapshot(level)

    await assessment_service.delete_grading_scale_level(
        db,
        scale_id=scale_id,
        level_id=level_id,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_GRADING_SCALE_LEVEL,
        verb="deleted",
        entity_id=level_id,
        before=before,
    )
    await db.commit()


# --- Assessments --------------------------------------------------------


@assessments_router.get("", response_model=list[AssessmentResponse])
async def list_assessments(
    context: ReadAssessments,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    subject_id: Annotated[UUID | None, Query()] = None,
    workflow_status: Annotated[AssessmentWorkflowStatus | None, Query()] = None,
    operational_status: Annotated[AssessmentOperationalStatus | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[AssessmentResponse]:
    """List assessments. Search by title, subject or class."""

    staff_id: UUID | None = None
    if not _is_manager(context):
        staff = await _teacher_staff(db, context)
        staff_id = staff.id

    assessments, total = await assessment_service.list_assessments(
        db,
        academic_term_id=academic_term_id,
        academic_year_id=academic_year_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        workflow_status=workflow_status,
        operational_status=operational_status,
        staff_id=staff_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [AssessmentResponse.model_validate(item) for item in assessments]


@assessments_router.post(
    "",
    response_model=AssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_assessment(
    payload: AssessmentCreate,
    request: Request,
    context: CreateAssessments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    ip_address, user_agent = _details(request)
    await _require_create_access(
        db,
        context,
        class_section_id=payload.class_section_id,
        subject_id=payload.subject_id,
        academic_term_id=payload.academic_term_id,
        assessment_date=payload.assessment_date,
    )

    assessment = await assessment_service.create_assessment(
        db,
        academic_term_id=payload.academic_term_id,
        class_section_id=payload.class_section_id,
        subject_id=payload.subject_id,
        grading_scale_id=payload.grading_scale_id,
        title=payload.title,
        assessment_type=payload.assessment_type,
        assessment_date=payload.assessment_date,
        maximum_marks=payload.maximum_marks,
        weight_percentage=payload.weight_percentage,
        operational_status=payload.operational_status,
        created_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="created",
        entity_id=assessment.id,
        after=academics_service.snapshot(assessment),
    )

    await db.commit()
    return AssessmentResponse.model_validate(assessment)


@assessments_router.get("/{assessment_id}", response_model=AssessmentResponse)
async def read_assessment(
    assessment_id: UUID,
    context: ReadAssessments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    assessment = await assessment_service.get_assessment(db, assessment_id)
    await _require_assessment_access(db, context, assessment=assessment)
    return AssessmentResponse.model_validate(assessment)


@assessments_router.patch("/{assessment_id}", response_model=AssessmentResponse)
async def update_assessment(
    assessment_id: UUID,
    payload: AssessmentUpdate,
    request: Request,
    context: CreateAssessments,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    ip_address, user_agent = _details(request)
    existing = await assessment_service.get_assessment(db, assessment_id)
    await _require_assessment_access(db, context, assessment=existing)

    if (
        not _is_manager(context)
        and payload.assessment_date is not None
        and payload.assessment_date != existing.assessment_date
    ):
        await _require_create_access(
            db,
            context,
            class_section_id=existing.class_section_id,
            subject_id=existing.subject_id,
            academic_term_id=existing.academic_term_id,
            assessment_date=payload.assessment_date,
        )

    before = academics_service.snapshot(existing)
    assessment = await assessment_service.update_assessment(
        db,
        assessment_id,
        title=payload.title,
        assessment_type=payload.assessment_type,
        assessment_date=payload.assessment_date,
        maximum_marks=payload.maximum_marks,
        weight_percentage=payload.weight_percentage,
        weight_percentage_given="weight_percentage" in payload.model_fields_set,
        grading_scale_id=payload.grading_scale_id,
        operational_status=payload.operational_status,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="updated",
        entity_id=assessment.id,
        before=before,
        after=academics_service.snapshot(assessment),
    )

    await db.commit()
    return AssessmentResponse.model_validate(assessment)


@assessments_router.post(
    "/{assessment_id}/submit",
    response_model=AssessmentResponse,
)
async def submit_assessment(
    assessment_id: UUID,
    request: Request,
    context: SubmitResults,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    ip_address, user_agent = _details(request)
    existing = await assessment_service.get_assessment(db, assessment_id)
    await _require_assessment_access(db, context, assessment=existing)
    before = academics_service.snapshot(existing)

    assessment = await assessment_service.submit_assessment(
        db,
        assessment_id,
        user=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="submitted",
        entity_id=assessment.id,
        before=before,
        after=academics_service.snapshot(assessment),
    )

    await db.commit()
    return AssessmentResponse.model_validate(assessment)


@assessments_router.post(
    "/{assessment_id}/review",
    response_model=AssessmentResponse,
)
async def review_assessment(
    assessment_id: UUID,
    payload: AssessmentReview,
    request: Request,
    context: ReviewResults,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    _require_reviewer(context)
    ip_address, user_agent = _details(request)
    existing = await assessment_service.get_assessment(db, assessment_id)
    before = academics_service.snapshot(existing)
    approve = payload.decision == "APPROVE"

    assessment = await assessment_service.review_assessment(
        db,
        assessment_id,
        reviewer=context.user,
        approve=approve,
        review_comment=payload.review_comment,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="approved" if approve else "returned",
        entity_id=assessment.id,
        before=before,
        after=academics_service.snapshot(assessment),
    )

    await db.commit()
    return AssessmentResponse.model_validate(assessment)


@assessments_router.post(
    "/{assessment_id}/publish",
    response_model=AssessmentResponse,
)
async def publish_assessment(
    assessment_id: UUID,
    request: Request,
    context: PublishResults,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssessmentResponse:
    ip_address, user_agent = _details(request)
    existing = await assessment_service.get_assessment(db, assessment_id)
    before = academics_service.snapshot(existing)

    assessment = await assessment_service.publish_assessment(
        db,
        assessment_id,
        publisher=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="published",
        entity_id=assessment.id,
        before=before,
        after=academics_service.snapshot(assessment),
    )

    await db.commit()
    return AssessmentResponse.model_validate(assessment)


@assessments_router.get(
    "/{assessment_id}/results",
    response_model=list[ExamResultResponse],
)
async def list_assessment_results(
    assessment_id: UUID,
    context: ReadResults,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: Annotated[str | None, Query()] = None,
) -> list[ExamResultResponse]:
    """List one assessment's results. Search by student name or number."""

    assessment = await assessment_service.get_assessment(db, assessment_id)
    await _require_assessment_access(db, context, assessment=assessment)
    rows, total = await assessment_service.list_results(
        db,
        assessment_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ExamResultResponse.model_validate(row) for row in rows]


@assessments_router.put(
    "/{assessment_id}/results",
    response_model=list[ExamResultResponse],
)
async def enter_assessment_results(
    assessment_id: UUID,
    payload: BulkResultsRequest,
    request: Request,
    context: EnterResults,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ExamResultResponse]:
    ip_address, user_agent = _details(request)
    assessment = await assessment_service.get_assessment(db, assessment_id)
    await _require_assessment_access(db, context, assessment=assessment)

    rows = await assessment_service.bulk_enter_results(
        db,
        assessment_id,
        entries=[entry.model_dump() for entry in payload.results],
        user=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ASSESSMENT,
        verb="results_entered",
        entity_id=assessment_id,
        after={"results": rows},
    )

    await db.commit()
    return [ExamResultResponse.model_validate(row) for row in rows]


# --- Result corrections and revisions -----------------------------------


@results_router.get(
    "/published",
    response_model=list[PublishedResultResponse],
)
async def list_published_results(
    context: ReadPublished,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    academic_year_id: Annotated[UUID | None, Query()] = None,
    academic_term_id: Annotated[UUID | None, Query()] = None,
    class_section_id: Annotated[UUID | None, Query()] = None,
    subject_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PublishedResultResponse]:
    """List published results. Search by student, subject, class or title."""

    rows, total = await assessment_service.list_published_results(
        db,
        academic_year_id=academic_year_id,
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        student_id=student_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [PublishedResultResponse.model_validate(row) for row in rows]


@results_router.get("/report-card", response_model=ReportCardResponse)
async def read_report_card(
    context: ReadPublished,
    db: Annotated[AsyncSession, Depends(get_db)],
    student_id: Annotated[UUID, Query()],
    academic_term_id: Annotated[UUID, Query()],
) -> ReportCardResponse:
    data = await assessment_service.get_report_card(
        db,
        student_id=student_id,
        academic_term_id=academic_term_id,
    )
    return ReportCardResponse.model_validate(data)


@results_router.get(
    "/corrections",
    response_model=list[ResultCorrectionResponse],
)
async def list_result_corrections(
    context: ReadResults,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    status_filter: Annotated[
        ResultCorrectionStatus | None,
        Query(alias="status"),
    ] = None,
    exam_result_id: Annotated[UUID | None, Query()] = None,
    assessment_id: Annotated[UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[ResultCorrectionResponse]:
    """List result correction requests. Search the reason."""

    requested_by = None if _is_manager(context) else context.user.id
    corrections, total = await assessment_service.list_result_corrections(
        db,
        status=status_filter,
        exam_result_id=exam_result_id,
        assessment_id=assessment_id,
        requested_by=requested_by,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [ResultCorrectionResponse.model_validate(item) for item in corrections]


@results_router.post(
    "/corrections",
    response_model=ResultCorrectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_result_correction(
    payload: ResultCorrectionCreate,
    request: Request,
    context: RequestCorrection,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResultCorrectionResponse:
    ip_address, user_agent = _details(request)
    result = await assessment_service.get_exam_result(db, payload.exam_result_id)
    assessment = await assessment_service.get_assessment(db, result.assessment_id)
    await _require_assessment_access(db, context, assessment=assessment)

    correction = await assessment_service.create_result_correction(
        db,
        exam_result_id=payload.exam_result_id,
        proposed_marks=payload.proposed_marks,
        reason=payload.reason,
        requested_by=context.user,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_RESULT_CORRECTION,
        verb="created",
        entity_id=correction.id,
        after=academics_service.snapshot(correction),
    )

    await db.commit()
    return ResultCorrectionResponse.model_validate(correction)


@results_router.get(
    "/corrections/{correction_id}",
    response_model=ResultCorrectionResponse,
)
async def read_result_correction(
    correction_id: UUID,
    context: ReadResults,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResultCorrectionResponse:
    correction = await assessment_service.get_result_correction(db, correction_id)

    if not _is_manager(context) and correction.requested_by != context.user.id:
        raise ForbiddenError("You can only view your own correction requests.")

    return ResultCorrectionResponse.model_validate(correction)


@results_router.post(
    "/corrections/{correction_id}/review",
    response_model=ResultCorrectionResponse,
)
async def review_result_correction(
    correction_id: UUID,
    payload: ResultCorrectionReview,
    request: Request,
    context: ApproveCorrection,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResultCorrectionResponse:
    _require_reviewer(context)
    ip_address, user_agent = _details(request)
    existing = await assessment_service.get_result_correction(db, correction_id)
    before = academics_service.snapshot(existing)

    correction = await assessment_service.review_result_correction(
        db,
        correction_id,
        reviewer=context.user,
        approve=payload.approve,
        review_comment=payload.review_comment,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_RESULT_CORRECTION,
        verb="approved" if payload.approve else "rejected",
        entity_id=correction.id,
        before=before,
        after=academics_service.snapshot(correction),
    )

    await db.commit()
    return ResultCorrectionResponse.model_validate(correction)


@results_router.get(
    "/{result_id}/revisions",
    response_model=list[ResultRevisionResponse],
)
async def list_result_revisions(
    result_id: UUID,
    context: ReadRevisions,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ResultRevisionResponse]:
    revisions = await assessment_service.list_result_revisions(db, result_id)
    return [ResultRevisionResponse.model_validate(item) for item in revisions]
