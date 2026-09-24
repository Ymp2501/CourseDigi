"""Every error leaves the API as JSON {code, message} with a web `ApiErrorCode`."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..recommender import RecommendationError

log = logging.getLogger("coursedigi.api")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str | None = None):
        self.status, self.code, self.message = status, code, message or code


def _body(code: str, message: str | None) -> dict:
    return {"code": code, "message": message} if message else {"code": code}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_req: Request, exc: ApiError):
        return JSONResponse(_body(exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(RecommendationError)
    async def _rec(_req: Request, exc: RecommendationError):
        return JSONResponse(_body("validation", str(exc)), status_code=422)

    @app.exception_handler(RequestValidationError)
    async def _validation(_req: Request, exc: RequestValidationError):
        errs = exc.errors()
        msg = "; ".join(f"{'.'.join(str(p) for p in e.get('loc', ())[1:])}: {e.get('msg')}" for e in errs[:5])
        return JSONResponse(_body("validation", msg or "invalid request"), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_req: Request, exc: StarletteHTTPException):
        code = {401: "unauthorized", 404: "not_found", 400: "validation", 422: "validation"}.get(exc.status_code, "server")
        return JSONResponse(_body(code, str(exc.detail) if exc.detail else None), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled(_req: Request, exc: Exception):
        log.exception("unhandled error: %s", exc)
        return JSONResponse(_body("server", "internal error"), status_code=500)
