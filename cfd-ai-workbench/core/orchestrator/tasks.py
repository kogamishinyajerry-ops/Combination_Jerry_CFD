"""
Celery Task Definitions

Defines asynchronous tasks for CFD simulation workflows.
"""

from celery import Task
from typing import Any, Dict, Optional
from datetime import datetime
import logging

from .task_queue import celery_app

logger = logging.getLogger(__name__)


class CFDTask(Task):
    """
    Base class for CFD tasks with common functionality.
    """

    # Abstract = True means subclasses must implement run()
    abstract = True

    # Track task progress
    track_started = True

    # Retry configuration
    autoretry_for = (Exception,)
    retry_backoff = True
    retry_backoff_max = 600
    max_retries = 3

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Called when task fails."""
        logger.error(f"Task {self.name} failed: {exc}")
        super().on_failure(exc, task_id, args, kwargs, einfo)

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Called when task is retried."""
        logger.warning(f"Task {self.name} retrying: {exc}")
        super().on_retry(exc, task_id, args, kwargs, einfo)

    def on_success(self, retval, task_id, args, kwargs):
        """Called when task succeeds."""
        logger.info(f"Task {self.name} succeeded: {retval}")
        super().on_success(retval, task_id, args, kwargs)


@celery_app.task(bind=True, base=CFDTask, name="tasks.submit_case")
def submit_case(
    self,
    case_id: int,
    project_id: int,
    solver: str = "simpleFoam",
    priority: int = 5,
) -> Dict[str, Any]:
    """
    Submit a CFD case for execution.

    Args:
        case_id: ID of the case to run
        project_id: ID of the project
        solver: Solver to use (simpleFoam, pimpleFoam, etc.)
        priority: Task priority (1-10, higher = more important)

    Returns:
        Dict with task_id and case information
    """
    from core.persistence import get_db_session
    from core.domain.models import Case, CaseStatus

    logger.info(f"Submitting case {case_id} with solver {solver}")

    # Update case status
    db = get_db_session()
    case = db.query(Case).filter(Case.id == case_id).first()
    if case:
        case.set_status(CaseStatus.QUEUED)
        case.submitted_at = datetime.utcnow()
        db.commit()

    return {
        "case_id": case_id,
        "project_id": project_id,
        "solver": solver,
        "priority": priority,
        "task_id": self.request.id,
        "submitted_at": datetime.utcnow().isoformat(),
    }


@celery_app.task(bind=True, base=CFDTask, name="tasks.run_case")
def run_case(
    self,
    case_name: str,
    solver: str = "simpleFoam",
    check_mesh_first: bool = True,
) -> Dict[str, Any]:
    """
    Run a CFD case in the background.

    This task executes blockMesh (if needed) and the solver
    in the OpenFOAM Docker container.

    Args:
        case_name: Name of the case directory
        solver: Solver to use
        check_mesh_first: Whether to check mesh quality first

    Returns:
        Dict with execution results
    """
    from services.runner.adapters import get_default_runner_adapter

    logger.info(f"Running case {case_name} with solver {solver}")

    adapter = get_default_runner_adapter()

    try:
        result = adapter.run_case(
            case_name=case_name,
            solver=solver,
            check_mesh_first=check_mesh_first,
        )
        return {
            "success": result.get("success", False),
            "case_name": case_name,
            "solver": solver,
            "result": result,
            "completed_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error running case {case_name}: {e}")
        raise


@celery_app.task(bind=True, base=CFDTask, name="tasks.run_mesh")
def run_mesh(
    self,
    case_name: str,
    mesh_type: str = "blockMesh",
) -> Dict[str, Any]:
    """
    Generate mesh for a case.

    Args:
        case_name: Name of the case directory
        mesh_type: Type of mesh generation (blockMesh, snappyHexMesh)

    Returns:
        Dict with mesh generation results
    """
    from services.mesh_builder.adapters import get_default_mesh_adapter

    logger.info(f"Generating mesh for case {case_name}")

    adapter = get_default_mesh_adapter()

    try:
        if mesh_type == "blockMesh":
            result = adapter.run_blockMesh(case_name)
            return {
                "success": result.success,
                "case_name": case_name,
                "mesh_type": mesh_type,
                "cell_count": result.cell_count,
                "quality": result.quality_metrics,
                "completed_at": datetime.utcnow().isoformat(),
            }
        else:
            raise ValueError(f"Unsupported mesh type: {mesh_type}")
    except Exception as e:
        logger.error(f"Error generating mesh for {case_name}: {e}")
        raise


@celery_app.task(bind=True, base=CFDTask, name="tasks.check_mesh_quality")
def check_mesh_quality(
    self,
    case_name: str,
) -> Dict[str, Any]:
    """
    Check mesh quality for a case.

    Args:
        case_name: Name of the case directory

    Returns:
        Dict with mesh quality metrics
    """
    from services.mesh_builder.adapters import get_default_mesh_adapter

    logger.info(f"Checking mesh quality for case {case_name}")

    adapter = get_default_mesh_adapter()

    try:
        quality = adapter.run_checkMesh(case_name)
        return {
            "case_name": case_name,
            "quality": quality,
            "checked_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error checking mesh quality for {case_name}: {e}")
        raise


@celery_app.task(bind=True, base=CFDTask, name="tasks.run_workflow")
def run_workflow(
    self,
    case_name: str,
    solver: str = "simpleFoam",
) -> Dict[str, Any]:
    """
    Run complete CFD workflow (mesh + solver).

    Args:
        case_name: Name of the case directory
        solver: Solver to use

    Returns:
        Dict with workflow results
    """
    from services.runner.adapters import get_default_runner_adapter

    logger.info(f"Running full workflow for case {case_name}")

    adapter = get_default_runner_adapter()

    try:
        # Get the Docker adapter directly for full workflow
        docker_adapter = adapter._adapter
        result = docker_adapter.run_full_workflow(case_name, solver=solver)

        return {
            "success": result.get("success", False),
            "case_name": case_name,
            "solver": solver,
            "steps": result.get("steps", {}),
            "solver_results": result.get("solver_results", {}),
            "completed_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error running workflow for {case_name}: {e}")
        raise


@celery_app.task(bind=True, base=CFDTask, name="tasks.generate_report")
def generate_report(
    self,
    case_id: int,
    report_type: str = "summary",
) -> Dict[str, Any]:
    """
    Generate a report for a completed case.

    Args:
        case_id: ID of the case
        report_type: Type of report (summary, full, comparison)

    Returns:
        Dict with report information
    """
    from services.reporter.service import ReporterService

    logger.info(f"Generating {report_type} report for case {case_id}")

    try:
        reporter = ReporterService()
        report_path = reporter.generate_report(case_id, report_type)

        return {
            "case_id": case_id,
            "report_type": report_type,
            "report_path": str(report_path),
            "generated_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error generating report for case {case_id}: {e}")
        raise


# Utility function for task status
def get_task_status(task_id: str) -> Dict[str, Any]:
    """
    Get the status of a task.

    Args:
        task_id: Celery task ID

    Returns:
        Dict with task state and result
    """
    from .task_queue import celery_app

    result = celery_app.AsyncResult(task_id)
    return {
        "task_id": task_id,
        "state": result.state,
        "ready": result.ready(),
        "successful": result.successful() if result.ready() else None,
        "result": result.result if result.ready() else None,
        "traceback": result.traceback if result.failed() else None,
    }


# Utility function for revoking tasks
def revoke_task(task_id: str, terminate: bool = False) -> bool:
    """
    Revoke (cancel) a task.

    Args:
        task_id: Celery task ID
        terminate: Whether to forcefully terminate

    Returns:
        True if revoked successfully
    """
    from .task_queue import celery_app

    celery_app.control.revoke(task_id, terminate=terminate)
    return True
