import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

PROBLEM_JSON = "application/problem+json"


class AppError(Exception):
    """Base class for errors that the API reports to the client."""

    status_code: int = 500
    title: str = "Internal Server Error"
    type_url: str = "about:blank"

    def __init__(self, detail: str, *, headers: dict[str, str] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.headers = headers


class BadRequestError(AppError):
    status_code = 400
    title = "Bad Request"


class UnauthorizedError(AppError):
    status_code = 401
    title = "Unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    title = "Forbidden"


class NotFoundError(AppError):
    status_code = 404
    title = "Not Found"


class ConflictError(AppError):
    status_code = 409
    title = "Conflict"


class TooManyRequestsError(AppError):
    status_code = 429
    title = "Too Many Requests"


class ServiceUnavailableError(AppError):
    status_code = 503
    title = "Service Unavailable"


def _problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    type_url: str = "about:blank",
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "type": type_url,
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": request.url.path,
    }
    return JSONResponse(
        status_code=status_code,
        content=body,
        media_type=PROBLEM_JSON,
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Report every error in RFC 9457 Problem Details format."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.exception("application_error", extra={"path": request.url.path})
        return _problem_response(
            request,
            status_code=exc.status_code,
            title=exc.title,
            detail=exc.detail,
            type_url=exc.type_url,
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _problem_response(
            request,
            status_code=exc.status_code,
            title=str(exc.detail),
            detail=str(exc.detail),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "type": "about:blank",
                "title": "Unprocessable Entity",
                "status": 422,
                "detail": "Request validation failed.",
                "instance": request.url.path,
                "errors": jsonable_encoder(exc.errors()),
            },
            media_type=PROBLEM_JSON,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_exception",
            extra={"path": request.url.path, "method": request.method},
        )
        return _problem_response(
            request,
            status_code=500,
            title="Internal Server Error",
            detail="An unexpected error occurred.",
        )
