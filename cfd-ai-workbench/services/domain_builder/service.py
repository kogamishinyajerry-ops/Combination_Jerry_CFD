"""Domain Builder Service - Step 3b orchestration with governance."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, CaseStatus
from core.domain.models import Case
from core.persistence import get_governance
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger

from . import builders as _domain_builders  # noqa: F401
from .builders.base import DomainBuilderContext
from .builders.registry import DomainBuilderRegistry
from .config import DomainBuilderConfig
from .schemas import DomainBuildMode, DomainReport, DomainSummary, RegionMap
from services.geometry_healer.schemas import HealingReport

logger = get_logger(__name__)


class DomainBuilderService:
    """Coordinate Step 3b domain building with full governance."""

    def __init__(
        self,
        db: Optional[Session] = None,
        config: Optional[DomainBuilderConfig] = None,
        registry: Optional[DomainBuilderRegistry] = None,
    ) -> None:
        self.db = db
        self.config = config or DomainBuilderConfig()
        self.registry = registry or DomainBuilderRegistry()

    def build_domain(
        self,
        case_id: int,
        healed_geometry_path: str,
        db: Session,
        build_mode: DomainBuildMode,
        healing_report: Optional[HealingReport] = None,
        output_dir: Optional[str] = None,
    ) -> DomainReport:
        """
        Build a fluid domain from healed geometry with full governance.

        Args:
            case_id: Case ID
            healed_geometry_path: Path to healed geometry
            db: Database session
            build_mode: Build mode (external_flow, internal_flow, etc.)
            healing_report: Optional healing report from Step 3a
            output_dir: Optional output directory

        Returns:
            DomainReport with results
        """
        # Initialize governance
        gov = get_governance(db, "domain_builder")

        # Get case
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting domain build (mode={build_mode.value})",
            metadata={
                "input_path": healed_geometry_path,
                "build_mode": build_mode.value,
            },
        )

        try:
            started_at = datetime.now()
            geometry_path = Path(healed_geometry_path)
            if not geometry_path.exists():
                raise ValueError(f"Healed geometry not found: {healed_geometry_path}")

            builder = self.registry.get_builder(build_mode)
            if builder is None:
                raise ValueError(f"No builder registered for mode: {build_mode.value}")

            if output_dir is None:
                output_dir = str(geometry_path.parent / "domain")
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            builder_result = builder.build(
                DomainBuilderContext(
                    shape=None,
                    config=self.config,
                    healing_report=healing_report,
                    case_id=case_id,
                )
            )

            output_geometry_path = output_path / f"domain_{case_id}.step"
            self._save_output_geometry(geometry_path, output_geometry_path)

            summary = DomainSummary(
                build_mode=build_mode,
                success=True,
                blocking_reason=None,
                boundary_candidate_count=len(builder_result.boundary_candidates),
                region_count=len(builder_result.region_map.fluid_regions) + len(builder_result.region_map.obstacle_regions),
                volume=builder_result.region_map.fluid_regions[0].volume if builder_result.region_map.fluid_regions else None,
                bounding_box=builder_result.region_map.fluid_regions[0].bounding_box if builder_result.region_map.fluid_regions else None,
            )

            report = DomainReport(
                case_id=case_id,
                build_mode=build_mode,
                started_at=started_at,
                finished_at=datetime.now(),
                summary=summary,
                boundary_candidates=builder_result.boundary_candidates,
                region_map=builder_result.region_map,
                output_domain_geometry_path=str(output_geometry_path),
                output_geometry_format="STEP",
            )

            # Emit completion event with artifacts
            gov.emit_completed(
                case_id=case_id,
                message=f"Domain build completed: {summary.boundary_candidate_count} boundaries, {summary.region_count} regions",
                artifacts=[
                    {
                        "artifact_type": ArtifactType.DOMAIN_REPORT,
                        "content": report,
                        "relative_path": f"artifacts/domain/domain_report.json",
                        "metadata": {"build_mode": build_mode.value},
                    },
                    {
                        "artifact_type": ArtifactType.FLUID_DOMAIN,
                        "content": {"path": str(output_geometry_path)},
                        "relative_path": f"artifacts/domain/fluid_domain.json",
                    },
                    {
                        "artifact_type": ArtifactType.BOUNDARY_CANDIDATES,
                        "content": builder_result.boundary_candidates,
                        "relative_path": f"artifacts/domain/boundary_candidates.json",
                    },
                    {
                        "artifact_type": ArtifactType.REGION_MAP,
                        "content": builder_result.region_map,
                        "relative_path": f"artifacts/domain/region_map.json",
                    },
                ],
                metadata={
                    "boundary_count": summary.boundary_candidate_count,
                    "region_count": summary.region_count,
                    "volume": summary.volume,
                },
            )

            # Update case status
            case.set_status(CaseStatus.DOMAIN_READY)
            db.add(case)
            db.commit()

            return report

        except Exception as exc:
            logger.error(f"Domain building failed for case {case_id}: {exc}")
            gov.emit_failed(
                case_id=case_id,
                message=f"Domain build failed: {str(exc)}",
                error=exc,
                metadata={"input_path": healed_geometry_path, "build_mode": build_mode.value},
            )

            # Create failed report
            return DomainReport(
                case_id=case_id,
                build_mode=build_mode,
                started_at=datetime.now(),
                finished_at=datetime.now(),
                summary=DomainSummary(
                    build_mode=build_mode,
                    success=False,
                    blocking_reason=str(exc),
                    boundary_candidate_count=0,
                    region_count=0,
                ),
                boundary_candidates=[],
                region_map=RegionMap(),
                output_domain_geometry_path="",
                output_geometry_format="STEP",
            )

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        """Return canonical paths for Step 3 domain artifacts."""
        case_dir = get_path_manager().get_case_dir(project_id, case_id)
        domain_dir = case_dir / "artifacts" / "domain"
        domain_dir.mkdir(parents=True, exist_ok=True)
        return {
            "domain_report": domain_dir / "domain_report.json",
            "boundary_candidates": domain_dir / "boundary_candidates.json",
            "region_map": domain_dir / "region_map.json",
            "domain_geometry": domain_dir / f"domain_{case_id}.step",
        }

    @classmethod
    def load_report(cls, project_id: int, case_id: int) -> DomainReport:
        """Load a persisted domain report."""
        path = cls.get_report_paths(project_id, case_id)["domain_report"]
        return DomainReport.model_validate_json(path.read_text(encoding="utf-8"))

    def get_builder_capabilities(self, build_mode: DomainBuildMode) -> dict[str, Any]:
        builder = self.registry.get_builder(build_mode)
        if builder is None:
            return {"available": False}
        return {
            "available": True,
            "name": builder.name,
            "description": builder.description,
            "supported_geometries": getattr(builder, "supported_geometries", ["STEP", "BREP", "IGES"]),
        }

    def validate_build_readiness(
        self,
        healing_report: Optional[HealingReport],
    ) -> tuple[bool, list[str]]:
        blocking_reasons: list[str] = []
        if healing_report is None:
            return False, ["No healing report available"]
        if not healing_report.summary.residual_readiness:
            blocking_reasons.extend(healing_report.summary.blocking_failures)
        if healing_report.summary.geometry_stability.value == "degraded":
            blocking_reasons.append("Geometry stability degraded after healing")
        return len(blocking_reasons) == 0, blocking_reasons

    @staticmethod
    def _save_output_geometry(source_geometry_path: Path, output_geometry_path: Path) -> None:
        output_geometry_path.parent.mkdir(parents=True, exist_ok=True)
        output_geometry_path.write_bytes(source_geometry_path.read_bytes())
