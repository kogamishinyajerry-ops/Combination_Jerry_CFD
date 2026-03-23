"""
Test the CAD Quality Gate service integration.
"""

import pytest
from pathlib import Path
from sqlalchemy.orm import Session

from services.cad_quality_gate import CadQualityGateService
from services.cad_quality_gate.schemas import QualityGateConfig, DetectorConfig


@pytest.mark.skipif(
    "not _occ_available()",
    reason="OpenCASCADE (pythonocc-core) not available"
)
def test_quality_check_with_clean_box(sample_case, db_session: Session):
    """Test quality check with a clean box geometry."""
    # Skip if no test file
    from tests.cad_quality_gate.conftest import get_fixture_path

    fixture_path = get_fixture_path("test_box.step")
    if not fixture_path.exists():
        pytest.skip(f"Test fixture not found: {fixture_path}")

    # Create service
    config = QualityGateConfig(
        detectors={
            "non_manifold_detector": DetectorConfig(enabled=True),
            "open_edges_detector": DetectorConfig(enabled=True),
            "small_faces_detector": DetectorConfig(
                thresholds={"min_face_area": 1e-6, "tiny_face_threshold": 1e-9}
            ),
            "duplicate_detector": DetectorConfig(enabled=True),
            "fluid_domain_gate": DetectorConfig(enabled=True),
        }
    )
    service = CadQualityGateService(db_session, config)

    # Run quality check
    report = service.run_quality_check(sample_case.id)

    # Assertions
    assert report.case_id == sample_case.id
    assert report.gate_passed is True  # Clean box should pass
    assert report.summary.readiness is True

    # Check that artifacts were created
    from core.domain.models import Artifact
    artifacts = (
        db_session.query(Artifact)
        .filter(Artifact.case_id == sample_case.id)
        .all()
    )
    assert len(artifacts) > 0

    # Check case status updated
    db_session.refresh(sample_case)
    assert sample_case.status == "cad_checked"


@pytest.mark.skipif(
    "not _occ_available()",
    reason="OpenCASCADE (pythonocc-core) not available"
)
def test_quality_check_creates_report_artifact(sample_case, db_session: Session):
    """Test that quality check creates a report artifact."""
    from tests.cad_quality_gate.conftest import get_fixture_path
    from core.domain.models import Artifact
    from core.domain.enums import ArtifactType

    fixture_path = get_fixture_path("test_box.step")
    if not fixture_path.exists():
        pytest.skip(f"Test fixture not found: {fixture_path}")

    service = CadQualityGateService(db_session)
    report = service.run_quality_check(sample_case.id)

    # Check for quality report artifact
    artifacts = (
        db_session.query(Artifact)
        .filter(
            Artifact.case_id == sample_case.id,
            Artifact.artifact_type == ArtifactType.QUALITY_REPORT.value,
        )
        .all()
    )

    assert len(artifacts) >= 1
    assert artifacts[0].relative_path == "cad/quality_report.json"

    # Check file exists
    from core.storage.paths import get_path_manager
    path_manager = get_path_manager()
    report_path = (
        path_manager.get_cad_dir(sample_case.project_id, sample_case.id)
        / "quality_report.json"
    )
    assert report_path.exists()


def _occ_available() -> bool:
    """Check if OpenCASCADE is available."""
    try:
        import OCC.Core.TopoDS
        return True
    except ImportError:
        return False
