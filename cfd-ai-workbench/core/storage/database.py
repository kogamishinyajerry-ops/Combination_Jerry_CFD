from __future__ import annotations

"""
Database connection and session management.

This module provides the database engine and session management
for SQLAlchemy. Supports both SQLite (development) and
PostgreSQL (production) with connection pooling.
"""

from pathlib import Path
from typing import Generator, Optional
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool, NullPool

from ..domain.models import Base

# Database URL types
SQLITE = "sqlite"
POSTGRESQL = "postgresql"


def parse_database_url(database_url: str | Path) -> tuple[str, str]:
    """
    Parse database URL to determine type and connection string.

    Args:
        database_url: Database URL (e.g., sqlite:///path or postgresql://user:pass@host/db)

    Returns:
        Tuple of (db_type, connection_string)
    """
    if isinstance(database_url, Path):
        return SQLITE, f"sqlite:///{database_url}"

    if database_url.startswith("postgresql"):
        return POSTGRESQL, database_url
    elif database_url.startswith("sqlite"):
        return SQLITE, database_url
    else:
        # Default to SQLite
        return SQLITE, f"sqlite:///{database_url}"


def get_engine(
    database_url: Optional[str] = None,
    db_path: Optional[str | Path] = None,
    pool_size: int = 5,
    max_overflow: int = 10,
    pool_timeout: int = 30,
    pool_recycle: int = 3600,
    echo: bool = False,
):
    """
    Create a SQLAlchemy engine.

    Args:
        database_url: Full database URL (overrides db_path if provided)
        db_path: Path to SQLite database (for local development)
        pool_size: Connection pool size (PostgreSQL only)
        max_overflow: Max overflow connections (PostgreSQL only)
        pool_timeout: Pool timeout in seconds
        pool_recycle: Recycle connections after N seconds
        echo: Log SQL queries

    Returns:
        SQLAlchemy engine
    """
    if database_url is None and db_path is None:
        # Default: workspace/cfd_ai_workbench.db
        workspace = Path.cwd() / "workspace"
        workspace.mkdir(exist_ok=True)
        db_path = workspace / "cfd_ai_workbench.db"

    if database_url:
        db_type, conn_str = parse_database_url(database_url)
    else:
        db_type = SQLITE
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn_str = f"sqlite:///{db_path}"

    if db_type == POSTGRESQL:
        # PostgreSQL with connection pooling
        engine = create_engine(
            conn_str,
            echo=echo,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_recycle=pool_recycle,
            pool_pre_ping=True,  # Verify connections
        )
    else:
        # SQLite - no pooling
        engine = create_engine(
            conn_str,
            echo=echo,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,
        )

    return engine


def init_db(database_url: Optional[str] = None, db_path: Optional[str | Path] = None) -> None:
    """
    Initialize the database by creating all tables.

    Args:
        database_url: Full database URL
        db_path: Path to SQLite database
    """
    engine = get_engine(database_url, db_path)
    Base.metadata.create_all(bind=engine)


def get_session_factory(
    database_url: Optional[str] = None,
    db_path: Optional[str | Path] = None,
):
    """
    Create a session factory for the database.

    Args:
        database_url: Full database URL
        db_path: Path to SQLite database

    Returns:
        SQLAlchemy sessionmaker
    """
    engine = get_engine(database_url, db_path)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Global session factory (initialized at app startup)
_session_factory = None
_configured_db_path: Optional[Path] = None
_configured_db_url: Optional[str] = None


def configure_db(
    database_url: Optional[str] = None,
    db_path: Optional[str | Path] = None,
    **engine_kwargs,
) -> None:
    """
    Configure the global session factory.

    This should be called at application startup.

    Args:
        database_url: Full database URL (postgresql://... or sqlite:///...)
        db_path: Path to SQLite database
        **engine_kwargs: Additional engine arguments
    """
    global _configured_db_path, _configured_db_url, _session_factory

    if database_url:
        _configured_db_url = database_url
        _configured_db_path = None
    else:
        _configured_db_url = None
        _configured_db_path = Path(db_path) if db_path is not None else None

    engine = get_engine(database_url, db_path, **engine_kwargs)
    _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def is_db_configured() -> bool:
    """Return whether the global session factory has been configured."""
    return _session_factory is not None


def get_configured_db_path() -> Optional[Path]:
    """Return the configured database path, if any."""
    return _configured_db_path


def get_configured_db_url() -> Optional[str]:
    """Return the configured database URL, if any."""
    return _configured_db_url


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI to get a database session.

    Yields:
        SQLAlchemy session

    Example:
        @app.get("/projects")
        def list_projects(db: Session = Depends(get_db)):
            return db.query(Project).all()
    """
    if _session_factory is None:
        configure_db()

    db = _session_factory()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.

    Yields:
        SQLAlchemy session

    Example:
        with get_db_context() as db:
            db.query(Case).all()
    """
    if _session_factory is None:
        configure_db()

    db = _session_factory()
    try:
        yield db
    finally:
        db.close()


def get_db_sync() -> Session:
    """
    Get a database session for synchronous use (e.g., in Celery tasks).

    Returns:
        SQLAlchemy session

    Note:
        The caller is responsible for closing the session.
    """
    if _session_factory is None:
        configure_db()

    return _session_factory()


def health_check() -> dict:
    """
    Check database connectivity.

    Returns:
        Dict with health status
    """
    try:
        if _session_factory is None:
            return {"status": "not_configured", "connected": False}

        db = _session_factory()
        try:
            db.execute("SELECT 1")
            return {
                "status": "healthy",
                "connected": True,
                "db_path": str(_configured_db_path) if _configured_db_path else None,
                "db_url": _configured_db_url,
            }
        finally:
            db.close()
    except Exception as e:
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e),
        }
