from fastapi import APIRouter

from app.api.v1 import (
    academic_catalog,
    academic_years,
    assessments,
    attendance,
    audit_logs,
    auth,
    documents,
    enrollment,
    finance,
    guardians,
    health,
    mfa,
    password_reset,
    settings,
    staff,
    students,
    timetable,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(mfa.router)
api_router.include_router(password_reset.router)
api_router.include_router(users.router)
api_router.include_router(audit_logs.router)
api_router.include_router(settings.router)
api_router.include_router(academic_years.router)
api_router.include_router(academic_catalog.grade_levels_router)
api_router.include_router(academic_catalog.class_sections_router)
api_router.include_router(academic_catalog.subjects_router)
api_router.include_router(academic_catalog.rooms_router)
api_router.include_router(students.router)
api_router.include_router(guardians.guardians_router)
api_router.include_router(guardians.links_router)
api_router.include_router(staff.departments_router)
api_router.include_router(staff.staff_router)
api_router.include_router(documents.student_docs_router)
api_router.include_router(documents.staff_docs_router)
api_router.include_router(enrollment.enrollments_router)
api_router.include_router(enrollment.class_roster_router)
api_router.include_router(enrollment.class_teachers_router)
api_router.include_router(enrollment.promotions_router)
api_router.include_router(timetable.router)
api_router.include_router(attendance.router)
api_router.include_router(assessments.grading_scales_router)
api_router.include_router(assessments.assessments_router)
api_router.include_router(assessments.results_router)
api_router.include_router(finance.fee_categories_router)
api_router.include_router(finance.fee_structures_router)
api_router.include_router(finance.fee_discounts_router)
api_router.include_router(finance.invoices_router)
api_router.include_router(finance.payment_methods_router)
api_router.include_router(finance.payments_router)
