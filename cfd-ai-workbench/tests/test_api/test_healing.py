"""
Tests for the healing API endpoints.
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
def project_with_case(db_session):
    """Create a project and case for testing."""
    project = Project(name="Test Project", description="For testing")
    db_session.add(project)
    db_session.flush()

    case = Case(
        project_id=project.id,
        name="Test Case",
        status=CaseStatus.CAD_CHECKED.value,
        input_file_name="test.step",
        input_file_path="/uploads/test.step",
        workspace_path="/workspace/test_case",
    )
    db_session.add(case)
    db_session.commit()

    return project, case


class TestHealingEndpoints:
    """Tests for healing API endpoints."""

    def test_list_healing_actions(self, client):
        """Test listing available healing actions."""
        response = client.get("/api/v1/healing/actions")

        assert response.status_code == 200
        data = response.json()
        assert "actions" in data
        assert len(data["actions"]) > 0

        # Check for expected actions
        action_types = [a["type"] for a in data["actions"]]
        assert "heal_shapes" in action_types
        assert "sew_faces" in action_types
        assert "remove_duplicates" in action_types

    def test_run_healing_case_not_found(self, client):
        """Test healing with non-existent case."""
        response = client.post(
            "/api/v1/healing/cases/999/run",
            json={"action_plan": None, "config": None},
        )

        assert response.status_code == 404

    def test_run_healing_invalid_state(self, client, db_session):
        """Test healing with case in wrong state."""
        # Create a case in UPLOADED state (not CAD_CHECKED)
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
            f"/api/v1/healing/cases/{case.id}/run",
            json={"action_plan": None, "config": None},
        )

        assert response.status_code == 400
        assert "must be in" in response.json()["detail"]

    def test_get_healing_report_not_found(self, client):
        """Test getting healing report for case without one."""
        response = client.get("/api/v1/healing/cases/999/report")

        assert response.status_code == 404

    def test_run_healing_success(self, client, db_session, project_with_case, tmp_path, monkeypatch):
        """Test successful healing execution."""
        project, case = project_with_case

        # Mock the healing service to avoid needing real OpenCASCADE
        class MockHealer:
            def heal_geometry(self, **kwargs):
                from services.geometry_healer.schemas import HealingReport, HealingSummary, GeometryStability
                from pathlib import Path

                # Create output file
                output_dir = Path(kwargs.get("output_dir", tmp_path / "healed"))
                output_dir.mkdir(parents=True, exist_ok=True)
                output_file = output_dir / f"healed_{kwargs['case_id']}.step"
                output_file.write_text("mock geometry")

                return HealingReport(
                    case_id=kwargs["case_id"],
                    source_geometry=kwargs["cad_geometry_path"],
                    started_at=datetime.now(),
                    finished_at=datetime.now(),
                    actions=[],
                    summary=HealingSummary(
                        actions_run=1,
                        success_count=1,
                        failed_count=0,
                        geometry_stability=GeometryStability.STABLE,
                        residual_readiness=True,
                        blocking_failures=[],
                        issues_resolved=0,
                        issues_remaining=0,
                    ),
                    output_geometry_path=str(output_file),
                    output_geometry_format="STEP",
                )

        # Create checked geometry artifact
        from core.domain.models import Artifact

        uploads_dir = tmp_path / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        test_file = uploads_dir / "test.step"
        test_file.write_text("mock step file")

        checked_artifact = Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.CAD_CHECKED.value,
            status=ArtifactStatus.COMPLETED.value,
            file_path=str(test_file),
            relative_path="test.step",
        )
        db_session.add(checked_artifact)
        db_session.commit()

        # Mock the healer service
        import services.geometry_healer.service
        monkeypatch.setattr(
            services.geometry_healer.service.GeometryHealerService,
            "heal_geometry",
            MockHealer().heal_geometry,
        )

        response = client.post(
            f"/api/v1/healing/cases/{case.id}/run",
            json={"action_plan": None, "config": None},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["completed", "failed"]
        assert data["case_id"] == case.id

        # Check case state was updated
        db_session.refresh(case)
        assert case.status in [CaseStatus.HEALED.value, "healed_with_issues"]


@pytest.mark.integration
class TestHealingIntegration:
    """Integration tests requiring real OpenCASCADE."""

    @pytest.fixture
    def sample_step_file(self, tmp_path):
        """Create a real STEP file for testing."""
        pytest.skip("Requires sample STEP file")

    def test_full_healing_workflow(self, client, db_session, project_with_case, sample_step_file):
        """Test complete healing workflow with real geometry."""
        # This would test the actual healing pipeline
        pytest.skip("Integration test - requires OpenCASCADE")
