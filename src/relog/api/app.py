"""FastAPI application factory and instance for Relog REST API."""

from fastapi import FastAPI

from relog import __version__
from relog.api.routes import router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title="Relog Diagnostic Readiness API",
        description=(
            "REST API for statically auditing Python repositories, inspecting error "
            "observability gaps, and generating safe, reviewable LibCST instrumentation patches."
        ),
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    application.include_router(router)
    return application


app = create_app()

