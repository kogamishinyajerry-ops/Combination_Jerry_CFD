"""Mesh Builder Service - Step 4 orchestration with governance."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, CaseStatus
from core.domain.models import Case
from core.persistence import get_governance
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger
from services.domain_builder.schemas import DomainReport
from services.mesh_builder.builders import MeshBuildContext, MeshBuilderRegistry
from services.mesh_builder.config import MeshBuilderServiceConfig, create_mesh_config
from services.mesh_builder.schemas import (
    MeshBuildMode,
    MeshBuildRecord,
    MeshConfig,
    MeshQualityMetrics,
    MeshReadiness,
    MeshReport,
    MeshStatus,
    MeshSummary,
)

logger = get_logger(__name__)


class MeshBuilderService:
    """Coordinate Step 4 mesh building with full governance."""

    def __init__(
        self,
        db: Optional[Session] = None,
        config: MeshBuilderServiceConfig | None = None,
    ) -> None:
        self.db = db
        self.config = config or MeshBuilderServiceConfig()
        self.registry = MeshBuilderRegistry()

    def build_mesh(
        self,
        case_id: int,
        fluid_domain_path: str,
        db: Session,
        boundary_candidates_path: str | None = None,
        region_map_path: str | None = None,
        domain_report_path: str | None = None,
        build_mode: MeshBuildMode = MeshBuildMode.GMSH,
        mesh_config_overrides: dict[str, Any] | None = None,
        output_dir: str | None = None,
    ) -> MeshReport:
        """
        Build mesh from fluid domain with full governance.

        Args:
            case_id: Case ID
            fluid_domain_path: Path to fluid domain geometry
            db: Database session
            boundary_candidates_path: Optional path to boundary candidates
            region_map_path: Optional path to region map
            domain_report_path: Optional path to domain report
            build_mode: Mesh build mode
            mesh_config_overrides: Optional config overrides
            output_dir: Optional output directory

        Returns:
            MeshReport with results
        """
        # Initialize governance
        gov = get_governance(db, "mesh_builder")

        # Get case
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        started_at = datetime.utcnow()

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting mesh build (mode={build_mode.value})",
            metadata={
                "input_path": fluid_domain_path,
                "build_mode": build_mode.value,
            },
        )

        try:
            fluid_path = Path(fluid_domain_path)
            if not fluid_path.exists():
                raise ValueError(f"Fluid domain geometry not found: {fluid_domain_path}")

            mesh_config = create_mesh_config(build_mode=build_mode, **(mesh_config_overrides or {}))
            if output_dir is None:
                output_dir = str(fluid_path.parent / "mesh")
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            if self.config.validate_step3_artifacts:
                ready, blocking = self._validate_step3_inputs(
                    fluid_domain_path=fluid_domain_path,
                    boundary_candidates_path=boundary_candidates_path,
                    region_map_path=region_map_path,
                    domain_report_path=domain_report_path,
                )
                if not ready:
                    report = self._create_failure_report(
                        case_id=case_id,
                        build_mode=build_mode,
                        mesh_config=mesh_config,
                        started_at=started_at,
                        finished_at=datetime.utcnow(),
                        blocking_reasons=blocking,
                        message="Step 3 artifacts validation failed",
                    )
                    gov.emit_failed(
                        case_id=case_id,
                        message="Mesh build failed: Step 3 validation failed",
                        metadata={"blocking_reasons": blocking},
                    )
                    return report

            builder = self.registry.create_builder(build_mode)
            if builder is None:
                report = self._create_failure_report(
                    case_id=case_id,
                    build_mode=build_mode,
                    mesh_config=mesh_config,
                    started_at=started_at,
                    finished_at=datetime.utcnow(),
                    blocking_reasons=[f"Builder not available for mode: {build_mode.value}"],
                    message="Mesh builder unavailable",
                )
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Mesh build failed: Builder unavailable for {build_mode.value}",
                )
                return report

            context = MeshBuildContext(
                case_id=case_id,
                fluid_domain_path=fluid_path,
                boundary_candidates_path=Path(boundary_candidates_path) if boundary_candidates_path else None,
                region_map_path=Path(region_map_path) if region_map_path else None,
                domain_report_path=Path(domain_report_path) if domain_report_path else None,
                output_dir=output_path,
                config=mesh_config,
            )
            ready, blocking = builder.validate_readiness(context)
            if not ready:
                report = self._create_failure_report(
                    case_id=case_id,
                    build_mode=build_mode,
                    mesh_config=mesh_config,
                    started_at=started_at,
                    finished_at=datetime.utcnow(),
                    blocking_reasons=blocking,
                    message="Mesh building readiness check failed",
                )
                gov.emit_failed(
                    case_id=case_id,
                    message="Mesh build failed: Readiness check failed",
                    metadata={"blocking_reasons": blocking},
                )
                return report

            result = builder.build(context)
            finished_at = datetime.utcnow()
            readiness = self._assess_readiness(result.quality_metrics, result.patch_map)

            # Save artifacts
            patch_map_path = output_path / f"patch_map_{case_id}.json"
            mesh_quality_path = output_path / f"mesh_quality_{case_id}.json"
            build_log_path = output_path / f"mesh_build_log_{case_id}.json"

            patch_map_path.write_text(
                result.patch_map.model_dump_json(indent=2)
                if result.patch_map
                else json.dumps({"case_id": case_id, "patches": []}, indent=2),
                encoding="utf-8",
            )
            mesh_quality_path.write_text(result.quality_metrics.model_dump_json(indent=2), encoding="utf-8")
            build_log_path.write_text(
                json.dumps(
                    {
                        "case_id": case_id,
                        "build_mode": build_mode.value,
                        "success": result.success,
                        "status": result.status.value,
                        "warnings": result.warnings,
                        "errors": result.errors,
                        "build_record": result.build_record.model_dump(mode="json"),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            summary = MeshSummary(
                build_mode=build_mode,
                success=result.success,
                status=result.status,
                blocking_reason=None if readiness.mesh_ready else "; ".join(readiness.blocking_reasons) or None,
                patch_count=len(result.patch_map.patches) if result.patch_map else 0,
                element_count=result.quality_metrics.element_count,
                quality_gate_result=readiness.quality_gate_passed,
                readiness=readiness,
            )

            report = MeshReport(
                case_id=case_id,
                build_mode=build_mode,
                started_at=started_at,
                finished_at=finished_at,
                duration_seconds=(finished_at - started_at).total_seconds(),
                config=mesh_config,
                build_record=result.build_record,
                summary=summary,
                quality_metrics=result.quality_metrics,
                patch_map_path=str(patch_map_path),
                raw_mesh_path=str(result.raw_mesh_path),
                converted_mesh_path=str(result.converted_mesh_path) if result.converted_mesh_path else None,
                build_log_path=str(build_log_path),
                metadata={"mesh_quality_path": str(mesh_quality_path), **result.metadata},
            )

            if result.success and readiness.mesh_ready:
                # Emit completion with artifacts
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Mesh build completed: {summary.element_count} elements, {summary.patch_count} patches",
                    artifacts=[
                        {
                            "artifact_type": ArtifactType.MESH_REPORT,
                            "content": report,
                            "relative_path": f"artifacts/mesh/mesh_report.json",
                            "metadata": {"build_mode": build_mode.value},
                        },
                        {
                            "artifact_type": ArtifactType.MESH_QUALITY,
                            "content": result.quality_metrics,
                            "relative_path": f"artifacts/mesh/mesh_quality.json",
                        },
                        {
                            "artifact_type": ArtifactType.PATCH_MAP,
                            "content": result.patch_map,
                            "relative_path": f"artifacts/mesh/patch_map.json",
                        },
                        {
                            "artifact_type": ArtifactType.MESH_FILE,
                            "content": {"path": str(result.converted_mesh_path or result.raw_mesh_path)},
                            "relative_path": f"artifacts/mesh/mesh_file.json",
                        },
                    ],
                    metadata={
                        "element_count": summary.element_count,
                        "patch_count": summary.patch_count,
                        "quality_gate_passed": readiness.quality_gate_passed,
                    },
                )

                # Update case status
                case.set_status(CaseStatus.MESHED)
                db.add(case)
                db.commit()
            else:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Mesh build failed: {summary.blocking_reason or 'Unknown error'}",
                    metadata={"element_count": summary.element_count},
                )

            return report

        except Exception as exc:
            logger.error(f"Mesh build failed for case {case_id}: {exc}")
            gov.emit_failed(
                case_id=case_id,
                message=f"Mesh build failed: {str(exc)}",
                error=exc,
            )

            mesh_config = create_mesh_config(build_mode, **(mesh_config_overrides or {}))
            return self._create_failure_report(
                case_id=case_id,
                build_mode=build_mode,
                mesh_config=mesh_config,
                started_at=started_at,
                finished_at=datetime.utcnow(),
                blocking_reasons=[str(exc)],
                message=f"Mesh build exception: {exc}",
            )

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        case_dir = get_path_manager().get_case_dir(project_id, case_id)
        mesh_dir = case_dir / "artifacts" / "mesh"
        mesh_dir.mkdir(parents=True, exist_ok=True)
        return {
            "mesh_report": mesh_dir / "mesh_report.json",
            "mesh_quality": mesh_dir / "mesh_quality.json",
            "patch_map": mesh_dir / "patch_map.json",
            "mesh_build_log": mesh_dir / "mesh_build_log.json",
            "raw_mesh": mesh_dir / f"mesh_{case_id}.msh",
        }

    @classmethod
    def load_report(cls, project_id: int, case_id: int) -> MeshReport:
        path = cls.get_report_paths(project_id, case_id)["mesh_report"]
        return MeshReport.model_validate_json(path.read_text(encoding="utf-8"))

    def get_supported_modes(self) -> list[MeshBuildMode]:
        return [mode for mode in MeshBuildMode if self.registry.is_registered(mode)]

    def get_default_config(self, build_mode: MeshBuildMode) -> MeshConfig:
        return create_mesh_config(build_mode)

    def validate_build_readiness(self, domain_report: DomainReport | dict[str, Any] | None) -> tuple[bool, list[str]]:
        if domain_report is None:
            return False, ["Domain report not available"]
        if isinstance(domain_report, dict):
            success = bool(domain_report.get("summary", {}).get("success", False))
            blocking_reason = domain_report.get("summary", {}).get("blocking_reason")
        else:
            success = domain_report.summary.success
            blocking_reason = domain_report.summary.blocking_reason
        if success:
            return True, []
        return False, [blocking_reason or "Domain build failed"]

    @staticmethod
    def _validate_step3_inputs(
        *,
        fluid_domain_path: str,
        boundary_candidates_path: str | None,
        region_map_path: str | None,
        domain_report_path: str | None,
    ) -> tuple[bool, list[str]]:
        errors: list[str] = []
        if not Path(fluid_domain_path).exists():
            errors.append(f"Fluid domain geometry not found: {fluid_domain_path}")
        for label, path_str in [
            ("Boundary candidates", boundary_candidates_path),
            ("Region map", region_map_path),
            ("Domain report", domain_report_path),
        ]:
            if path_str and not Path(path_str).exists():
                errors.append(f"{label} file not found: {path_str}")
        return len(errors) == 0, errors

    @staticmethod
    def _assess_readiness(quality_metrics: MeshQualityMetrics, patch_map) -> MeshReadiness:
        blocking_reasons: list[str] = []
        warnings = list(quality_metrics.warnings)
        if quality_metrics.invalid_element_count > 0:
            blocking_reasons.append("Mesh contains invalid elements")
        if quality_metrics.element_count <= 0:
            blocking_reasons.append("Mesh contains no elements")
        patch_map_complete = bool(patch_map and patch_map.patches)
        if not patch_map_complete:
            warnings.append("Patch map is empty")
        mesh_ready = len(blocking_reasons) == 0
        return MeshReadiness(
            mesh_ready=mesh_ready,
            blocking_reasons=blocking_reasons,
            warnings=warnings,
            recommended_next_step="proceed_to_step5" if mesh_ready else "review_blocking_issues",
            quality_gate_passed=mesh_ready,
            patch_map_complete=patch_map_complete,
        )

    @staticmethod
    def _create_failure_report(
        *,
        case_id: int,
        build_mode: MeshBuildMode,
        mesh_config: MeshConfig,
        started_at: datetime,
        finished_at: datetime,
        blocking_reasons: list[str],
        message: str,
    ) -> MeshReport:
        quality_metrics = MeshQualityMetrics(
            node_count=0,
            element_count=0,
            invalid_element_count=0,
            min_quality=0.0,
            max_quality=0.0,
            avg_quality=0.0,
            boundary_group_count=0,
            volume_region_count=0,
            warnings=[],
            notes=[message],
        )
        readiness = MeshReadiness(
            mesh_ready=False,
            blocking_reasons=blocking_reasons,
            warnings=[],
            recommended_next_step="review_blocking_issues",
            quality_gate_passed=False,
            patch_map_complete=False,
        )
        summary = MeshSummary(
            build_mode=build_mode,
            success=False,
            status=MeshStatus.FAILED,
            blocking_reason=message,
            patch_count=0,
            element_count=0,
            quality_gate_result=False,
            readiness=readiness,
        )
        build_record = MeshBuildRecord(
            builder_name=build_mode.value,
            success=False,
            message=message,
            parameters=mesh_config.model_dump(mode="json"),
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            warnings=[],
            errors=blocking_reasons,
            output_paths={},
        )
        return MeshReport(
            case_id=case_id,
            build_mode=build_mode,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            config=mesh_config,
            build_record=build_record,
            summary=summary,
            quality_metrics=quality_metrics,
            patch_map_path="",
            raw_mesh_path="",
            converted_mesh_path=None,
            build_log_path=None,
            metadata={"error": message},
        )
