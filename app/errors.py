import logging
import re
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("fraud_api")

TRACE_HEADER = "X-Request-ID"
_TRACE_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_LOCATIONS = {"body", "query", "path", "header"}
_HTTP_CODES = {
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
}


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, details: list[dict] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or []


class InvalidRequestError(AppError):
    status_code = 422
    code = "validation_error"


class AuthenticationError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", None) or uuid.uuid4().hex


def error_response(
    request: Request, status_code: int, code: str, message: str, details: list[dict] | None = None
) -> JSONResponse:
    trace_id = _trace_id(request)
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
                "trace_id": trace_id,
            }
        },
        headers={TRACE_HEADER: trace_id},
    )


async def add_trace_id(request: Request, call_next):
    incoming = request.headers.get(TRACE_HEADER, "")
    request.state.trace_id = incoming if _TRACE_PATTERN.match(incoming) else uuid.uuid4().hex
    response = await call_next(request)
    response.headers[TRACE_HEADER] = request.state.trace_id
    return response


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return error_response(request, exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = [
            {
                "field": ".".join(str(part) for part in err["loc"] if part not in _LOCATIONS),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        return error_response(
            request, 422, "validation_error", "The request is not valid.", details
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        return error_response(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error, trace_id=%s", _trace_id(request))
        return error_response(request, 500, "internal_error", "Something went wrong on our side.")
