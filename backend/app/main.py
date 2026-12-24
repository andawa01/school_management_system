"""Application entry point and factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware import CSRFMiddleware, RequestContextMiddleware
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info(
        "application_startup",
        extra={"environment": settings.APP_ENV, "debug": settings.DEBUG},
    )
    yield
    logger.info("application_shutdown")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""

    setup_logging(settings.LOG_LEVEL)

    application = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    # Middleware order is reversed at runtime: CORS is outermost, then
    # request logging/headers, then CSRF. CORS must wrap the others so
    # that rejection responses still get CORS headers.
    application.add_middleware(CSRFMiddleware)
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        # The client reads the total row count for paged lists.
        expose_headers=["X-Total-Count"],
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @application.get("/", tags=["meta"])
    async def root() -> dict[str, str]:
        """Basic information about the API, for a quick check in a browser."""

        return {
            "status": "ok",
            "application": settings.APP_NAME,
            "environment": settings.APP_ENV,
            "docs": "/docs",
            "openapi": "/openapi.json",
            "health": "/health",
            "api": settings.API_V1_PREFIX,
        }

    @application.get("/health", tags=["health"])
    async def liveness() -> dict[str, str]:
        """Report that the process is running. Does not touch the database."""

        return {
            "status": "ok",
            "application": settings.APP_NAME,
            "environment": settings.APP_ENV,
        }

    return application


app = create_app()
