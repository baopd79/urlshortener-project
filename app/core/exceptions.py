from fastapi import Request
from fastapi.responses import JSONResponse


class URLNotFoundError(Exception):
    pass


class URLExpiredError(Exception):
    pass


class CodeGenerationError(Exception):
    pass


async def url_not_found_handler(request: Request, exc: URLNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "URL not found"})


async def url_expired_handler(request: Request, exc: URLExpiredError) -> JSONResponse:
    return JSONResponse(status_code=410, content={"detail": "URL has expired"})


async def code_generation_handler(request: Request, exc: CodeGenerationError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Service temporarily unavailable"})
