"""Read access to the append-only audit log."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.models.security import AuditLog
from app.schemas.audit import AuditLogResponse

router = APIRouter(prefix="/audit-logs", tags=["audit"])

ReadAudit = Annotated[AuthContext, Depends(require_permission("audit.read"))]


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    context: ReadAudit,
    db: Annotated[AsyncSession, Depends(get_db)],
    action: str | None = None,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    actor_user_id: UUID | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AuditLogResponse]:
    """List audit rows, newest first. Needs `audit.read`."""

    statement = (
        select(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    )

    if action is not None:
        statement = statement.where(AuditLog.action == action)

    if entity_type is not None:
        statement = statement.where(AuditLog.entity_type == entity_type)

    if entity_id is not None:
        statement = statement.where(AuditLog.entity_id == entity_id)

    if actor_user_id is not None:
        statement = statement.where(AuditLog.actor_user_id == actor_user_id)

    if created_from is not None:
        statement = statement.where(AuditLog.created_at >= created_from)

    if created_to is not None:
        statement = statement.where(AuditLog.created_at <= created_to)

    rows = (await db.execute(statement)).scalars()

    return [
        AuditLogResponse(
            id=row.id,
            actor_user_id=row.actor_user_id,
            actor_type=row.actor_type,
            actor_source=row.actor_source,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            before_data=row.before_data,
            after_data=row.after_data,
            ip_address=str(row.ip_address) if row.ip_address is not None else None,
            user_agent=row.user_agent,
            created_at=row.created_at,
        )
        for row in rows
    ]
