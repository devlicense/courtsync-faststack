"""Global error handlers — coerce errors into the `{success, message}` envelope
that the frontend expects, matching the Express `errorHandler` middleware."""

import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import settings


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def _http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "message": exc.detail},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _starlette_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "message": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Pick the first error's message for a short human-readable string;
        # full details remain available under `errors`.
        first = exc.errors()[0] if exc.errors() else {}
        msg = first.get("msg", "Validation error")
        loc = ".".join(str(x) for x in first.get("loc", []))
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "message": f"{loc}: {msg}" if loc else msg,
                "errors": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        traceback.print_exc()
        payload: dict = {"success": False, "message": "Something went wrong"}
        if settings.node_env == "development":
            payload["stack"] = traceback.format_exc()
        return JSONResponse(status_code=500, content=payload)
