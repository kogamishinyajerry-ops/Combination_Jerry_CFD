"""
Gmsh Mesh Builder

Implementation of mesh building using Gmsh Python API.
This is the primary meshing route for v1.
"""

import time
import gc
from typing import Optional, List, Dict, Any
from pathlib import Path
from datetime import datetime

from .base import BaseMeshBuilder, MeshBuildContext, MeshBuilderResult
from ..schemas import MeshBuildMode, MeshStatus, MeshConfig, PatchMap, PatchMapEntry, PatchType, CandidateType
from ..constants import GmshConstants, MeshErrorMessages


class GmshBuilder(BaseMeshBuilder):
    """
    Gmsh-based mesh builder.

    Uses the Gmsh Python API for headless mesh generation. Supports 3D
    tetrahedral meshing with basic quality optimization.
    """

    build_mode = MeshBuildMode.GMSH

    def __init__(self, config: Optional[Any] = None):
        """
        Initialize Gmsh builder.

        Args:
            config: GmshBuilderConfig instance
        """
        from ..config import GmshBuilderConfig

        super().__init__(config)
        self.config: GmshBuilderConfig = config or GmshBuilderConfig()
        self._gmsh = None
        self._model = None

    # =============================================================================
    # Main Build Method
    # =============================================================================

    def build(self, context: MeshBuildContext) -> MeshBuilderResult:
        """
        Build mesh using Gmsh.

        Args:
            context: Mesh building context

        Returns:
            MeshBuilderResult with all outputs
        """
        started_at = datetime.utcnow()
        warnings: List[str] = []
        errors: List[str] = []

        try:
            # 1. Validate context
            is_valid, validation_errors = self.validate_context(context)
            if not is_valid:
                return self._create_error_result(
                    context, started_at, "Context validation failed", validation_errors
                )

            # 2. Initialize Gmsh
            if not self._initialize_gmsh():
                return self._create_error_result(
                    context, started_at, "Failed to initialize Gmsh"
                )

            # 3. Load geometry
            geom_ok, geom_errors = self._load_geometry(context.fluid_domain_path)
            if not geom_ok:
                return self._create_error_result(
                    context, started_at, "Failed to load geometry", geom_errors
                )

            # 4. Create mesh
            mesh_ok, mesh_warnings = self._create_mesh(context.config)
            if not mesh_ok:
                return self._create_error_result(
                    context, started_at, "Failed to create mesh"
                )

            warnings.extend(mesh_warnings)

            # 5. Optimize mesh (if enabled)
            if self.config.optimize:
                opt_ok, opt_warnings = self._optimize_mesh()
                if not opt_ok:
                    warnings.append("Mesh optimization failed, continuing with unoptimized mesh")
                else:
                    warnings.extend(opt_warnings)

            # 6. Save mesh
            raw_mesh_path = self._get_output_path(context, '.msh')
            save_ok, save_errors = self._save_mesh(raw_mesh_path)
            if not save_ok:
                return self._create_error_result(
                    context, started_at, "Failed to save mesh", save_errors
                )

            # 7. Compute quality metrics
            quality_metrics = self._compute_quality_metrics()

            # 8. Generate patch map
            patch_map = self._generate_patch_map(context)

            # 9. Finalize
            finished_at = datetime.utcnow()

            # 10. Determine status
            status = self._determine_status(quality_metrics, warnings)

            # 11. Create build record
            build_record = self._create_build_record(
                success=True,
                message="Mesh built successfully with Gmsh",
                parameters=self._get_parameters_snapshot(),
                started_at=started_at,
                finished_at=finished_at,
                warnings=warnings,
                output_paths={
                    'raw_mesh': str(raw_mesh_path),
                    'patch_map': str(self._get_output_path(context, '_patch_map.json')),
                }
            )

            return MeshBuilderResult(
                success=True,
                status=status,
                raw_mesh_path=raw_mesh_path,
                build_record=build_record,
                quality_metrics=quality_metrics,
                patch_map=patch_map,
                warnings=warnings,
                metadata={
                    'builder_version': 'gmsh_4.x',
                    'algorithm': self.config.algorithm,
                    'optimize': self.config.optimize,
                }
            )

        except Exception as e:
            errors.append(f"Unexpected error: {str(e)}")
            return self._create_error_result(
                context, started_at, "Unexpected error during mesh building", errors
            )

        finally:
            # Always finalize Gmsh
            self._finalize_gmsh()

    # =============================================================================
    # Validation
    # =============================================================================

    def validate_context(self, context: MeshBuildContext) -> tuple[bool, List[str]]:
        """Validate mesh building context"""
        errors = []

        # Check geometry file
        geom_valid, geom_errors = self._validate_geometry_file(context.fluid_domain_path)
        if not geom_valid:
            errors.extend(geom_errors)

        # Check config
        if context.config.characteristic_length_min >= context.config.characteristic_length_max:
            errors.append(
                "characteristic_length_min must be less than characteristic_length_max"
            )

        if context.config.global_size <= 0:
            errors.append("global_size must be positive")

        return len(errors) == 0, errors

    def validate_readiness(self, context: MeshBuildContext) -> tuple[bool, List[str]]:
        """Validate readiness for meshing"""
        is_valid, errors = self.validate_context(context)

        # Additional readiness checks
        if context.boundary_candidates_path and not context.boundary_candidates_path.exists():
            errors.append(f"Boundary candidates file not found: {context.boundary_candidates_path}")

        if context.region_map_path and not context.region_map_path.exists():
            errors.append(f"Region map file not found: {context.region_map_path}")

        return len(errors) == 0, errors

    # =============================================================================
    # Gmsh Operations
    # =============================================================================

    def _initialize_gmsh(self) -> bool:
        """Initialize Gmsh Python API"""
        try:
            import gmsh

            self._gmsh = gmsh
            gmsh.initialize()
            gmsh.option.setNumber("General.Terminal", 1)  # Enable output

            # Set options from config
            gmsh.option.setNumber("Mesh.Algorithm", self.config.algorithm)
            gmsh.option.setNumber("Mesh.Algorithm3D", self.config.algorithm)

            # Optimization
            if self.config.optimize:
                gmsh.option.setNumber("Mesh.Optimize", 1)
                gmsh.option.setNumber(
                    "Mesh.OptimizeThreshold",
                    self.config.optimize_quality_threshold
                )

            return True

        except ImportError:
            return False
        except Exception as e:
            return False

    def _load_geometry(self, geometry_path: Path) -> tuple[bool, List[str]]:
        """Load geometry file into Gmsh"""
        try:
            # Create model
            self._model = self._gmsh.model
            self._model.add("mesh_model")

            # Load geometry
            # Try different formats based on extension
            ext = geometry_path.suffix.lower()

            if ext in ['.step', '.stp']:
                self._gmsh.merge(str(geometry_path))
            elif ext in ['.brep', '.breap']:
                self._gmsh.merge(str(geometry_path))
            elif ext in ['.iges', '.igs']:
                self._gmsh.merge(str(geometry_path))
            else:
                # Try generic merge
                self._gmsh.merge(str(geometry_path))

            # Synchronize model
            self._model.occ.synchronize()

            return True, []

        except Exception as e:
            return False, [f"Failed to load geometry: {str(e)}"]

    def _create_mesh(self, config: MeshConfig) -> tuple[bool, List[str]]:
        """Create mesh from geometry"""
        warnings = []

        try:
            # Set mesh size
            self._gmsh.option.setNumber("Mesh.CharacteristicLengthMin", config.characteristic_length_min)
            self._gmsh.option.setNumber("Mesh.CharacteristicLengthMax", config.characteristic_length_max)

            # Create mesh
            self._model.mesh.generate(3)  # 3D mesh

            # Check if mesh was created
            node_tags = self._model.mesh.getNodes()[0]
            if len(node_tags) == 0:
                return False, ["No nodes generated"]

            return True, warnings

        except Exception as e:
            return False, [f"Failed to create mesh: {str(e)}"]

    def _optimize_mesh(self) -> tuple[bool, List[str]]:
        """Optimize mesh quality"""
        warnings = []

        try:
            # Run optimization
            self._gmsh.option.setNumber("Mesh.OptimizeAlgorithm", self.config.optimize_algorithm)

            for i in range(self.config.optimize_max_iterations):
                self._model.mesh.optimize(
                    self.config.optimize_algorithm,
                    self.config.optimize_quality_threshold
                )

            return True, warnings

        except Exception as e:
            warnings.append(f"Optimization warning: {str(e)}")
            return False, warnings

    def _save_mesh(self, output_path: Path) -> tuple[bool, List[str]]:
        """Save mesh to file"""
        try:
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Save in Gmsh format (version 2.2)
            self._gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists() or output_path.stat().st_size == 0:
                return False, ["Output file is empty or not created"]

            return True, []

        except Exception as e:
            return False, [f"Failed to save mesh: {str(e)}"]

    def _finalize_gmsh(self) -> None:
        """Finalize Gmsh and clean up"""
        if self._gmsh is not None:
            try:
                self._gmsh.finalize()
            except:
                pass
            finally:
                self._gmsh = None
                self._model = None

    # =============================================================================
    # Quality Metrics
    # =============================================================================

    def _compute_quality_metrics(self) -> Optional[Any]:
        """
        Compute mesh quality metrics.

        Returns a MeshQualityMetrics object or None if computation fails.
        """
        from ..schemas import MeshQualityMetrics

        try:
            # Get mesh statistics
            node_tags = self._model.mesh.getNodes()[0]
            element_types = self._model.mesh.getElementTypes()[0]
            element_tags = self._model.mesh.getElements()[0]

            node_count = len(node_tags)
            element_count = sum(len(tags) for tags in element_tags) if element_tags else 0

            # Compute element qualities
            # For 3D tetrahedral elements, quality is measured by eta metric
            qualities = []
            invalid_count = 0

            for element_type in element_types:
                try:
                    element_qualities = self._model.mesh.getQuality(
                        element_type, [0], "eta"
                    )
                    qualities.extend(element_qualities)
                except:
                    pass

            if qualities:
                min_quality = float(min(qualities))
                max_quality = float(max(qualities))
                avg_quality = float(sum(qualities) / len(qualities))

                # Count invalid elements (quality < threshold)
                from ..constants import QualityThresholds
                invalid_count = sum(
                    1 for q in qualities
                    if q < QualityThresholds.MIN_ELEMENT_QUALITY
                )
            else:
                min_quality = 0.0
                max_quality = 0.0
                avg_quality = None
                invalid_count = 0

            # Get boundary info
            boundary_group_count = len(self._model.getPhysicalGroups(2))  # 2D boundaries

            return MeshQualityMetrics(
                node_count=node_count,
                element_count=element_count,
                invalid_element_count=invalid_count,
                min_quality=min_quality,
                max_quality=max_quality,
                avg_quality=avg_quality,
                boundary_group_count=boundary_group_count,
                volume_region_count=1,  # Single fluid domain
                warnings=[] if invalid_count == 0 else [f"{invalid_count} invalid elements detected"],
                notes=["Computed using Gmsh quality metrics (eta measure)"]
            )

        except Exception as e:
            # Return minimal metrics on error
            return MeshQualityMetrics(
                node_count=0,
                element_count=0,
                invalid_element_count=0,
                min_quality=0.0,
                max_quality=0.0,
                warnings=[f"Quality computation failed: {str(e)}"],
                notes=["Quality metrics unavailable due to computation error"]
            )

    # =============================================================================
    # Patch Map Generation
    # =============================================================================

    def _generate_patch_map(self, context: MeshBuildContext) -> PatchMap:
        """
        Generate patch map from boundary candidates.

        Bridges Step 3 boundary_candidates to Step 5 OpenFOAM patches.
        """
        from ..quality.readiness import generate_patch_map_from_candidates

        # Use the quality module to generate patch map
        return generate_patch_map_from_candidates(
            case_id=context.case_id,
            boundary_candidates=context.boundary_candidates,
            region_map=context.region_map,
            gmsh_model=self._model,
        )

    # =============================================================================
    # Helper Methods
    # =============================================================================

    def _determine_status(self, quality_metrics, warnings) -> MeshStatus:
        """Determine mesh status based on quality and warnings"""
        from ..constants import QualityThresholds

        if quality_metrics is None:
            return MeshStatus.FAILED

        # Check for blocking issues
        if quality_metrics.invalid_element_count > QualityThresholds.MAX_INVALID_ELEMENTS:
            return MeshStatus.FAILED

        if quality_metrics.element_count < QualityThresholds.MIN_ELEMENT_COUNT:
            return MeshStatus.FAILED

        # Check for partial success (warnings)
        if quality_metrics.invalid_element_count > 0 or len(warnings) > 0:
            return MeshStatus.PARTIAL

        return MeshStatus.SUCCESS

    def _get_parameters_snapshot(self) -> Dict[str, Any]:
        """Get snapshot of current parameters"""
        return {
            'algorithm': self.config.algorithm,
            'optimize': self.config.optimize,
            'optimize_algorithm': self.config.optimize_algorithm,
            'optimize_threshold': self.config.optimize_quality_threshold,
            'characteristic_length_min': self.config.base_config.characteristic_length_min,
            'characteristic_length_max': self.config.base_config.characteristic_length_max,
            'global_size': self.config.base_config.global_size,
        }

    def _create_error_result(
        self,
        context: MeshBuildContext,
        started_at: datetime,
        message: str,
        errors: Optional[List[str]] = None,
    ) -> MeshBuilderResult:
        """Create error result"""
        finished_at = datetime.utcnow()

        build_record = self._create_build_record(
            success=False,
            message=message,
            parameters={},
            started_at=started_at,
            finished_at=finished_at,
            errors=errors or [],
        )

        return MeshBuilderResult(
            success=False,
            status=MeshStatus.FAILED,
            raw_mesh_path=context.output_dir / f"mesh_{context.case_id}_failed.msh",
            build_record=build_record,
            errors=errors or [],
        )


# =============================================================================
# Register Builder
# =============================================================================

from .registry import register_mesh_builder

@register_mesh_builder
class _RegisteredGmshBuilder(GmshBuilder):
    """Decorator-registered Gmsh builder"""
    pass
