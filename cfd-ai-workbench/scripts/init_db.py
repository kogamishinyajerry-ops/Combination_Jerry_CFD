"""
Database initialization script.

Run this script to create all database tables.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.storage.database import init_db, get_db_sync
from core.storage.paths import get_path_manager
from configs.settings import get_settings
from core.utils.logging import setup_logging, get_logger

# Setup logging
settings = get_settings()
setup_logging(log_level=settings.log_level)
logger = get_logger(__name__)


def main():
    """Initialize the database."""
    logger.info("Initializing CFD-AI Workbench database...")

    # Initialize database
    db_path = settings.db_path
    logger.info(f"Database path: {db_path}")

    init_db(db_path)
    logger.info("Database tables created successfully")

    # Create workspace directories
    path_manager = get_path_manager(settings.project_root)
    path_manager.workspace.mkdir(exist_ok=True)
    path_manager.projects_dir.mkdir(exist_ok=True)
    path_manager.uploads_dir.mkdir(exist_ok=True)

    logger.info("Workspace directories created")
    logger.info("Initialization complete!")


if __name__ == "__main__":
    main()
