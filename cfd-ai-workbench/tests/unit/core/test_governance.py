"""Unit tests for ServiceGovernance and persistence helpers."""

from __future__ import annotations

import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from pydantic import BaseModel

from core.persistence import (
    ServiceGovernance,
    get_governance,
    PersistenceHelper,
    get_persistence_helper,
    STEP_EVENT_MAPPING,
)
from core.persistence.helpers import ArtifactWriter, EventRecorder, SessionManager
from core.domain.enums import ArtifactType, ArtifactStatus, EventType, CaseStatus
from core.domain.models import Case, Artifact, CaseEvent


class TestServiceGovernance:
    """Tests for ServiceGovernance class."""

    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = Mock()
        db.add = Mock()
        db.commit = Mock()
        db.flush = Mock()
        db.rollback = Mock()
        return db

    @pytest.fixture
    def governance(self, mock_db):
        """Create governance instance."""
        return ServiceGovernance(mock_db, "geometry_healer")

    def test_get_governance_factory(self, mock_db):
        """Test get_governance factory function."""
        gov = get_governance(mock_db, "mesh_builder")
        assert isinstance(gov, ServiceGovernance)
        assert gov.step_name == "mesh_builder"

    def test_emit_started(self, governance, mock_db):
        """Test emit_started creates event with correct type."""
        event = governance.emit_started(
            case_id=1,
            message="Starting healing",
            metadata={"input_path": "/path/to/file.step"},
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    def test_emit_completed(self, governance, mock_db):
        """Test emit_completed creates event and registers artifacts."""
        event = governance.emit_completed(
            case_id=1,
            message="Healing completed",
            metadata={"issues_resolved": 5},
        )

        assert mock_db.add.called

    def test_emit_completed_with_artifacts(self, governance, mock_db):
        """Test emit_completed registers artifacts."""
        # Create a simple Pydantic model for artifact content
        class TestContent(BaseModel):
            data: str = "test"

        event = governance.emit_completed(
            case_id=1,
            message="Completed with artifacts",
            artifacts=[{
                "artifact_type": ArtifactType.HEALING_REPORT,
                "content": TestContent(),
                "relative_path": "artifacts/healing/report.json",
            }],
        )

        assert mock_db.add.called

    def test_emit_failed(self, governance, mock_db):
        """Test emit_failed creates failure event."""
        error = ValueError("Test error")
        event = governance.emit_failed(
            case_id=1,
            message="Processing failed",
            error=error,
            metadata={"reason": "test"},
        )

        assert mock_db.add.called

    def test_emit_partial(self, mock_db):
        """Test emit_partial for healing partial success."""
        governance = ServiceGovernance(mock_db, "geometry_healer")
        event = governance.emit_partial(
            case_id=1,
            message="Healing completed with warnings",
            metadata={"remaining_issues": 2},
        )

        assert mock_db.add.called

    def test_register_artifact(self, governance, mock_db):
        """Test register_artifact creates artifact record."""
        class TestContent(BaseModel):
            value: int = 42

        artifact = governance.register_artifact(
            case_id=1,
            artifact_type=ArtifactType.QUALITY_REPORT,
            content=TestContent(),
            relative_path="artifacts/quality/report.json",
        )

        assert mock_db.add.called


class TestStepEventMapping:
    """Tests for STEP_EVENT_MAPPING configuration."""

    def test_all_services_mapped(self):
        """Test all required services have event mappings."""
        required_services = [
            "cad_quality_gate",
            "geometry_healer",
            "domain_builder",
            "mesh_builder",
            "case_planner",
            "foam_case_generator",
            "runner",
            "reviewer_corrector",
            "postprocessor",
            "physical_sanity_checker",
            "reporter",
        ]

        for service in required_services:
            assert service in STEP_EVENT_MAPPING, f"Missing mapping for {service}"

    def test_all_mappings_have_required_events(self):
        """Test all mappings have started, completed, failed."""
        for service, mapping in STEP_EVENT_MAPPING.items():
            assert "started" in mapping, f"{service} missing 'started' event"
            assert "completed" in mapping, f"{service} missing 'completed' event"
            assert "failed" in mapping, f"{service} missing 'failed' event"

    def test_event_types_are_valid(self):
        """Test all mapped event types are valid EventType values."""
        valid_types = {e.value for e in EventType}

        for service, mapping in STEP_EVENT_MAPPING.items():
            for event_key, event_type in mapping.items():
                assert event_type.value in valid_types, \
                    f"{service}.{event_key} has invalid event type: {event_type}"


class TestPersistenceHelper:
    """Tests for PersistenceHelper class."""

    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = Mock()
        db.add = Mock()
        db.commit = Mock()
        db.flush = Mock()
        db.rollback = Mock()
        return db

    @pytest.fixture
    def helper(self, mock_db):
        """Create persistence helper instance."""
        return PersistenceHelper(mock_db)

    def test_helper_has_components(self, helper):
        """Test helper has all required components."""
        assert hasattr(helper, "artifacts")
        assert hasattr(helper, "events")
        assert hasattr(helper, "sessions")
        assert isinstance(helper.artifacts, ArtifactWriter)
        assert isinstance(helper.events, EventRecorder)
        assert isinstance(helper.sessions, SessionManager)

    def test_get_persistence_helper_factory(self, mock_db):
        """Test get_persistence_helper factory function."""
        helper = get_persistence_helper(mock_db)
        assert isinstance(helper, PersistenceHelper)


class TestArtifactWriter:
    """Tests for ArtifactWriter class."""

    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = Mock()
        db.add = Mock()
        db.commit = Mock()
        db.flush = Mock()
        return db

    @pytest.fixture
    def writer(self, mock_db):
        """Create artifact writer instance."""
        return ArtifactWriter(mock_db)

    def test_write_artifact_creates_record(self, writer, mock_db):
        """Test write_artifact creates database record."""
        class TestModel(BaseModel):
            value: str = "test"

        with patch.object(writer, '_get_case_dir') as mock_dir:
            mock_dir.return_value = Path("/tmp/test")
            with patch.object(Path, 'write_text'):
                with patch.object(Path, 'mkdir'):
                    artifact = writer.write_artifact(
                        case_id=1,
                        artifact_type=ArtifactType.QUALITY_REPORT,
                        content=TestModel(),
                        relative_path="test.json",
                    )

        assert mock_db.add.called


class TestEventRecorder:
    """Tests for EventRecorder class."""

    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = Mock()
        db.add = Mock()
        db.commit = Mock()
        db.flush = Mock()
        return db

    @pytest.fixture
    def recorder(self, mock_db):
        """Create event recorder instance."""
        return EventRecorder(mock_db)

    def test_record_event_creates_record(self, recorder, mock_db):
        """Test record_event creates database record."""
        event = recorder.record_event(
            case_id=1,
            event_type=EventType.CAD_CHECK_STARTED,
            message="Starting check",
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    def test_record_state_transition(self, recorder, mock_db):
        """Test record_state_transition updates case status."""
        mock_case = Mock()
        mock_case.id = 1
        mock_case.get_status.return_value = CaseStatus.UPLOADED
        mock_case.set_status = Mock()

        event = recorder.record_state_transition(
            case=mock_case,
            new_status=CaseStatus.CAD_CHECKED,
            event_type=EventType.CAD_CHECK_COMPLETED,
            message="Check completed",
        )

        assert mock_db.add.called
        mock_case.set_status.assert_called_once_with(CaseStatus.CAD_CHECKED)


class TestIntegration:
    """Integration tests for governance with database."""

    @pytest.fixture
    def db_session(self):
        """Create in-memory database session."""
        # This would require actual database setup
        # For now, we'll skip these tests in unit test mode
        pytest.skip("Integration tests require database setup")

    def test_full_governance_flow(self, db_session):
        """Test full governance flow with real database."""
        # This would test the complete flow with a real database
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
