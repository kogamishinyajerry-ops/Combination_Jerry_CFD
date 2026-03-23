"""
Pytest configuration and shared fixtures for mesh builder tests.
"""

import pytest
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Import fixtures from fixtures.py
from tests.mesh_builder.fixtures import (
    sample_fluid_domain_path,
    sample_boundary_candidates,
    sample_region_map,
    sample_domain_report,
    boundary_candidates_file,
    region_map_file,
    domain_report_file,
    mesh_output_dir,
    sample_mesh_config,
    sample_quality_metrics,
    sample_patch_map,
    failing_fluid_domain_path,
)

# Make fixtures available to all tests
__all__ = [
    "sample_fluid_domain_path",
    "sample_boundary_candidates",
    "sample_region_map",
    "sample_domain_report",
    "boundary_candidates_file",
    "region_map_file",
    "domain_report_file",
    "mesh_output_dir",
    "sample_mesh_config",
    "sample_quality_metrics",
    "sample_patch_map",
    "failing_fluid_domain_path",
]


@pytest.fixture(scope="session")
def test_data_dir():
    """Get test data directory"""
    return Path(__file__).parent / "fixtures"


def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests (slow, require external deps)"
    )
    config.addinivalue_line(
        "markers", "unit: marks tests as unit tests (fast, no external deps)"
    )
