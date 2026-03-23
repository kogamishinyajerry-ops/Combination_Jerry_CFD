"""
Base Mesh Builder

Abstract base class for all mesh builders (Gmsh, snappyHexMesh, etc.).
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime

from ..schemas import (
    MeshConfig,
    MeshBuildRecord,
    MeshQualityMetrics,
    PatchMap,
    MeshStatus,
    MeshBuildMode,
)


class MeshBuildContext:
    """
    Context object passed to mesh builders.

    Contains all input data needed for mesh building.
    """
    def __init__(
        self,
        case_id: int,
        fluid_domain_path: Path,
        boundary_candidates_path: Optional[Path] = None,
        region_map_path: Optional[Path] = None,
        domain_report_path: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        config: Optional[MeshConfig] = None,
    ):
        self.case_id = case_id
        self.fluid_domain_path = fluid_domain_path
        self.boundary_candidates_path = boundary_candidates_path
        self.region_map_path = region_map_path
        self.domain_report_path = domain_report_path
        self.output_dir = output_dir or Path("output/mesh")
        self.config = config or MeshConfig()

        # Loaded data (cached)
        self._boundary_candidates: Optional[List[Dict[str, Any]]] = None
        self._region_map: Optional[Dict[str, Any]] = None
        self._domain_report: Optional[Dict[str, Any]] = None

    @property
    def boundary_candidates(self) -> List[Dict[str, Any]]:
        """Lazy load boundary candidates"""
        if self._boundary_candidates is None and self.boundary_candidates_path:
            import json
            with open(self.boundary_candidates_path, 'r') as f:
                self._boundary_candidates = json.load(f)
        return self._boundary_candidates or []

    @property
    def region_map(self) -> Dict[str, Any]:
        """Lazy load region map"""
        if self._region_map is None and self.region_map_path:
            import json
            with open(self.region_map_path, 'r') as f:
                self._region_map = json.load(f)
        return self._region_map or {}

    @property
    def domain_report(self) -> Dict[str, Any]:
        """Lazy load domain report"""
        if self._domain_report is None and self.domain_report_path:
            import json
            with open(self.domain_report_path, 'r') as f:
                self._domain_report = json.load(f)
        return self._domain_report or {}


class MeshBuilderResult:
    """
    Result object returned by mesh builders.

    Contains all outputs from the mesh building process.
    """
    def __init__(
        self,
        success: bool,
        status: MeshStatus,
        raw_mesh_path: Path,
        build_record: MeshBuildRecord,
        quality_metrics: Optional[MeshQualityMetrics] = None,
        patch_map: Optional[PatchMap] = None,
        converted_mesh_path: Optional[Path] = None,
        warnings: Optional[List[str]] = None,
        errors: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.success = success
        self.status = status
        self.raw_mesh_path = raw_mesh_path
        self.build_record = build_record
        self.quality_metrics = quality_metrics
        self.patch_map = patch_map
        self.converted_mesh_path = converted_mesh_path
        self.warnings = warnings or []
        self.errors = errors or []
        self.metadata = metadata or {}


class BaseMeshBuilder(ABC):
    """
    Abstract base class for mesh builders.

    All mesh builders (Gmsh, snappyHexMesh, etc.) must inherit from this class
    and implement the required methods.
    """

    # Subclasses must define their build mode
    build_mode: MeshBuildMode = None

    def __init__(self, config: Optional[Any] = None):
        """
        Initialize the mesh builder.

        Args:
            config: Builder-specific configuration
        """
        self.config = config

    @abstractmethod
    def build(self, context: MeshBuildContext) -> MeshBuilderResult:
        """
        Build a mesh from the given context.

        This is the main entry point for mesh building. Subclasses must
        implement this method to perform the actual meshing.

        Args:
            context: Mesh building context with input data

        Returns:
            MeshBuilderResult with all outputs
        """
        pass

    @abstractmethod
    def validate_context(self, context: MeshBuildContext) -> tuple[bool, List[str]]:
        """
        Validate the mesh building context.

        Checks that all required inputs are present and valid.

        Args:
            context: Mesh building context

        Returns:
            Tuple of (is_valid, error_messages)
        """
        pass

    def validate_readiness(self, context: MeshBuildContext) -> tuple[bool, List[str]]:
        """
        Validate that inputs are ready for meshing.

        This is a higher-level check that validates not just the presence
        of inputs, but their suitability for meshing.

        Args:
            context: Mesh building context

        Returns:
            Tuple of (is_ready, blocking_reasons)
        """
        # Default implementation just validates context
        is_valid, errors = self.validate_context(context)
        return is_valid, errors

    def get_supported_formats(self) -> List[str]:
        """
        Get list of supported input geometry formats.

        Returns:
            List of supported file extensions (e.g., ['.step', '.brep'])
        """
        return ['.step', '.stp', '.brep', '.iges', '.igs']

    def get_output_format(self) -> str:
        """
        Get the output mesh format.

        Returns:
            File extension for output mesh (e.g., '.msh')
        """
        return '.msh'

    def supports_conversion_to(self, format: str) -> bool:
        """
        Check if this builder supports conversion to a target format.

        Args:
            format: Target format (e.g., 'openfoam', 'vtk')

        Returns:
            True if conversion is supported
        """
        # Default: no conversion support
        return False

    # =============================================================================
    # Helper Methods (can be overridden by subclasses)
    # =============================================================================

    def _create_build_record(
        self,
        success: bool,
        message: str,
        parameters: Dict[str, Any],
        started_at: datetime,
        finished_at: Optional[datetime] = None,
        warnings: Optional[List[str]] = None,
        errors: Optional[List[str]] = None,
        output_paths: Optional[Dict[str, str]] = None,
    ) -> MeshBuildRecord:
        """Create a MeshBuildRecord object"""
        duration = None
        if finished_at and started_at:
            duration = (finished_at - started_at).total_seconds()

        return MeshBuildRecord(
            builder_name=self.build_mode.value,
            success=success,
            message=message,
            parameters=parameters,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration,
            warnings=warnings or [],
            errors=errors or [],
            output_paths=output_paths or {},
        )

    def _get_output_path(self, context: MeshBuildContext, suffix: str) -> Path:
        """Get output path for a given file suffix"""
        context.output_dir.mkdir(parents=True, exist_ok=True)
        return context.output_dir / f"mesh_{context.case_id}{suffix}"

    def _validate_geometry_file(self, geometry_path: Path) -> tuple[bool, List[str]]:
        """Validate that geometry file exists and is readable"""
        errors = []

        if not geometry_path.exists():
            errors.append(f"Geometry file not found: {geometry_path}")
            return False, errors

        if not geometry_path.is_file():
            errors.append(f"Geometry path is not a file: {geometry_path}")
            return False, errors

        # Check file extension
        valid_extensions = self.get_supported_formats()
        if geometry_path.suffix.lower() not in valid_extensions:
            errors.append(
                f"Unsupported geometry format: {geometry_path.suffix}. "
                f"Supported: {', '.join(valid_extensions)}"
            )
            return False, errors

        # Check file is not empty
        if geometry_path.stat().st_size == 0:
            errors.append(f"Geometry file is empty: {geometry_path}")
            return False, errors

        return True, []

    def _load_json_artifact(self, path: Optional[Path]) -> Optional[Dict[str, Any]]:
        """Safely load a JSON artifact"""
        if path is None or not path.exists():
            return None

        try:
            import json
            with open(path, 'r') as f:
                return json.load(f)
        except Exception as e:
            # Log error but don't fail
            return None
