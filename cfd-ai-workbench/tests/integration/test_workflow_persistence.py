"""
Integration tests for workflow persistence.

These tests verify that artifacts are correctly persisted
through the entire CFD workflow.
"""

import json
import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session

from tests.fixtures import (
    get_fixture_path,
    load_json_fixture,
    get_quality_report_template,
    get_healing_report_template,
    get_mesh_report_template,
    get_case_plan_template,
    get_sanity_report_template,
    get_high_risk_sanity_report_template,
    get_converged_log_sample,
    get_diverged_log_sample,
    get_timeout_log_sample,
    create_minimal_openfoam_case,
)


class TestArtifactPersistence:
    """Test that artifacts are persisted correctly."""

    @pytest.fixture
    def temp_case_dir(self, tmp_path):
        """Create a temporary case directory."""
        case_dir = tmp_path / "test_case"
        create_minimal_openfoam_case(case_dir)
        return case_dir

    @pytest.fixture
    def artifact_store(self, tmp_path):
        """Create artifact store for testing."""
        from core.storage.artifact_store import ArtifactStore
        return ArtifactStore(tmp_path / "artifacts")

    def test_quality_report_persistence(self, artifact_store, db_session, sample_case):
        """Test quality report is persisted correctly."""
        from core.domain.enums import ArtifactType
        from core.persistence import get_governance
        from services.cad_quality_gate.service import CADQualityGateService

        from services.cad_quality_gate.schemas import QualityReport

        # Create quality report
        report = QualityReport(**get_quality_report_template())

        # Save using artifact store
        path = artifact_store.save_quality_report(sample_case.id, "session_001", report)
        assert path.exists()

        # Verify content
        loaded = artifact_store.load_quality_report(sample_case.id, "session_001", QualityReport)
        assert loaded is not None
        assert loaded.overall_status == "passed"

    def test_healing_report_persistence(self, artifact_store, db_session, sample_case):
        """Test healing report is persisted correctly."""
        from services.geometry_healer.schemas import HealingReport

        # Create healing report
        report = HealingReport(**get_healing_report_template())

        # Save using artifact store
        path = artifact_store.save_healing_report(sample_case.id, "session_001", report)
        assert path.exists()

        # Verify content
        loaded = artifact_store.load_healing_report(sample_case.id, "session_001", HealingReport)
        assert loaded is not None
        assert loaded.overall_status == "healed"

    def test_mesh_report_persistence(self, artifact_store, db_session, sample_case):
        """Test mesh report is persisted correctly."""
        from services.mesh_builder.schemas import MeshReport

        # Create mesh report
        report = MeshReport(**get_mesh_report_template())

        # Save using artifact store
        path = artifact_store.save_mesh_report(sample_case.id, "session_001", report)
        assert path.exists()

        # Verify content
        loaded = artifact_store.load_mesh_report(sample_case.id, "session_001", MeshReport)
        assert loaded is not None
        assert loaded.overall_status == "passed"

    def test_case_plan_persistence(self, artifact_store, db_session, sample_case):
        """Test case plan is persisted correctly."""
        from services.case_planner.schemas import CasePlan

        # Create case plan
        plan = CasePlan(**get_case_plan_template())

        # Save using artifact store
        path = artifact_store.save_case_plan(sample_case.id, plan)
        assert path.exists()

        # Verify content
        loaded = artifact_store.load_case_plan(sample_case.id, CasePlan)
        assert loaded is not None
        assert loaded.solver.value == "simpleFoam"

    def test_sanity_report_persistence(self, artifact_store, db_session, sample_case):
        """Test sanity report is persisted correctly."""
        from services.physical_sanity_checker.schemas import SanityReport

        # Create sanity report
        report = SanityReport(**get_sanity_report_template())

        # Save using artifact store
        path = artifact_store.save_sanity_report(sample_case.id, "session_001", report)
        assert path.exists()

        # Verify content
        loaded = artifact_store.load_sanity_report(sample_case.id, "session_001", SanityReport)
        assert loaded is not None
        assert loaded.overall_passed is True


class TestLogParsing:
    """Test log file parsing for runtime status."""

    def test_converged_log_parsing(self):
        """Test converged log is parsed correctly."""
        from services.runner.monitor import RuntimeMonitor

        monitor = RuntimeMonitor()
        log_content = get_converged_log_sample()

        runtime_status, residual_summary = monitor.analyze_log(
            log_content=log_content,
            session_id="test_session",
            case_id=1,
        )

        assert runtime_status is not None
        assert runtime_status.solver_completed is True
        assert runtime_status.diverged is False

        assert residual_summary is not None
        assert residual_summary.total_iterations == 100
        assert residual_summary.all_fields_converged is True

    def test_diverged_log_parsing(self):
        """Test diverged log is parsed correctly."""
        from services.runner.monitor import RuntimeMonitor

        monitor = RuntimeMonitor()
        log_content = get_diverged_log_sample()

        runtime_status, residual_summary = monitor.analyze_log(
            log_content=log_content,
            session_id="test_session",
            case_id=1,
        )

        assert runtime_status is not None
        assert runtime_status.solver_completed is False
        assert runtime_status.diverged is True

        assert residual_summary is not None
        assert residual_summary.convergence_hint == "diverging"

    def test_timeout_log_parsing(self):
        """Test timeout log is parsed correctly."""
        from services.runner.monitor import RuntimeMonitor

        monitor = RuntimeMonitor()
        log_content = get_timeout_log_sample()

        runtime_status, residual_summary = monitor.analyze_log(
            log_content=log_content,
            session_id="test_session",
            case_id=1,
        )

        assert runtime_status is not None
        assert runtime_status.solver_completed is False
        assert runtime_status.timeout_occurred is True


class TestGovernanceIntegration:
    """Test governance integration with artifact persistence."""

    def test_governance_with_artifact_registration(self, db_session, sample_case, artifact_store):
        """Test governance correctly registers artifacts."""
        from core.persistence import get_governance
        from core.domain.enums import ArtifactType

        gov = get_governance(db_session, "test_service")

        # Emit started
        gov.emit_started(
            case_id=sample_case.id,
            message="Starting test service",
            metadata={"test_key": "test_value"},
        )

        # Create artifact content
        from services.cad_quality_gate.schemas import QualityReport
        report = QualityReport(**get_quality_report_template())

        # Emit completed with artifacts
        gov.emit_completed(
            case_id=sample_case.id,
            message="Completed successfully",
            artifacts=[
                {
                    "artifact_type": ArtifactType.QUALITY_REPORT,
                    "content": report,
                    "relative_path": "artifacts/quality_report.json",
                }
            ],
        )

        # Verify artifact was created
        artifacts = db_session.query(Artifact).filter(
            Artifact.case_id == sample_case.id,
            Artifact.artifact_type == ArtifactType.QUALITY_REPORT.value
        ).all()

        assert len(artifacts) >= 1


class TestDatabaseFixtures:
    """Test database fixtures for integration tests."""

    def test_sample_project_creation(self, sample_project):
        """Test that sample project is created correctly."""
        assert sample_project.id is not None
        assert sample_project.name == "Test Project"
        assert sample_project.description == "A project for testing"

    def test_sample_case_creation(self, sample_case, sample_project):
        """Test that sample case is created correctly."""
        assert sample_case.id is not None
        assert sample_case.project_id == sample_project.id
        assert sample_case.name == "Test Case"

    def test_multiple_cases_creation(self, db_session):
        """Test creation of multiple cases with different states."""
        from tests.fixtures import create_project_with_cases
        from core.domain.enums import CaseStatus

        from core.domain.models import Case

        project, cases = create_project_with_cases(db_session, num_cases=3)

        assert len(cases) == 3
        assert cases[0].get_status() == CaseStatus.UPLOADED
        assert cases[1].get_status() == CaseStatus.CAD_CHECKED
        assert cases[2].get_status() == CaseStatus.HEALED

    def test_case_with_artifacts_creation(self, db_session, sample_case):
        """Test creation of case with artifacts."""
        from tests.fixtures import create_case_with_artifacts
        from core.domain.enums import ArtifactType
        from core.domain.models import Artifact

        case, artifacts = create_case_with_artifacts(
            db_session,
            case_id=sample_case.id,
            artifact_types=[
                ArtifactType.QUALITY_REPORT.value,
                ArtifactType.HEALING_REPORT.value,
            ],
        )

        assert len(artifacts) == 2
        for artifact in artifacts:
            assert artifact.case_id == sample_case.id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
