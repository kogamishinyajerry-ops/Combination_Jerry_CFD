"""
Path management for CFD-AI Workbench.

This module manages all file system paths used by the system,
including workspace, project directories, and artifact locations.
"""

from pathlib import Path
from typing import Optional


class PathManager:
    """
    Centralized path management for the CFD-AI Workbench.

    This class provides a single source of truth for all file system paths,
    making it easier to reorganize the directory structure in the future.
    """

    def __init__(self, root_dir: Optional[Path] = None):
        """
        Initialize the path manager.

        Args:
            root_dir: Root directory of the project. If None, uses current working directory.
        """
        self.root = Path(root_dir) if root_dir else Path.cwd()

    @property
    def workspace(self) -> Path:
        """Get the workspace directory root."""
        ws = self.root / "workspace"
        ws.mkdir(exist_ok=True)
        return ws

    @property
    def projects_dir(self) -> Path:
        """Get the directory containing all project data."""
        pd = self.workspace / "projects"
        pd.mkdir(exist_ok=True)
        return pd

    @property
    def cache_dir(self) -> Path:
        """Get the cache directory for temporary files."""
        cd = self.workspace / "cache"
        cd.mkdir(exist_ok=True)
        return cd

    @property
    def upload_dir(self) -> Path:
        """Get the directory for uploaded files."""
        ud = self.workspace / "uploads"
        ud.mkdir(exist_ok=True)
        return ud

    @property
    def uploads_dir(self) -> Path:
        """Compatibility alias used by the existing Step 1 startup scripts."""
        return self.upload_dir

    def get_project_dir(self, project_id: int) -> Path:
        """
        Get the directory for a specific project.

        Args:
            project_id: The project ID

        Returns:
            Path to the project directory
        """
        pd = self.projects_dir / f"project_{project_id:06d}"
        pd.mkdir(exist_ok=True)
        return pd

    def get_case_dir(self, project_id: int, case_id: int) -> Path:
        """
        Get the directory for a specific case.

        Args:
            project_id: The project ID
            case_id: The case ID

        Returns:
            Path to the case directory
        """
        cd = self.get_project_dir(project_id) / f"case_{case_id:06d}"
        cd.mkdir(exist_ok=True)
        return cd

    def get_case_input_path(self, project_id: int, case_id: int, filename: str) -> Path:
        """
        Get the path for an input file within a case.

        Args:
            project_id: The project ID
            case_id: The case ID
            filename: The input file name

        Returns:
            Path to the input file location
        """
        input_dir = self.get_case_dir(project_id, case_id) / "input"
        input_dir.mkdir(exist_ok=True)
        return input_dir / filename

    def get_case_artifacts_dir(self, project_id: int, case_id: int) -> Path:
        """
        Get the artifacts directory for a case.

        Args:
            project_id: The project ID
            case_id: The case ID

        Returns:
            Path to the artifacts directory
        """
        ad = self.get_case_dir(project_id, case_id) / "artifacts"
        ad.mkdir(exist_ok=True)
        return ad

    def get_artifact_path(
        self, project_id: int, case_id: int, artifact_type: str, filename: str
    ) -> Path:
        """
        Get the path for a specific artifact.

        Args:
            project_id: The project ID
            case_id: The case ID
            artifact_type: The type of artifact (e.g., 'mesh', 'quality_report')
            filename: The artifact file name

        Returns:
            Path to the artifact location
        """
        type_dir = self.get_case_artifacts_dir(project_id, case_id) / artifact_type
        type_dir.mkdir(exist_ok=True)
        return type_dir / filename

    def get_cad_dir(self, project_id: int, case_id: int) -> Path:
        """Get the CAD processing directory for a case."""
        cad_dir = self.get_case_artifacts_dir(project_id, case_id) / "cad"
        cad_dir.mkdir(exist_ok=True)
        return cad_dir

    def get_mesh_dir(self, project_id: int, case_id: int) -> Path:
        """Get the mesh output directory for a case."""
        mesh_dir = self.get_case_artifacts_dir(project_id, case_id) / "mesh"
        mesh_dir.mkdir(exist_ok=True)
        return mesh_dir

    def get_foam_dir(self, project_id: int, case_id: int) -> Path:
        """Get the OpenFOAM case directory for a case."""
        foam_dir = self.get_case_artifacts_dir(project_id, case_id) / "openfoam"
        foam_dir.mkdir(exist_ok=True)
        return foam_dir

    def get_results_dir(self, project_id: int, case_id: int) -> Path:
        """Get the results directory for a case."""
        results_dir = self.get_case_artifacts_dir(project_id, case_id) / "results"
        results_dir.mkdir(exist_ok=True)
        return results_dir

    def get_logs_dir(self, project_id: int, case_id: int) -> Path:
        """Get the logs directory for a case."""
        logs_dir = self.get_case_dir(project_id, case_id) / "logs"
        logs_dir.mkdir(exist_ok=True)
        return logs_dir

    def get_case_log_path(self, project_id: int, case_id: int) -> Path:
        """Get the path for the main case log file."""
        return self.get_logs_dir(project_id, case_id) / "case.log"

    def get_db_path(self) -> Path:
        """Get the SQLite database path."""
        return self.workspace / "cfd_ai_workbench.db"


# Global path manager instance
_path_manager: Optional[PathManager] = None


def get_path_manager(root_dir: Optional[Path] = None) -> PathManager:
    """
    Get the global path manager instance.

    Args:
        root_dir: Root directory (only used on first call)

    Returns:
        PathManager instance
    """
    global _path_manager
    if _path_manager is None:
        _path_manager = PathManager(root_dir)
    return _path_manager
