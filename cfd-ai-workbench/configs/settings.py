"""
Application configuration settings.

This module uses Pydantic for type-safe configuration management.
Configuration can be set via environment variables or .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings.

    Settings are loaded from environment variables and .env file.
    """

    # Application
    app_name: str = "CFD-AI Workbench"
    app_version: str = "0.2.0"
    debug: bool = False

    # Paths
    project_root: Path = Path.cwd()
    workspace_dir: Path = Path.cwd() / "workspace"

    # Database
    # Use postgresql://user:pass@host:5432/db for PostgreSQL
    # Use sqlite:///path for SQLite (default)
    database_url: str = ""

    # Database connection pool (PostgreSQL only)
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600

    # Redis (for Celery and caching)
    redis_url: str = "redis://localhost:6379/0"
    redis_result_backend: str = "redis://localhost:6379/1"

    # API Server
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_prefix: str = "/api/v1"

    # Operator provenance / trusted identity provider
    operator_identity_provider_mode: str = "gateway_headers"
    operator_identity_gateway_user_id_header: str = "X-Authenticated-User-Id"
    operator_identity_gateway_display_name_header: str = "X-Authenticated-Display-Name"
    operator_identity_gateway_identifier_header: str = "X-Authenticated-Identifier"
    operator_identity_gateway_source_header: str = "X-Authenticated-Identity-Source"
    operator_identity_gateway_method_header: str = "X-Authenticated-Auth-Method"
    operator_identity_gateway_default_source: str = "gateway_request_state"
    operator_identity_gateway_default_method: str = "gateway_identity_provider"
    operator_identity_request_state_json_header: str = "X-Authenticated-Context-Json"
    operator_identity_request_state_json_state_key: str = "gateway_identity_context"
    operator_identity_request_state_json_identity_key: str = "operator_identity"
    operator_identity_request_state_json_default_source: str = "gateway_session_context"
    operator_identity_request_state_json_default_method: str = "request_state_json_provider"
    workflow_visibility_default: str = "full"
    workflow_visibility_max: str = "full"
    workflow_visibility_context_header: str = "X-Workflow-Read-Context"
    workflow_visibility_context_state_key: str = "workflow_read_context"

    # Web UI
    web_host: str = "127.0.0.1"
    web_port: int = 8501

    # File Upload
    max_upload_size_mb: int = 500
    allowed_extensions: list[str] = [".step", ".stp", ".iges", ".igs", ".brep"]

    # Processing
    max_retries: int = 3
    processing_timeout_seconds: int = 3600

    # OpenFOAM (for future use)
    openfoam_path: Optional[Path] = None
    openfoam_version: str = "2406"

    # Gmsh (for future use)
    gmsh_path: Optional[Path] = None

    # LLM Configuration (for future use)
    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-4-20250514"
    llm_api_key: Optional[str] = None

    # Logging
    log_level: str = "INFO"
    log_dir: Optional[Path] = None

    # Celery Worker
    celery_worker_concurrency: int = 4
    celery_task_acks_late: bool = True
    celery_task_reject_on_worker_lost: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="CFD_AI_",
        extra="ignore",
    )

    @property
    def workspace_path(self) -> Path:
        """Get the workspace path, creating if needed."""
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        return self.workspace_dir

    @property
    def projects_dir(self) -> Path:
        """Get the projects directory path."""
        return self.workspace_path / "projects"

    @property
    def uploads_dir(self) -> Path:
        """Get the uploads directory path."""
        uploads = self.workspace_path / "uploads"
        uploads.mkdir(exist_ok=True)
        return uploads

    @property
    def db_path(self) -> Path:
        """Get the database file path."""
        return self.workspace_path / "cfd_ai_workbench.db"

    @property
    def api_url(self) -> str:
        """Get the base API URL."""
        return f"http://{self.api_host}:{self.api_port}{self.api_prefix}"

    @property
    def use_postgresql(self) -> bool:
        """Check if PostgreSQL is configured."""
        return bool(self.database_url and self.database_url.startswith("postgresql"))

    @property
    def use_sqlite(self) -> bool:
        """Check if SQLite is configured (default)."""
        return not self.use_postgresql


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.

    This function is cached to ensure settings are loaded only once.

    Returns:
        Settings instance
    """
    return Settings()


def reload_settings() -> Settings:
    """
    Reload settings (useful for testing).

    Returns:
        Fresh Settings instance
    """
    get_settings.cache_clear()
    return get_settings()
