"""
Test the non-manifold topology detector.
"""

import pytest
from sqlalchemy.orm import Session

from services.cad_quality_gate.detectors.base import DetectorContext
from services.cad_quality_gate.detectors.registry import DetectorRegistry
from services.cad_quality_gate.schemas import DetectorConfig, IssueSeverity


@pytest.mark.skipif(
    "not _occ_available()",
    reason="OpenCASCADE (pythonocc-core) not available"
)
def test_non_manifold_detector_clean_box(mock_shape):
    """Test detector with a clean box (should have no issues)."""
    config = DetectorConfig(enabled=True)
    detector = DetectorRegistry.create("non_manifold_detector", config)

    context = DetectorContext(
        shape=mock_shape,
        case_id=1,
        input_file_path="test.step",
        config=config,
        geometry_stats={},
    )

    result = detector.execute(context)

    assert result.success is True
    assert len(result.issues_found) == 0  # Clean box has no non-manifold issues


@pytest.mark.skipif(
    "not _occ_available()",
    reason="OpenCASCADE (pythonocc-core) not available"
)
def test_non_manifold_detector_metadata():
    """Test that detector metadata is properly defined."""
    detector_class = DetectorRegistry.get("non_manifold_detector")
    assert detector_class is not None
    assert detector_class.metadata.name == "non_manifold_detector"
    assert detector_class.metadata.version == "1.0.0"


def _occ_available() -> bool:
    """Check if OpenCASCADE is available."""
    try:
        import OCC.Core.TopoDS
        return True
    except ImportError:
        return False
