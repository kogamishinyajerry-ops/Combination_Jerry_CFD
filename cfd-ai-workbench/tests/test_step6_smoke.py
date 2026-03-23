"""Smoke tests for Step 6: Runner + Reviewer/Corrector

This test suite verifies the basic functionality of the runner and reviewer modules.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime


class TestRunnerSmoke:
    """Smoke tests for runner module"""

    def test_import_runner_service(self):
        """Test that RunnerService can be imported"""
        from services.runner import RunnerService
        assert RunnerService is not None

    def test_import_runner_schemas(self):
        """Test that runner schemas can be imported"""
        from services.runner import (
            RunPhase,
            RunStatus,
            RunSession,
            RuntimeStatus,
            ResidualFieldRecord,
            ResidualSummary,
            RunConfig,
            RunSessionRecord,
        )
        assert RunPhase is not None
        assert RunStatus is not None
        assert RunSession is not None

    def test_import_runner_config(self):
        """Test that RunnerConfig can be imported"""
        from services.runner import RunnerConfig
        config = RunnerConfig()
        assert config is not None

    def test_import_environment_wrappers(self):
        """Test that environment wrappers can be imported"""
        from services.runner.environment import (
            EnvironmentWrapper,
            WSLWrapper,
            LinuxWrapper,
        )
        assert EnvironmentWrapper is not None
        assert WSLWrapper is not None
        assert LinuxWrapper is not None

    def test_import_runtime_monitor(self):
        """Test that RuntimeMonitor can be imported"""
        from services.runner.monitor import RuntimeMonitor
        assert RuntimeMonitor is not None

    def test_run_phase_enum(self):
        """Test RunPhase enum values"""
        from services.runner import RunPhase
        assert RunPhase.CHECKMESH.value == "checkmesh"
        assert RunPhase.SOLVER.value == "solver"

    def test_run_status_enum(self):
        """Test RunStatus enum values"""
        from services.runner import RunStatus
        assert RunStatus.PENDING.value == "pending"
        assert RunStatus.RUNNING.value == "running"
        assert RunStatus.SUCCESS.value == "success"
        assert RunStatus.FAILED.value == "failed"
        assert RunStatus.TIMEOUT.value == "timeout"
        assert RunStatus.INTERRUPTED.value == "interrupted"

    def test_run_config_defaults(self):
        """Test RunConfig default values"""
        from services.runner import RunConfig, RunPhase
        config = RunConfig()
        assert config.checkmesh_timeout_seconds == 300
        assert config.solver_timeout_seconds == 3600
        assert config.run_phase == RunPhase.SOLVER
        assert config.allow_auto_retry is True

    def test_run_session_schema(self):
        """Test RunSession schema creation"""
        from services.runner import RunSession, RunPhase, RunStatus
        session = RunSession(
            session_id="test_session",
            case_id=1,
            phase=RunPhase.SOLVER,
            status=RunStatus.PENDING,
        )
        assert session.session_id == "test_session"
        assert session.case_id == 1
        assert session.phase == RunPhase.SOLVER

    def test_runtime_status_schema(self):
        """Test RuntimeStatus schema creation"""
        from services.runner import RuntimeStatus
        status = RuntimeStatus(
            case_id=1,
            session_id="test_session",
        )
        assert status.case_id == 1
        assert status.solver_started is False

    def test_residual_field_record_schema(self):
        """Test ResidualFieldRecord schema creation"""
        from services.runner import ResidualFieldRecord
        record = ResidualFieldRecord(
            field_name="Ux",
            initial_residual=0.01,
            final_residual=0.0001,
        )
        assert record.field_name == "Ux"
        assert record.initial_residual == 0.01

    def test_residual_summary_schema(self):
        """Test ResidualSummary schema creation"""
        from services.runner import ResidualSummary, ResidualFieldRecord
        summary = ResidualSummary(
            case_id=1,
            session_id="test_session",
            field_records=[
                ResidualFieldRecord(field_name="Ux"),
                ResidualFieldRecord(field_name="p"),
            ],
        )
        assert summary.case_id == 1
        assert len(summary.field_records) == 2

    def test_run_session_record_schema(self):
        """Test RunSessionRecord schema creation"""
        from services.runner import (
            RunSessionRecord,
            RunSession,
            RunPhase,
            RunStatus,
        )
        session = RunSession(
            session_id="test_session",
            case_id=1,
            phase=RunPhase.SOLVER,
            status=RunStatus.SUCCESS,
        )
        record = RunSessionRecord(
            case_id=1,
            session_id="test_session",
            run_session=session,
        )
        assert record.case_id == 1
        assert record.run_session.session_id == "test_session"

    @patch("services.runner.environment.create_environment_wrapper")
    def test_runner_service_creation(self, mock_wrapper):
        """Test RunnerService creation"""
        mock_wrapper.return_value = Mock()
        from services.runner import RunnerService
        service = RunnerService()
        assert service is not None

    def test_runtime_monitor_creation(self):
        """Test RuntimeMonitor creation"""
        from services.runner.monitor import RuntimeMonitor
        monitor = RuntimeMonitor()
        assert monitor is not None

    def test_runtime_monitor_check_mesh_quality(self):
        """Test RuntimeMonitor.check_mesh_quality"""
        from services.runner.monitor import RuntimeMonitor
        monitor = RuntimeMonitor()

        # Test with OK mesh
        result = monitor.check_mesh_quality("Mesh OK.\n")
        assert result["mesh_ok"] is True

        # Test with failed mesh
        result = monitor.check_mesh_quality("Mesh failed.\n")
        assert result["mesh_ok"] is False

    def test_wsl_path_conversion(self):
        """Test WSL path conversion"""
        from services.runner.environment import WSLWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment()
        wrapper = WSLWrapper(config)

        # Test Windows path conversion
        wsl_path = wrapper._windows_to_wsl_path(Path("C:\\Users\\test\\case"))
        assert wsl_path == "/mnt/c/Users/test/case"


class TestReviewerSmoke:
    """Smoke tests for reviewer module"""

    def test_import_reviewer_service(self):
        """Test that ReviewerCorrectorService can be imported"""
        from services.reviewer_corrector import ReviewerCorrectorService
        assert ReviewerCorrectorService is not None

    def test_import_reviewer_schemas(self):
        """Test that reviewer schemas can be imported"""
        from services.reviewer_corrector import (
            ErrorType,
            PatchType,
            RetryableStatus,
            ReviewReport,
            RetryDecision,
            PatchRecord,
            FinalRunOutcome,
        )
        assert ErrorType is not None
        assert PatchType is not None
        assert RetryableStatus is not None

    def test_import_log_classifier(self):
        """Test that LogClassifier can be imported"""
        from services.reviewer_corrector import LogClassifier
        assert LogClassifier is not None

    def test_error_type_enum(self):
        """Test ErrorType enum values"""
        from services.reviewer_corrector import ErrorType
        assert ErrorType.MESH_QUALITY_ISSUE.value == "mesh_quality_issue"
        assert ErrorType.BOUNDARY_CONDITION_ISSUE.value == "boundary_condition_issue"
        assert ErrorType.DICTIONARY_SYNTAX_ISSUE.value == "dictionary_syntax_issue"
        assert ErrorType.NUMERICAL_INSTABILITY.value == "numerical_instability"
        assert ErrorType.UNKNOWN.value == "unknown"

    def test_patch_type_enum(self):
        """Test PatchType enum values"""
        from services.reviewer_corrector import PatchType
        assert PatchType.BOUNDARY_PATCH.value == "boundary_patch"
        assert PatchType.DICTIONARY_PATCH.value == "dictionary_patch"
        assert PatchType.TURBULENCE_PATCH.value == "turbulence_patch"

    def test_retryable_status_enum(self):
        """Test RetryableStatus enum values"""
        from services.reviewer_corrector import RetryableStatus
        assert RetryableStatus.YES.value == "yes"
        assert RetryableStatus.NO.value == "no"
        assert RetryableStatus.MAYBE.value == "maybe"

    def test_review_report_schema(self):
        """Test ReviewReport schema creation"""
        from services.reviewer_corrector import ReviewReport, ErrorType, RetryableStatus
        report = ReviewReport(
            report_id="review_1",
            case_id=1,
            session_id="test_session",
        )
        assert report.case_id == 1
        assert report.primary_error_type == ErrorType.UNKNOWN

    def test_retry_decision_schema(self):
        """Test RetryDecision schema creation"""
        from services.reviewer_corrector import RetryDecision
        decision = RetryDecision(
            case_id=1,
            session_id="test_session",
        )
        assert decision.case_id == 1
        assert decision.should_retry is False

    def test_patch_record_schema(self):
        """Test PatchRecord schema creation"""
        from services.reviewer_corrector import PatchRecord, PatchType
        record = PatchRecord(
            patch_id="patch_1",
            case_id=1,
            session_id="test_session",
            patch_type=PatchType.BOUNDARY_PATCH,
        )
        assert record.patch_type == PatchType.BOUNDARY_PATCH

    def test_final_run_outcome_schema(self):
        """Test FinalRunOutcome schema creation"""
        from services.reviewer_corrector import FinalRunOutcome
        outcome = FinalRunOutcome(
            case_id=1,
            original_session_id="session_1",
        )
        assert outcome.case_id == 1
        assert outcome.run_success is False

    def test_reviewer_service_creation(self):
        """Test ReviewerCorrectorService creation"""
        from services.reviewer_corrector import ReviewerCorrectorService
        service = ReviewerCorrectorService()
        assert service is not None
        assert service.max_retry == 1

    def test_log_classifier_creation(self):
        """Test LogClassifier creation"""
        from services.reviewer_corrector import LogClassifier
        classifier = LogClassifier()
        assert classifier is not None

    def test_log_classifier_classify_mesh_error(self):
        """Test LogClassifier mesh error classification"""
        from services.reviewer_corrector import LogClassifier, ErrorType, RetryableStatus
        classifier = LogClassifier()

        log = """Mesh non-orthogonality Max: 75.5
        Highly non-orthogonal cells detected
        """
        report = classifier.classify(log, case_id=1, session_id="test")

        assert report.primary_error_type == ErrorType.MESH_QUALITY_ISSUE
        assert report.retryable == RetryableStatus.NO

    def test_log_classifier_classify_boundary_error(self):
        """Test LogClassifier boundary error classification"""
        from services.reviewer_corrector import LogClassifier, ErrorType, RetryableStatus
        classifier = LogClassifier()

        log = """--> FOAM FATAL IO ERROR:
        Cannot find patchEntry for patch inlet
        """
        report = classifier.classify(log, case_id=1, session_id="test")

        assert report.primary_error_type == ErrorType.BOUNDARY_CONDITION_ISSUE
        assert report.retryable == RetryableStatus.YES

    def test_patcher_registry(self):
        """Test PatcherRegistry"""
        from services.reviewer_corrector.patchers.base import PatcherRegistry
        from services.reviewer_corrector import PatchType

        # Check that patchers are registered
        all_patchers = PatcherRegistry.get_all_patchers()
        patcher_types = [p.patch_type for p in all_patchers]

        assert PatchType.BOUNDARY_PATCH in patcher_types
        assert PatchType.DICTIONARY_PATCH in patcher_types
        assert PatchType.TURBULENCE_PATCH in patcher_types


class TestArtifactStoreSmoke:
    """Smoke tests for artifact store"""

    def test_import_artifact_store(self):
        """Test that ArtifactStore can be imported"""
        from core.storage.artifact_store import ArtifactStore
        assert ArtifactStore is not None

    def test_artifact_store_creation(self, tmp_path):
        """Test ArtifactStore creation"""
        from core.storage.artifact_store import ArtifactStore
        store = ArtifactStore(tmp_path / "artifacts")
        assert store is not None

    def test_artifact_store_get_run_dir(self, tmp_path):
        """Test ArtifactStore run directory creation"""
        from core.storage.artifact_store import ArtifactStore
        store = ArtifactStore(tmp_path / "artifacts")
        run_dir = store._get_run_dir(case_id=1, session_id="test_session")
        assert run_dir.exists()
        assert "case_1" in str(run_dir)
        assert "runs" in str(run_dir)
        assert "test_session" in str(run_dir)

    def test_artifact_store_save_load_run_session(self, tmp_path):
        """Test ArtifactStore save/load run session"""
        from core.storage.artifact_store import ArtifactStore
        from services.runner import RunSession, RunPhase, RunStatus

        store = ArtifactStore(tmp_path / "artifacts")
        session = RunSession(
            session_id="test_session",
            case_id=1,
            phase=RunPhase.SOLVER,
            status=RunStatus.SUCCESS,
        )

        # Save
        path = store.save_run_session(case_id=1, session_id="test_session", data=session)
        assert path.exists()

        # Load
        loaded = store.load_run_session(case_id=1, session_id="test_session", model_class=RunSession)
        assert loaded is not None
        assert loaded.session_id == "test_session"


class TestAPIRoutesSmoke:
    """Smoke tests for API routes"""

    def test_import_runner_routes(self):
        """Test that runner routes can be imported"""
        from apps.api.routes import runner
        assert runner.router is not None

    def test_import_reviewer_routes(self):
        """Test that reviewer routes can be imported"""
        from apps.api.routes import reviewer
        assert reviewer.router is not None

    def test_runner_route_count(self):
        """Test runner route count"""
        from apps.api.routes import runner
        routes = list(runner.router.routes)
        assert len(routes) >= 4  # At least 4 routes

    def test_reviewer_route_count(self):
        """Test reviewer route count"""
        from apps.api.routes import reviewer
        routes = list(reviewer.router.routes)
        assert len(routes) >= 4  # At least 4 routes


class TestUIComponentsSmoke:
    """Smoke tests for UI components"""

    def test_import_runner_summary_components(self):
        """Test that runner summary components can be imported"""
        from apps.web.components.runner_summary import (
            render_run_session,
            render_runtime_status,
            render_residual_summary,
            render_runner_section,
        )
        assert render_run_session is not None
        assert render_runtime_status is not None

    def test_import_reviewer_summary_components(self):
        """Test that reviewer summary components can be imported"""
        from apps.web.components.reviewer_summary import (
            render_review_report,
            render_retry_decision,
            render_patch_records,
            render_final_outcome,
        )
        assert render_review_report is not None
        assert render_retry_decision is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
