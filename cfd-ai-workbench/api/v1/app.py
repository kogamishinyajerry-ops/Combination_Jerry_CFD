"""
AI-CFD Workbench — FastAPI Application Factory.

Serves:
    - Copilot REST API at /api/v1/copilot/
    - Static files for the Copilot Web UI at /
    - Health check at /health
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title="AI-CFD Workbench",
        description="Governance-first AI-CFD Copilot — Phase 1 Postprocess",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    # ── CORS ────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── API Routes ──────────────────────────────────────────
    from api.v1.copilot.routes import router as copilot_router
    app.include_router(copilot_router, prefix="/api/v1")

    # ── Health Check ────────────────────────────────────────
    @app.get("/health")
    async def health():
        return {
            "status": "healthy",
            "service": "ai-cfd-workbench",
            "phase": "P1-S4",
            "version": "0.1.0",
        }

    # ── Static Files (Copilot Web UI) ──────────────────────
    web_dir = Path(__file__).resolve().parent.parent.parent / "web" / "copilot"
    if web_dir.exists():
        app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")

        @app.get("/")
        async def serve_ui():
            index_path = web_dir / "index.html"
            if index_path.exists():
                return FileResponse(str(index_path))
            return {"message": "Copilot UI not found. Visit /api/docs for API documentation."}
    else:
        @app.get("/")
        async def serve_root():
            return {"message": "AI-CFD Workbench API. Visit /api/docs for documentation."}

    logger.info("AI-CFD Workbench app created")
    return app


# Module-level app instance for `uvicorn api.v1.app:app`
app = create_app()
