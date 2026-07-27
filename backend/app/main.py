from contextlib import asynccontextmanager
from time import monotonic

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from .api.auth_routes import router as auth_router
from .api.chat_routes import router as chat_router
from .api.preset_routes import router as preset_router
from .api.settings_routes import router as settings_router
from .cache import create_redis_client
from .checkpoints import checkpoint_saver
from .config import get_settings
from .errors import (
    APIError,
    api_error_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from .middleware import RequestSecurityMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.started_at = monotonic()
    app.state.redis = create_redis_client()
    async with checkpoint_saver() as saver:
        app.state.checkpointer = saver
        try:
            yield
        finally:
            await app.state.redis.aclose()


settings = get_settings()
app = FastAPI(title="DS酱 Agent API", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(APIError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.add_middleware(RequestSecurityMiddleware)
app.include_router(auth_router)
app.include_router(settings_router)
app.include_router(chat_router)
app.include_router(preset_router)


@app.get("/health")
async def health() -> dict[str, object]:
    checks: dict[str, str] = {"api": "ok"}

    try:
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import create_async_engine

        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        await engine.dispose()
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "unavailable"

    try:
        from redis.asyncio import from_url

        redis = from_url(settings.redis_url)
        await redis.ping()
        await redis.aclose()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "unavailable"

    healthy = all(value == "ok" for value in checks.values())
    return {"status": "ok" if healthy else "degraded", "checks": checks}


@app.get("/api/health")
async def api_health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/tools/ping")
async def tools_ping() -> dict[str, str]:
    """A network-free placeholder used by the frontend smoke test."""
    return {
        "tool": "ready",
        "message": "External tools are enabled after deployment configuration.",
    }
