"""Tests for ObjectiveValidationService — task-specific engineering objective QA."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Mock docker modules before importing RuntimeMonitor
sys.modules["docker"] = MagicMock()
sys.modules["docker.models"] = MagicMock()
sys.modules["docker.models.containers"] = MagicMock()

try:
    from services.objective_validation import (
        ObjectiveValidationService,
        ObjectiveValidationConfig,
        ObjectiveValidationReport,
    )
    from services.objective_validation.schemas import (
        ObjectiveValidationStatus,
        ObjectiveSpec,
        ObjectiveMetrics,
        ObjectiveValidationThresholds,
        ObjectiveCheckResult,
        ComparisonOperator,
    )
finally:
    for mod in ["docker", "docker.models", "docker.models.containers"]:
        if mod in sys.modules:
            del sys.modules[mod]


class TestObjectiveValidationSchemas:
    """Schema validation tests for objective validation service."""

    def test_objective_spec_defaults(self):
        """ObjectiveSpec has sensible defaults."""
        spec = ObjectiveSpec(
            objective_id="obj-1",
            title="Drag target",
            metric_name="Cd",
            target_value=0.02,
            operator=ComparisonOperator.LE,
        )
        assert spec.blocking is True
        assert spec.weight == 1.0

    def test_objective_spec_in_range(self):
        """ObjectiveSpec supports IN_RANGE operator."""
        spec = ObjectiveSpec(
            objective_id="obj-2",
            title="Lift range",
            metric_name="Cl",
            target_min=0.4,
            target_max=0.6,
            operator=ComparisonOperator.IN_RANGE,
        )
        assert spec.target_min == 0.4
        assert spec.target_max == 0.6

    def test_objective_metrics_extraction(self):
        """ObjectiveMetrics holds Cd/Cl/Cm values."""
        metrics = ObjectiveMetrics(
            Cd=0.015,
            Cl=0.45,
            Cm=-0.001,
            Cd_final=0.014,
            Cl_final=0.44,
            mass_flow_inlet=1.0,
        )
        assert metrics.Cd == 0.015
        assert metrics.Cl == 0.45
        assert metrics.mass_flow_inlet == 1.0

    def test_objective_validation_report_defaults(self):
        """ObjectiveValidationReport can be created with minimal fields."""
        report = ObjectiveValidationReport(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            can_proceed=True,
        )
        assert report.report_type == "objective_validation"
        assert report.blocking_failures == 0
        assert report.missing_objective_spec is False

    def test_objective_check_result_fields(self):
        """ObjectiveCheckResult contains all required fields."""
        result = ObjectiveCheckResult(
            check_id="OBJECTIVE-obj-1",
            objective_id="obj-1",
            title="Drag target",
            status=ObjectiveValidationStatus.PASSED,
            message="Cd=0.015 <= 0.020",
            details={"actual": 0.015, "target": 0.02},
            severity="blocking",
            metric_name="Cd",
            actual_value=0.015,
            target_value=0.02,
            deviation=0.005,
        )
        assert result.status == ObjectiveValidationStatus.PASSED
        assert result.severity == "blocking"


class TestObjectiveValidationServicePass:
    """Tests for pass paths through ObjectiveValidationService."""

    def _make_service(self, config=None):
        return ObjectiveValidationService(config=config)

    def test_passes_when_all_objectives_met(self):
        """Returns can_proceed=True when all blocking objectives pass."""
        specs = [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            }
        ]
        forces = {"Cd_final": 0.015, "Cd": 0.015}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert len(report.checks) == 1
        assert report.checks[0].status == ObjectiveValidationStatus.PASSED

    def test_passes_when_multiple_objectives_met(self):
        """Returns can_proceed=True when both Cd and Cl objectives are met."""
        specs = [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            },
            {
                "objective_id": "lift",
                "title": "Lift target",
                "metric_name": "Cl",
                "target_value": 0.40,
                "operator": "ge",
                "blocking": True,
            },
        ]
        forces = {"Cd_final": 0.015, "Cl_final": 0.45}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is True
        assert report.summary.passed == 2
        assert report.summary.failed == 0

    def test_passes_with_5pct_tolerance(self):
        """Passes when actual is within 5% relative tolerance."""
        specs = [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
                "tolerance": 0.05,
            }
        ]
        # Actual = 0.021, target = 0.02, within 5% relative tolerance
        forces = {"Cd_final": 0.021}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is True
        assert report.checks[0].status == ObjectiveValidationStatus.PASSED


class TestObjectiveValidationServiceFail:
    """Tests for fail paths through ObjectiveValidationService."""

    def _make_service(self, config=None):
        return ObjectiveValidationService(config=config)

    def test_fails_when_objective_not_met(self):
        """Returns can_proceed=False when a blocking objective fails."""
        specs = [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            }
        ]
        # Actual Cd = 0.030 > target 0.02 → FAIL
        forces = {"Cd_final": 0.030}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is False
        assert report.blocking_failures == 1
        assert report.checks[0].status == ObjectiveValidationStatus.FAILED

    def test_fails_when_cl_below_minimum(self):
        """Returns can_proceed=False when Cl objective fails."""
        specs = [
            {
                "objective_id": "lift",
                "title": "Lift minimum",
                "metric_name": "Cl",
                "target_value": 0.50,
                "operator": "ge",
                "blocking": True,
            }
        ]
        # Cl = 0.30 < target 0.50 → FAIL
        forces = {"Cl_final": 0.30}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is False
        assert report.summary.failed == 1

    def test_advisory_objective_fails_dont_block(self):
        """Non-blocking objective failures produce warnings, not blocking failures."""
        specs = [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            },
            {
                "objective_id": "moment",
                "title": "Moment advisory",
                "metric_name": "Cm",
                "target_value": 0.0,
                "operator": "abs_lt",
                "tolerance": 0.001,
                "blocking": False,
            },
        ]
        # Cd fails (blocking), Cm fails (advisory)
        forces = {"Cd_final": 0.050, "Cm_final": 0.05}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is False
        assert report.blocking_failures == 1
        assert report.summary.warnings == 1


class TestObjectiveValidationMissingSpec:
    """Tests for missing objective specification paths."""

    def _make_service(self, config=None):
        return ObjectiveValidationService(config=config)

    def test_missing_spec_allow_missing_true_is_warning(self):
        """When allow_missing_spec=True, missing spec is advisory WARNING."""
        service = self._make_service(
            config=ObjectiveValidationConfig(allow_missing_spec=True)
        )
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary={"Cd_final": 0.015},
            objective_specs=None,
        )

        # allow_missing_spec=True → advisory WARNING
        assert report.missing_objective_spec is True
        assert report.can_proceed is True
        assert len(report.checks) == 1
        assert report.checks[0].status == ObjectiveValidationStatus.WARNING
        assert report.checks[0].severity == "advisory"

    def test_missing_spec_allow_missing_false_is_blocking(self):
        """When allow_missing_spec=False, missing spec is a blocking FAILURE."""
        service = self._make_service(
            config=ObjectiveValidationConfig(allow_missing_spec=False)
        )
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary={"Cd_final": 0.015},
            objective_specs=None,
        )

        # allow_missing_spec=False → blocking FAILURE
        assert report.missing_objective_spec is True
        assert report.can_proceed is False
        assert report.blocking_failures == 1
        assert report.checks[0].status == ObjectiveValidationStatus.FAILED

    def test_missing_metric_returns_warning(self):
        """When objective spec exists but metric not in data, returns WARNING."""
        specs = [
            {
                "objective_id": "mass_flow",
                "title": "Mass flow target",
                "metric_name": "mass_flow_inlet",
                "target_value": 1.0,
                "operator": "ge",
                "blocking": True,
            }
        ]
        # No mass_flow_inlet in forces_summary
        forces = {"Cd_final": 0.015}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        # metric not available → WARNING (not blocking)
        assert len(report.checks) == 1
        assert report.checks[0].status == ObjectiveValidationStatus.WARNING
        assert report.can_proceed is True
        assert "mass_flow_inlet" in report.checks[0].message

    def test_in_range_operator(self):
        """IN_RANGE operator correctly validates bounds."""
        specs = [
            {
                "objective_id": "cl-range",
                "title": "Cl within range",
                "metric_name": "Cl",
                "target_min": 0.4,
                "target_max": 0.6,
                "operator": "in_range",
                "blocking": True,
            }
        ]
        forces_in_range = {"Cl_final": 0.50}
        forces_out_of_range = {"Cl_final": 0.70}

        service = self._make_service()

        report_in = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces_in_range,
            objective_specs=specs,
        )
        assert report_in.can_proceed is True
        assert report_in.checks[0].status == ObjectiveValidationStatus.PASSED

        report_out = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces_out_of_range,
            objective_specs=specs,
        )
        assert report_out.can_proceed is False
        assert report_out.checks[0].status == ObjectiveValidationStatus.FAILED

    def test_abs_lt_operator(self):
        """ABS_LT operator checks convergence to target."""
        specs = [
            {
                "objective_id": "cd-stability",
                "title": "Cd stability",
                "metric_name": "Cd",
                "target_value": 0.020,
                "operator": "abs_lt",
                "tolerance": 0.001,
                "blocking": True,
            }
        ]
        forces_stable = {"Cd_final": 0.0205}  # |0.0205 - 0.020| = 0.0005 < 0.001
        forces_unstable = {"Cd_final": 0.025}  # |0.025 - 0.020| = 0.005 > 0.001

        service = self._make_service()

        report_stable = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces_stable,
            objective_specs=specs,
        )
        assert report_stable.can_proceed is True
        assert report_stable.checks[0].status == ObjectiveValidationStatus.PASSED

        report_unstable = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces_unstable,
            objective_specs=specs,
        )
        assert report_unstable.can_proceed is False
        assert report_unstable.checks[0].status == ObjectiveValidationStatus.FAILED


class TestObjectiveValidationConfig:
    """Config-driven objective validation tests."""

    def test_config_from_objectives_list(self):
        """Config can be initialized with explicit ObjectiveSpec list."""
        specs = [
            ObjectiveSpec(
                objective_id="drag",
                title="Drag",
                metric_name="Cd",
                target_value=0.02,
                operator=ComparisonOperator.LE,
                blocking=True,
            )
        ]
        config = ObjectiveValidationConfig(
            objectives=specs,
            allow_missing_spec=False,
        )
        assert len(config.objectives) == 1
        assert config.allow_missing_spec is False

    def test_config_default_allows_missing(self):
        """Default config allows missing spec (advisory, not blocking)."""
        config = ObjectiveValidationConfig()
        assert config.allow_missing_spec is True
        assert config.allow_partial_pass is True

    def test_summary_counts_all_checks(self):
        """ObjectiveValidationSummary correctly counts passed/warned/failed."""
        specs = [
            {"objective_id": "obj1", "title": "A", "metric_name": "Cd",
             "target_value": 0.02, "operator": "le", "blocking": True},
            {"objective_id": "obj2", "title": "B", "metric_name": "Cl",
             "target_value": 0.40, "operator": "ge", "blocking": True},
            {"objective_id": "obj3", "title": "C", "metric_name": "Cm",
             "target_value": 0.0, "operator": "abs_lt", "tolerance": 0.001, "blocking": False},
        ]
        # obj1: PASS (Cd=0.015 <= 0.02), obj2: PASS (Cl=0.50 >= 0.40), obj3: FAIL (Cm=0.005 > 0.001, advisory)
        forces = {"Cd_final": 0.015, "Cl_final": 0.50, "Cm_final": 0.005}

        service = ObjectiveValidationService()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.summary.total_checks == 3
        assert report.summary.passed == 2
        assert report.summary.failed == 0  # obj3 fails but is advisory (non-blocking) → WARNING not FAILED
        assert report.summary.warnings == 1
        assert report.blocking_failures == 0
        assert report.can_proceed is True


class TestObjectiveValidationEdgeCases:
    """Edge case tests for ObjectiveValidationService."""

    def _make_service(self, config=None):
        return ObjectiveValidationService(config=config)

    def test_empty_forces_summary_returns_empty_metrics(self):
        """Empty forces_summary results in empty extracted metrics."""
        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary={},
            objective_specs=[
                {
                    "objective_id": "drag",
                    "title": "Drag",
                    "metric_name": "Cd",
                    "target_value": 0.02,
                    "operator": "le",
                    "blocking": True,
                }
            ],
        )
        # No Cd in forces_summary → metric unavailable → WARNING
        assert report.can_proceed is True
        assert report.checks[0].status == ObjectiveValidationStatus.WARNING

    def test_report_contains_extracted_metrics(self):
        """ObjectiveValidationReport includes extracted metrics."""
        forces = {"Cd_final": 0.015, "Cl_final": 0.45, "Cd": 0.016}

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=None,
        )

        assert report.extracted_metrics is not None
        assert report.extracted_metrics.Cd_final == 0.015
        assert report.extracted_metrics.Cl_final == 0.45

    def test_multiple_blocking_failures_count_correctly(self):
        """Multiple blocking objective failures each count as blocking_failure."""
        specs = [
            {"objective_id": "drag", "title": "Drag", "metric_name": "Cd",
             "target_value": 0.01, "operator": "le", "blocking": True},
            {"objective_id": "lift", "title": "Lift", "metric_name": "Cl",
             "target_value": 0.50, "operator": "ge", "blocking": True},
        ]
        forces = {"Cd_final": 0.050, "Cl_final": 0.20}  # Both fail

        service = self._make_service()
        report = service.run(
            case_id=1,
            case_status="physically_valid",
            session_id="sess-1",
            forces_summary=forces,
            objective_specs=specs,
        )

        assert report.can_proceed is False
        assert report.blocking_failures == 2
        assert report.summary.failed == 2


class TestArtifactStoreObjectiveValidationMethods:
    """ArtifactStore helper coverage for objective validation artifacts."""

    def test_get_objective_validation_report_path_is_canonical(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        path = store.get_objective_validation_report_path(10)

        assert path == (
            tmp_path
            / "artifacts"
            / "case_10"
            / "objective_validation"
            / "objective_validation_report.json"
        )

    def test_save_and_load_objective_validation_report(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        report = ObjectiveValidationReport(
            case_id=10,
            case_status="physically_valid",
            session_id="sess-10",
            can_proceed=True,
        )

        path = store.save_objective_validation_report(10, report)
        assert path.exists()

        loaded = store.load_objective_validation_report(10, ObjectiveValidationReport)
        assert loaded is not None
        assert loaded.case_id == 10
        assert loaded.can_proceed is True


class TestGovernanceObjectiveValidationMapping:
    """Test objective_validation step in STEP_EVENT_MAPPING."""

    def test_objective_validation_events_in_mapping(self):
        from core.domain.enums import EventType
        from core.persistence.governance import STEP_EVENT_MAPPING

        assert "objective_validation" in STEP_EVENT_MAPPING
        mapping = STEP_EVENT_MAPPING["objective_validation"]
        assert mapping["started"] == EventType.OBJECTIVE_VALIDATION_STARTED
        assert mapping["completed"] == EventType.OBJECTIVE_VALIDATION_COMPLETED
        assert mapping["failed"] == EventType.OBJECTIVE_VALIDATION_FAILED


class TestRunnerObjectiveValidationIntegration:
    """Integration tests for RunnerService.run_objective_validation."""

    @staticmethod
    def _create_case(db_session, *, status: str = "physically_valid"):
        from core.domain.models import Case, Project

        project = Project(
            name=f"Objective Validation Project {status}",
            description="objective validation integration tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Objective Validation Case", status=status)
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

    @staticmethod
    def _passing_specs():
        return [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            }
        ]

    @staticmethod
    def _failing_specs():
        return [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.01,
                "operator": "le",
                "blocking": True,
            }
        ]

    def test_run_objective_validation_persists_to_artifact_store(self, tmp_path: Path, db_session):
        RunnerService = self._import_runner_service()
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_pass",
            forces_summary={"Cd_final": 0.015},
            objective_specs=self._passing_specs(),
        )

        expected_path = service._artifact_store.get_objective_validation_report_path(case.id)
        assert expected_path.exists()
        assert report.metadata["artifact_paths"]["objective_validation_report"] == str(expected_path)
        loaded = service._artifact_store.load_objective_validation_report(case.id, type(report))
        assert loaded is not None
        assert loaded.case_id == case.id
        assert loaded.can_proceed is True

    def test_run_objective_validation_emits_one_started_and_one_outcome_event(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        from core.domain.enums import EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_events",
            forces_summary={"Cd_final": 0.015},
            objective_specs=self._passing_specs(),
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.OBJECTIVE_VALIDATION_STARTED.value) == 1
        assert event_types.count(EventType.OBJECTIVE_VALIDATION_COMPLETED.value) == 1
        assert event_types.count(EventType.OBJECTIVE_VALIDATION_FAILED.value) == 0

    def test_run_objective_validation_transitions_to_reviewed_on_pass(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_pass_transition",
            forces_summary={"Cd_final": 0.015},
            objective_specs=self._passing_specs(),
        )

        assert report.can_proceed is True
        db_session.refresh(case)
        assert case.status == CaseStatus.REVIEWED.value

    def test_run_objective_validation_transitions_to_needs_review_on_fail(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus, EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_fail_transition",
            forces_summary={"Cd_final": 0.05},
            objective_specs=self._failing_specs(),
        )

        assert report.can_proceed is False
        db_session.refresh(case)
        assert case.status == CaseStatus.NEEDS_REVIEW.value
        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.OBJECTIVE_VALIDATION_FAILED.value) == 1
        assert event_types.count(EventType.OBJECTIVE_VALIDATION_COMPLETED.value) == 0

    def test_run_objective_validation_upserts_artifact_record_on_repeat(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        from core.domain.enums import ArtifactType
        from core.domain.models import Artifact
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_repeat_1",
            forces_summary={"Cd_final": 0.015},
            objective_specs=self._passing_specs(),
        )
        db_session.refresh(case)
        service.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_objective_repeat_2",
            forces_summary={"Cd_final": 0.015},
            objective_specs=self._passing_specs(),
        )

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.OBJECTIVE_VALIDATION_REPORT.value,
            )
            .all()
        )
        assert len(artifacts) == 1
        assert artifacts[0].file_path == str(
            service._artifact_store.get_objective_validation_report_path(case.id)
        )
        assert (
            artifacts[0].relative_path
            == f"case_{case.id}/objective_validation/objective_validation_report.json"
        )
