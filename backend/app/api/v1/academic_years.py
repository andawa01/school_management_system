"""Academic years and their terms."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, CurrentAuth, require_permission
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.pagination import Page, set_total_header
from app.schemas.academics import (
    AcademicTermCreate,
    AcademicTermResponse,
    AcademicTermUpdate,
    AcademicYearCreate,
    AcademicYearResponse,
    AcademicYearUpdate,
)
from app.services import academics_service, audit_service

router = APIRouter(prefix="/academic-years", tags=["academics"])

ManageAcademics = Annotated[
    AuthContext,
    Depends(require_permission("settings.manage")),
]


def _details(request: Request) -> tuple[str | None, str | None]:
    return (
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )


@router.get("", response_model=list[AcademicYearResponse])
async def list_years(
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[AcademicYearResponse]:
    """List the academic years, newest first. Search by name."""

    rows, total = await academics_service.list_academic_years(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [AcademicYearResponse.model_validate(row) for row in rows]


@router.post(
    "",
    response_model=AcademicYearResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_year(
    payload: AcademicYearCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicYearResponse:
    """Create an academic year. Setting it current clears the old one."""

    ip_address, user_agent = _details(request)

    year = await academics_service.create_academic_year(
        db,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        is_current=payload.is_current,
    )

    await db.refresh(year)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_YEAR,
        verb="created",
        entity_id=year.id,
        after=academics_service.snapshot(year),
    )

    await db.commit()

    return AcademicYearResponse.model_validate(year)


@router.get("/{year_id}", response_model=AcademicYearResponse)
async def read_year(
    year_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicYearResponse:
    """Read one academic year."""

    year = await academics_service.get_academic_year(db, year_id)
    return AcademicYearResponse.model_validate(year)


@router.patch("/{year_id}", response_model=AcademicYearResponse)
async def update_year(
    year_id: UUID,
    payload: AcademicYearUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicYearResponse:
    """Update an academic year. Use this to set the current year."""

    ip_address, user_agent = _details(request)
    year = await academics_service.get_academic_year(db, year_id)
    before = academics_service.snapshot(year)

    year = await academics_service.update_academic_year(
        db,
        year_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(year)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_YEAR,
        verb="updated",
        entity_id=year.id,
        before=before,
        after=academics_service.snapshot(year),
    )

    await db.commit()

    return AcademicYearResponse.model_validate(year)


@router.delete("/{year_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_year(
    year_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete an academic year that has no terms."""

    ip_address, user_agent = _details(request)
    year = await academics_service.get_academic_year(db, year_id)
    before = academics_service.snapshot(year)
    await db.refresh(year)

    await academics_service.delete_academic_year(db, year_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_YEAR,
        verb="deleted",
        entity_id=year_id,
        before=before,
    )

    await db.commit()


@router.get("/{year_id}/terms", response_model=list[AcademicTermResponse])
async def list_year_terms(
    year_id: UUID,
    context: CurrentAuth,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[AcademicTermResponse]:
    """List the terms of one academic year, in order. Search by name."""

    rows, total = await academics_service.list_terms(
        db,
        year_id,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [AcademicTermResponse.model_validate(row) for row in rows]


@router.post(
    "/{year_id}/terms",
    response_model=AcademicTermResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_year_term(
    year_id: UUID,
    payload: AcademicTermCreate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicTermResponse:
    """Add a term. Dates must stay inside the year and must not overlap."""

    ip_address, user_agent = _details(request)

    term = await academics_service.create_term(
        db,
        year_id,
        term_number=payload.term_number,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
    )

    await db.refresh(term)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_TERM,
        verb="created",
        entity_id=term.id,
        after=academics_service.snapshot(term),
    )

    await db.commit()

    return AcademicTermResponse.model_validate(term)


@router.patch(
    "/{year_id}/terms/{term_id}",
    response_model=AcademicTermResponse,
)
async def update_year_term(
    year_id: UUID,
    term_id: UUID,
    payload: AcademicTermUpdate,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AcademicTermResponse:
    """Update a term of one academic year."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_term(db, term_id)

    if existing.academic_year_id != year_id:
        raise NotFoundError("The academic term does not exist in this year.")

    before = academics_service.snapshot(existing)

    term = await academics_service.update_term(
        db,
        term_id,
        **payload.model_dump(exclude_unset=True),
    )
    await db.refresh(term)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_TERM,
        verb="updated",
        entity_id=term.id,
        before=before,
        after=academics_service.snapshot(term),
    )

    await db.commit()

    return AcademicTermResponse.model_validate(term)


@router.delete(
    "/{year_id}/terms/{term_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_year_term(
    year_id: UUID,
    term_id: UUID,
    request: Request,
    context: ManageAcademics,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a term of one academic year."""

    ip_address, user_agent = _details(request)
    existing = await academics_service.get_term(db, term_id)

    if existing.academic_year_id != year_id:
        raise NotFoundError("The academic term does not exist in this year.")

    before = academics_service.snapshot(existing)
    await db.refresh(existing)

    await academics_service.delete_term(db, term_id)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_ACADEMIC_TERM,
        verb="deleted",
        entity_id=term_id,
        before=before,
    )

    await db.commit()
