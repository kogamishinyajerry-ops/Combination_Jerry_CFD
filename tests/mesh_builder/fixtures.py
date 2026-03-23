"""
Test fixtures for mesh builder tests.
"""

import json
from pathlib import Path
from typing import Dict, Any, List
import pytest


@pytest.fixture
def sample_fluid_domain_path(tmp_path) -> Path:
    """Create a sample fluid domain geometry file (placeholder)"""
    # In real tests, this would be an actual STEP file
    # For unit tests, we can use a dummy file
    geometry_path = tmp_path / "fluid_domain.step"
    geometry_path.write_text("# Placeholder STEP file")
    return geometry_path


@pytest.fixture
def sample_boundary_candidates() -> List[Dict[str, Any]]:
    """Sample boundary candidates from Step 3"""
    return [
        {
            "id": "inlet_1",
            "name": "Inlet",
            "type": "plane",
            "surface_area": 0.01,
            "normal": [0, 0, -1],
            "center": [0, 0, 0],
        },
        {
            "id": "outlet_1",
            "name": "Outlet",
            "type": "plane",
            "surface_area": 0.01,
            "normal": [0, 0, 1],
            "center": [0, 0, 1],
        },
        {
            "id": "wall_1",
            "name": "Walls",
            "type": "cylinder",
            "surface_area": 0.1,
            "radius": 0.05,
            "axis": [0, 0, 1],
        },
    ]


@pytest.fixture
def sample_region_map() -> Dict[str, Any]:
    """Sample region map from Step 3"""
    return {
        "fluid_region": {
            "name": "fluid",
            "volume": 0.001,
            "boundary_refs": ["inlet_1", "outlet_1", "wall_1"],
        },
        "notes": ["Single fluid domain"],
    }


@pytest.fixture
def sample_domain_report() -> Dict[str, Any]:
    """Sample domain report from Step 3"""
    return {
        "case_id": 1,
        "build_mode": "external_flow",
        "summary": {
            "success": True,
            "fluid_domain_created": True,
            "boundary_count": 3,
        },
        "boundary_candidates": sample_boundary_candidates().__wrapped__(),
        "region_map": sample_region_map().__wrapped__(),
    }


@pytest.fixture
def boundary_candidates_file(tmp_path, sample_boundary_candidates) -> Path:
    """Create boundary candidates JSON file"""
    file_path = tmp_path / "boundary_candidates.json"
    file_path.write_text(json.dumps(sample_boundary_candidates, indent=2))
    return file_path


@pytest.fixture
def region_map_file(tmp_path, sample_region_map) -> Path:
    """Create region map JSON file"""
    file_path = tmp_path / "region_map.json"
    file_path.write_text(json.dumps(sample_region_map, indent=2))
    return file_path


@pytest.fixture
def domain_report_file(tmp_path, sample_domain_report) -> Path:
    """Create domain report JSON file"""
    file_path = tmp_path / "domain_report.json"
    file_path.write_text(json.dumps(sample_domain_report, indent=2))
    return file_path


@pytest.fixture
def mesh_output_dir(tmp_path) -> Path:
    """Create output directory for mesh files"""
    output_dir = tmp_path / "mesh_output"
    output_dir.mkdir(exist_ok=True)
    return output_dir


@pytest.fixture
def sample_mesh_config():
    """Sample mesh configuration"""
    from services.mesh_builder import MeshConfig, MeshBuildMode

    return MeshConfig(
        build_mode=MeshBuildMode.GMSH,
        characteristic_length_min=1e-4,
        characteristic_length_max=1e-2,
        global_size=1e-3,
        optimize=True,
    )


@pytest.fixture
def sample_quality_metrics():
    """Sample mesh quality metrics"""
    from services.mesh_builder import MeshQualityMetrics

    return MeshQualityMetrics(
        node_count=1000,
        element_count=5000,
        invalid_element_count=0,
        min_quality=0.3,
        max_quality=0.95,
        avg_quality=0.7,
        boundary_group_count=3,
        volume_region_count=1,
        warnings=[],
        notes=["Test mesh metrics"],
    )


@pytest.fixture
def sample_patch_map():
    """Sample patch map"""
    from services.mesh_builder import PatchMap, PatchMapEntry, PatchType, CandidateType

    return PatchMap(
        case_id=1,
        patches=[
            PatchMapEntry(
                patch_name="inlet_0",
                patch_type=PatchType.INLET,
                candidate_type=CandidateType.PLANE,
                source_refs=["inlet_1"],
                confidence=0.9,
                notes="Auto-classified from geometry",
                original_candidate_id="inlet_1",
            ),
            PatchMapEntry(
                patch_name="outlet_0",
                patch_type=PatchType.OUTLET,
                candidate_type=CandidateType.PLANE,
                source_refs=["outlet_1"],
                confidence=0.9,
                notes="Auto-classified from geometry",
                original_candidate_id="outlet_1",
            ),
            PatchMapEntry(
                patch_name="wall_0",
                patch_type=PatchType.WALL,
                candidate_type=CandidateType.CYLINDER,
                source_refs=["wall_1"],
                confidence=0.8,
                notes="Auto-classified from geometry",
                original_candidate_id="wall_1",
            ),
        ],
        metadata={
            "generation_method": "boundary_candidate_mapping",
            "source_step": "step3_domain_builder",
        },
    )


@pytest.fixture
def failing_fluid_domain_path(tmp_path) -> Path:
    """Create a failing fluid domain file (empty)"""
    geometry_path = tmp_path / "failed_domain.step"
    geometry_path.write_text("")  # Empty file
    return geometry_path
