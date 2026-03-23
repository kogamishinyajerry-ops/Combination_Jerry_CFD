"""
Logging configuration for CFD-AI Workbench.

This module sets up structured logging for the entire application.
"""

import logging
import sys
from pathlib import Path
from typing import Optional

from loguru import logger as loguru_logger


class InterceptHandler(logging.Handler):
    """
    Intercept standard logging messages and redirect to loguru.

    This allows us to use loguru for all logging while maintaining
    compatibility with third-party libraries that use standard logging.
    """

    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record to loguru."""
        # Get corresponding loguru level if it exists
        try:
            level = loguru_logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Find caller from where originated the logged message
        frame, depth = logging.currentframe(), 2
        while frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        loguru_logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[Path] = None,
    log_dir: Optional[Path] = None,
) -> None:
    """
    Configure logging for the application.

    Args:
        log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Specific file to write logs to
        log_dir: Directory to write rotating log files to
    """
    # Remove default handler
    loguru_logger.remove()

    # Add console handler with color
    loguru_logger.add(
        sys.stdout,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        level=log_level,
        colorize=True,
    )

    # Add file handler if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        loguru_logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level=log_level,
            rotation="100 MB",
            retention="30 days",
            compression="zip",
        )
    elif log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        loguru_logger.add(
            log_dir / "cfd_ai_workbench_{time:YYYY-MM-DD}.log",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level=log_level,
            rotation="1 day",
            retention="30 days",
            compression="zip",
        )

    # Intercept standard logging
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)


def get_logger(name: str):
    """
    Get a logger instance.

    Args:
        name: Logger name (typically __name__ of the module)

    Returns:
        Logger instance
    """
    return loguru_logger.bind(name=name)


# Convenience function for case-specific logging
def get_case_logger(project_id: int, case_id: int):
    """
    Get a logger bound to a specific case.

    Args:
        project_id: The project ID
        case_id: The case ID

    Returns:
        Logger instance with case context
    """
    return loguru_logger.bind(project_id=project_id, case_id=case_id)
