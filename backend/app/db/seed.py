"""Seed data for the five Version 1 roles and their permissions.

The seed is idempotent. Run it as often as needed.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import (
    Permission,
    Role,
    RolePermission,
)

ROLE_SEEDS: dict[str, str] = {
    "SCHOOL_ADMIN": "Overall school administration",
    "HEAD_TEACHER": "Academic oversight",
    "TEACHER": "Assigned classes, attendance and academic duties",
    "ACCOUNTANT": "Financial operations",
    "RECEPTIONIST": "Admissions and permitted student and guardian records",
}

PERMISSION_SEEDS: dict[str, str] = {
    "students.read": "View student records",
    "students.create": "Create student records",
    "students.update": "Update student records",
    "students.archive": "Archive student records",
    "enrollments.read": "View enrollments, placements and rosters",
    "enrollments.manage": "Enroll students and manage placements",
    "enrollments.promote": "Propose and review promotion decisions",
    "timetable.read": "View timetables",
    "timetable.manage": "Manage subject assignments and timetable slots",
    "attendance.read": "View attendance",
    "attendance.mark": "Mark attendance",
    "attendance.submit": "Submit attendance",
    "attendance.correct.request": "Request an attendance correction",
    "attendance.correct.approve": "Approve an attendance correction",
    "assessments.create": "Create assessments",
    "results.enter": "Enter marks",
    "results.submit": "Submit results",
    "results.review": "Review results",
    "results.publish": "Publish results",
    "results.correct.request": "Request a result correction",
    "results.correct.approve": "Approve a result correction",
    "finance.read": "View financial records",
    "finance.fees.manage": "Manage fee structures",
    "finance.invoice.create": "Create invoices",
    "finance.payment.record": "Record payments",
    "finance.payment.allocate": "Allocate payments",
    "finance.refund.request": "Request refunds",
    "finance.refund.approve": "Approve refunds",
    "finance.reversal.approve": "Approve payment reversals",
    "reports.academic.read": "View academic reports",
    "reports.financial.read": "View financial reports",
    "reports.export": "Export reports",
    "staff.manage": "Manage staff records",
    "users.manage": "Manage user accounts",
    "settings.manage": "Manage school and system settings",
    "audit.read": "View audit logs",
}

_ROLE_PERMISSION_CODES: dict[str, set[str]] = {
    "SCHOOL_ADMIN": set(PERMISSION_SEEDS),
    "HEAD_TEACHER": {
        "students.read",
        "enrollments.read",
        "enrollments.promote",
        "timetable.read",
        "timetable.manage",
        "attendance.read",
        "attendance.correct.approve",
        "assessments.create",
        "results.review",
        "results.correct.approve",
        "reports.academic.read",
        "reports.export",
    },
    "TEACHER": {
        "students.read",
        "enrollments.read",
        "timetable.read",
        "attendance.read",
        "attendance.mark",
        "attendance.submit",
        "attendance.correct.request",
        "assessments.create",
        "results.enter",
        "results.submit",
        "results.correct.request",
    },
    "ACCOUNTANT": {
        "students.read",
        "finance.read",
        "finance.fees.manage",
        "finance.invoice.create",
        "finance.payment.record",
        "finance.payment.allocate",
        "finance.refund.request",
        "finance.refund.approve",
        "finance.reversal.approve",
        "reports.financial.read",
        "reports.export",
    },
    "RECEPTIONIST": {
        "students.read",
        "students.create",
        "students.update",
        "students.archive",
        "enrollments.read",
        "enrollments.manage",
    },
}


async def seed_identity(db: AsyncSession) -> None:
    """Insert missing roles, permissions and their links.

    The caller commits the transaction.
    """

    roles = {role.name: role for role in (await db.execute(select(Role))).scalars()}

    for name, description in ROLE_SEEDS.items():
        if name not in roles:
            role = Role(name=name, description=description)
            db.add(role)
            roles[name] = role

    permissions = {
        permission.code: permission
        for permission in (await db.execute(select(Permission))).scalars()
    }

    for code, description in PERMISSION_SEEDS.items():
        if code not in permissions:
            permission = Permission(code=code, description=description)
            db.add(permission)
            permissions[code] = permission

    await db.flush()

    existing_links = {
        (link.role_id, link.permission_id)
        for link in (await db.execute(select(RolePermission))).scalars()
    }

    for role_name, codes in _ROLE_PERMISSION_CODES.items():
        role = roles[role_name]
        for code in codes:
            permission = permissions[code]
            if (role.id, permission.id) not in existing_links:
                db.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                    )
                )
                existing_links.add((role.id, permission.id))

    await db.flush()
