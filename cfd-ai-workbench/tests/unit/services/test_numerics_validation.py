"""Tests for the numerics validation service and runner integration."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from services.numerics_validation import (
    ConvergenceMetrics,
    NumericsValidationReport,
    NumericsValidationService,
    NumericsValidationStatus,
    RuntimeSignalMetrics,
)


# ---------------------------------------------------------------------------
# NumericsValidationService schema tests
# ---------------------------------------------------------------------------

class TestNumericsValidationSchemas:
    """Schema validation tests for numerics validation."""

    def test_numerics_validation_status_enum(self):
        """NumericsValidationStatus has expected values."""
        assert NumericsValidationStatus.PASSED.value == "passed"
        assert NumericsValidationStatus.WARNING.value == "warning"
        assert NumericsValidationStatus.FAILED.value == "failed"

    def test_convergence_metrics_model(self):
        """ConvergenceMetrics model round-trips."""
        m = ConvergenceMetrics(
            convergence_hint="converged",
            all_fields_converged=True,
            total_iterations=500,
            total_time_steps=0,
            fields_converged=["p", "U", "k", "epsilon"],
            fields_not_converged=[],
        )
        assert m.all_fields_converged is True
        assert m.convergence_hint == "converged"
        assert len(m.fields_converged) == 4

    def test_runtime_signal_metrics_model(self):
        """RuntimeSignalMetrics model round-trips."""
        m = RuntimeSignalMetrics(
            solver_started=True,
            solver_completed=True,
            diverged=False,
            timeout_occurred=False,
            interrupted=False,
            startup_status="completed",
            startup_messages=["SIMPLE: iteration 500"],
            errors=[],
            warnings=["Small lip rotation"],
        )
        assert m.solver_completed is True
        assert m.startup_status == "completed"

    def test_numerics_validation_report_model(self):
        """NumericsValidationReport model round-trips."""
        report = NumericsValidationReport(
            case_id=1,
            case_status="running",
            session_id="sess_1",
            can_proceed=True,
            blocking_failures=0,
        )
        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert report.report_type == "numerics_validation"


# ---------------------------------------------------------------------------
# NumericsValidationService tests
# ---------------------------------------------------------------------------

class TestNumericsValidationService:
    """Unit tests for NumericsValidationService."""

    def _good_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": True,
            "diverged": False,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "completed",
            "startup_messages": ["SIMPLE: iteration 500"],
            "errors": [],
            "warnings": [],
        }

    def _good_residual_summary(self) -> dict:
        return {
            "convergence_hint": "converged",
            "all_fields_converged": True,
            "total_iterations": 500,
            "total_time_steps": 0,
            "field_records": [
                {
                    "field_name": "p",
                    "initial_residual": 1e-1,
                    "final_residual": 1e-6,
                    "latest_residual": 1e-6,
                    "min_residual": 1e-7,
                    "max_residual": 1e-1,
                    "iteration_count": 500,
                    "converged": True,
                },
                {
                    "field_name": "U",
                    "initial_residual": 5e-2,
                    "final_residual": 5e-7,
                    "latest_residual": 5e-7,
                    "min_residual": 5e-8,
                    "max_residual": 5e-2,
                    "iteration_count": 500,
                    "converged": True,
                },
            ],
        }

    def _diverged_residual_summary(self) -> dict:
        return {
            "convergence_hint": "diverging",
            "all_fields_converged": False,
            "total_iterations": 50,
            "total_time_steps": 0,
            "field_records": [
                {
                    "field_name": "p",
                    "initial_residual": 1e-1,
                    "final_residual": 1e2,
                    "latest_residual": 1e2,
                    "min_residual": 1e-7,
                    "max_residual": 1e3,
                    "iteration_count": 50,
                    "converged": False,
                },
            ],
        }

    def _diverged_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": False,
            "diverged": True,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "running",
            "startup_messages": [],
            "errors": ["FOAM FATAL: Floating point exception"],
            "warnings": [],
        }

    def _warning_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": False,
            "diverged": False,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "running",
            "startup_messages": [],
            "errors": [],
            "warnings": [],
        }

    def test_passes_for_fully_converged_run(self):
        """Service returns PASSED for a clean converged run."""
        service = NumericsValidationService()
        report = service.run(
            case_id=1,
            case_status="running",
            session_id="sess_1",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )
        assert report.can_proceed is True
        assert report.blocking_failures == 0
        # Should have multiple checks: startup, completion, convergence-hint, field-convergence, per-field checks
        assert report.summary.total_checks >= 5

    def test_fails_for_diverged_run(self):
        """Service returns FAILED for a diverged run."""
        service = NumericsValidationService()
        report = service.run(
            case_id=2,
            case_status="running",
            session_id="sess_2",
            runtime_status=self._diverged_runtime_status(),
            residual_summary=self._diverged_residual_summary(),
        )
        assert report.can_proceed is False
        assert report.blocking_failures > 0
        # Divergence check should have failed
        div_check = next(
            (c for c in report.checks if c.check_id == "NUMERICS-VALIDATION-DIVERGENCE"),
            None,
        )
        assert div_check is not None
        assert div_check.status == NumericsValidationStatus.FAILED

    def test_fails_for_timeout(self):
        """Service returns FAILED for a timeout."""
        service = NumericsValidationService()
        runtime = self._good_runtime_status()
        runtime["timeout_occurred"] = True
        runtime["solver_completed"] = False
        report = service.run(
            case_id=3,
            case_status="running",
            session_id="sess_3",
            runtime_status=runtime,
            residual_summary=self._good_residual_summary(),
        )
        assert report.can_proceed is False
        timeout_check = next(
            (c for c in report.checks if c.check_id == "NUMERICS-VALIDATION-TIMEOUT"),
            None,
        )
        assert timeout_check is not None
        assert timeout_check.status == NumericsValidationStatus.FAILED

    def test_warns_when_solver_did_not_complete(self):
        """Service returns WARNING (not FAIL) when solver didn't complete but no divergence."""
        service = NumericsValidationService()
        report = service.run(
            case_id=4,
            case_status="running",
            session_id="sess_4",
            runtime_status=self._warning_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )
        # No divergence, so should pass startup and divergence checks
        div_check = next(
            (c for c in report.checks if c.check_id == "NUMERICS-VALIDATION-DIVERGENCE"),
            None,
        )
        assert div_check is not None
        assert div_check.status == NumericsValidationStatus.PASSED

    def test_accepts_pre_parsed_runtime_status_and_residual_dicts(self):
        """Service accepts pre-parsed dicts for runtime_status and residual_summary."""
        service = NumericsValidationService()
        report = service.run(
            case_id=5,
            case_status="running",
            session_id="sess_5",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )
        assert isinstance(report, NumericsValidationReport)
        assert report.convergence_metrics is not None
        assert report.runtime_metrics is not None
        assert len(report.residual_fields) == 2

    def test_handles_empty_runtime_status(self):
        """Service handles empty runtime_status gracefully."""
        service = NumericsValidationService()
        report = service.run(
            case_id=6,
            case_status="running",
            session_id="sess_6",
            runtime_status={},
            residual_summary={},
        )
        # Should not crash, but will have startup and completion failures
        assert report.can_proceed is False
        startup_check = next(
            (c for c in report.checks if c.check_id == "NUMERICS-VALIDATION-START"),
            None,
        )
        assert startup_check is not None
        assert startup_check.status == NumericsValidationStatus.FAILED


# ---------------------------------------------------------------------------
# ArtifactStore numerics validation methods tests
# ---------------------------------------------------------------------------

class TestArtifactStoreNumericsValidationMethods:
    """Tests for ArtifactStore numerics validation artifact persistence."""

    def test_get_numerics_validation_report_path_is_canonical(self, tmp_path: Path):
        """ArtifactStore exposes the canonical numerics validation report path."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        path = store.get_numerics_validation_report_path(10)

        assert path == tmp_path / "artifacts" / "case_10" / "numerics_validation" / "numerics_validation_report.json"

    def test_save_and_load_numerics_validation_report(self, tmp_path: Path):
        """ArtifactStore can save and load numerics validation reports."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")

        report = NumericsValidationReport(
            case_id=10,
            case_status="running",
            session_id="sess_10",
            can_proceed=True,
            blocking_failures=0,
        )

        path = store.save_numerics_validation_report(10, report)
        assert path.exists()

        loaded = store.load_numerics_validation_report(10, NumericsValidationReport)
        assert loaded is not None
        assert loaded.case_id == 10
        assert loaded.can_proceed is True
        assert loaded.session_id == "sess_10"

    def test_load_numerics_validation_report_returns_none_when_missing(self, tmp_path: Path):
        """ArtifactStore returns None when numerics validation report is missing."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        loaded = store.load_numerics_validation_report(999, NumericsValidationReport)
        assert loaded is None


# ---------------------------------------------------------------------------
# Governance: event types for numerics_validation exist
# ---------------------------------------------------------------------------

class TestGovernanceNumericsValidationMapping:
    """Test numerics_validation step in STEP_EVENT_MAPPING."""

    def test_numerics_validation_events_in_mapping(self):
        from core.domain.enums import EventType
        from core.persistence.governance import STEP_EVENT_MAPPING

        assert "numerics_validation" in STEP_EVENT_MAPPING
        mapping = STEP_EVENT_MAPPING["numerics_validation"]
        assert mapping["started"] == EventType.NUMERICS_VALIDATION_STARTED
        assert mapping["completed"] == EventType.NUMERICS_VALIDATION_COMPLETED
        assert mapping["failed"] == EventType.NUMERICS_VALIDATION_FAILED


# ---------------------------------------------------------------------------
# RunnerService.run_numerics_validation integration tests
# ---------------------------------------------------------------------------

class TestRunnerNumericsValidationIntegration:
    """Integration tests for RunnerService.run_numerics_validation."""

    def _good_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": True,
            "diverged": False,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "completed",
            "startup_messages": [],
            "errors": [],
            "warnings": [],
        }

    def _good_residual_summary(self) -> dict:
        return {
            "convergence_hint": "converged",
            "all_fields_converged": True,
            "total_iterations": 500,
            "total_time_steps": 0,
            "field_records": [
                {
                    "field_name": "p",
                    "initial_residual": 1e-1,
                    "final_residual": 1e-6,
                    "latest_residual": 1e-6,
                    "min_residual": 1e-7,
                    "max_residual": 1e-1,
                    "iteration_count": 500,
                    "converged": True,
                },
            ],
        }

    def _diverged_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": False,
            "diverged": True,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "running",
            "startup_messages": [],
            "errors": ["FOAM FATAL: Floating point exception"],
            "warnings": [],
        }

    def _diverged_residual_summary(self) -> dict:
        return {
            "convergence_hint": "diverging",
            "all_fields_converged": False,
            "total_iterations": 10,
            "total_time_steps": 0,
            "field_records": [
                {
                    "field_name": "p",
                    "initial_residual": 1e-1,
                    "final_residual": 1e2,
                    "latest_residual": 1e2,
                    "min_residual": 1e-7,
                    "max_residual": 1e3,
                    "iteration_count": 10,
                    "converged": False,
                },
            ],
        }

    @staticmethod
    def _create_case(db_session, *, status: str = "running"):
        from core.domain.models import Case, Project

        project = Project(
            name=f"Numerics Validation Project {status}",
            description="numerics validation integration tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Numerics Validation Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    @staticmethod
    def _import_runner_service():
        import sys
        from unittest.mock import MagicMock

        sys.modules["docker"] = MagicMock()
        sys.modules["docker.models"] = MagicMock()
        sys.modules["docker.models.containers"] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ["docker", "docker.models", "docker.models.containers"]:
                if mod in sys.modules:
                    del sys.modules[mod]
        return RunnerService

    def test_run_numerics_validation_persists_to_artifact_store(self, tmp_path: Path, db_session):
        """RunnerService.run_numerics_validation persists the canonical numerics report."""
        RunnerService = self._import_runner_service()
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_pass",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )

        expected_path = service._artifact_store.get_numerics_validation_report_path(case.id)
        assert expected_path.exists()
        assert report.metadata["artifact_paths"]["numerics_validation_report"] == str(expected_path)
        loaded = service._artifact_store.load_numerics_validation_report(case.id, type(report))
        assert loaded is not None
        assert loaded.case_id == case.id
        assert loaded.can_proceed is True

    def test_run_numerics_validation_emits_one_started_and_one_outcome_event(
        self,
        tmp_path: Path,
        db_session,
    ):
        """One integrated numerics run emits exactly one started event and one outcome event."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_events",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.NUMERICS_VALIDATION_STARTED.value) == 1
        assert event_types.count(EventType.NUMERICS_VALIDATION_COMPLETED.value) == 1
        assert event_types.count(EventType.NUMERICS_VALIDATION_FAILED.value) == 0

    def test_run_numerics_validation_transitions_to_numerically_valid_on_pass(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Case transitions to numerically_valid when numerics validation passes."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_pass_transition",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )

        assert report.can_proceed is True
        db_session.refresh(case)
        assert case.status == CaseStatus.NUMERICALLY_VALID.value
        expected_path = service._artifact_store.get_numerics_validation_report_path(case.id)
        assert expected_path.exists()

    def test_run_numerics_validation_transitions_to_needs_review_on_fail(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Case transitions to needs_review when numerics validation fails."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus, EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_fail_transition",
            runtime_status=self._diverged_runtime_status(),
            residual_summary=self._diverged_residual_summary(),
        )

        assert report.can_proceed is False
        db_session.refresh(case)
        assert case.status == CaseStatus.NEEDS_REVIEW.value
        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.NUMERICS_VALIDATION_FAILED.value) == 1
        assert event_types.count(EventType.NUMERICS_VALIDATION_COMPLETED.value) == 0

    def test_run_numerics_validation_upserts_artifact_record_on_repeat(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Repeated numerics validation runs reuse the canonical artifact record."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import ArtifactType
        from core.domain.models import Artifact
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_repeat_1",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )
        db_session.refresh(case)
        service.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_repeat_2",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
        )

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.NUMERICS_VALIDATION_REPORT.value,
            )
            .all()
        )
        assert len(artifacts) == 1
        assert artifacts[0].file_path == str(service._artifact_store.get_numerics_validation_report_path(case.id))
        assert artifacts[0].relative_path == f"case_{case.id}/numerics_validation/numerics_validation_report.json"
