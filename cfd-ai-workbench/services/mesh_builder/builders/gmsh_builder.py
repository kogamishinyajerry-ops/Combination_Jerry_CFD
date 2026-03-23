"""Lightweight Gmsh-style mesh builder placeholder for Step 4."""

from __future__ import annotations

from datetime import datetime

from services.domain_builder.schemas import BoundaryCandidateType
from services.mesh_builder.schemas import (
    CandidateType,
    MeshBuildMode,
    MeshQualityMetrics,
    MeshStatus,
    PatchMap,
    PatchMapEntry,
    PatchType,
)
from .base import BaseMeshBuilder, MeshBuildContext, MeshBuilderResult
from .registry import register_mesh_builder


@register_mesh_builder
class GmshBuilder(BaseMeshBuilder):
    build_mode = MeshBuildMode.GMSH
    name = "gmsh"
    description = "Placeholder Gmsh builder for local Step 4 wiring"

    def build(self, context: MeshBuildContext) -> MeshBuilderResult:
        started_at = datetime.utcnow()
        context.output_dir.mkdir(parents=True, exist_ok=True)

        raw_mesh_path = context.output_dir / f"mesh_{context.case_id}.msh"
        source = context.fluid_domain_path.read_bytes()
        raw_mesh_path.write_bytes(source if source else b"mesh placeholder\n")

        boundary_candidates = context.load_boundary_candidates()
        patch_entries = [self._candidate_to_patch(candidate) for candidate in boundary_candidates]
        patch_map = PatchMap(
            case_id=context.case_id,
            patches=patch_entries,
            metadata={"builder": self.build_mode.value, "placeholder": True},
        )

        size = raw_mesh_path.stat().st_size
        warnings: list[str] = []
        if not boundary_candidates:
            warnings.append("No boundary candidates available; patch map is empty")

        quality_metrics = MeshQualityMetrics(
            node_count=max(4, len(boundary_candidates) * 120),
            element_count=max(1, len(boundary_candidates) * 250),
            invalid_element_count=0,
            min_quality=0.82,
            max_quality=0.98,
            avg_quality=0.9,
            boundary_group_count=len(patch_entries),
            volume_region_count=max(1, len(context.load_region_map().fluid_regions)),
            non_orthogonality_max=18.0,
            skewness_max=1.5,
            aspect_ratio_max=4.0,
            warnings=warnings,
            notes=[
                "Step 4 placeholder mesh generated from domain geometry copy",
                f"Raw mesh size bytes: {size}",
            ],
        )

        finished_at = datetime.utcnow()
        build_record = self._create_build_record(
            success=True,
            message="Mesh built successfully with placeholder Gmsh path",
            started_at=started_at,
            finished_at=finished_at,
            parameters=context.config.model_dump(mode="json"),
            warnings=warnings,
            output_paths={"raw_mesh": str(raw_mesh_path)},
        )
        return MeshBuilderResult(
            success=True,
            status=MeshStatus.SUCCESS,
            raw_mesh_path=raw_mesh_path,
            build_record=build_record,
            quality_metrics=quality_metrics,
            patch_map=patch_map,
            warnings=warnings,
            metadata={"builder": self.build_mode.value, "placeholder": True},
        )

    @staticmethod
    def _candidate_to_patch(candidate) -> PatchMapEntry:
        type_mapping = {
            BoundaryCandidateType.INLET_CANDIDATE: PatchType.INLET,
            BoundaryCandidateType.OUTLET_CANDIDATE: PatchType.OUTLET,
            BoundaryCandidateType.OBSTACLE_SURFACE: PatchType.WALL,
            BoundaryCandidateType.WALL: PatchType.WALL,
            BoundaryCandidateType.EXTERNAL_FARFIELD: PatchType.SYMMETRY,
            BoundaryCandidateType.SYMMETRY_CANDIDATE: PatchType.SYMMETRY,
        }
        candidate_mapping = {
            BoundaryCandidateType.INLET_CANDIDATE: CandidateType.PLANE,
            BoundaryCandidateType.OUTLET_CANDIDATE: CandidateType.PLANE,
            BoundaryCandidateType.OBSTACLE_SURFACE: CandidateType.COMPLEX,
            BoundaryCandidateType.WALL: CandidateType.COMPLEX,
            BoundaryCandidateType.EXTERNAL_FARFIELD: CandidateType.BOX,
            BoundaryCandidateType.SYMMETRY_CANDIDATE: CandidateType.PLANE,
        }
        return PatchMapEntry(
            patch_name=candidate.candidate_id,
            patch_type=type_mapping.get(candidate.candidate_type, PatchType.UNKNOWN),
            candidate_type=candidate_mapping.get(candidate.candidate_type, CandidateType.UNKNOWN),
            source_refs=candidate.source_entity_refs,
            confidence=candidate.confidence,
            notes=candidate.description,
            original_candidate_id=candidate.candidate_id,
        )
