"""Tests for the physics validation service and runner integration."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from services.physics_validation import (
    PhysicsValidationReport,
    PhysicsValidationService,
    PhysicsValidationStatus,
    PhysicsValidationThresholds,
    MassBalanceMetrics,
    ForceCoefficientMetrics,
    NonPhysicalMarkerMetrics,
    PhysicsCheckResult,
    PhysicsValidationSummary,
)


# ---------------------------------------------------------------------------
# PhysicsValidationService schema tests
# ---------------------------------------------------------------------------

class TestPhysicsValidationSchemas:
    """Schema validation tests for physics validation."""

    def test_physics_validation_status_enum(self):
        """PhysicsValidationStatus has expected values."""
        assert PhysicsValidationStatus.PASSED.value == "passed"
        assert PhysicsValidationStatus.WARNING.value == "warning"
        assert PhysicsValidationStatus.FAILED.value == "failed"

    def test_physics_validation_thresholds_model(self):
        """PhysicsValidationThresholds model round-trips."""
        t = PhysicsValidationThresholds(
            max_mass_imbalance_ratio=0.02,
            warn_mass_imbalance_ratio=0.01,
            max_Cd=5.0,
            min_Cl=-3.0,
            max_Cl=3.0,
            warn_Cd_change_rate=0.15,
        )
        assert t.max_mass_imbalance_ratio == 0.02
        assert t.max_Cd == 5.0
        assert t.min_Cl == -3.0

    def test_mass_balance_metrics_model(self):
        """MassBalanceMetrics model round-trips."""
        m = MassBalanceMetrics(
            net_mass_flow_inlet=1.0,
            net_mass_flow_outlet=0.99,
            mass_imbalance_ratio=0.01,
            continuity_residual=1e-4,
            continuity_converged=True,
        )
        assert m.net_mass_flow_inlet == 1.0
        assert m.mass_imbalance_ratio == 0.01
        assert m.continuity_converged is True

    def test_force_coefficient_metrics_model(self):
        """ForceCoefficientMetrics model round-trips."""
        m = ForceCoefficientMetrics(
            Cd=0.04,
            Cl=0.8,
            Cd_final=0.042,
            Cl_final=0.81,
            Cd_avg=0.04,
            Cl_avg=0.79,
            reference_area=1.0,
            fluid_density=1.225,
            inlet_velocity=30.0,
        )
        assert m.Cd == 0.04
        assert m.Cl == 0.8
        assert m.reference_area == 1.0

    def test_non_physical_marker_metrics_model(self):
        """NonPhysicalMarkerMetrics model round-trips."""
        m = NonPhysicalMarkerMetrics(
            negative_density_cells=0,
            negative_pressure_cells=0,
            supersonic_velocity_cells=0,
            NaN_fields=[],
            k_below_min=0,
            epsilon_above_max=0,
            velocity_magnitude_max=45.0,
        )
        assert m.negative_density_cells == 0
        assert m.velocity_magnitude_max == 45.0

    def test_physics_check_result_model(self):
        """PhysicsCheckResult model round-trips."""
        r = PhysicsCheckResult(
            check_id="PHYSICS-MASS-BALANCE",
            title="Mass continuity",
            status=PhysicsValidationStatus.PASSED,
            message="Mass imbalance within tolerance.",
            details={"mass_imbalance_ratio": 0.005},
        )
        assert r.check_id == "PHYSICS-MASS-BALANCE"
        assert r.status == PhysicsValidationStatus.PASSED

    def test_physics_validation_summary_model(self):
        """PhysicsValidationSummary model round-trips."""
        s = PhysicsValidationSummary(
            total_checks=5,
            passed=4,
            warnings=1,
            failed=0,
        )
        assert s.total_checks == 5
        assert s.passed == 4
        assert s.warnings == 1
        assert s.failed == 0

    def test_physics_validation_report_model(self):
        """PhysicsValidationReport model round-trips."""
        report = PhysicsValidationReport(
            case_id=1,
            case_status="numerically_valid",
            session_id="sess_1",
            can_proceed=True,
            blocking_failures=0,
            summary=PhysicsValidationSummary(
                total_checks=5,
                passed=5,
                warnings=0,
                failed=0,
            ),
        )
        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert report.report_type == "physics_validation"


# ---------------------------------------------------------------------------
# PhysicsValidationService tests
# ---------------------------------------------------------------------------

class TestPhysicsValidationService:
    """Unit tests for PhysicsValidationService."""

    def _good_mass_balance(self) -> dict:
        return {
            "net_mass_flow_inlet": 1.0,
            "net_mass_flow_outlet": 0.999,
            "mass_imbalance_ratio": 0.001,
            "continuity_residual": 1e-5,
            "continuity_converged": True,
        }

    def _bad_mass_balance(self) -> dict:
        return {
            "net_mass_flow_inlet": 1.0,
            "net_mass_flow_outlet": 0.95,
            "mass_imbalance_ratio": 0.05,  # 5% imbalance — exceeds 1% threshold
            "continuity_residual": 1e-2,
            "continuity_converged": False,
        }

    def _good_force_coefficients(self) -> dict:
        return {
            "Cd": 0.04,
            "Cl": 0.8,
            "Cd_final": 0.041,
            "Cl_final": 0.81,
            "Cd_avg": 0.04,
            "Cl_avg": 0.80,
            "reference_area": 1.0,
            "fluid_density": 1.225,
            "inlet_velocity": 30.0,
        }

    def _out_of_range_force_coefficients(self) -> dict:
        return {
            "Cd": 0.04,
            "Cl": 50.0,  # Cl=50 is physically impossible for aircraft
            "Cd_final": 0.041,
            "Cl_final": 52.0,
            "Cd_avg": 0.04,
            "Cl_avg": 49.0,
        }

    def _negative_density_markers(self) -> dict:
        return {
            "negative_density_cells": 100,
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": [],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
        }

    def _clean_non_physical_markers(self) -> dict:
        return {
            "negative_density_cells": 0,
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": [],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
            "max_residual_continuity": 1e-4,
            "max_residual_momentum": 1e-3,
        }

    def _nan_field_markers(self) -> dict:
        return {
            "negative_density_cells": 0,
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": ["U", "p"],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
        }

    def _residual_summary(self) -> dict:
        return {
            "convergence_hint": "converged",
            "all_fields_converged": True,
            "total_iterations": 500,
            "field_records": [
                {
                    "field_name": "p",
                    "final_residual": 1e-6,
                    "converged": True,
                },
                {
                    "field_name": "U",
                    "final_residual": 5e-7,
                    "converged": True,
                },
                {
                    "field_name": "k",
                    "final_residual": 1e-6,
                    "converged": True,
                },
                {
                    "field_name": "epsilon",
                    "final_residual": 1e-6,
                    "converged": True,
                },
            ],
        }

    def test_passes_for_clean_physics_run(self):
        """Service returns PASSED for a physically clean run."""
        service = PhysicsValidationService()
        report = service.run(
            case_id=1,
            case_status="numerically_valid",
            session_id="sess_1",
            runtime_status={
                **self._good_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        assert report.can_proceed is True
        assert report.blocking_failures == 0
        # Should have: mass balance, force coeffs, non-physical markers, velocity, boundary, residuals
        assert report.summary.total_checks >= 6

    def test_fails_for_mass_imbalance(self):
        """Service returns FAILED for significant mass imbalance."""
        service = PhysicsValidationService()
        report = service.run(
            case_id=2,
            case_status="numerically_valid",
            session_id="sess_2",
            runtime_status={
                **self._bad_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        assert report.can_proceed is False
        assert report.blocking_failures > 0
        mass_check = next(
            (c for c in report.checks if c.check_id == "PHYSICS-MASS-BALANCE"),
            None,
        )
        assert mass_check is not None
        assert mass_check.status == PhysicsValidationStatus.FAILED

    def test_fails_for_out_of_range_force_coefficients(self):
        """Service returns FAILED for physically impossible Cl when strict mode."""
        from services.physics_validation.config import PhysicsValidationConfig
        config = PhysicsValidationConfig(allow_coefficient_warnings=False)
        service = PhysicsValidationService(config=config)
        report = service.run(
            case_id=3,
            case_status="numerically_valid",
            session_id="sess_3",
            runtime_status={
                **self._good_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._out_of_range_force_coefficients(),
        )
        assert report.can_proceed is False
        force_check = next(
            (c for c in report.checks if c.check_id == "PHYSICS-FORCE-COEFFICIENTS"),
            None,
        )
        assert force_check is not None
        assert force_check.status == PhysicsValidationStatus.FAILED

    def test_fails_for_negative_density(self):
        """Service returns FAILED for negative density cells."""
        service = PhysicsValidationService()
        report = service.run(
            case_id=4,
            case_status="numerically_valid",
            session_id="sess_4",
            runtime_status={
                **self._good_mass_balance(),
                **self._negative_density_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        assert report.can_proceed is False
        density_check = next(
            (c for c in report.checks if c.check_id == "PHYSICS-NEGATIVE-DENSITY"),
            None,
        )
        assert density_check is not None
        assert density_check.status == PhysicsValidationStatus.FAILED

    def test_fails_for_nan_fields(self):
        """Service returns FAILED when NaN is detected in solver fields."""
        service = PhysicsValidationService()
        report = service.run(
            case_id=5,
            case_status="numerically_valid",
            session_id="sess_5",
            runtime_status={
                **self._good_mass_balance(),
                **self._nan_field_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        assert report.can_proceed is False
        nan_checks = [c for c in report.checks if "NAN" in c.check_id]
        assert len(nan_checks) == 2  # U and p fields

    def test_warns_for_turbulence_anomalies(self):
        """Service returns WARNING for turbulence floor/ceiling violations."""
        from services.physics_validation.config import PhysicsValidationConfig
        service = PhysicsValidationService(config=PhysicsValidationConfig())
        markers = self._clean_non_physical_markers()
        markers["k_below_min"] = 50
        markers["epsilon_above_max"] = 20
        report = service.run(
            case_id=6,
            case_status="numerically_valid",
            session_id="sess_6",
            runtime_status={
                **self._good_mass_balance(),
                **markers,
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        tke_check = next(
            (c for c in report.checks if c.check_id == "PHYSICS-TKE-FLOOR"),
            None,
        )
        assert tke_check is not None
        assert tke_check.status == PhysicsValidationStatus.WARNING

    def test_passes_with_no_forces_summary(self):
        """Service handles missing forces_summary with a warning, not a crash."""
        service = PhysicsValidationService()
        report = service.run(
            case_id=7,
            case_status="numerically_valid",
            session_id="sess_7",
            runtime_status={
                **self._good_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=None,
        )
        # Should not crash, but returns can_proceed=False because force check is a warning-only
        assert isinstance(report, PhysicsValidationReport)
        force_check = next(
            (c for c in report.checks if c.check_id == "PHYSICS-FORCE-COEFFICIENTS"),
            None,
        )
        assert force_check is not None
        assert force_check.status == PhysicsValidationStatus.WARNING

    def test_accepts_case_status_string_or_enum(self):
        """Service accepts both string and CaseStatus for case_status."""
        service = PhysicsValidationService()
        r1 = service.run(
            case_id=8,
            case_status="numerically_valid",
            session_id="sess_8",
            runtime_status={
                **self._good_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        from core.domain.enums import CaseStatus
        r2 = service.run(
            case_id=8,
            case_status=CaseStatus.NUMERICALLY_VALID,
            session_id="sess_8b",
            runtime_status={
                **self._good_mass_balance(),
                **self._clean_non_physical_markers(),
            },
            residual_summary=self._residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        assert r1.can_proceed == r2.can_proceed
        assert r1.summary.total_checks == r2.summary.total_checks


# ---------------------------------------------------------------------------
# ArtifactStore physics validation methods tests
# ---------------------------------------------------------------------------

class TestArtifactStorePhysicsValidationMethods:
    """Tests for ArtifactStore physics validation artifact persistence."""

    def test_get_physics_validation_report_path_is_canonical(self, tmp_path: Path):
        """ArtifactStore exposes the canonical physics validation report path."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        path = store.get_physics_validation_report_path(20)

        assert path == tmp_path / "artifacts" / "case_20" / "physics_validation" / "physics_validation_report.json"

    def test_save_and_load_physics_validation_report(self, tmp_path: Path):
        """ArtifactStore can save and load physics validation reports."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")

        report = PhysicsValidationReport(
            case_id=20,
            case_status="numerically_valid",
            session_id="sess_20",
            can_proceed=True,
            blocking_failures=0,
            summary=PhysicsValidationSummary(
                total_checks=5,
                passed=5,
                warnings=0,
                failed=0,
            ),
        )

        path = store.save_physics_validation_report(20, report)
        assert path.exists()

        loaded = store.load_physics_validation_report(20, PhysicsValidationReport)
        assert loaded is not None
        assert loaded.case_id == 20
        assert loaded.can_proceed is True
        assert loaded.session_id == "sess_20"

    def test_load_physics_validation_report_returns_none_when_missing(self, tmp_path: Path):
        """ArtifactStore returns None when physics validation report is missing."""
        from core.storage.artifact_store import ArtifactStore

        store = ArtifactStore(tmp_path / "artifacts")
        loaded = store.load_physics_validation_report(999, PhysicsValidationReport)
        assert loaded is None


# ---------------------------------------------------------------------------
# Governance: event types for physics_validation exist
# ---------------------------------------------------------------------------

class TestGovernancePhysicsValidationMapping:
    """Test physics_validation step in STEP_EVENT_MAPPING."""

    def test_physics_validation_events_in_mapping(self):
        from core.domain.enums import EventType
        from core.persistence.governance import STEP_EVENT_MAPPING

        assert "physics_validation" in STEP_EVENT_MAPPING
        mapping = STEP_EVENT_MAPPING["physics_validation"]
        assert mapping["started"] == EventType.PHYSICS_VALIDATION_STARTED
        assert mapping["completed"] == EventType.PHYSICS_VALIDATION_COMPLETED
        assert mapping["failed"] == EventType.PHYSICS_VALIDATION_FAILED


# ---------------------------------------------------------------------------
# RunnerService.run_physics_validation integration tests
# ---------------------------------------------------------------------------

class TestRunnerPhysicsValidationIntegration:
    """Integration tests for RunnerService.run_physics_validation."""

    def _good_runtime_status(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": True,
            "diverged": False,
            "timeout_occurred": False,
            "net_mass_flow_inlet": 1.0,
            "net_mass_flow_outlet": 0.999,
            "mass_imbalance_ratio": 0.001,
            "continuity_converged": True,
            "negative_density_cells": 0,
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": [],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
        }

    def _good_residual_summary(self) -> dict:
        return {
            "convergence_hint": "converged",
            "all_fields_converged": True,
            "total_iterations": 500,
            "field_records": [
                {
                    "field_name": "p",
                    "final_residual": 1e-6,
                    "converged": True,
                },
                {
                    "field_name": "U",
                    "final_residual": 5e-7,
                    "converged": True,
                },
            ],
        }

    def _good_force_coefficients(self) -> dict:
        return {
            "Cd": 0.04,
            "Cl": 0.8,
            "Cd_final": 0.041,
            "Cl_final": 0.81,
            "Cd_avg": 0.04,
            "Cl_avg": 0.79,
        }

    def _bad_physics_runtime(self) -> dict:
        return {
            "solver_started": True,
            "solver_completed": True,
            "diverged": False,
            "timeout_occurred": False,
            "net_mass_flow_inlet": 1.0,
            "net_mass_flow_outlet": 0.90,
            "mass_imbalance_ratio": 0.10,  # 10% imbalance
            "continuity_converged": False,
            "negative_density_cells": 500,  # 500 negative density cells
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": [],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
        }

    @staticmethod
    def _create_case(db_session, *, status: str = "numerically_valid"):
        from core.domain.models import Case, Project

        project = Project(
            name=f"Physics Validation Project {status}",
            description="physics validation integration tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Physics Validation Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    @staticmethod
    def _import_runner_service():
        import sys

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

    def test_run_physics_validation_persists_to_artifact_store(self, tmp_path: Path, db_session):
        """RunnerService.run_physics_validation persists the canonical physics report."""
        RunnerService = self._import_runner_service()
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_pass",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )

        expected_path = service._artifact_store.get_physics_validation_report_path(case.id)
        assert expected_path.exists()
        assert report.metadata["artifact_paths"]["physics_validation_report"] == str(expected_path)
        loaded = service._artifact_store.load_physics_validation_report(case.id, type(report))
        assert loaded is not None
        assert loaded.case_id == case.id
        assert loaded.can_proceed is True

    def test_run_physics_validation_emits_one_started_and_one_outcome_event(
        self,
        tmp_path: Path,
        db_session,
    ):
        """One integrated physics run emits exactly one started event and one outcome event."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_events",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.PHYSICS_VALIDATION_STARTED.value) == 1
        assert event_types.count(EventType.PHYSICS_VALIDATION_COMPLETED.value) == 1
        assert event_types.count(EventType.PHYSICS_VALIDATION_FAILED.value) == 0

    def test_run_physics_validation_transitions_to_needs_review_on_fail(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Case transitions to needs_review when physics validation fails."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus, EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_fail_transition",
            runtime_status=self._bad_physics_runtime(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )

        assert report.can_proceed is False
        db_session.refresh(case)
        assert case.status == CaseStatus.NEEDS_REVIEW.value
        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.PHYSICS_VALIDATION_FAILED.value) == 1
        assert event_types.count(EventType.PHYSICS_VALIDATION_COMPLETED.value) == 0

    def test_run_physics_validation_transitions_to_physically_valid_on_pass(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Case transitions to physically_valid when physics validation passes."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import CaseStatus
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_pass_transition",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )

        assert report.can_proceed is True
        db_session.refresh(case)
        assert case.status == CaseStatus.PHYSICALLY_VALID.value
        expected_path = service._artifact_store.get_physics_validation_report_path(case.id)
        assert expected_path.exists()

    def test_run_physics_validation_upserts_artifact_record_on_repeat(
        self,
        tmp_path: Path,
        db_session,
    ):
        """Repeated physics validation runs reuse the canonical artifact record."""
        RunnerService = self._import_runner_service()
        from core.domain.enums import ArtifactType
        from core.domain.models import Artifact
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_repeat_1",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )
        db_session.refresh(case)
        service.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status=case.status,
            session_id="sess_repeat_2",
            runtime_status=self._good_runtime_status(),
            residual_summary=self._good_residual_summary(),
            forces_summary=self._good_force_coefficients(),
        )

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.PHYSICS_VALIDATION_REPORT.value,
            )
            .all()
        )
        assert len(artifacts) == 1
        assert artifacts[0].file_path == str(service._artifact_store.get_physics_validation_report_path(case.id))
        assert artifacts[0].relative_path == f"case_{case.id}/physics_validation/physics_validation_report.json"
