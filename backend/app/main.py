"""Builds the FastAPI app. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import Settings, load_settings
from .db import initialize
from .errors import AppError
from .providers.base import Provider
from .providers.fake import FakeProvider
from .routes import assistant, attention, inbox, tasks
from .schemas import Health
from .workspace import Ws

LOCAL_HOSTS = ["127.0.0.1", "localhost"]
# 5173 is the Vite dev server; 8000 is FastAPI's own /docs page.
ALLOWED_ORIGINS = {f"http://{host}:{port}" for host in LOCAL_HOSTS for port in (5173, 8000)}


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def build_provider(settings: Settings) -> Provider:
    if settings.provider == "claude":
        from .providers.claude_agent import ClaudeAgentProvider

        return ClaudeAgentProvider(settings)
    return FakeProvider()


def create_app(
    settings: Settings | None = None,
    provider: Provider | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> FastAPI:
    app = FastAPI(title="Relay")
    app.state.settings = settings or load_settings()
    app.state.provider = provider or build_provider(app.state.settings)
    app.state.clock = clock
    initialize(app.state.settings.db_path)

    @app.middleware("http")
    async def protect_mutations(request: Request, call_next):
        """Stops another website open in the same browser from changing local data."""
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin is not None and origin not in ALLOWED_ORIGINS:
                return error_response(403, "bad_origin", "Requests from this site are blocked.")
            content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if content_type != "application/json":
                return error_response(415, "json_required", "Send JSON.")
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

    @app.exception_handler(AppError)
    def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        return error_response(error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        field = str(first["loc"][-1]).replace("_", " ")
        message = first["msg"].removeprefix("Value error, ")
        return error_response(422, "invalid_input", f"{field}: {message}")

    @app.get("/api/health")
    def health(ws: Ws) -> Health:
        ws.conn.execute("SELECT 1 FROM sources LIMIT 1")
        return Health(
            status="ok", message="Relay API is running", provider=ws.provider.name,
            provider_is_ai=ws.provider.is_ai, database="ok",
        )

    app.include_router(inbox.router)
    app.include_router(tasks.router)
    app.include_router(attention.router)
    app.include_router(assistant.router)
    return app
