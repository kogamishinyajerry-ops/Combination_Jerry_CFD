"""
Mesh Builder Service

Main service for mesh building orchestration.
Coordinates between builders, quality evaluators, and exporters.
"""

import time
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime

from .config import MeshBuilderServiceConfig, create_mesh_config
from .schemas import (
    MeshBuildMode,
    MeshConfig,
    MeshReport,
    MeshSummary,
    MeshReadiness,
    MeshStatus,
    PatchMap,
)
from .builders import MeshBuilderRegistry, MeshBuildContext
from .quality import MeshQualityEvaluator, assess_mesh_readiness
from .exporters import (
    PatchMapExporter,
    MeshBuildLogExporter,
    MeshConfigSnapshotExporter,
)
from .constants import MeshArtifactType, MeshErrorMessages


class MeshBuilderService:
    """
    Mesh builder service.

    Orchestrates the mesh building workflow:
    1. Validate inputs
    2. Select builder based on mode
    3. Build mesh
    4. Evaluate quality
    5. Generate patch map
    6. Export artifacts
    """

    def __init__(self, config: Optional[MeshBuilderServiceConfig] = None):
        """
        Initialize mesh builder service.

        Args:
            config: Service configuration
        """
        self.config = config or MeshBuilderServiceConfig()
        self.registry = MeshBuilderRegistry()

    # ==========================================================================
    # Main Entry Point
    # ==========================================================================

    def build_mesh(
        self,
        case_id: int,
        fluid_domain_path: str,
        boundary_candidates_path: Optional[str] = None,
        region_map_path: Optional[str] = None,
        domain_report_path: Optional[str] = None,
        build_mode: MeshBuildMode = MeshBuildMode.GMSH,
        mesh_config_overrides: Optional[Dict[str, Any]] = None,
    ) -> MeshReport:
        """
        Build mesh for a case.

        Args:
            case_id: Case identifier
            fluid_domain_path: Path to fluid domain geometry from Step 3
            boundary_candidates_path: Path to boundary_candidates.json from Step 3
            region_map_path: Path to region_map.json from Step 3
            domain_report_path: Path to domain_report.json from Step 3
            build_mode: Mesh building mode
            mesh_config_overrides: Optional config overrides

        Returns:
            MeshReport with all results
        """
        started_at = datetime.utcnow()

        # Create output directory
        output_dir = self.config.output_base_dir / f"case_{case_id}"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Create mesh config
        mesh_config = create_mesh_config(
            build_mode=build_mode,
            **(mesh_config_overrides or {})
        )

        try:
            # 1. Validate Step 3 artifacts
            if self.config.validate_step3_artifacts:
                is_ready, blocking_reasons = self._validate_step3_artifacts(
                    fluid_domain_path,
                    boundary_candidates_path,
                    region_map_path,
                )
                if not is_ready:
                    return self._create_failure_report(
                        case_id=case_id,
                        build_mode=build_mode,
                        started_at=started_at,
                        error_reason="Step 3 artifacts validation failed",
                        blocking_reasons=blocking_reasons,
                        mesh_config=mesh_config,
                        output_dir=output_dir,
                    )

            # 2. Get builder
            builder = self.registry.create_builder(build_mode)
            if builder is None:
                return self._create_failure_report(
                    case_id=case_id,
                    build_mode=build_mode,
                    started_at=started_at,
                    error_reason=f"Builder not available for mode: {build_mode.value}",
                    blocking_reasons=[f"Build mode {build_mode.value} is not registered"],
                    mesh_config=mesh_config,
                    output_dir=output_dir,
                )

            # 3. Create build context
            context = MeshBuildContext(
                case_id=case_id,
                fluid_domain_path=Path(fluid_domain_path),
                boundary_candidates_path=Path(boundary_candidates_path) if boundary_candidates_path else None,
                region_map_path=Path(region_map_path) if region_map_path else None,
                domain_report_path=Path(domain_report_path) if domain_report_path else None,
                output_dir=output_dir,
                config=mesh_config,
            )

            # 4. Validate readiness
            is_ready, blocking_reasons = builder.validate_readiness(context)
            if not is_ready:
                return self._create_failure_report(
                    case_id=case_id,
                    build_mode=build_mode,
                    started_at=started_at,
                    error_reason="Mesh building readiness check failed",
                    blocking_reasons=blocking_reasons,
                    mesh_config=mesh_config,
                    output_dir=output_dir,
                )

            # 5. Build mesh
            build_result = builder.build(context)

            # 6. Evaluate quality
            if self.config.enable_quality_evaluation and build_result.quality_metrics:
                evaluator = MeshQualityEvaluator(thresholds=None)  # Use defaults
                is_ready, readiness, warnings = evaluator.evaluate(
                    build_result.quality_metrics,
                    build_result.patch_map or PatchMap(case_id=case_id, patches=[]),
                )
            else:
                # Default readiness if evaluation disabled
                readiness = MeshReadiness(
                    mesh_ready=build_result.success,
                    blocking_reasons=[],
                    warnings=build_result.warnings,
                    recommended_next_step="proceed_to_step5" if build_result.success else "review_blocking_issues",
                    quality_gate_passed=build_result.success,
                    patch_map_complete=build_result.patch_map is not None,
                )

            # 7. Export artifacts
            self._export_artifacts(
                case_id=case_id,
                build_result=build_result,
                mesh_config=mesh_config,
                readiness=readiness,
                output_dir=output_dir,
            )

            # 8. Create report
            finished_at = datetime.utcnow()
            duration = (finished_at - started_at).total_seconds()

            report = self._create_success_report(
                case_id=case_id,
                build_mode=build_mode,
                started_at=started_at,
                finished_at=finished_at,
                duration=duration,
                build_result=build_result,
                mesh_config=mesh_config,
                readiness=readiness,
                output_dir=output_dir,
            )

            return report

        except Exception as e:
            # Unexpected error
            finished_at = datetime.utcnow()
            duration = (finished_at - started_at).total_seconds()

            return self._create_failure_report(
                case_id=case_id,
                build_mode=build_mode,
                started_at=started_at,
                error_reason=f"Unexpected error: {str(e)}",
                blocking_reasons=[str(e)],
                mesh_config=mesh_config,
                output_dir=output_dir,
            )

    # ==========================================================================
    # Validation
    # ==========================================================================

    def _validate_step3_artifacts(
        self,
        fluid_domain_path: str,
        boundary_candidates_path: Optional[str],
        region_map_path: Optional[str],
    ) -> tuple[bool, List[str]]:
        """Validate Step 3 artifacts"""
        errors = []

        # Check fluid domain geometry
        fluid_path = Path(fluid_domain_path)
        if not fluid_path.exists():
            errors.append(f"Fluid domain geometry not found: {fluid_domain_path}")
        elif fluid_path.stat().st_size == 0:
            errors.append(f"Fluid domain geometry is empty: {fluid_domain_path}")

        # Check boundary candidates
        if boundary_candidates_path:
            bc_path = Path(boundary_candidates_path)
            if not bc_path.exists():
                errors.append(f"Boundary candidates file not found: {boundary_candidates_path}")

        # Check region map
        if region_map_path:
            rm_path = Path(region_map_path)
            if not rm_path.exists():
                errors.append(f"Region map file not found: {region_map_path}")

        return len(errors) == 0, errors

    def validate_build_readiness(
        self,
        domain_report: Optional[Dict[str, Any]] = None,
    ) -> tuple[bool, List[str]]:
        """
        Validate that domain is ready for meshing.

        Args:
            domain_report: Domain report from Step 3

        Returns:
            Tuple of (is_ready, blocking_reasons)
        """
        blocking = []

        if domain_report is None:
            blocking.append("Domain report not available")
            return False, blocking

        # Check domain build success
        summary = domain_report.get('summary', {})
        if not summary.get('success', False):
            blocking.append(f"Domain build failed: {summary.get('blocking_reason', 'Unknown reason')}")

        # Check for fluid domain
        if not summary.get('fluid_domain_created', False):
            blocking.append("Fluid domain was not created in Step 3")

        return len(blocking) == 0, blocking

    # ==========================================================================
    # Artifact Export
    # ==========================================================================

    def _export_artifacts(
        self,
        case_id: int,
        build_result: Any,
        mesh_config: MeshConfig,
        readiness: MeshReadiness,
        output_dir: Path,
    ) -> None:
        """Export all artifacts"""
        # Export patch map
        if build_result.patch_map:
            patch_map_path = output_dir / f"patch_map_{case_id}.json"
            patch_map_exporter = PatchMapExporter()
            patch_map_exporter.export(build_result.patch_map, patch_map_path)

        # Export build log
        if self.config.enable_detailed_logging:
            build_log_path = output_dir / f"mesh_build_log_{case_id}.json"
            log_exporter = MeshBuildLogExporter()
            log_exporter.export(
                case_id=case_id,
                build_record=build_result.build_record,
                quality_metrics=build_result.quality_metrics,
                output_path=build_log_path,
            )

        # Export config snapshot
        config_path = output_dir / f"mesh_config_{case_id}.json"
            config_exporter = MeshConfigSnapshotExporter()
            config_exporter.export(
                case_id=case_id,
                config=mesh_config,
                output_path=config_path,
            )

    # ==========================================================================
    # Report Creation
    # ==========================================================================

    def _create_success_report(
        self,
        case_id: int,
        build_mode: MeshBuildMode,
        started_at: datetime,
        finished_at: datetime,
        duration: float,
        build_result: Any,
        mesh_config: MeshConfig,
        readiness: MeshReadiness,
        output_dir: Path,
    ) -> MeshReport:
        """Create success report"""
        # Create summary
        summary = MeshSummary(
            build_mode=build_mode,
            success=build_result.success,
            status=build_result.status,
            blocking_reason=None,
            patch_count=len(build_result.patch_map.patches) if build_result.patch_map else 0,
            element_count=build_result.quality_metrics.element_count if build_result.quality_metrics else 0,
            quality_gate_result=readiness.quality_gate_passed,
            readiness=readiness,
        )

        # Determine paths
        raw_mesh_path = str(build_result.raw_mesh_path)
        patch_map_path = str(output_dir / f"patch_map_{case_id}.json")
        build_log_path = str(output_dir / f"mesh_build_log_{case_id}.json") if self.config.enable_detailed_logging else None

        return MeshReport(
            case_id=case_id,
            build_mode=build_mode,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration,
            config=mesh_config,
            build_record=build_result.build_record,
            summary=summary,
            quality_metrics=build_result.quality_metrics,
            patch_map_path=patch_map_path,
            raw_mesh_path=raw_mesh_path,
            converted_mesh_path=build_result.converted_mesh_path,
            build_log_path=build_log_path,
            metadata={
                'service_version': 'v1',
                'builder_used': build_mode.value,
            },
        )

    def _create_failure_report(
        self,
        case_id: int,
        build_mode: MeshBuildMode,
        started_at: datetime,
        error_reason: str,
        blocking_reasons: List[str],
        mesh_config: MeshConfig,
        output_dir: Path,
    ) -> MeshReport:
        """Create failure report"""
        from .schemas import MeshBuildRecord, MeshQualityMetrics, MeshReadiness, MeshSummary

        finished_at = datetime.utcnow()
        duration = (finished_at - started_at).total_seconds()

        # Create minimal build record
        build_record = MeshBuildRecord(
            builder_name=build_mode.value,
            success=False,
            message=error_reason,
            parameters={},
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration,
            errors=blocking_reasons,
        )

        # Create minimal quality metrics
        quality_metrics = MeshQualityMetrics(
            node_count=0,
            element_count=0,
            invalid_element_count=0,
            min_quality=0.0,
            max_quality=0.0,
            boundary_group_count=0,
            volume_region_count=0,
            warnings=[],
            notes=["Mesh building failed, no quality metrics available"],
        )

        # Create readiness
        readiness = MeshReadiness(
            mesh_ready=False,
            blocking_reasons=blocking_reasons,
            warnings=[],
            recommended_next_step="review_blocking_issues",
            quality_gate_passed=False,
            patch_map_complete=False,
        )

        # Create summary
        summary = MeshSummary(
            build_mode=build_mode,
            success=False,
            status=MeshStatus.FAILED,
            blocking_reason=error_reason,
            patch_count=0,
            element_count=0,
            quality_gate_result=False,
            readiness=readiness,
        )

        return MeshReport(
            case_id=case_id,
            build_mode=build_mode,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration,
            config=mesh_config,
            build_record=build_record,
            summary=summary,
            quality_metrics=quality_metrics,
            patch_map_path="",
            raw_mesh_path="",
            converted_mesh_path=None,
            build_log_path=None,
            metadata={
                'service_version': 'v1',
                'error': error_reason,
            },
        )

    # ==========================================================================
    # Utility Methods
    # ==========================================================================

    def get_supported_modes(self) -> List[MeshBuildMode]:
        """Get list of supported mesh build modes"""
        return [
            mode for mode in [MeshBuildMode.GMSH, MeshBuildMode.SNAPPY_FALLBACK]
            if self.registry.is_registered(mode)
        ]

    def get_default_config(self, build_mode: MeshBuildMode) -> MeshConfig:
        """Get default configuration for a build mode"""
        return create_mesh_config(build_mode)
