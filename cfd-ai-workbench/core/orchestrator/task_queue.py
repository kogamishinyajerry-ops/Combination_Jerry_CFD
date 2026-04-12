"""
Celery Task Queue Configuration

CFD AI Workbench uses Celery with Redis as the message broker
for asynchronous CFD simulation task execution.
"""

from celery import Celery
from typing import Optional

# Default broker URL (Redis)
DEFAULT_BROKER = "redis://localhost:6379/0"
DEFAULT_RESULT_BACKEND = "redis://localhost:6379/1"

# Task routing
TASK_ROUTES = {
    "tasks.run_case": {"queue": "cfd求解器"},
    "tasks.run_mesh": {"queue": "mesh"},
    "tasks.run_workflow": {"queue": "cfd求解器"},
    "tasks.generate_mesh": {"queue": "mesh"},
    "tasks.check_mesh_quality": {"queue": "quality"},
}


def create_celery_app(
    broker: str = DEFAULT_BROKER,
    result_backend: str = DEFAULT_RESULT_BACKEND,
    app_name: str = "cfd-workbench",
) -> Celery:
    """
    Create and configure a Celery application.

    Args:
        broker: Redis broker URL
        result_backend: Redis result backend URL
        app_name: Name of the Celery application

    Returns:
        Configured Celery application
    """
    app = Celery(app_name)

    # Broker configuration
    app.conf.broker_url = broker
    app.conf.result_backend = result_backend

    # Serialization
    app.conf.task_serializer = "json"
    app.conf.result_serializer = "json"
    app.conf.accept_content = ["json"]

    # Timezone
    app.conf.timezone = "UTC"
    app.conf.enable_utc = True

    # Task routing
    app.conf.task_routes = TASK_ROUTES

    # Task execution
    app.conf.task_acks_late = True  # Acknowledge after task completes
    app.conf.task_reject_on_worker_lost = True
    app.conf.task_track_started = True

    # Result expiration (1 week)
    app.conf.result_expires = 604800

    # Worker configuration
    app.conf.worker_prefetch_multiplier = 1  # One task per worker at a time
    app.conf.worker_concurrency = 4

    # Beat schedule for periodic tasks (if needed)
    app.conf.beat_schedule = {}

    return app


def get_celery_app() -> Celery:
    """
    Get the global Celery application instance.

    Returns:
        Global Celery application
    """
    return create_celery_app()


# Global Celery app instance
celery_app = get_celery_app()
