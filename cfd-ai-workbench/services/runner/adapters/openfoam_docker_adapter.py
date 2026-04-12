"""
OpenFOAM Docker Adapter for Runner Service

Bridges the RunnerService with Docker-based OpenFOAM execution.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, Dict, Any

from adapters.openfoam import (
    OpenFOAMDockerClient,
    DockerExecutionResult,
    SolverProgress,
    get_default_client,
)

logger = logging.getLogger(__name__)


@dataclass
class DockerExecutionContext:
    """Execution context for Docker-based operations"""
    case_id: int
    case_name: str
    workspace_path: Path
    container_client: OpenFOAMDockerClient


class OpenFOAMDockerAdapter:
    """
    Adapter that connects RunnerService with Docker-based OpenFOAM.

    This adapter:
    1. Manages Docker container lifecycle
    2. Executes OpenFOAM commands
    3. Reports progress through callbacks
    4. Returns structured results
    """

    def __init__(
        self,
        container_name: str = "cfd-openfoam",
        workspace_host: Optional[Path] = None,
    ):
        """
        Initialize the Docker adapter.

        Args:
            container_name: Name of the Docker container
            workspace_host: Host path for case files
        """
        self._client: Optional[OpenFOAMDockerClient] = None
        self._container_name = container_name
        self._workspace_host = workspace_host
        self._default_client_initialized = False

    @property
    def client(self) -> OpenFOAMDockerClient:
        """Get or create the Docker client"""
        if self._client is None:
            if self._workspace_host:
                self._client = OpenFOAMDockerClient(
                    container_name=self._container_name,
                    workspace_host=self._workspace_host,
                )
            else:
                self._client = get_default_client()
        return self._client

    def is_available(self) -> bool:
        """Check if Docker container is available"""
        try:
            return self.client.is_running()
        except Exception as e:
            logger.error(f"Docker client error: {e}")
            return False

    def ensure_available(self) -> None:
        """Ensure the container is available, raise if not"""
        if not self.is_available():
            raise RuntimeError(
                f"Docker container '{self._container_name}' is not available. "
                "Please ensure the container is running."
            )

    def copy_case_to_workspace(
        self,
        source_path: Path,
        case_name: str,
    ) -> bool:
        """
        Copy a case to the Docker workspace.

        Args:
            source_path: Source directory on host
            case_name: Name for the case in workspace

        Returns:
            True if successful
        """
        return self.client.copy_to_workspace(source_path, case_name)

    def run_blockMesh(
        self,
        case_name: str,
        save_log: bool = True,
    ) -> DockerExecutionResult:
        """
        Run blockMesh for a case.

        Args:
            case_name: Name of the case (relative to workspace)
            save_log: Whether to save log to file

        Returns:
            DockerExecutionResult with execution details
        """
        logger.info(f"Running blockMesh for case: {case_name}")
        return self.client.run_blockMesh(case_name, save_log=save_log)

    def run_checkMesh(
        self,
        case_name: str,
    ) -> DockerExecutionResult:
        """
        Run checkMesh for a case.

        Args:
            case_name: Name of the case (relative to workspace)

        Returns:
            DockerExecutionResult with execution details
        """
        logger.info(f"Running checkMesh for case: {case_name}")
        return self.client.execute(
            command="checkMesh",
            working_dir=f"{self.client.workspace_container}/{case_name}",
            timeout=300,
        )

    def run_solver(
        self,
        case_name: str,
        solver: str = "simpleFoam",
        save_log: bool = True,
        progress_callback: Optional[Callable[[SolverProgress], None]] = None,
    ) -> DockerExecutionResult:
        """
        Run an OpenFOAM solver.

        Args:
            case_name: Name of the case (relative to workspace)
            solver: Solver name (simpleFoam, pimpleFoam, etc.)
            save_log: Whether to save log to file
            progress_callback: Optional callback for progress updates

        Returns:
            DockerExecutionResult with execution details
        """
        logger.info(f"Running {solver} for case: {case_name}")

        result = self.client.run_solver(case_name, solver, save_log=save_log)

        # If we have a progress callback, poll for final status
        if progress_callback and result.log_path:
            try:
                progress = self.client.get_solver_progress(case_name, solver)
                if progress:
                    progress_callback(progress)
            except Exception as e:
                logger.warning(f"Failed to get solver progress: {e}")

        return result

    def get_solver_progress(
        self,
        case_name: str,
        solver: str = "simpleFoam",
    ) -> Optional[SolverProgress]:
        """
        Get current solver progress.

        Args:
            case_name: Name of the case (relative to workspace)
            solver: Solver name

        Returns:
            SolverProgress if available, None otherwise
        """
        return self.client.get_solver_progress(case_name, solver)

    def run_full_workflow(
        self,
        case_name: str,
        solver: str = "simpleFoam",
        progress_callback: Optional[Callable[[SolverProgress], None]] = None,
    ) -> Dict[str, Any]:
        """
        Run the complete CFD workflow (blockMesh + solver).

        Args:
            case_name: Name of the case (relative to workspace)
            solver: Solver name
            progress_callback: Optional callback for progress updates

        Returns:
            Dictionary with workflow results
        """
        return self.client.run_full_workflow(
            case_name,
            solver=solver,
            progress_callback=progress_callback,
        )

    def get_case_info(self, case_name: str) -> Dict[str, Any]:
        """
        Get information about a case in the workspace.

        Args:
            case_name: Name of the case

        Returns:
            Dictionary with case information
        """
        case_path = self.client.workspace_host / case_name

        if not case_path.exists():
            return {"exists": False}

        return {
            "exists": True,
            "path": str(case_path),
            "has_mesh": (case_path / "constant" / "polyMesh").exists(),
            "has_system": (case_path / "system").exists(),
            "log_files": list(case_path.glob("log.*")),
        }


class DockerRunnerAdapter:
    """
    High-level adapter for running cases via Docker.

    This class provides a simpler interface for common operations.
    """

    def __init__(
        self,
        container_name: str = "cfd-openfoam",
        workspace_host: Optional[Path] = None,
    ):
        self._adapter = OpenFOAMDockerAdapter(
            container_name=container_name,
            workspace_host=workspace_host,
        )

    def run_case(
        self,
        case_name: str,
        solver: str = "simpleFoam",
        check_mesh_first: bool = True,
    ) -> Dict[str, Any]:
        """
        Run a complete case.

        Args:
            case_name: Name of the case
            solver: Solver to use
            check_mesh_first: Whether to run checkMesh first

        Returns:
            Dictionary with run results
        """
        if not self._adapter.is_available():
            return {
                "success": False,
                "error": "Docker container not available",
            }

        try:
            # Run checkMesh if requested
            mesh_result = None
            if check_mesh_first:
                mesh_result = self._adapter.run_checkMesh(case_name)

            # Run solver
            solver_result = self._adapter.run_solver(case_name, solver)

            # Get case info
            case_info = self._adapter.get_case_info(case_name)

            return {
                "success": solver_result.success,
                "case_name": case_name,
                "solver": solver,
                "mesh_check": {
                    "success": mesh_result.success if mesh_result else None,
                    "output": mesh_result.stdout if mesh_result else None,
                } if mesh_result else None,
                "solver_result": {
                    "success": solver_result.success,
                    "exit_code": solver_result.exit_code,
                    "duration": solver_result.duration_seconds,
                    "log_path": str(solver_result.log_path) if solver_result.log_path else None,
                },
                "case_info": case_info,
            }

        except Exception as e:
            logger.error(f"Error running case: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def check_status(self, case_name: str) -> Dict[str, Any]:
        """Check the status of a case"""
        return self._adapter.get_case_info(case_name)


def get_default_runner_adapter() -> DockerRunnerAdapter:
    """Get a default configured Docker runner adapter"""
    return DockerRunnerAdapter()
