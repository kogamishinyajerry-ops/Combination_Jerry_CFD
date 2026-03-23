"""
Integration tests - End-to-end workflow tests.

These tests verify complete workflows from start to finish.
They require a working environment with all dependencies.
"""

import pytest
from pathlib import Path
from datetime import datetime


class TestBasicWorkflow:
    """Test basic case workflow."""

    @pytest.fixture
    def test_case(self, db_session, sample_project):
        """Create a test case for workflow testing."""
        from core.domain.models import Case, CaseStatus

        case = Case(
            project_id=sample_project.id,
            name="Integration Test Case",
            status=CaseStatus.UPLOADED.value,
        )
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    def test_case_creation(self, test_case):
        """Test that a case can be created."""
        assert test_case.id is not None
        assert test_case.name == "Integration Test Case"

    def test_state_machine_transition(self, db_session, test_case):
        """Test state machine transitions."""
        from core.orchestrator.state_machine import CaseStateMachine
        from core.domain.enums import CaseStatus, EventType

        sm = CaseStateMachine(db_session)

        # Transition from uploaded to cad_checked
        event = sm.transition(
            case=test_case,
            new_status=CaseStatus.CAD_CHECKED,
            message="CAD quality check completed",
            event_type=EventType.CAD_CHECK_COMPLETED,
        )

        assert event is not None
        assert test_case.get_status() == CaseStatus.CAD_CHECKED

    def test_event_history(self, db_session, test_case):
        """Test event history retrieval."""
        from core.orchestrator.state_machine import CaseStateMachine
        from core.domain.enums import CaseStatus, EventType

        sm = CaseStateMachine(db_session)

        # Create some events
        sm.transition(
            case=test_case,
            new_status=CaseStatus.CAD_CHECKED,
            message="First transition",
        )
        sm.transition(
            case=test_case,
            new_status=CaseStatus.HEALED,
            message="Second transition",
        )

        # Get history
        history = sm.get_event_history(test_case)

        assert len(history) >= 2

    def test_artifact_creation(self, db_session, test_case):
        """Test artifact creation."""
        from core.domain.models import Artifact
        from core.domain.enums import ArtifactType, ArtifactStatus

        artifact = Artifact(
            case_id=test_case.id,
            artifact_type=ArtifactType.QUALITY_REPORT.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="reports/quality_report.json",
            metadata_json={"check_count": 5},
        )
        db_session.add(artifact)
        db_session.commit()
        db_session.refresh(artifact)

        assert artifact.id is not None
        assert artifact.get_artifact_type() == ArtifactType.QUALITY_REPORT


class TestArtifactPersistence:
    """Test artifact persistence."""

    @pytest.fixture
    def artifact_store(self, tmp_path):
        """Create artifact store for testing."""
        from core.storage.artifact_store import ArtifactStore

        return ArtifactStore(tmp_path / "artifacts")

    def test_run_session_persistence(self, artifact_store):
        """Test run session can be saved and loaded."""
        from services.runner.schemas import RunSession, RunStatus
        from datetime import datetime

        session = RunSession(
            session_id="test-session-001",
            case_id=1,
            solver_name="simpleFoam",
            status=RunStatus.COMPLETED,
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )

        # Save
        path = artifact_store.save_run_session(1, "test-session-001", session)
        assert path.exists()

        # Load
        loaded = artifact_store.load_run_session(1, "test-session-001", RunSession)
        assert loaded is not None
        assert loaded.session_id == "test-session-001"

    def test_review_report_persistence(self, artifact_store):
        """Test review report can be saved and loaded."""
        from services.reviewer_corrector.schemas import ReviewReport

        report = ReviewReport(
            session_id="test-session-001",
            case_id=1,
            classified_errors=[],
            recommended_actions=[],
            overall_status="ok",
        )

        # Save
        path = artifact_store.save_review_report(1, "test-session-001", report)
        assert path.exists()

        # Load
        loaded = artifact_store.load_review_report(1, "test-session-001", ReviewReport)
        assert loaded is not None
        assert loaded.overall_status == "ok"


class TestServiceIntegration:
    """Test service-level integrations."""

    def test_quality_gate_healer_handoff(self, db_session, sample_project, tmp_path):
        """Test handoff between quality gate and healer."""
        # This would test that quality gate output can be consumed by healer
        # Skipped for now as it requires OCC
        pytest.skip("Requires OCC integration")

    def test_mesh_builder_case_generator_handoff(self, db_session, sample_project, tmp_path):
        """Test handoff between mesh builder and case generator."""
        # This would test that mesh output can be consumed by case generator
        # Skipped for now as it requires full environment
        pytest.skip("Requires full OpenFOAM environment")
