"""CodeMind API entry point.

Run locally with:
    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.health import router as health_router
from app.api.repositories import router as repositories_router
from app.core.config import get_settings
from app.services.errors import AnalysisError


def create_app() -> FastAPI:
    """Build and configure the FastAPI application (app factory pattern)."""
    settings = get_settings()

    app = FastAPI(
        title="CodeMind API",
        description=(
            "Repository intelligence: deterministic structural analysis of "
            "JavaScript/TypeScript GitHub repositories."
        ),
        version="0.1.0",
    )

    # The browser (Next.js on :3000) is a different origin than this API
    # (:8000), so browsers require explicit CORS permission. Local dev only;
    # origins come from the CORS_ORIGINS env var.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.exception_handler(AnalysisError)
    async def analysis_error_handler(_request: Request, exc: AnalysisError) -> JSONResponse:
        """Render pipeline failures as {"code": ..., "message": ...}."""
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    app.include_router(health_router)
    app.include_router(repositories_router)
    return app


app = create_app()
