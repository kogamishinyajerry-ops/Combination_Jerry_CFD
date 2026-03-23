"""Base mesh builder primitives for Step 4."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import json

from services.domain_builder.schemas import BoundaryCandidate, DomainReport, RegionMap
from services.mesh_builder.schemas import (
    MeshBuildMode,
    MeshBuildRecord,
    MeshConfig,
    MeshQualityMetrics,
    MeshStatus,
    PatchMap,
)


@dataclass
class MeshBuildContext:
    case_id: int
    fluid_domain_path: Path
    boundary_candidates_path: Path | None = None
    region_map_path: Path | None = None
    domain_report_path: Path | None = None
    output_dir: Path = Path("artifacts/mesh")
    config: MeshConfig = field(default_factory=MeshConfig)

    def load_boundary_candidates(self) -> list[BoundaryCandidate]:
        if self.boundary_candidates_path is None or not self.boundary_candidates_path.exists():
            return []
        payload = json.loads(self.boundary_candidates_path.read_text(encoding="utf-8"))
        return [BoundaryCandidate.model_validate(item) for item in payload]

    def load_region_map(self) -> RegionMap:
        if self.region_map_path is None or not self.region_map_path.exists():
            return RegionMap()
        return RegionMap.model_validate_json(self.region_map_path.read_text(encoding="utf-8"))

    def load_domain_report(self) -> DomainReport | None:
        if self.domain_report_path is None or not self.domain_report_path.exists():
            return None
        return DomainReport.model_validate_json(self.domain_report_path.read_text(encoding="utf-8"))


@dataclass
class MeshBuilderResult:
    success: bool
    status: MeshStatus
    raw_mesh_path: Path
    build_record: MeshBuildRecord
    quality_metrics: MeshQualityMetrics
    patch_map: PatchMap | None = None
    converted_mesh_path: Path | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseMeshBuilder(ABC):
    build_mode: MeshBuildMode | None = None
    name: str = "base"
    description: str = "Base mesh builder"

    def __init__(self, config: Any | None = None) -> None:
        self.config = config

    @abstractmethod
    def build(self, context: MeshBuildContext) -> MeshBuilderResult:
        raise NotImplementedError

    def validate_readiness(self, context: MeshBuildContext) -> tuple[bool, list[str]]:
        errors: list[str] = []
        if not context.fluid_domain_path.exists():
            errors.append(f"Fluid domain geometry not found: {context.fluid_domain_path}")
        elif context.fluid_domain_path.stat().st_size == 0:
            errors.append(f"Fluid domain geometry is empty: {context.fluid_domain_path}")
        return len(errors) == 0, errors

    def _create_build_record(
        self,
        *,
        success: bool,
        message: str,
        started_at: datetime,
        finished_at: datetime,
        parameters: dict[str, Any] | None = None,
        warnings: list[str] | None = None,
        errors: list[str] | None = None,
        output_paths: dict[str, str] | None = None,
    ) -> MeshBuildRecord:
        return MeshBuildRecord(
            builder_name=(self.build_mode.value if self.build_mode else self.name),
            success=success,
            message=message,
            parameters=parameters or {},
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            warnings=warnings or [],
            errors=errors or [],
            output_paths=output_paths or {},
        )
