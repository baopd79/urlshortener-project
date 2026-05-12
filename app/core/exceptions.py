from fastapi import Request
from fastapi.responses import JSONResponse


# ---------- Base ----------

class AppException(Exception):  # noqa: N818
    """Base exception cho tất cả domain errors.
    Subclass chỉ cần khai báo code, http_status, default_message — không override __init__.
    """

    code: str = "INTERNAL_ERROR"
    http_status: int = 500
    default_message: str = "An unexpected error occurred"

    def __init__(self, message: str | None = None, details: dict | None = None) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


# ---------- Domain exceptions ----------

class URLNotFoundError(AppException):
    code = "URL_NOT_FOUND"
    http_status = 404
    default_message = "URL not found"


class URLExpiredError(AppException):
    code = "URL_EXPIRED"
    http_status = 410
    default_message = "URL has expired"


class CodeGenerationError(AppException):
    code = "CODE_GENERATION_FAILED"
    http_status = 503
    default_message = "Service temporarily unavailable"


# ---------- Single handler ----------

async def app_exception_handler(_request: Request, exc: AppException) -> JSONResponse:
    content: dict = {"error": exc.code, "detail": exc.message}
    if exc.details:
        content["details"] = exc.details
    return JSONResponse(status_code=exc.http_status, content=content)
