"""Departments and staff records."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.pagination import Page, set_total_header
from app.schemas.staff import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    StaffCreate,
    StaffResponse,
    StaffUpdate,
)
from app.services import audit_service, staff_service

departments_router = APIRouter(prefix="/departments", tags=["staff"])
staff_router = APIRouter(prefix="/staff", tags=["staff"])

ManageStaff = Annotated[AuthContext, Depends(require_permission("staff.manage"))]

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


# --- Departments -------------------------------------------------------


@departments_router.get("", response_model=list[DepartmentResponse])
async def list_departments(
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    search: str | None = Query(default=None),
) -> list[DepartmentResponse]:
    """List departments by name. Search by name or description."""

    rows, total = await staff_service.list_departments(
        db,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [DepartmentResponse.model_validate(row) for row in rows]


@departments_router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_department(
    payload: DepartmentCreate,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DepartmentResponse:
    """Create a department."""

    ip_address, user_agent = _details(request)

    department = await staff_service.create_department(
        db,
        name=payload.name,
        description=payload.description,
        is_active=payload.is_active,
    )

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_DEPARTMENT,
        verb="created",
        entity_id=department.id,
        after=staff_service.department_snapshot(department),
    )

    await db.commit()

    return DepartmentResponse.model_validate(department)


@departments_router.get("/{department_id}", response_model=DepartmentResponse)
async def read_department(
    department_id: UUID,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DepartmentResponse:
    """Read one department."""

    department = await staff_service.get_department(db, department_id)
    return DepartmentResponse.model_validate(department)


@departments_router.patch("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DepartmentResponse:
    """Update a department."""

    ip_address, user_agent = _details(request)
    existing = await staff_service.get_department(db, department_id)
    before = staff_service.department_snapshot(existing)

    data = payload.model_dump(exclude_unset=True)

    department = await staff_service.update_department(
        db,
        department_id,
        name=data.get("name"),
        description=data.get("description"),
        description_set="description" in data,
        is_active=data.get("is_active"),
    )
    await db.refresh(department)

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_DEPARTMENT,
        verb="updated",
        entity_id=department.id,
        before=before,
        after=staff_service.department_snapshot(department),
    )

    await db.commit()

    return DepartmentResponse.model_validate(department)


# --- Staff -------------------------------------------------------------


@staff_router.get("", response_model=list[StaffResponse])
async def list_staff(
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
    page: Page,
    department_id: UUID | None = None,
    employment_status: str | None = None,
    search: str | None = Query(default=None),
) -> list[StaffResponse]:
    """List staff. Filter by department or status, and search by name or number."""

    rows, total = await staff_service.list_staff(
        db,
        department_id=department_id,
        employment_status=employment_status,
        search=search,
        page=page,
    )
    set_total_header(response, total)
    return [StaffResponse.model_validate(row) for row in rows]


@staff_router.post(
    "",
    response_model=StaffResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_staff(
    payload: StaffCreate,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffResponse:
    """Create a person and a staff record. No login account is created."""

    ip_address, user_agent = _details(request)
    data = payload.model_dump()
    person_fields = {key: data[key] for key in PERSON_FIELDS}

    staff = await staff_service.create_staff(
        db,
        person_fields=person_fields,
        employee_number=data["employee_number"],
        department_id=data["department_id"],
        job_title=data["job_title"],
        employment_type=data["employment_type"],
        employment_status=data["employment_status"],
        hire_date=data["hire_date"],
    )
    await db.refresh(staff, ["department"])

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STAFF,
        verb="created",
        entity_id=staff.id,
        after=staff_service.staff_snapshot(staff),
    )

    await db.commit()

    return StaffResponse.model_validate(staff)


@staff_router.get("/{staff_id}", response_model=StaffResponse)
async def read_staff(
    staff_id: UUID,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffResponse:
    """Read one staff record."""

    staff = await staff_service.get_staff(db, staff_id)
    return StaffResponse.model_validate(staff)


@staff_router.patch("/{staff_id}", response_model=StaffResponse)
async def update_staff(
    staff_id: UUID,
    payload: StaffUpdate,
    request: Request,
    context: ManageStaff,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffResponse:
    """Update a staff record and the linked person."""

    ip_address, user_agent = _details(request)
    existing = await staff_service.get_staff(db, staff_id)
    before = staff_service.staff_snapshot(existing)

    data = payload.model_dump(exclude_unset=True)
    person_fields = {key: data[key] for key in PERSON_FIELDS if key in data}

    staff = await staff_service.update_staff(
        db,
        staff_id,
        person_fields=person_fields,
        department_id=data.get("department_id"),
        department_set="department_id" in data,
        job_title=data.get("job_title"),
        employment_type=data.get("employment_type"),
        employment_status=data.get("employment_status"),
        hire_date=data.get("hire_date"),
    )
    await db.refresh(staff)
    await db.refresh(staff, ["department"])

    await audit_service.record_structure_change(
        db,
        actor=context.user,
        ip_address=ip_address,
        user_agent=user_agent,
        entity_type=audit_service.ENTITY_STAFF,
        verb="updated",
        entity_id=staff.id,
        before=before,
        after=staff_service.staff_snapshot(staff),
    )

    await db.commit()

    return StaffResponse.model_validate(staff)
