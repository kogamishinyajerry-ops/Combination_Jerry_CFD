"""
Tests for the domain builder API endpoints.
"""

import pytest
import json
from pathlib import Path
from datetime import datetime

from fastapi.testclient import TestClient

from apps.api.main import app
from core.domain.models import Project, Case
from core.domain.enums import CaseStatus, ArtifactType, ArtifactStatus


@pytest.fixture
def client(db_session):
    """Create a test client."""
    from core.storage.database import get_db

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def healed_case(db_session):
    """Create a case with healed geometry for testing."""
    project = Project(name="Test Project", description="For testing")
    db_session.add(project)
    db_session.flush()

    case = Case(
        project_id=project.id,
        name="Test Case",
        status=CaseStatus.HEALED.value,
        input_file_name="test.step",
        input_file_path="/uploads/test.step",
        workspace_path="/workspace/test_case",
    )
    db_session.add(case)
    db_session.flush()

    # Create healed geometry artifact
    from core.domain.models import Artifact

    healed_artifact = Artifact(
        case_id=case.id,
        artifact_type=ArtifactType.GEOMETRY_HEALED.value,
        status=ArtifactStatus.COMPLETED.value,
        file_path="/workspace/healed.step",
        relative_path="healed.step",
    )
    db_session.add(healed_artifact)

    # Create healing report artifact
    import tempfile
    report_dir = Path(tempfile.gettempdir()) / "cfd_test_reports"
    report_dir.mkdir(exist_ok=True)
    report_file = report_dir / f"healing_report_{case.id}.json"

    report_data = {
        "case_id": case.id,
        "summary": {
            "residual_readiness": True,
            "blocking_failures": [],
        },
    }
    with open(report_file, "w") as f:
        json.dump(report_data, f)

    report_artifact = Artifact(
        case_id=case.id,
        artifact_type=ArtifactType.HEALING_REPORT.value,
        status=ArtifactStatus.COMPLETED.value,
        metadata_path=str(report_file),
    )
    db_session.add(report_artifact)

    db_session.commit()

    return project, case


class TestDomainEndpoints:
    """Tests for domain builder API endpoints."""

    def test_list_build_modes(self, client):
        """Test listing available build modes."""
        response = client.get("/api/v1/domain/modes")

        assert response.status_code == 200
        data = response.json()
        assert "modes" in data
        assert len(data["modes"]) >= 2

        mode_names = [m["mode"] for m in data["modes"]]
        assert "external_flow" in mode_names
        assert "internal_flow" in mode_names

    def test_build_domain_case_not_found(self, client):
        """Test domain building with non-existent case."""
        response = client.post(
            "/api/v1/domain/cases/999/build",
            json={"build_mode": "external_flow", "config": None},
        )

        assert response.status_code == 404

    def test_build_domain_invalid_state(self, client, db_session):
        """Test domain building with case in wrong state."""
        # Create a case in UPLOADED state (not HEALED)
        project = Project(name="Test Project")
        db_session.add(project)
        db_session.flush()

        case = Case(
            project_id=project.id,
            name="Test Case",
            status=CaseStatus.UPLOADED.value,
        )
        db_session.add(case)
        db_session.commit()

        response = client.post(
            f"/api/v1/domain/cases/{case.id}/build",
            json={"build_mode": "external_flow", "config": None},
        )

        assert response.status_code == 400
        assert "must be in" in response.json()["detail"]

    def test_build_domain_no_healed_geometry(self, client, db_session):
        """Test domain building without healed geometry artifact."""
        project = Project(name="Test Project")
        db_session.add(project)
        db_session.flush()

        case = Case(
            project_id=project.id,
            name="Test Case",
            status=CaseStatus.HEALED.value,
        )
        db_session.add(case)
        db_session.commit()

        response = client.post(
            f"/api/v1/domain/cases/{case.id}/build",
            json={"build_mode": "external_flow", "config": None},
        )

        assert response.status_code == 400
        assert "No healed geometry" in response.json()["detail"]

    def test_get_domain_report_not_found(self, client):
        """Test getting domain report for case without one."""
        response = client.get("/api/v1/domain/cases/999/report")

        assert response.status_code == 404

    def test_get_boundary_candidates_not_found(self, client):
        """Test getting boundary candidates for case without domain."""
        response = client.get("/api/v1/domain/cases/999/boundaries")

        assert response.status_code == 404

    def test_get_region_map_not_found(self, client):
        """Test getting region map for case without domain."""
        response = client.get("/api/v1/domain/cases/999/regions")

        assert response.status_code == 404

    def test_build_domain_success(self, client, db_session, healed_case, tmp_path, monkeypatch):
        """Test successful domain building."""
        project, case = healed_case

        # Mock the domain builder service
        class MockDomainBuilder:
            def validate_build_readiness(self, report):
                return True, []

            def build_domain(self, **kwargs):
                from services.domain_builder.schemas import DomainReport, DomainSummary, BoundaryCandidate, RegionMap
                from pathlib import Path

                # Create output file
                output_dir = Path(kwargs.get("output_dir", tmp_path / "domain"))
                output_dir.mkdir(parents=True, exist_ok=True)
                output_file = output_dir / f"domain_{kwargs['case_id']}.step"
                output_file.write_text("mock domain")

                # Create report file
                report_file = output_dir / f"domain_report_{kwargs['case_id']}.json"
                report_data = {
                    "case_id": kwargs["case_id"],
                    "build_mode": kwargs["build_mode"].value,
                    "summary": {
                        "success": True,
                        "build_mode": kwargs["build_mode"].value,
                        "boundary_candidate_count": 5,
                        "region_count": 1,
                    },
                    "boundary_candidates": [],
                    "region_map": {"fluid_regions": [], "obstacle_regions": [], "boundary_groups": {}, "notes": []},
                }
                with open(report_file, "w") as f:
                    json.dump(report_data, f)

                return DomainReport(
                    case_id=kwargs["case_id"],
                    build_mode=kwargs["build_mode"],
                    started_at=datetime.now(),
                    finished_at=datetime.now(),
                    summary=DomainSummary(
                        build_mode=kwargs["build_mode"],
                        success=True,
                        boundary_candidate_count=5,
                        region_count=1,
                    ),
                    boundary_candidates=[],
                    region_map=RegionMap(),
                    output_domain_geometry_path=str(output_file),
                    output_geometry_format="STEP",
                )

        # Update the healed artifact to have a real file
        from core.domain.models import Artifact

        test_file = tmp_path / "healed.step"
        test_file.write_text("mock healed geometry")

        healed_artifact = db_session.query(Artifact).filter(
            Artifact.case_id == case.id,
            Artifact.artifact_type == ArtifactType.GEOMETRY_HEALED.value,
        ).first()
        healed_artifact.file_path = str(test_file)
        db_session.commit()

        # Mock the builder service
        import services.domain_builder.service
        monkeypatch.setattr(
            services.domain_builder.service.DomainBuilderService,
            "validate_build_readiness",
            MockDomainBuilder().validate_build_readiness,
        )
        monkeypatch.setattr(
            services.domain_builder.service.DomainBuilderService,
            "build_domain",
            MockDomainBuilder().build_domain,
        )

        response = client.post(
            f"/api/v1/domain/cases/{case.id}/build",
            json={"build_mode": "external_flow", "config": None},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["completed", "failed"]
        assert data["case_id"] == case.id

        # Check case state was updated
        db_session.refresh(case)
        assert case.status == CaseStatus.DOMAIN_READY.value


@pytest.mark.integration
class TestDomainBuilderIntegration:
    """Integration tests requiring real OpenCASCADE."""

    @pytest.fixture
    def sample_healed_geometry(self, tmp_path):
        """Create a real healed geometry file for testing."""
        pytest.skip("Requires sample healed geometry file")

    def test_full_domain_workflow(self, client, db_session, healed_case, sample_healed_geometry):
        """Test complete domain building workflow with real geometry."""
        pytest.skip("Integration test - requires OpenCASCADE")
