"""
OpenFOAM Docker Client - Bridge between Python and OpenFOAM Docker Container

Provides Docker-based execution environment for OpenFOAM operations.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable

import docker
from docker.models.containers import Container

from .log_parsers import OpenFOAMLogParser
from .process_utils import ProcessTimeoutError


@dataclass
class DockerExecutionResult:
    """Result of a Docker command execution"""
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float
    log_path: Optional[Path] = None


@dataclass
class SolverProgress:
    """Progress information for a running solver"""
    time_step: int
    current_time: float
    residuals: Dict[str, float]
    iterations: int
    estimated_completion: Optional[float] = None


class OpenFOAMDockerClient:
    """
    Client for interacting with OpenFOAM running in Docker container.

    This client:
    1. Manages Docker container lifecycle
    2. Executes OpenFOAM commands in the container
    3. Monitors solver progress
    4. Parses and returns results
    """

    DEFAULT_CONTAINER_NAME = "cfd-openfoam"
    DEFAULT_WORKSPACE = "/workspace/cases"  # Container path for cases
    BLOCK_MESH_TIMEOUT = 600  # 10 minutes
    SNAPPY_TIMEOUT = 1800     # 30 minutes
    SOLVER_TIMEOUT = 7200    # 2 hours

    def __init__(
        self,
        container_name: str = DEFAULT_CONTAINER_NAME,
        workspace_host: Optional[Path] = None,
    ):
        """
        Initialize the Docker client.

        Args:
            container_name: Name of the OpenFOAM Docker container
            workspace_host: Host path to mount as workspace (default: ~/OpenFOAM/cases)
        """
        self.container_name = container_name
        self.workspace_host = workspace_host or Path.home() / "OpenFOAM" / "cases"
        self.workspace_container = self.DEFAULT_WORKSPACE

        # Initialize Docker client
        self._docker = docker.from_env()
        self._container: Optional[Container] = None

        # Initialize log parser
        self._log_parser = OpenFOAMLogParser()

    @property
    def container(self) -> Container:
        """Get or find the Docker container"""
        if self._container is None:
            self._container = self._find_container()
        return self._container

    def _find_container(self) -> Container:
        """Find the OpenFOAM container by name"""
        try:
            return self._docker.containers.get(self.container_name)
        except docker.errors.NotFound:
            raise RuntimeError(
                f"Container '{self.container_name}' not found. "
                f"Please ensure the container is running."
            )

    def is_running(self) -> bool:
        """Check if the container is running"""
        try:
            container = self._docker.containers.get(self.container_name)
            return container.status == "running"
        except docker.errors.NotFound:
            return False

    def ensure_running(self) -> None:
        """Ensure the container is running, raise if not"""
        if not self.is_running():
            raise RuntimeError(
                f"Container '{self.container_name}' is not running. "
                f"Please start it with: docker start {self.container_name}"
            )

    def execute(
        self,
        command: str,
        working_dir: Optional[str] = None,
        timeout: int = 300,
        save_log: Optional[Path] = None,
    ) -> DockerExecutionResult:
        """
        Execute a command in the OpenFOAM container.

        Args:
            command: Command to execute (will be wrapped with bash -c)
            working_dir: Working directory inside container
            timeout: Command timeout in seconds
            save_log: Optional path to save output log

        Returns:
            DockerExecutionResult with execution details
        """
        self.ensure_running()

        # Build full command
        full_command = f"source /opt/openfoam10/etc/bashrc && cd {working_dir or self.workspace_container} && {command}"

        started_at = datetime.utcnow()

        try:
            result = self.container.exec_run(
                cmd=["bash", "-c", full_command],
                workdir=working_dir,
            )

            duration = (datetime.utcnow() - started_at).total_seconds()

            # Save log if requested
            log_path = None
            if save_log and result.output:
                save_log.parent.mkdir(parents=True, exist_ok=True)
                save_log.write_bytes(result.output)
                log_path = save_log

            return DockerExecutionResult(
                success=result.exit_code == 0,
                exit_code=result.exit_code,
                stdout=result.output.decode("utf-8", errors="ignore") if isinstance(result.output, bytes) else str(result.output),
                stderr="",
                duration_seconds=duration,
                log_path=log_path,
            )

        except Exception as e:
            duration = (datetime.utcnow() - started_at).total_seconds()
            return DockerExecutionResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=str(e),
                duration_seconds=duration,
            )

    def run_blockMesh(
        self,
        case_path: str,
        save_log: bool = True,
    ) -> DockerExecutionResult:
        """
        Run blockMesh for the given case.

        Args:
            case_path: Path to case directory (relative to workspace)
            save_log: Whether to save the log file

        Returns:
            DockerExecutionResult
        """
        log_path = Path(self.workspace_host) / case_path / "log.blockMesh" if save_log else None
        return self.execute(
            command="blockMesh",
            working_dir=f"{self.workspace_container}/{case_path}",
            timeout=self.BLOCK_MESH_TIMEOUT,
            save_log=log_path,
        )

    def run_snappyHexMesh(
        self,
        case_path: str,
        save_log: bool = True,
    ) -> DockerExecutionResult:
        """
        Run snappyHexMesh for the given case.

        Args:
            case_path: Path to case directory (relative to workspace)
            save_log: Whether to save the log file

        Returns:
            DockerExecutionResult
        """
        log_path = Path(self.workspace_host) / case_path / "log.snappyHexMesh" if save_log else None
        return self.execute(
            command="snappyHexMesh",
            working_dir=f"{self.workspace_container}/{case_path}",
            timeout=self.SNAPPY_TIMEOUT,
            save_log=log_path,
        )

    def run_solver(
        self,
        case_path: str,
        solver: str = "simpleFoam",
        save_log: bool = True,
    ) -> DockerExecutionResult:
        """
        Run an OpenFOAM solver for the given case.

        Args:
            case_path: Path to case directory (relative to workspace)
            solver: Solver name (simpleFoam, pimpleFoam, etc.)
            save_log: Whether to save the log file

        Returns:
            DockerExecutionResult
        """
        log_path = Path(self.workspace_host) / case_path / f"log.{solver}" if save_log else None
        return self.execute(
            command=solver,
            working_dir=f"{self.workspace_container}/{case_path}",
            timeout=self.SOLVER_TIMEOUT,
            save_log=log_path,
        )

    def check_mesh(self, case_path: str) -> Dict[str, Any]:
        """
        Run checkMesh and return analysis results.

        Args:
            case_path: Path to case directory (relative to workspace)

        Returns:
            Dictionary with mesh quality metrics
        """
        result = self.execute(
            command="checkMesh",
            working_dir=f"{self.workspace_container}/{case_path}",
            timeout=300,
        )

        if result.success:
            log_path = Path(self.workspace_host) / case_path / "log.checkMesh"
            return self._log_parser.parse_solver_log(log_path)
        return {"error": result.stderr}

    def get_solver_progress(
        self,
        case_path: str,
        solver: str = "simpleFoam",
    ) -> Optional[SolverProgress]:
        """
        Get current solver progress by parsing the log file.

        Args:
            case_path: Path to case directory (relative to workspace)
            solver: Solver name

        Returns:
            SolverProgress if available, None otherwise
        """
        log_path = Path(self.workspace_host) / case_path / f"log.{solver}"
        if not log_path.exists():
            return None

        parsed = self._log_parser.parse_solver_log(log_path)
        iterations = parsed.get("iterations", [])

        if not iterations:
            return None

        last_iter = iterations[-1]
        final_residuals = parsed.get("final_residuals", {})

        return SolverProgress(
            time_step=last_iter.get("iteration", 0),
            current_time=last_iter.get("time", 0.0),
            residuals=final_residuals,
            iterations=len(iterations),
        )

    def run_full_workflow(
        self,
        case_path: str,
        solver: str = "simpleFoam",
        progress_callback: Optional[Callable[[SolverProgress], None]] = None,
    ) -> Dict[str, Any]:
        """
        Run the complete CFD workflow for a case.

        Workflow:
        1. blockMesh (mesh generation)
        2. solver (simulation)
        3. Parse and return results

        Args:
            case_path: Path to case directory
            solver: Solver to use
            progress_callback: Optional callback for progress updates

        Returns:
            Dictionary with workflow results
        """
        results = {
            "case_path": case_path,
            "solver": solver,
            "started_at": datetime.utcnow().isoformat(),
            "steps": {},
        }

        # Step 1: blockMesh
        print(f"[CFD] Running blockMesh for {case_path}...")
        blockmesh_result = self.run_blockMesh(case_path)
        results["steps"]["blockMesh"] = {
            "success": blockmesh_result.success,
            "duration": blockmesh_result.duration_seconds,
            "log": str(blockmesh_result.log_path) if blockmesh_result.log_path else None,
        }

        if not blockmesh_result.success:
            results["success"] = False
            results["error"] = "blockMesh failed"
            return results

        # Step 2: Run solver
        print(f"[CFD] Running {solver} for {case_path}...")
        solver_result = self.run_solver(case_path, solver)
        results["steps"][solver] = {
            "success": solver_result.success,
            "duration": solver_result.duration_seconds,
            "log": str(solver_result.log_path) if solver_result.log_path else None,
        }

        # Parse solver log
        if solver_result.log_path:
            parsed = self._log_parser.parse_solver_log(solver_result.log_path)
            results["solver_results"] = parsed

        results["success"] = solver_result.success
        results["completed_at"] = datetime.utcnow().isoformat()

        return results

    def copy_to_workspace(
        self,
        src_path: Path,
        dest_relative: str,
    ) -> bool:
        """
        Copy files from host to container workspace.

        Args:
            src_path: Source path on host
            dest_relative: Destination path relative to workspace

        Returns:
            True if successful
        """
        try:
            dest_path = Path(self.workspace_host) / dest_relative
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            if src_path.is_dir():
                import shutil
                shutil.copytree(src_path, dest_path, dirs_exist_ok=True)
            else:
                import shutil
                shutil.copy2(src_path, dest_path)

            return True
        except Exception as e:
            print(f"Error copying files: {e}")
            return False

    def copy_from_workspace(
        self,
        src_relative: str,
        dest_path: Path,
    ) -> bool:
        """
        Copy files from container workspace to host.

        Args:
            src_relative: Source path relative to workspace
            dest_path: Destination path on host

        Returns:
            True if successful
        """
        try:
            src_path = Path(self.workspace_host) / src_relative
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            if src_path.is_dir():
                import shutil
                shutil.copytree(src_path, dest_path, dirs_exist_ok=True)
            else:
                import shutil
                shutil.copy2(src_path, dest_path)

            return True
        except Exception as e:
            print(f"Error copying files: {e}")
            return False

    def close(self) -> None:
        """Close the Docker client connection"""
        if self._docker:
            self._docker.close()


def get_default_client() -> OpenFOAMDockerClient:
    """Get a default configured OpenFOAM Docker client"""
    return OpenFOAMDockerClient(
        container_name="cfd-openfoam",
        workspace_host=Path.home() / "Documents" / "Combination_Jerry_CFD" / "docker" / "workspace" / "cases",
    )
