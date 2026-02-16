"""
Application module.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.dependencies import session_scope
from app.core.exceptions import AuthenticationException
from app.core.logging import configure_logging
from app.core.openapi import OPENAPI_TAGS, build_custom_openapi
from app.core.redis_client import get_redis_client
from app.events import get_event_broker
from app.middleware.exceptions import GlobalExceptionMiddleware
from app.middleware.logging import RequestResponseLoggingMiddleware
from app.websocket.manager import get_websocket_manager


def create_app() -> FastAPI:
    """
    Create app.

    Returns:
        FastAPI: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> create_app(...)
    """
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        openapi_tags=OPENAPI_TAGS,
        swagger_ui_parameters={
            "persistAuthorization": True,
            "tryItOutEnabled": True,
            "displayRequestDuration": True,
            "docExpansion": "none",
            "filter": True,
        },
    )
    app.add_middleware(GlobalExceptionMiddleware)
    app.add_middleware(RequestResponseLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins_list,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )
    app.include_router(api_router, prefix="/api/v1")
    app.openapi = lambda: build_custom_openapi(app)  # type: ignore[method-assign]

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    ws_manager = get_websocket_manager()
    event_broker = get_event_broker()

    @app.on_event("startup")
    async def startup_websocket_manager() -> None:
        await ws_manager.startup()
        await event_broker.startup()

    @app.on_event("shutdown")
    async def shutdown_websocket_manager() -> None:
        await event_broker.shutdown()
        await ws_manager.shutdown()

    @app.get("/health", tags=["health"])
    async def health_check() -> dict:
        db_ok = False
        redis_ok = False
        db_error = None
        redis_error = None

        try:
            with session_scope() as session:
                session.execute(text("SELECT 1"))
            db_ok = True
        except Exception as exc:
            db_error = str(exc)

        try:
            redis_client = get_redis_client()
            redis_ok = bool(redis_client.ping())
        except Exception as exc:
            redis_error = str(exc)

        overall_status = "ok" if db_ok and redis_ok else "degraded"
        return {
            "status": overall_status,
            "checks": {
                "database": {"ok": db_ok, "error": db_error},
                "redis": {"ok": redis_ok, "error": redis_error},
                "environment": {
                    "ok": True,
                    "app_env": settings.environment.value,
                    "database_url_loaded": bool(settings.database_url),
                    "redis_url_loaded": bool(settings.redis_url),
                    "jwt_loaded": bool(settings.jwt_secret and settings.jwt_algorithm),
                },
            },
        }

    @app.get("/_test/auth-401", tags=["test"])
    async def test_auth_401() -> dict:
        raise AuthenticationException(message="Invalid credentials")

    @app.get("/_test/validation", tags=["test"])
    async def test_validation(value: int) -> dict[str, int]:
        return {"value": value}

    return app


app = create_app()
