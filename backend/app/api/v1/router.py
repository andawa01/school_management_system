from fastapi import APIRouter

from app.api.v1 import auth, health, mfa, password_reset, users

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(mfa.router)
api_router.include_router(password_reset.router)
api_router.include_router(users.router)
