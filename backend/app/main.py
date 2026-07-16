"""FastAPI application factory and entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app import __version__
from app.api import root_router, API_PREFIX
from app.core.config import Settings, get_settings
from app.core.container import Container
from app.core.error_handlers import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import AccessLogMiddleware, RequestContextMiddleware

logger = get_logger(__name__)


def _build_lifespan(settings: Settings):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings)
        container = Container()
        container.config.from_pydantic(settings)
        app.state.container = container
        app.state.settings = settings
        logger.info("application.startup", env=settings.app_env, version=__version__)
        try:
            yield
        finally:
            logger.info("application.shutdown")
            # Dispose singletons that hold sockets/pools.
            try:
                db = container.database()
                await db.dispose()
            except Exception:  # noqa: BLE001
                logger.warning("shutdown.database.dispose_failed", exc_info=True)

    return lifespan


def _configure_middleware(app: FastAPI, settings: Settings) -> None:
    # Order matters: outermost is added last.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Response-Time-ms"],
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory."""
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.app_debug,
        lifespan=_build_lifespan(settings),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    _configure_middleware(app, settings)
    register_exception_handlers(app)

    app.include_router(root_router, prefix=API_PREFIX)
    return app


app = create_app()
