"""Grading scales, assessments, results, workflow and corrections.

The caller commits the transaction. Assessment rows are locked for state
changes, so two requests cannot change the workflow at the same time.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.pagination import PageParams, fetch_page
from app.core.search import like_pattern, matches_any
from app.models.academics import AcademicTerm, ClassSection, Subject
from app.models.assessment import (
    Assessment,
    ExamResult,
    GradingScale,
    GradingScaleLevel,
    ResultCorrectionRequest,
    ResultRevision,
)
from app.models.enrollment import ClassPlacement, Enrollment
from app.models.identity import Person, User
from app.models.people import Staff, Student
from app.models.timetable import ClassSubjectAssignment
from app.services import notifications_service


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def _percentage_decimal(marks: int, maximum_marks: int) -> Decimal:
    return Decimal(marks) * Decimal(100) / Decimal(maximum_marks)


def percentage_float(marks: int, maximum_marks: int) -> float:
    value = _percentage_decimal(marks, maximum_marks).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    return float(value)


def _grade_from_scale(
    scale: GradingScale,
    marks: int,
    maximum_marks: int,
) -> tuple[str, int]:
    percentage = int(
        _percentage_decimal(marks, maximum_marks).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP,
        )
    )
    for level in scale.levels:
        if level.minimum_percentage <= percentage <= level.maximum_percentage:
            return level.grade, level.points

    raise BadRequestError("No grade range on the grading scale matches these marks.")


# --- Grading scales -----------------------------------------------------


async def get_grading_scale(db: AsyncSession, scale_id: uuid.UUID) -> GradingScale:
    result = await db.execute(
        select(GradingScale)
        .options(selectinload(GradingScale.levels))
        .where(GradingScale.id == scale_id)
    )
    scale = result.scalar_one_or_none()

    if scale is None:
        raise NotFoundError("The grading scale does not exist.")

    return scale


async def list_grading_scales(
    db: AsyncSession,
    *,
    status: str | None = None,
    name: str | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[GradingScale], int]:
    statement = select(GradingScale).options(selectinload(GradingScale.levels))

    if status is not None:
        statement = statement.where(GradingScale.status == status)

    if name is not None:
        statement = statement.where(
            func.lower(GradingScale.name) == name.strip().lower(),
        )

    if search:
        statement = statement.where(
            func.lower(GradingScale.name).like(like_pattern(search))
        )

    statement = statement.order_by(GradingScale.name, GradingScale.version)
    return await fetch_page(db, statement, page)


async def _scale_used_by_published(db: AsyncSession, scale_id: uuid.UUID) -> bool:
    statement = (
        select(Assessment.id)
        .where(
            Assessment.grading_scale_id == scale_id,
            Assessment.workflow_status == "PUBLISHED",
        )
        .limit(1)
    )
    return (await db.execute(statement)).scalar_one_or_none() is not None


async def _duplicate_scale_version(
    db: AsyncSession,
    *,
    name: str,
    version: int,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(GradingScale.id).where(
        func.lower(GradingScale.name) == name.lower(),
        GradingScale.version == version,
    )
    if exclude_id is not None:
        statement = statement.where(GradingScale.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def _another_active_scale(
    db: AsyncSession,
    *,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(GradingScale.id).where(
        func.lower(GradingScale.name) == name.lower(),
        GradingScale.status == "ACTIVE",
    )
    if exclude_id is not None:
        statement = statement.where(GradingScale.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


async def create_grading_scale(
    db: AsyncSession,
    *,
    name: str,
    version: int,
    status: str,
) -> GradingScale:
    clean_name = name.strip()
    if not clean_name:
        raise BadRequestError("The grading scale name is required.")

    if await _duplicate_scale_version(db, name=clean_name, version=version):
        raise ConflictError("This grading scale version already exists.")

    if status == "ACTIVE" and await _another_active_scale(db, name=clean_name):
        raise ConflictError("Another version of this grading scale is active.")

    scale = GradingScale(name=clean_name, version=version, status=status)
    db.add(scale)
    await db.flush()
    await db.refresh(scale, ["levels"])
    return scale


async def update_grading_scale(
    db: AsyncSession,
    scale_id: uuid.UUID,
    *,
    name: str | None = None,
    version: int | None = None,
    status: str | None = None,
) -> GradingScale:
    scale = await get_grading_scale(db, scale_id)

    if await _scale_used_by_published(db, scale_id):
        raise ConflictError(
            "The grading scale is used by published results and cannot be changed.",
        )

    new_name = scale.name
    if name is not None:
        new_name = name.strip()
        if not new_name:
            raise BadRequestError("The grading scale name is required.")

    new_version = version if version is not None else scale.version
    new_status = status if status is not None else scale.status

    if await _duplicate_scale_version(
        db,
        name=new_name,
        version=new_version,
        exclude_id=scale_id,
    ):
        raise ConflictError("This grading scale version already exists.")

    if new_status == "ACTIVE" and await _another_active_scale(
        db,
        name=new_name,
        exclude_id=scale_id,
    ):
        raise ConflictError("Another version of this grading scale is active.")

    scale.name = new_name
    scale.version = new_version
    scale.status = new_status
    await db.flush()
    await db.refresh(scale)
    return scale


async def delete_grading_scale(db: AsyncSession, scale_id: uuid.UUID) -> None:
    scale = await get_grading_scale(db, scale_id)

    used = (
        await db.execute(
            select(Assessment.id)
            .where(Assessment.grading_scale_id == scale_id)
            .limit(1)
        )
    ).scalar_one_or_none()
    if used is not None:
        raise ConflictError("The grading scale is used by assessments.")

    for level in list(scale.levels):
        await db.delete(level)
    await db.flush()
    await db.delete(scale)
    await db.flush()


def _validate_level_range(minimum_percentage: int, maximum_percentage: int) -> None:
    if minimum_percentage < 0 or maximum_percentage > 100:
        raise BadRequestError("Grade percentages must be between 0 and 100.")

    if minimum_percentage >= maximum_percentage:
        raise BadRequestError(
            "The minimum percentage must be lower than the maximum percentage.",
        )


async def _level_grade_exists(
    db: AsyncSession,
    *,
    scale_id: uuid.UUID,
    grade: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(GradingScaleLevel.id).where(
        GradingScaleLevel.grading_scale_id == scale_id,
        func.lower(GradingScaleLevel.grade) == grade.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(GradingScaleLevel.id != exclude_id)
    return (await db.execute(statement.limit(1))).scalar_one_or_none() is not None


def _find_overlapping_level(
    scale: GradingScale,
    *,
    minimum_percentage: int,
    maximum_percentage: int,
    exclude_id: uuid.UUID | None = None,
) -> GradingScaleLevel | None:
    for level in scale.levels:
        if exclude_id is not None and level.id == exclude_id:
            continue
        if (
            level.minimum_percentage <= maximum_percentage
            and level.maximum_percentage >= minimum_percentage
        ):
            return level
    return None


async def create_grading_scale_level(
    db: AsyncSession,
    scale_id: uuid.UUID,
    *,
    minimum_percentage: int,
    maximum_percentage: int,
    grade: str,
    points: int,
    description: str | None,
) -> GradingScaleLevel:
    scale = await get_grading_scale(db, scale_id)

    if await _scale_used_by_published(db, scale_id):
        raise ConflictError(
            "The grading scale is used by published results and cannot be changed.",
        )

    _validate_level_range(minimum_percentage, maximum_percentage)

    clean_grade = grade.strip()
    if not clean_grade:
        raise BadRequestError("The grade is required.")

    if await _level_grade_exists(db, scale_id=scale_id, grade=clean_grade):
        raise ConflictError("This grade already exists on the grading scale.")

    if _find_overlapping_level(
        scale,
        minimum_percentage=minimum_percentage,
        maximum_percentage=maximum_percentage,
    ):
        raise ConflictError("The percentage range overlaps another grade range.")

    level = GradingScaleLevel(
        grading_scale_id=scale_id,
        minimum_percentage=minimum_percentage,
        maximum_percentage=maximum_percentage,
        grade=clean_grade,
        points=points,
        description=_clean_text(description),
    )
    db.add(level)
    await db.flush()
    await db.refresh(level)
    return level


async def get_grading_scale_level(
    db: AsyncSession,
    *,
    scale_id: uuid.UUID,
    level_id: uuid.UUID,
) -> GradingScaleLevel:
    result = await db.execute(
        select(GradingScaleLevel).where(
            GradingScaleLevel.id == level_id,
            GradingScaleLevel.grading_scale_id == scale_id,
        )
    )
    level = result.scalar_one_or_none()

    if level is None:
        raise NotFoundError("The grading scale level does not exist.")

    return level


async def update_grading_scale_level(
    db: AsyncSession,
    *,
    scale_id: uuid.UUID,
    level_id: uuid.UUID,
    minimum_percentage: int | None = None,
    maximum_percentage: int | None = None,
    grade: str | None = None,
    points: int | None = None,
    description: str | None = None,
    description_given: bool = False,
) -> GradingScaleLevel:
    scale = await get_grading_scale(db, scale_id)

    if await _scale_used_by_published(db, scale_id):
        raise ConflictError(
            "The grading scale is used by published results and cannot be changed.",
        )

    level = await get_grading_scale_level(db, scale_id=scale_id, level_id=level_id)

    new_min = (
        minimum_percentage
        if minimum_percentage is not None
        else level.minimum_percentage
    )
    new_max = (
        maximum_percentage
        if maximum_percentage is not None
        else level.maximum_percentage
    )
    new_grade = level.grade
    if grade is not None:
        new_grade = grade.strip()
        if not new_grade:
            raise BadRequestError("The grade is required.")

    _validate_level_range(new_min, new_max)

    if await _level_grade_exists(
        db,
        scale_id=scale_id,
        grade=new_grade,
        exclude_id=level_id,
    ):
        raise ConflictError("This grade already exists on the grading scale.")

    if _find_overlapping_level(
        scale,
        minimum_percentage=new_min,
        maximum_percentage=new_max,
        exclude_id=level_id,
    ):
        raise ConflictError("The percentage range overlaps another grade range.")

    level.minimum_percentage = new_min
    level.maximum_percentage = new_max
    level.grade = new_grade
    if points is not None:
        level.points = points
    if description_given:
        level.description = _clean_text(description)

    await db.flush()
    await db.refresh(level)
    return level


async def delete_grading_scale_level(
    db: AsyncSession,
    *,
    scale_id: uuid.UUID,
    level_id: uuid.UUID,
) -> None:
    await get_grading_scale(db, scale_id)

    if await _scale_used_by_published(db, scale_id):
        raise ConflictError(
            "The grading scale is used by published results and cannot be changed.",
        )

    level = await get_grading_scale_level(db, scale_id=scale_id, level_id=level_id)
    await db.delete(level)
    await db.flush()


# --- Shared lookups -----------------------------------------------------


async def _get_term(db: AsyncSession, term_id: uuid.UUID) -> AcademicTerm:
    term = await db.get(AcademicTerm, term_id)

    if term is None:
        raise NotFoundError("The academic term does not exist.")

    return term


async def _get_section(db: AsyncSession, section_id: uuid.UUID) -> ClassSection:
    section = await db.get(ClassSection, section_id)

    if section is None:
        raise NotFoundError("The class section does not exist.")

    return section


async def _get_subject(db: AsyncSession, subject_id: uuid.UUID) -> Subject:
    subject = await db.get(Subject, subject_id)

    if subject is None:
        raise NotFoundError("The subject does not exist.")

    return subject


async def get_assessment(db: AsyncSession, assessment_id: uuid.UUID) -> Assessment:
    assessment = await db.get(Assessment, assessment_id)

    if assessment is None:
        raise NotFoundError("The assessment does not exist.")

    return assessment


async def _lock_assessment(
    db: AsyncSession,
    assessment_id: uuid.UUID,
) -> Assessment:
    result = await db.execute(
        select(Assessment).where(Assessment.id == assessment_id).with_for_update()
    )
    assessment = result.scalar_one_or_none()

    if assessment is None:
        raise NotFoundError("The assessment does not exist.")

    return assessment


async def get_staff_for_user(db: AsyncSession, user: User) -> Staff | None:
    return await db.scalar(
        select(Staff)
        .join(Person, Staff.person_id == Person.id)
        .where(func.lower(Person.email) == user.email.strip().lower())
    )


async def assessment_academic_year_id(
    db: AsyncSession,
    assessment: Assessment,
) -> uuid.UUID:
    term = await _get_term(db, assessment.academic_term_id)
    return term.academic_year_id


async def teacher_has_subject_assignment(
    db: AsyncSession,
    *,
    staff_id: uuid.UUID,
    class_section_id: uuid.UUID,
    subject_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    assessment_date: date,
) -> bool:
    statement = (
        select(ClassSubjectAssignment.id)
        .where(
            ClassSubjectAssignment.staff_id == staff_id,
            ClassSubjectAssignment.class_section_id == class_section_id,
            ClassSubjectAssignment.subject_id == subject_id,
            ClassSubjectAssignment.academic_year_id == academic_year_id,
            ClassSubjectAssignment.effective_from <= assessment_date,
            or_(
                ClassSubjectAssignment.effective_to.is_(None),
                ClassSubjectAssignment.effective_to >= assessment_date,
            ),
        )
        .limit(1)
    )
    return (await db.execute(statement)).scalar_one_or_none() is not None


async def _teaching_assignment_exists(
    db: AsyncSession,
    *,
    class_section_id: uuid.UUID,
    subject_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    assessment_date: date,
) -> bool:
    statement = (
        select(ClassSubjectAssignment.id)
        .where(
            ClassSubjectAssignment.class_section_id == class_section_id,
            ClassSubjectAssignment.subject_id == subject_id,
            ClassSubjectAssignment.academic_year_id == academic_year_id,
            ClassSubjectAssignment.effective_from <= assessment_date,
            or_(
                ClassSubjectAssignment.effective_to.is_(None),
                ClassSubjectAssignment.effective_to >= assessment_date,
            ),
        )
        .limit(1)
    )
    return (await db.execute(statement)).scalar_one_or_none() is not None


def _validate_assessment_fields(
    *,
    term: AcademicTerm,
    assessment_date: date,
    maximum_marks: int,
    weight_percentage: int | None,
) -> None:
    if term.status == "CLOSED":
        raise BadRequestError("The academic term is closed.")

    if assessment_date < term.start_date or assessment_date > term.end_date:
        raise BadRequestError(
            "The assessment date must fall inside the academic term.",
        )

    if maximum_marks <= 0:
        raise BadRequestError("Maximum marks must be greater than zero.")

    if weight_percentage is not None and (
        weight_percentage <= 0 or weight_percentage > 100
    ):
        raise BadRequestError("The weight percentage must be between 1 and 100.")


async def _active_scale(db: AsyncSession, scale_id: uuid.UUID) -> GradingScale:
    scale = await get_grading_scale(db, scale_id)

    if scale.status != "ACTIVE":
        raise BadRequestError("The grading scale is not active.")

    if not scale.levels:
        raise BadRequestError("The grading scale has no grade ranges.")

    return scale


# --- Assessments --------------------------------------------------------


async def list_assessments(
    db: AsyncSession,
    *,
    academic_term_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    workflow_status: str | None = None,
    operational_status: str | None = None,
    staff_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[Assessment], int]:
    statement = select(Assessment).join(
        AcademicTerm,
        Assessment.academic_term_id == AcademicTerm.id,
    )

    if academic_term_id is not None:
        statement = statement.where(Assessment.academic_term_id == academic_term_id)

    if academic_year_id is not None:
        statement = statement.where(AcademicTerm.academic_year_id == academic_year_id)

    if class_section_id is not None:
        statement = statement.where(Assessment.class_section_id == class_section_id)

    if subject_id is not None:
        statement = statement.where(Assessment.subject_id == subject_id)

    if workflow_status is not None:
        statement = statement.where(Assessment.workflow_status == workflow_status)

    if operational_status is not None:
        statement = statement.where(
            Assessment.operational_status == operational_status,
        )

    if staff_id is not None:
        assignment = exists().where(
            ClassSubjectAssignment.staff_id == staff_id,
            ClassSubjectAssignment.academic_year_id == AcademicTerm.academic_year_id,
            ClassSubjectAssignment.class_section_id == Assessment.class_section_id,
            ClassSubjectAssignment.subject_id == Assessment.subject_id,
            ClassSubjectAssignment.effective_from <= Assessment.assessment_date,
            or_(
                ClassSubjectAssignment.effective_to.is_(None),
                ClassSubjectAssignment.effective_to >= Assessment.assessment_date,
            ),
        )
        statement = statement.where(assignment)

    if search:
        pattern = like_pattern(search)
        matching_subjects = select(Subject.id).where(
            matches_any(pattern, Subject.code, Subject.name)
        )
        matching_sections = select(ClassSection.id).where(
            matches_any(pattern, ClassSection.code, ClassSection.name)
        )
        statement = statement.where(
            or_(
                func.lower(Assessment.title).like(pattern),
                Assessment.subject_id.in_(matching_subjects),
                Assessment.class_section_id.in_(matching_sections),
            )
        )

    statement = statement.order_by(
        Assessment.assessment_date.desc(),
        Assessment.created_at.desc(),
    )
    return await fetch_page(db, statement, page)


async def create_assessment(
    db: AsyncSession,
    *,
    academic_term_id: uuid.UUID,
    class_section_id: uuid.UUID,
    subject_id: uuid.UUID,
    grading_scale_id: uuid.UUID,
    title: str,
    assessment_type: str,
    assessment_date: date,
    maximum_marks: int,
    weight_percentage: int | None,
    operational_status: str,
    created_by: User,
) -> Assessment:
    term = await _get_term(db, academic_term_id)
    section = await _get_section(db, class_section_id)
    subject = await _get_subject(db, subject_id)

    if not section.is_active:
        raise BadRequestError("The class section is not active.")

    if not subject.is_active:
        raise BadRequestError("The subject is not active.")

    _validate_assessment_fields(
        term=term,
        assessment_date=assessment_date,
        maximum_marks=maximum_marks,
        weight_percentage=weight_percentage,
    )

    await _active_scale(db, grading_scale_id)

    if not await _teaching_assignment_exists(
        db,
        class_section_id=class_section_id,
        subject_id=subject_id,
        academic_year_id=term.academic_year_id,
        assessment_date=assessment_date,
    ):
        raise BadRequestError(
            "There is no class subject assignment for this class and subject "
            "on the assessment date.",
        )

    clean_title = title.strip()
    if not clean_title:
        raise BadRequestError("The assessment title is required.")

    assessment = Assessment(
        academic_term_id=academic_term_id,
        class_section_id=class_section_id,
        subject_id=subject_id,
        grading_scale_id=grading_scale_id,
        title=clean_title,
        assessment_type=assessment_type,
        assessment_date=assessment_date,
        maximum_marks=maximum_marks,
        weight_percentage=weight_percentage,
        operational_status=operational_status,
        workflow_status="NOT_SUBMITTED",
        created_by=created_by.id,
    )
    db.add(assessment)
    await db.flush()
    await db.refresh(assessment)
    return assessment


async def _max_entered_marks(db: AsyncSession, assessment_id: uuid.UUID) -> int | None:
    statement = select(func.max(ExamResult.marks_obtained)).where(
        ExamResult.assessment_id == assessment_id,
    )
    return (await db.execute(statement)).scalar_one_or_none()


async def _has_results(db: AsyncSession, assessment_id: uuid.UUID) -> bool:
    statement = (
        select(ExamResult.id).where(ExamResult.assessment_id == assessment_id).limit(1)
    )
    return (await db.execute(statement)).scalar_one_or_none() is not None


async def update_assessment(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    title: str | None = None,
    assessment_type: str | None = None,
    assessment_date: date | None = None,
    maximum_marks: int | None = None,
    weight_percentage: int | None = None,
    weight_percentage_given: bool = False,
    grading_scale_id: uuid.UUID | None = None,
    operational_status: str | None = None,
) -> Assessment:
    assessment = await _lock_assessment(db, assessment_id)

    if assessment.workflow_status == "PUBLISHED":
        raise ConflictError("The assessment cannot be changed after publication.")

    metadata_change = any(
        [
            title is not None,
            assessment_type is not None,
            assessment_date is not None,
            maximum_marks is not None,
            weight_percentage_given,
            grading_scale_id is not None,
        ]
    )

    if metadata_change:
        if assessment.workflow_status not in ("NOT_SUBMITTED", "RETURNED"):
            raise ConflictError(
                "The assessment cannot be edited in its current status.",
            )
        if assessment.operational_status == "CANCELLED":
            raise ConflictError("A cancelled assessment cannot be edited.")

        term = await _get_term(db, assessment.academic_term_id)
        new_title = assessment.title
        if title is not None:
            new_title = title.strip()
            if not new_title:
                raise BadRequestError("The assessment title is required.")

        new_type = assessment_type or assessment.assessment_type
        new_date = assessment_date or assessment.assessment_date
        new_max = (
            maximum_marks if maximum_marks is not None else assessment.maximum_marks
        )
        new_weight = (
            weight_percentage
            if weight_percentage_given
            else assessment.weight_percentage
        )

        _validate_assessment_fields(
            term=term,
            assessment_date=new_date,
            maximum_marks=new_max,
            weight_percentage=new_weight,
        )

        if maximum_marks is not None:
            highest = await _max_entered_marks(db, assessment_id)
            if highest is not None and new_max < highest:
                raise BadRequestError(
                    "Maximum marks cannot be lower than an entered result.",
                )

        if (
            grading_scale_id is not None
            and grading_scale_id != assessment.grading_scale_id
        ):
            if await _has_results(db, assessment_id):
                raise BadRequestError(
                    "The grading scale cannot change after results exist.",
                )
            await _active_scale(db, grading_scale_id)
            assessment.grading_scale_id = grading_scale_id

        if new_date != assessment.assessment_date and await _has_results(
            db, assessment_id
        ):
            raise BadRequestError(
                "The assessment date cannot change after results exist.",
            )

        if not await _teaching_assignment_exists(
            db,
            class_section_id=assessment.class_section_id,
            subject_id=assessment.subject_id,
            academic_year_id=term.academic_year_id,
            assessment_date=new_date,
        ):
            raise BadRequestError(
                "There is no class subject assignment for this class and subject "
                "on the assessment date.",
            )

        assessment.title = new_title
        assessment.assessment_type = new_type
        assessment.assessment_date = new_date
        assessment.maximum_marks = new_max
        assessment.weight_percentage = new_weight

    if operational_status is not None:
        if operational_status == "CANCELLED" and assessment.workflow_status in (
            "SUBMITTED",
            "APPROVED",
        ):
            raise ConflictError(
                "The assessment cannot be cancelled after results are submitted.",
            )
        assessment.operational_status = operational_status

    await db.flush()
    await db.refresh(assessment)
    return assessment


async def submit_assessment(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    user: User,
) -> Assessment:
    assessment = await _lock_assessment(db, assessment_id)

    if assessment.operational_status == "CANCELLED":
        raise ConflictError("The assessment is cancelled.")

    if assessment.workflow_status == "SUBMITTED":
        raise ConflictError("The results are already submitted.")

    if assessment.workflow_status not in ("NOT_SUBMITTED", "RETURNED"):
        raise ConflictError(
            "The assessment results cannot be submitted in the current status.",
        )

    if not await _has_results(db, assessment_id):
        raise BadRequestError("Add at least one result before submitting.")

    assessment.workflow_status = "SUBMITTED"
    assessment.submitted_by = user.id
    assessment.submitted_at = datetime.now(UTC)
    assessment.reviewed_by = None
    assessment.reviewed_at = None
    assessment.review_comment = None
    assessment.returned_at = None
    await db.flush()
    await db.refresh(assessment)
    return assessment


async def review_assessment(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    reviewer: User,
    approve: bool,
    review_comment: str | None,
) -> Assessment:
    assessment = await _lock_assessment(db, assessment_id)

    if assessment.workflow_status != "SUBMITTED":
        raise ConflictError("Only submitted results can be reviewed.")

    if assessment.operational_status == "CANCELLED":
        raise ConflictError("The assessment is cancelled.")

    if assessment.submitted_by == reviewer.id:
        raise ForbiddenError("A different reviewer must review the results.")

    clean_comment = _clean_text(review_comment)

    if not approve:
        if clean_comment is None:
            raise BadRequestError(
                "A comment is required to return results for correction.",
            )
        now = datetime.now(UTC)
        assessment.workflow_status = "RETURNED"
        assessment.reviewed_by = reviewer.id
        assessment.reviewed_at = now
        assessment.review_comment = clean_comment
        assessment.returned_at = now
    else:
        assessment.workflow_status = "APPROVED"
        assessment.reviewed_by = reviewer.id
        assessment.reviewed_at = datetime.now(UTC)
        assessment.review_comment = clean_comment
        assessment.returned_at = None

    await db.flush()
    await db.refresh(assessment)
    return assessment


async def publish_assessment(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    publisher: User,
) -> Assessment:
    assessment = await _lock_assessment(db, assessment_id)

    if assessment.operational_status == "CANCELLED":
        raise ConflictError("The assessment is cancelled.")

    if assessment.workflow_status == "PUBLISHED":
        raise ConflictError("The results are already published.")

    if assessment.workflow_status != "APPROVED":
        raise ConflictError("Only approved results can be published.")

    assessment.workflow_status = "PUBLISHED"
    assessment.published_by = publisher.id
    assessment.published_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(assessment)

    await notifications_service.enqueue_event(
        db,
        event_type="assessment.published",
        event_id=assessment.id,
        idempotency_key=f"assessment.published:{assessment.id}",
        payload={
            "template_name": "assessment_published",
            "title": "Assessment results published",
            "message": f"Results for {assessment.title} were published.",
            "recipient_roles": ["TEACHER", "HEAD_TEACHER"],
            "related_entity_type": "assessment",
            "related_entity_id": str(assessment.id),
        },
    )
    return assessment


# --- Result entry -------------------------------------------------------


async def _valid_student_ids(
    db: AsyncSession,
    *,
    assessment: Assessment,
    term: AcademicTerm,
    student_ids: set[uuid.UUID],
) -> set[uuid.UUID]:
    if not student_ids:
        return set()

    statement = (
        select(Enrollment.student_id)
        .join(ClassPlacement, ClassPlacement.enrollment_id == Enrollment.id)
        .where(
            Enrollment.student_id.in_(student_ids),
            Enrollment.academic_year_id == term.academic_year_id,
            ClassPlacement.class_section_id == assessment.class_section_id,
            ClassPlacement.start_date <= assessment.assessment_date,
            or_(
                ClassPlacement.end_date.is_(None),
                ClassPlacement.end_date >= assessment.assessment_date,
            ),
        )
    )
    rows = await db.execute(statement)
    return set(rows.scalars())


async def list_results(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[dict[str, Any]], int]:
    await get_assessment(db, assessment_id)

    statement = (
        select(
            ExamResult.id,
            ExamResult.assessment_id,
            ExamResult.student_id,
            Student.admission_number,
            Person.first_name,
            Person.last_name,
            ExamResult.marks_obtained,
            ExamResult.grade_snapshot,
            ExamResult.points_snapshot,
            ExamResult.remarks,
            ExamResult.entered_by,
            ExamResult.created_at,
            ExamResult.updated_at,
        )
        .join(Student, ExamResult.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(ExamResult.assessment_id == assessment_id)
        .order_by(Person.last_name, Person.first_name, Student.admission_number)
    )

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                Person.first_name,
                Person.last_name,
                Student.admission_number,
            )
        )

    total = int(
        await db.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
        or 0
    )

    if page is not None:
        statement = statement.limit(page.limit).offset(page.offset)

    rows = await db.execute(statement)
    return [dict(row) for row in rows.mappings()], total


async def bulk_enter_results(
    db: AsyncSession,
    assessment_id: uuid.UUID,
    *,
    entries: list[dict[str, Any]],
    user: User,
) -> list[dict[str, Any]]:
    assessment = await _lock_assessment(db, assessment_id)

    if assessment.operational_status != "OPEN":
        raise ConflictError("The assessment is not open for result entry.")

    if assessment.workflow_status not in ("NOT_SUBMITTED", "RETURNED"):
        raise ConflictError("The assessment is not open for result entry.")

    if not entries:
        raise BadRequestError("Add at least one result.")

    student_ids = [entry["student_id"] for entry in entries]
    if len(set(student_ids)) != len(student_ids):
        raise BadRequestError("The request contains the same student more than once.")

    for entry in entries:
        marks = entry["marks_obtained"]
        if marks < 0 or marks > assessment.maximum_marks:
            raise BadRequestError(
                "Marks must be between 0 and the maximum marks.",
            )

    term = await _get_term(db, assessment.academic_term_id)
    valid_ids = await _valid_student_ids(
        db,
        assessment=assessment,
        term=term,
        student_ids=set(student_ids),
    )
    if valid_ids != set(student_ids):
        raise BadRequestError(
            "Some students were not in this class on the assessment date.",
        )

    scale = await get_grading_scale(db, assessment.grading_scale_id)

    existing_rows = await db.execute(
        select(ExamResult).where(
            ExamResult.assessment_id == assessment_id,
            ExamResult.student_id.in_(set(student_ids)),
        )
    )
    existing_by_student = {row.student_id: row for row in existing_rows.scalars()}

    for entry in entries:
        student_id = entry["student_id"]
        marks = entry["marks_obtained"]
        remarks = _clean_text(entry.get("remarks"))
        grade, points = _grade_from_scale(scale, marks, assessment.maximum_marks)

        existing = existing_by_student.get(student_id)
        if existing is None:
            db.add(
                ExamResult(
                    assessment_id=assessment_id,
                    student_id=student_id,
                    marks_obtained=marks,
                    grade_snapshot=grade,
                    points_snapshot=points,
                    remarks=remarks,
                    entered_by=user.id,
                )
            )
            continue

        if (
            existing.marks_obtained != marks
            and assessment.workflow_status == "RETURNED"
        ):
            db.add(
                ResultRevision(
                    exam_result_id=existing.id,
                    previous_marks=existing.marks_obtained,
                    new_marks=marks,
                    previous_grade=existing.grade_snapshot,
                    new_grade=grade,
                    previous_points=existing.points_snapshot,
                    new_points=points,
                    reason="Updated after return for correction.",
                    authorized_by=user.id,
                )
            )

        existing.marks_obtained = marks
        existing.grade_snapshot = grade
        existing.points_snapshot = points
        existing.remarks = remarks
        existing.entered_by = user.id

    await db.flush()
    results, _ = await list_results(db, assessment_id)
    return results


# --- Corrections and revisions -----------------------------------------


async def get_exam_result(
    db: AsyncSession,
    result_id: uuid.UUID,
) -> ExamResult:
    result = await db.get(ExamResult, result_id)

    if result is None:
        raise NotFoundError("The exam result does not exist.")

    return result


async def _lock_exam_result(
    db: AsyncSession,
    result_id: uuid.UUID,
) -> ExamResult:
    result = await db.execute(
        select(ExamResult).where(ExamResult.id == result_id).with_for_update()
    )
    row = result.scalar_one_or_none()

    if row is None:
        raise NotFoundError("The exam result does not exist.")

    return row


async def get_result_correction(
    db: AsyncSession,
    correction_id: uuid.UUID,
) -> ResultCorrectionRequest:
    correction = await db.get(ResultCorrectionRequest, correction_id)

    if correction is None:
        raise NotFoundError("The result correction request does not exist.")

    return correction


async def _lock_result_correction(
    db: AsyncSession,
    correction_id: uuid.UUID,
) -> ResultCorrectionRequest:
    result = await db.execute(
        select(ResultCorrectionRequest)
        .where(ResultCorrectionRequest.id == correction_id)
        .with_for_update()
    )
    correction = result.scalar_one_or_none()

    if correction is None:
        raise NotFoundError("The result correction request does not exist.")

    return correction


async def list_result_corrections(
    db: AsyncSession,
    *,
    status: str | None = None,
    exam_result_id: uuid.UUID | None = None,
    assessment_id: uuid.UUID | None = None,
    requested_by: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[ResultCorrectionRequest], int]:
    statement = select(ResultCorrectionRequest)

    if assessment_id is not None:
        statement = statement.join(
            ExamResult,
            ResultCorrectionRequest.exam_result_id == ExamResult.id,
        ).where(ExamResult.assessment_id == assessment_id)

    if status is not None:
        statement = statement.where(ResultCorrectionRequest.status == status)

    if exam_result_id is not None:
        statement = statement.where(
            ResultCorrectionRequest.exam_result_id == exam_result_id
        )

    if requested_by is not None:
        statement = statement.where(
            ResultCorrectionRequest.requested_by == requested_by
        )

    if search:
        statement = statement.where(
            func.lower(ResultCorrectionRequest.reason).like(like_pattern(search))
        )

    statement = statement.order_by(ResultCorrectionRequest.created_at.desc())
    return await fetch_page(db, statement, page)


async def create_result_correction(
    db: AsyncSession,
    *,
    exam_result_id: uuid.UUID,
    proposed_marks: int,
    reason: str,
    requested_by: User,
) -> ResultCorrectionRequest:
    result = await _lock_exam_result(db, exam_result_id)
    assessment = await get_assessment(db, result.assessment_id)

    if assessment.workflow_status not in ("APPROVED", "PUBLISHED"):
        raise ConflictError(
            "Corrections are only allowed for approved or published results.",
        )

    existing = (
        await db.execute(
            select(ResultCorrectionRequest.id)
            .where(
                ResultCorrectionRequest.exam_result_id == exam_result_id,
                ResultCorrectionRequest.status == "PENDING",
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            "A correction request is already pending for this result.",
        )

    if proposed_marks < 0 or proposed_marks > assessment.maximum_marks:
        raise BadRequestError("Marks must be between 0 and the maximum marks.")

    if proposed_marks == result.marks_obtained:
        raise BadRequestError("The correction does not change the marks.")

    clean_reason = _clean_text(reason)
    if clean_reason is None:
        raise BadRequestError("The correction reason is required.")

    correction = ResultCorrectionRequest(
        exam_result_id=exam_result_id,
        requested_by=requested_by.id,
        original_marks=result.marks_obtained,
        proposed_marks=proposed_marks,
        reason=clean_reason,
        status="PENDING",
    )
    db.add(correction)
    await db.flush()
    await db.refresh(correction)
    return correction


async def review_result_correction(
    db: AsyncSession,
    correction_id: uuid.UUID,
    *,
    reviewer: User,
    approve: bool,
    review_comment: str | None,
) -> ResultCorrectionRequest:
    correction = await _lock_result_correction(db, correction_id)

    if correction.status != "PENDING":
        raise ConflictError("The correction request is already reviewed.")

    if correction.requested_by == reviewer.id:
        raise ForbiddenError(
            "A different reviewer must decide the correction request.",
        )

    now = datetime.now(UTC)
    clean_comment = _clean_text(review_comment)

    if approve:
        result = await _lock_exam_result(db, correction.exam_result_id)
        assessment = await get_assessment(db, result.assessment_id)
        scale = await get_grading_scale(db, assessment.grading_scale_id)
        new_grade, new_points = _grade_from_scale(
            scale,
            correction.proposed_marks,
            assessment.maximum_marks,
        )

        db.add(
            ResultRevision(
                exam_result_id=result.id,
                previous_marks=result.marks_obtained,
                new_marks=correction.proposed_marks,
                previous_grade=result.grade_snapshot,
                new_grade=new_grade,
                previous_points=result.points_snapshot,
                new_points=new_points,
                reason=correction.reason,
                authorized_by=reviewer.id,
            )
        )
        result.marks_obtained = correction.proposed_marks
        result.grade_snapshot = new_grade
        result.points_snapshot = new_points
        result.entered_by = reviewer.id
        correction.status = "APPROVED"
    else:
        correction.status = "REJECTED"

    correction.reviewed_by = reviewer.id
    correction.reviewed_at = now
    correction.review_comment = clean_comment
    await db.flush()
    await db.refresh(correction)
    return correction


async def list_result_revisions(
    db: AsyncSession,
    exam_result_id: uuid.UUID,
) -> list[ResultRevision]:
    await get_exam_result(db, exam_result_id)
    statement = (
        select(ResultRevision)
        .where(ResultRevision.exam_result_id == exam_result_id)
        .order_by(ResultRevision.created_at.desc())
    )
    rows = await db.execute(statement)
    return list(rows.scalars())


# --- Published reporting ------------------------------------------------


async def list_published_results(
    db: AsyncSession,
    *,
    academic_year_id: uuid.UUID | None = None,
    academic_term_id: uuid.UUID | None = None,
    class_section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    search: str | None = None,
    page: PageParams | None = None,
) -> tuple[list[dict[str, Any]], int]:
    statement = (
        select(
            ExamResult.id.label("result_id"),
            Assessment.id.label("assessment_id"),
            Assessment.academic_term_id,
            Assessment.title.label("assessment_title"),
            Assessment.assessment_type,
            Assessment.assessment_date,
            Assessment.maximum_marks,
            Assessment.class_section_id,
            ClassSection.name.label("class_section_name"),
            Assessment.subject_id,
            Subject.code.label("subject_code"),
            Subject.name.label("subject_name"),
            ExamResult.student_id,
            Student.admission_number,
            Person.first_name,
            Person.last_name,
            ExamResult.marks_obtained,
            ExamResult.grade_snapshot,
            ExamResult.points_snapshot,
            Assessment.published_at,
        )
        .join(AcademicTerm, Assessment.academic_term_id == AcademicTerm.id)
        .join(ClassSection, Assessment.class_section_id == ClassSection.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .join(ExamResult, ExamResult.assessment_id == Assessment.id)
        .join(Student, ExamResult.student_id == Student.id)
        .join(Person, Student.person_id == Person.id)
        .where(Assessment.workflow_status == "PUBLISHED")
    )

    if academic_year_id is not None:
        statement = statement.where(AcademicTerm.academic_year_id == academic_year_id)

    if academic_term_id is not None:
        statement = statement.where(Assessment.academic_term_id == academic_term_id)

    if class_section_id is not None:
        statement = statement.where(Assessment.class_section_id == class_section_id)

    if subject_id is not None:
        statement = statement.where(Assessment.subject_id == subject_id)

    if student_id is not None:
        statement = statement.where(ExamResult.student_id == student_id)

    if search:
        statement = statement.where(
            matches_any(
                like_pattern(search),
                Person.first_name,
                Person.last_name,
                Student.admission_number,
                Assessment.title,
                Subject.code,
                Subject.name,
                ClassSection.name,
            )
        )

    statement = statement.order_by(
        Person.last_name,
        Person.first_name,
        Assessment.assessment_date,
        Subject.code,
    )

    total = int(
        await db.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
        or 0
    )

    if page is not None:
        statement = statement.limit(page.limit).offset(page.offset)

    rows = await db.execute(statement)

    results: list[dict[str, Any]] = []
    for row in rows.mappings():
        item = dict(row)
        item["percentage"] = percentage_float(
            item["marks_obtained"],
            item["maximum_marks"],
        )
        results.append(item)
    return results, total


async def get_report_card(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    academic_term_id: uuid.UUID,
) -> dict[str, Any]:
    student_row = (
        (
            await db.execute(
                select(
                    Student.id,
                    Student.admission_number,
                    Person.first_name,
                    Person.last_name,
                )
                .join(Person, Student.person_id == Person.id)
                .where(Student.id == student_id)
            )
        )
        .mappings()
        .first()
    )
    if student_row is None:
        raise NotFoundError("The student does not exist.")

    await _get_term(db, academic_term_id)

    results, _ = await list_published_results(
        db,
        academic_term_id=academic_term_id,
        student_id=student_id,
    )
    total_points = sum(int(r["points_snapshot"] or 0) for r in results)
    average_percentage = (
        round(sum(float(r["percentage"]) for r in results) / len(results), 2)
        if results
        else 0.0
    )

    return {
        "student_id": student_row["id"],
        "admission_number": student_row["admission_number"],
        "first_name": student_row["first_name"],
        "last_name": student_row["last_name"],
        "academic_term_id": academic_term_id,
        "results": results,
        "total_points": total_points,
        "average_percentage": average_percentage,
    }
