from fastapi import APIRouter

from app.api.v1 import (
    audit_logs,
    auth,
    health,
    mfa,
    password_reset,
    settings,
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
