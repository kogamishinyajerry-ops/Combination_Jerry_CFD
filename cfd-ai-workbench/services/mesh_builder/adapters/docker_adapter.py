"""
Mesh Builder Docker Adapter

Bridges MeshBuilderService with Docker-based OpenFOAM mesh generation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from adapters.openfoam import (
    OpenFOAMDockerClient,
    DockerExecutionResult,
    get_default_client,
)

logger = logging.getLogger(__name__)


@dataclass
class MeshGenerationResult:
    """Result of mesh generation"""
    success: bool
    mesh_type: str
    cell_count: int
    node_count: int
    quality_metrics: Dict[str, Any]
    log_output: str
    duration_seconds: float
    error: Optional[str] = None


class MeshDockerAdapter:
    """
    Adapter for mesh generation via Docker.

    Supports:
    - blockMesh (structured meshes)
    - snappyHexMesh (unstructured meshes from CAD)
    """

    def __init__(
        self,
        container_name: str = "cfd-openfoam",
        workspace_host: Optional[Path] = None,
    ):
        self._client: Optional[OpenFOAMDockerClient] = None
        self._container_name = container_name
        self._workspace_host = workspace_host

    @property
    def client(self) -> OpenFOAMDockerClient:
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
        except Exception:
            return False

    def run_blockMesh(
        self,
        case_name: str,
        save_log: bool = True,
    ) -> MeshGenerationResult:
        """
        Run blockMesh for mesh generation.

        Args:
            case_name: Name of the case

        Returns:
            MeshGenerationResult
        """
        logger.info(f"Running blockMesh for case: {case_name}")

        result = self.client.run_blockMesh(case_name, save_log=save_log)

        # Parse mesh info from log
        metrics = self._parse_blockMesh_metrics(result.stdout + result.stderr)

        return MeshGenerationResult(
            success=result.success,
            mesh_type="blockMesh",
            cell_count=metrics.get("cells", 0),
            node_count=metrics.get("points", 0),
            quality_metrics=metrics,
            log_output=result.stdout,
            duration_seconds=result.duration_seconds,
            error=result.stderr if not result.success else None,
        )

    def run_checkMesh(
        self,
        case_name: str,
    ) -> Dict[str, Any]:
        """
        Run checkMesh and return quality metrics.

        Args:
            case_name: Name of the case

        Returns:
            Dictionary with mesh quality metrics
        """
        result = self.client.execute(
            command="checkMesh",
            working_dir=f"{self.client.workspace_container}/{case_name}",
            timeout=300,
        )

        if not result.success:
            return {"error": result.stderr}

        # Parse checkMesh output
        metrics = self._parse_checkMesh_metrics(result.stdout)
        return metrics

    def get_mesh_info(self, case_name: str) -> Dict[str, Any]:
        """
        Get information about the mesh for a case.

        Args:
            case_name: Name of the case

        Returns:
            Dictionary with mesh information
        """
        case_path = self.client.workspace_host / case_name
        poly_mesh = case_path / "constant" / "polyMesh"

        if not poly_mesh.exists():
            return {"exists": False, "type": None}

        # Try to get mesh stats
        check_result = self.run_checkMesh(case_name)

        return {
            "exists": True,
            "type": "polyMesh" if poly_mesh.exists() else "unknown",
            "metrics": check_result,
        }

    def _parse_blockMesh_metrics(self, output: str) -> Dict[str, Any]:
        """Parse blockMesh output for metrics"""
        metrics = {}

        # Simple parsing - in production would use regex
        lines = output.split("\n")
        for line in lines:
            if "cells" in line.lower() and ":" in line:
                try:
                    parts = line.split(":")
                    if len(parts) >= 2:
                        val = parts[1].strip().split()[0]
                        metrics["cells"] = int(val)
                except (ValueError, IndexError):
                    pass

            if "points" in line.lower() and ":" in line:
                try:
                    parts = line.split(":")
                    if len(parts) >= 2:
                        val = parts[1].strip().split()[0]
                        metrics["points"] = int(val)
                except (ValueError, IndexError):
                    pass

        return metrics

    def _parse_checkMesh_metrics(self, output: str) -> Dict[str, Any]:
        """Parse checkMesh output for quality metrics"""
        metrics = {}

        lines = output.split("\n")
        for line in lines:
            line_lower = line.lower().strip()

            # Max aspect ratio
            if "max aspect ratio" in line_lower:
                try:
                    val = line.split("=")[1].strip().split()[0]
                    metrics["max_aspect_ratio"] = float(val)
                except (IndexError, ValueError):
                    pass

            # Max skewness
            if "max skewness" in line_lower:
                try:
                    val = line.split("=")[1].strip().split()[0]
                    metrics["max_skewness"] = float(val)
                except (IndexError, ValueError):
                    pass

            # Non-orthogonality
            if "non-orthogonality max" in line_lower:
                try:
                    val = line.split(":")[1].strip().split()[0]
                    metrics["max_non_orthogonality"] = float(val)
                except (IndexError, ValueError):
                    pass

            # Mesh OK
            if "mesh ok" in line_lower:
                metrics["mesh_ok"] = True

            # Overall quality
            if "checking basic" in line_lower:
                metrics["basic_check"] = line.strip()

        return metrics


def get_default_mesh_adapter() -> MeshDockerAdapter:
    """Get a default configured mesh adapter"""
    return MeshDockerAdapter()
