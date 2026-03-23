"""Tests for Step 4 mesh builder service."""

from __future__ import annotations

import json
from datetime import datetime

from services.domain_builder.schemas import BoundaryCandidate, BoundaryCandidateType, DomainBuildMode, DomainReport, DomainSummary, RegionMap
from services.mesh_builder.service import MeshBuilderService
from services.mesh_builder.schemas import MeshBuildMode


def test_build_mesh_placeholder(tmp_path):
    domain_geometry = tmp_path / "domain_1.step"
    domain_geometry.write_text("domain geometry")

    boundary_candidates = [
        BoundaryCandidate(
            candidate_id="inlet_1",
            candidate_type=BoundaryCandidateType.INLET_CANDIDATE,
            source_entity_refs=["face:1"],
            confidence=0.95,
            description="Inlet candidate",
        ).model_dump(mode="json")
    ]
    boundary_path = tmp_path / "boundary_candidates.json"
    boundary_path.write_text(json.dumps(boundary_candidates, indent=2), encoding="utf-8")

    region_path = tmp_path / "region_map.json"
    region_path.write_text(RegionMap().model_dump_json(indent=2), encoding="utf-8")

    domain_report = DomainReport(
        case_id=1,
        build_mode=DomainBuildMode.EXTERNAL_FLOW,
        started_at=datetime.now(),
        finished_at=datetime.now(),
        summary=DomainSummary(
            build_mode=DomainBuildMode.EXTERNAL_FLOW,
            success=True,
            boundary_candidate_count=1,
            region_count=1,
        ),
        boundary_candidates=[BoundaryCandidate.model_validate(boundary_candidates[0])],
        region_map=RegionMap(),
        output_domain_geometry_path=str(domain_geometry),
    )
    domain_report_path = tmp_path / "domain_report.json"
    domain_report_path.write_text(domain_report.model_dump_json(indent=2), encoding="utf-8")

    service = MeshBuilderService()
    report = service.build_mesh(
        case_id=1,
        fluid_domain_path=str(domain_geometry),
        boundary_candidates_path=str(boundary_path),
        region_map_path=str(region_path),
        domain_report_path=str(domain_report_path),
        build_mode=MeshBuildMode.GMSH,
        output_dir=str(tmp_path / "mesh"),
    )

    assert report.summary.success is True
    assert report.summary.element_count > 0
    assert report.summary.patch_count == 1
    assert report.summary.readiness.mesh_ready is True
