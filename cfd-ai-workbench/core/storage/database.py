"""
Database connection and session management.

This module provides the database engine and session management
for SQLAlchemy.
"""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from ..domain.models import Base


def get_engine(db_path: str | Path = None):
    """
    Create a SQLAlchemy engine for SQLite database.

    Args:
        db_path: Path to the SQLite database file. If None, uses default.

    Returns:
        SQLAlchemy engine
    """
    if db_path is None:
        # Default: workspace/cfd_ai_workbench.db
        workspace = Path.cwd() / "workspace"
        workspace.mkdir(exist_ok=True)
        db_path = workspace / "cfd_ai_workbench.db"

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        f"sqlite:///{db_path}",
        echo=False,  # Set to True for SQL query logging
        connect_args={"check_same_thread": False},  # Needed for SQLite
    )
    return engine


def init_db(db_path: str | Path = None) -> None:
    """
    Initialize the database by creating all tables.

    Args:
        db_path: Path to the SQLite database file. If None, uses default.
    """
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)


def get_session_factory(db_path: str | Path = None):
    """
    Create a session factory for the database.

    Args:
        db_path: Path to the SQLite database file. If None, uses default.

    Returns:
        SQLAlchemy sessionmaker
    """
    engine = get_engine(db_path)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Global session factory (initialized at app startup)
_session_factory = None
_configured_db_path: Path | None = None


def configure_db(db_path: str | Path = None) -> None:
    """
    Configure the global session factory.

    This should be called at application startup.

    Args:
        db_path: Path to the SQLite database file. If None, uses default.
    """
    global _configured_db_path, _session_factory
    _session_factory = get_session_factory(db_path)
    _configured_db_path = Path(db_path) if db_path is not None else None


def is_db_configured() -> bool:
    """Return whether the global session factory has been configured."""
    return _session_factory is not None


def get_configured_db_path() -> Path | None:
    """Return the configured database path, if any."""
    return _configured_db_path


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


def get_db_sync() -> Session:
    """
    Get a database session for synchronous use (e.g., in Streamlit).

    Returns:
        SQLAlchemy session

    Note:
        The caller is responsible for closing the session.
    """
    if _session_factory is None:
        configure_db()

    return _session_factory()
