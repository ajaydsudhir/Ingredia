import os
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

from ingredia.api.chat import router as chat_router
from ingredia.api.ingredients import router as ingredients_router
from ingredia.api.sessions import router as sessions_router
from ingredia.db.engine import database_url, make_engine
from ingredia.logging_setup import configure_logging
from ingredia.observability import metrics_response, observe_request
from ingredia.ratelimit import FixedWindowLimiter
from ingredia.services import Services

REQUEST_ID_HEADER = "X-Request-ID"
DEFAULT_CORS_ORIGINS = "http://localhost:5173"
# Requests per minute per client IP. Chat and detection call paid model APIs, so they are tight.
DEFAULT_RATE_LIMITS = {"parse": 30, "detect": 10, "chat": 20}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    # This API returns JSON and never needs to load anything, so block all of it.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


def _cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS") or DEFAULT_CORS_ORIGINS
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _error_body(
    request: Request, code: str, message: str, details: object = None
) -> dict[str, object]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": getattr(request.state, "request_id", None),
        }
    }


def create_app(
    log_level: str = "INFO",
    db_url: str | None = None,
    services: Services | None = None,
    rate_limits: dict[str, int] | None = None,
) -> FastAPI:
    configure_logging(log_level)
    app = FastAPI(title="Ingredia API", version="0.1.0")
    engine = make_engine(db_url or database_url())
    app.state.engine = engine
    app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    # Built from settings on first ingredient request when not injected (keeps create_app keyless).
    app.state.services = services
    app.state.limiters = {
        bucket: FixedWindowLimiter(limit)
        for bucket, limit in {**DEFAULT_RATE_LIMITS, **(rate_limits or {})}.items()
    }
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )

    app.middleware("http")(observe_request)

    @app.middleware("http")
    async def add_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = f"http_{exc.status_code}"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(request, code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_body(
                request,
                "validation_error",
                "Request validation failed",
                jsonable_encoder(exc.errors()),
            ),
        )

    app.include_router(sessions_router)
    app.include_router(ingredients_router)
    app.include_router(chat_router)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return metrics_response()

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    def readyz() -> JSONResponse:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return JSONResponse(content={"status": "ok"})

    return app
