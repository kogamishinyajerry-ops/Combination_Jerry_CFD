"""FastAPI application entry point for the Step 1 skeleton."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from configs.settings import get_settings
from core.storage.paths import get_path_manager
from core.storage.database import configure_db, get_configured_db_path, init_db, is_db_configured
from core.utils.logging import get_logger, setup_logging

from apps.api.routes import case_generator, cases, domain, healing, health, mesh, projects, quality, runner, reviewer

settings = get_settings()

log_dir = settings.log_dir or settings.workspace_path / "logs"
setup_logging(
    log_level=settings.log_level,
    log_dir=log_dir,
)
logger = get_logger(__name__)

path_manager = get_path_manager(settings.project_root)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Local CFD automation workbench with CAD quality gates",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    db_path = get_configured_db_path() or settings.db_path
    logger.info(f"Database path: {db_path}")
    if not is_db_configured():
        configure_db(db_path)
    init_db(db_path)
    path_manager.workspace.mkdir(exist_ok=True)
    path_manager.projects_dir.mkdir(exist_ok=True)
    path_manager.uploads_dir.mkdir(exist_ok=True)
    logger.info("Startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down")


app.include_router(health.router, prefix=settings.api_prefix)
app.include_router(projects.router, prefix=settings.api_prefix)
app.include_router(cases.router, prefix=settings.api_prefix)
app.include_router(quality.router, prefix=settings.api_prefix)
app.include_router(healing.router, prefix=settings.api_prefix)
app.include_router(domain.router, prefix=settings.api_prefix)
app.include_router(mesh.router, prefix=settings.api_prefix)
app.include_router(case_generator.router, prefix=settings.api_prefix)
app.include_router(runner.router, prefix=settings.api_prefix)
app.include_router(reviewer.router, prefix=settings.api_prefix)


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "api_url": settings.api_url,
        "docs_url": "/docs",
    }


def main():
    import uvicorn

    uvicorn.run(
        "apps.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
