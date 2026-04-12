"""
Unit tests for services/mesh_validation/* modules.
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


# ---------------------------------------------------------------------------
# MeshValidationService: direct unit tests
# ---------------------------------------------------------------------------

class TestMeshValidationServiceSchemas:
    """Test mesh validation schema contracts."""

    def test_mesh_quality_thresholds_defaults(self):
        from services.mesh_validation.schemas import MeshQualityThresholds

        t = MeshQualityThresholds()
        assert t.max_non_orthogonality == 70.0
        assert t.max_aspect_ratio == 1000.0
        assert t.max_skewness == 4.0

    def test_mesh_validation_status_enum(self):
        from services.mesh_validation.schemas import MeshValidationStatus

        assert MeshValidationStatus.PASSED.value == "passed"
        assert MeshValidationStatus.WARNING.value == "warning"
        assert MeshValidationStatus.FAILED.value == "failed"

    def test_mesh_validation_report_model(self):
        from services.mesh_validation.schemas import (
            MeshValidationReport,
            MeshValidationSummary,
            MeshValidationStatus,
        )

        report = MeshValidationReport(
            case_id=1,
            case_status="meshed",
            can_proceed=True,
            blocking_failures=0,
        )
        assert report.case_id == 1
        assert report.can_proceed is True
        assert report.blocking_failures == 0

    def test_mesh_validation_summary(self):
        from services.mesh_validation.schemas import MeshValidationSummary

        s = MeshValidationSummary(total_checks=5, passed=3, warnings=1, failed=1)
        assert s.total_checks == 5
        assert s.passed == 3
        assert s.warnings == 1
        assert s.failed == 1


class TestMeshValidationService:
    """Test MeshValidationService.run() behavior."""

    # -------------------------------------------------------------------------
    # Helper: minimal valid checkMesh log with Mesh OK
    # -------------------------------------------------------------------------

    @staticmethod
    def _valid_checkmesh_output() -> str:
        return """
    /*---------------------------------------------------------------------------*\\
    | =========                 |
    | \\\\      /  F i e l d   | OpenFOAM: The Open Source CFD Toolbox
    |  \\\\    /   O p e n F O A M   | Version: 10
    |   \\\\  /    W e b           |
    |    \\\\/     M a n i f o l d   |
    \\*---------------------------------------------------------------------------*/

    Build  : 10
    Exec   : checkMesh
    Date   : Mar 2026
    Time   : 14:00:00

    // * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

    Time = 0

    Mesh stats
    . . .
    cells:  1234567
    points: 2345678
    faces:  3456789

    Overall number of cells of each type:
    . . .

    Checking patch → mesh OK.

    Mesh non-orthogonality Max: 45.3 average: 12.1
    Max aspect ratio = 23.4 average = 3.2
    Max skewness = 1.8 average = 0.4
    """
    # -------------------------------------------------------------------------
    # Pass path
    # -------------------------------------------------------------------------

    def test_passes_for_valid_mesh(self):
        from services.mesh_validation.service import MeshValidationService

        service = MeshValidationService()
        report = service.run(
            case_id=1,
            case_status="meshed",
            case_directory="/tmp/case_1",
            checkmesh_output=self._valid_checkmesh_output(),
        )

        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert report.metrics is not None
        assert report.metrics.n_cells == 1234567
        assert report.metrics.mesh_ok is True

    def test_passes_when_all_thresholds_met(self):
        from services.mesh_validation.service import MeshValidationService
        from services.mesh_validation.config import MeshValidationConfig
        from services.mesh_validation.schemas import MeshQualityThresholds

        # Strict thresholds that the valid output still meets
        config = MeshValidationConfig(
            thresholds=MeshQualityThresholds(
                max_non_orthogonality=50.0,  # below 45.3 → pass
                max_aspect_ratio=30.0,        # below 23.4 → pass
                max_skewness=2.0,             # below 1.8 → pass
            )
        )
        service = MeshValidationService(config=config)
        report = service.run(
            case_id=2,
            case_status="meshed",
            case_directory="/tmp/case_2",
            checkmesh_output=self._valid_checkmesh_output(),
        )

        assert report.can_proceed is True
        assert report.blocking_failures == 0

    # -------------------------------------------------------------------------
    # Fail path: threshold exceeded
    # -------------------------------------------------------------------------

    def test_fails_when_non_orthogonality_exceeds_threshold(self):
        from services.mesh_validation.service import MeshValidationService
        from services.mesh_validation.config import MeshValidationConfig
        from services.mesh_validation.schemas import MeshQualityThresholds

        # Threshold that the valid output exceeds
        config = MeshValidationConfig(
            thresholds=MeshQualityThresholds(
                max_non_orthogonality=40.0,  # below 45.3 → fail
                max_aspect_ratio=1000.0,
                max_skewness=4.0,
            )
        )
        service = MeshValidationService(config=config)
        report = service.run(
            case_id=3,
            case_status="meshed",
            case_directory="/tmp/case_3",
            checkmesh_output=self._valid_checkmesh_output(),
        )

        assert report.can_proceed is False
        assert report.blocking_failures > 0
        # Find the failed check
        failed_ids = [c.check_id for c in report.checks if c.status == "failed"]
        assert "MESH-VALIDATION-NONORTHO" in failed_ids

    def test_fails_when_skewness_exceeds_threshold(self):
        from services.mesh_validation.service import MeshValidationService
        from services.mesh_validation.config import MeshValidationConfig
        from services.mesh_validation.schemas import MeshQualityThresholds

        config = MeshValidationConfig(
            thresholds=MeshQualityThresholds(
                max_non_orthogonality=70.0,
                max_aspect_ratio=1000.0,
                max_skewness=1.0,  # below 1.8 → fail
            )
        )
        service = MeshValidationService(config=config)
        report = service.run(
            case_id=4,
            case_status="meshed",
            case_directory="/tmp/case_4",
            checkmesh_output=self._valid_checkmesh_output(),
        )

        assert report.can_proceed is False
        failed_ids = [c.check_id for c in report.checks if c.status == "failed"]
        assert "MESH-VALIDATION-SKEWNESS" in failed_ids

    # -------------------------------------------------------------------------
    # Fail path: checkMesh reports errors
    # -------------------------------------------------------------------------

    def test_fails_when_checkmesh_reports_errors(self):
        from services.mesh_validation.service import MeshValidationService

        bad_output = self._valid_checkmesh_output() + "\nFOAM FATAL ERROR: cannot find patch 'wing'"
        service = MeshValidationService()
        report = service.run(
            case_id=5,
            case_status="meshed",
            case_directory="/tmp/case_5",
            checkmesh_output=bad_output,
        )

        assert report.can_proceed is False
        assert any(c.check_id == "MESH-VALIDATION-ERRORS" and c.status == "failed"
                   for c in report.checks)

    # -------------------------------------------------------------------------
    # Warning path: mesh_ok=False but allow_checkmesh_warning=True
    # -------------------------------------------------------------------------

    def test_warns_but_passes_when_mesh_not_ok_and_warning_allowed(self):
        from services.mesh_validation.service import MeshValidationService
        from services.mesh_validation.config import MeshValidationConfig

        # Output without "Mesh OK" line
        output_no_mesh_ok = """
    Time = 0
    Mesh stats
    cells:  1234567
    points: 2345678
    faces:  3456789
    Mesh non-orthogonality Max: 45.3 average: 12.1
    Max aspect ratio = 23.4 average = 3.2
    Max skewness = 1.8 average = 0.4
    """
        config = MeshValidationConfig(allow_checkmesh_warning=True)
        service = MeshValidationService(config=config)
        report = service.run(
            case_id=6,
            case_status="meshed",
            case_directory="/tmp/case_6",
            checkmesh_output=output_no_mesh_ok,
        )

        # With allow_checkmesh_warning=True: mesh_ok=False produces a WARNING,
        # so can_proceed=True (warning is non-blocking)
        assert report.can_proceed is True
        assert report.blocking_failures == 0
        warning_ids = [c.check_id for c in report.checks if c.status == "warning"]
        assert "MESH-VALIDATION-OK" in warning_ids

    # -------------------------------------------------------------------------
    # Fail path: no metrics provided
    # -------------------------------------------------------------------------

    def test_fails_when_no_metrics_provided(self):
        from services.mesh_validation.service import MeshValidationService

        service = MeshValidationService()
        report = service.run(
            case_id=7,
            case_status="meshed",
            case_directory="/tmp/case_7",
            checkmesh_output=None,
            metrics=None,
        )

        assert report.can_proceed is False
        assert any(c.check_id == "MESH-VALIDATION-PARSE" and c.status == "failed"
                   for c in report.checks)

    # -------------------------------------------------------------------------
    # Accepts pre-parsed metrics dict
    # -------------------------------------------------------------------------

    def test_accepts_pre_parsed_metrics_dict(self):
        from services.mesh_validation.service import MeshValidationService

        service = MeshValidationService()
        metrics = {
            "mesh_ok": True,
            "n_cells": 500000,
            "n_points": 900000,
            "n_faces": 1400000,
            "max_non_orthogonality": 35.0,
            "max_aspect_ratio": 50.0,
            "max_skewness": 1.5,
            "errors": [],
            "warnings": [],
        }
        report = service.run(
            case_id=8,
            case_status="meshed",
            case_directory="/tmp/case_8",
            metrics=metrics,
        )

        assert report.can_proceed is True
        assert report.metrics is not None
        assert report.metrics.n_cells == 500000


# ---------------------------------------------------------------------------
# Artifact store: save/load mesh validation report
# ---------------------------------------------------------------------------

class TestArtifactStoreMeshValidationMethods:
    """Test ArtifactStore save/load methods for mesh_validation_report."""

    def test_save_and_load_mesh_validation_report(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.mesh_validation.schemas import MeshValidationReport, MeshValidationSummary

        store = ArtifactStore(tmp_path / "artifacts")
        report = MeshValidationReport(
            case_id=99,
            case_status="meshed",
            can_proceed=True,
            blocking_failures=0,
            summary=MeshValidationSummary(total_checks=5, passed=5, warnings=0, failed=0),
        )

        path = store.save_mesh_validation_report(99, report)
        assert path.exists()

        loaded = store.load_mesh_validation_report(99, MeshValidationReport)
        assert loaded is not None
        assert loaded.case_id == 99
        assert loaded.can_proceed is True
        assert loaded.summary.total_checks == 5

    def test_load_mesh_validation_report_returns_none_when_missing(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.mesh_validation.schemas import MeshValidationReport

        store = ArtifactStore(tmp_path / "artifacts")
        result = store.load_mesh_validation_report(99999, MeshValidationReport)
        assert result is None


# ---------------------------------------------------------------------------
# Governance: event types for mesh_validation exist
# ---------------------------------------------------------------------------

class TestGovernanceMeshValidationMapping:
    """Test mesh_validation step in STEP_EVENT_MAPPING."""

    def test_mesh_validation_events_in_mapping(self):
        from core.domain.enums import EventType
        from core.persistence.governance import STEP_EVENT_MAPPING

        assert "mesh_validation" in STEP_EVENT_MAPPING
        mapping = STEP_EVENT_MAPPING["mesh_validation"]
        assert mapping["started"] == EventType.MESH_VALIDATION_STARTED
        assert mapping["completed"] == EventType.MESH_VALIDATION_COMPLETED
        assert mapping["failed"] == EventType.MESH_VALIDATION_FAILED

    def test_mesh_validation_event_types_exist(self):
        from core.domain.enums import EventType

        assert hasattr(EventType, "MESH_VALIDATION_STARTED")
        assert hasattr(EventType, "MESH_VALIDATION_COMPLETED")
        assert hasattr(EventType, "MESH_VALIDATION_FAILED")


# ---------------------------------------------------------------------------
# RunnerService.run_mesh_validation integration
# ---------------------------------------------------------------------------

class TestRunnerMeshValidationIntegration:
    """Integration tests for RunnerService.run_mesh_validation."""

    @staticmethod
    def _write_minimal_mesh(case_dir: Path) -> None:
        """Write a minimal polyMesh directory."""
        poly = case_dir / "constant" / "polyMesh"
        poly.mkdir(parents=True, exist_ok=True)
        (poly / "points").write_text("// dummy\n", encoding="utf-8")
        (poly / "faces").write_text("// dummy\n", encoding="utf-8")
        (poly / "owner").write_text("// dummy\n", encoding="utf-8")
        (poly / "neighbour").write_text("// dummy\n", encoding="utf-8")

    @staticmethod
    def _valid_checkmesh_output() -> str:
        return """
Time = 0
Mesh stats
cells:  1234567
points: 2345678
faces:  3456789
Checking patch → mesh OK.
Mesh non-orthogonality Max: 45.3 average: 12.1
Max aspect ratio = 23.4 average = 3.2
Max skewness = 1.8 average = 0.4
"""

    @staticmethod
    def _create_case(db_session, *, status: str = "meshed"):
        from core.domain.models import Case, Project

        project = Project(name=f"Mesh Validation Project {status}", description="mesh validation integration tests")
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Mesh Validation Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    def test_run_mesh_validation_emits_governance_events(self, tmp_path: Path, db_session):
        """RunnerService.run_mesh_validation emits one started event and one completion event."""
        import sys
        from unittest.mock import MagicMock

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        from core.domain.enums import EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_12"
        self._write_minimal_mesh(case_dir)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_mesh_validation(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
            checkmesh_output=self._valid_checkmesh_output(),
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.MESH_VALIDATION_STARTED.value) == 1
        assert event_types.count(EventType.MESH_VALIDATION_COMPLETED.value) == 1
        assert event_types.count(EventType.MESH_VALIDATION_FAILED.value) == 0
        assert report.can_proceed is True

    def test_run_mesh_validation_transitions_to_mesh_verified_on_pass(self, tmp_path: Path, db_session):
        """When mesh validation passes, case.status = MESH_VERIFIED."""
        import sys
        from unittest.mock import MagicMock
        from core.domain.enums import CaseStatus

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_13"
        self._write_minimal_mesh(case_dir)
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_mesh_validation(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
            checkmesh_output=self._valid_checkmesh_output(),
        )

        assert report.can_proceed is True
        db_session.refresh(case)
        assert case.status == CaseStatus.MESH_VERIFIED.value
        expected_path = service._artifact_store.get_mesh_validation_report_path(case.id)
        assert expected_path.exists()
        assert report.metadata["artifact_paths"]["mesh_validation_report"] == str(expected_path)

    def test_run_mesh_validation_transitions_to_needs_review_on_fail(self, tmp_path: Path, db_session):
        """When mesh validation fails, case.status = NEEDS_REVIEW (not FAILED)."""
        import sys
        from unittest.mock import MagicMock
        from core.domain.enums import CaseStatus

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        from core.domain.enums import EventType
        from core.domain.models import CaseEvent
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_14"
        self._write_minimal_mesh(case_dir)

        # Output that fails non-orthogonality check
        bad_output = """
Time = 0
cells:  1234567
points: 2345678
faces:  3456789
Mesh non-orthogonality Max: 85.0 average: 12.1
Max aspect ratio = 23.4 average = 3.2
Max skewness = 1.8 average = 0.4
"""
        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        report = service.run_mesh_validation(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
            checkmesh_output=bad_output,
        )

        assert report.can_proceed is False
        db_session.refresh(case)
        assert case.status == CaseStatus.NEEDS_REVIEW.value
        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.MESH_VALIDATION_FAILED.value) == 1
        assert event_types.count(EventType.MESH_VALIDATION_COMPLETED.value) == 0

    def test_run_mesh_validation_upserts_artifact_record_on_repeat(self, tmp_path: Path, db_session):
        """Repeated mesh validation runs reuse the canonical artifact record."""
        import sys
        from unittest.mock import MagicMock

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        from core.domain.models import Artifact
        from core.domain.enums import ArtifactType
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_15"
        self._write_minimal_mesh(case_dir)

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "artifacts")
        service.run_mesh_validation(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
            checkmesh_output=self._valid_checkmesh_output(),
        )
        db_session.refresh(case)
        service.run_mesh_validation(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
            checkmesh_output=self._valid_checkmesh_output(),
        )

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.MESH_VALIDATION_REPORT.value,
            )
            .all()
        )
        assert len(artifacts) == 1
        assert artifacts[0].file_path == str(service._artifact_store.get_mesh_validation_report_path(case.id))
        assert artifacts[0].relative_path == f"case_{case.id}/mesh_validation/mesh_validation_report.json"


# ---------------------------------------------------------------------------
# RunnerService.run_solver mesh validation gate tests
# ---------------------------------------------------------------------------

class TestRunnerSolverMeshValidationGate:
    """Tests for the mesh validation gate in run_solver."""

    @staticmethod
    def _good_mesh_metrics() -> dict:
        return {
            "mesh_ok": True,
            "n_cells": 1234567,
            "n_points": 2345678,
            "n_faces": 3456789,
            "max_non_orthogonality": 45.0,
            "max_aspect_ratio": 23.0,
            "max_skewness": 1.8,
            "errors": [],
            "warnings": [],
        }

    @staticmethod
    def _bad_mesh_metrics() -> dict:
        return {
            "mesh_ok": False,
            "n_cells": 1234567,
            "n_points": 2345678,
            "n_faces": 3456789,
            "max_non_orthogonality": 85.0,  # exceeds default 70.0 threshold
            "max_aspect_ratio": 23.0,
            "max_skewness": 1.8,
            "errors": [],
            "warnings": [],
        }

    def test_run_solver_blocks_when_mesh_validation_fails(self, tmp_path: Path):
        """run_solver raises RuntimeError when mesh validation fails."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        case_dir = tmp_path / "case_20"

        mock_gov = MagicMock()
        mock_db = MagicMock()
        mock_case = MagicMock()
        mock_case.status = "mesh_verified"
        mock_case.project_id = 1
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        # Also mock the env_wrapper so solver doesn't actually execute
        mock_env = MagicMock()
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )
        mock_env.is_available.return_value = True

        with patch("services.runner.service.get_governance", return_value=mock_gov):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                # Mesh metrics fail validation
                with pytest.raises(RuntimeError, match="Mesh validation failed"):
                    service.run_solver(
                        case_id=20,
                        case_dir=case_dir,
                        db=mock_db,
                        skip_preflight=True,
                        skip_mesh_validation=False,
                        mesh_metrics=self._bad_mesh_metrics(),
                    )

        # Solver should NOT have been called
        assert not mock_env.execute.called

    def test_run_solver_continues_when_mesh_validation_passes(self, tmp_path: Path):
        """run_solver proceeds to solver when mesh validation passes."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        case_dir = tmp_path / "case_21"

        mock_gov = MagicMock()
        mock_db = MagicMock()
        mock_case = MagicMock()
        mock_case.status = "mesh_verified"
        mock_case.project_id = 1
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        # Mock env_wrapper so solver doesn't actually execute but records the call
        mock_env = MagicMock()
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )
        mock_env.is_available.return_value = True

        with patch("services.runner.service.get_governance", return_value=mock_gov):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                # Should NOT raise — mesh metrics pass validation
                service.run_solver(
                    case_id=21,
                    case_dir=case_dir,
                    db=mock_db,
                    skip_preflight=True,
                    skip_mesh_validation=False,
                    mesh_metrics=self._good_mesh_metrics(),
                )

        # Solver env_wrapper.execute should have been called
        assert mock_env.execute.called

    def test_run_solver_skips_mesh_validation_when_requested(self, tmp_path: Path):
        """run_solver bypasses mesh validation gate when skip_mesh_validation=True."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        case_dir = tmp_path / "case_22"

        mock_gov = MagicMock()
        mock_db = MagicMock()
        mock_case = MagicMock()
        mock_case.status = "mesh_verified"
        mock_case.project_id = 1
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        # Mock env_wrapper so solver doesn't actually execute
        mock_env = MagicMock()
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )
        mock_env.is_available.return_value = True

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        with patch("services.runner.service.get_governance", return_value=mock_gov):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                # Should NOT raise even with bad metrics (skip_mesh_validation=True)
                service.run_solver(
                    case_id=22,
                    case_dir=case_dir,
                    db=mock_db,
                    skip_preflight=True,
                    skip_mesh_validation=True,
                    mesh_metrics=self._bad_mesh_metrics(),  # would fail if checked
                )

        # Solver should have been called (no mesh validation gate)
        assert mock_env.execute.called


# ---------------------------------------------------------------------------
# RunnerService.run_full mesh validation gate tests
# ---------------------------------------------------------------------------

class TestRunnerFullMeshValidationGate:
    """Tests for the mesh validation gate in run_full."""

    @staticmethod
    def _good_mesh_metrics() -> dict:
        return {
            "mesh_ok": True,
            "n_cells": 1234567,
            "n_points": 2345678,
            "n_faces": 3456789,
            "max_non_orthogonality": 45.0,
            "max_aspect_ratio": 23.0,
            "max_skewness": 1.8,
            "errors": [],
            "warnings": [],
        }

    @staticmethod
    def _bad_mesh_metrics() -> dict:
        return {
            "mesh_ok": False,
            "n_cells": 1234567,
            "n_points": 2345678,
            "n_faces": 3456789,
            "max_non_orthogonality": 85.0,
            "max_aspect_ratio": 23.0,
            "max_skewness": 1.8,
            "errors": [],
            "warnings": [],
        }

    def test_run_full_blocks_when_mesh_validation_fails(self, tmp_path: Path):
        """run_full returns blocked_reason when mesh validation fails."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
            from services.runner.schemas import RunSessionRecord, RunSession, RunPhase, RunStatus
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        mock_checkmesh_record = MagicMock(spec=RunSessionRecord)
        mock_checkmesh_record.metadata = {"mesh_quality": self._bad_mesh_metrics()}

        mock_env = MagicMock()
        mock_env.is_available.return_value = True
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        with patch("services.runner.service.get_governance", return_value=MagicMock()):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                # Patch run_checkmesh to return our mock
                with patch.object(service, "run_checkmesh", return_value=mock_checkmesh_record):
                    result = service.run_full(
                        case_id=30,
                        case_dir=tmp_path / "case_30",
                        db=MagicMock(),
                        skip_preflight=True,
                        skip_mesh_validation=False,
                    )

        # Solver should NOT have been called
        assert result["proceeded_to_solver"] is False
        assert result["blocked_reason"] is not None
        assert "Mesh validation failed" in result["blocked_reason"]
        assert result["mesh_validation"] is not None
        assert result["mesh_validation"].can_proceed is False

    def test_run_full_continues_when_mesh_validation_passes(self, tmp_path: Path):
        """run_full proceeds to solver when mesh validation passes."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
            from services.runner.schemas import RunSessionRecord
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        mock_checkmesh_record = MagicMock(spec=RunSessionRecord)
        mock_checkmesh_record.metadata = {"mesh_quality": self._good_mesh_metrics()}

        mock_env = MagicMock()
        mock_env.is_available.return_value = True
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        with patch("services.runner.service.get_governance", return_value=MagicMock()):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                with patch.object(service, "run_checkmesh", return_value=mock_checkmesh_record):
                    result = service.run_full(
                        case_id=31,
                        case_dir=tmp_path / "case_31",
                        db=MagicMock(),
                        skip_preflight=True,
                        skip_mesh_validation=False,
                    )

        assert result["proceeded_to_solver"] is True
        assert result["blocked_reason"] is None
        assert result["mesh_validation"] is not None
        assert result["mesh_validation"].can_proceed is True
        assert result["solver"] is not None

    def test_run_full_skips_mesh_validation_when_requested(self, tmp_path: Path):
        """run_full bypasses mesh validation when skip_mesh_validation=True."""
        import sys
        from unittest.mock import MagicMock, patch

        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()

        try:
            from services.runner.service import RunnerService
            from services.runner.schemas import RunSessionRecord
        finally:
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        mock_checkmesh_record = MagicMock(spec=RunSessionRecord)
        mock_checkmesh_record.metadata = {"mesh_quality": self._bad_mesh_metrics()}

        mock_db = MagicMock()
        mock_case = MagicMock()
        mock_case.status = "mesh_verified"
        mock_case.project_id = 1
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        mock_env = MagicMock()
        mock_env.is_available.return_value = True
        mock_env.execute.return_value = MagicMock(
            exit_code=0, timed_out=False, interrupted=False, stdout="", stderr=""
        )

        from core.storage.artifact_store import ArtifactStore
        artifact_store = ArtifactStore(tmp_path / "artifacts")

        with patch("services.runner.service.get_governance", return_value=MagicMock()):
            with patch("core.storage.artifact_store.get_artifact_store", return_value=artifact_store):
                service = RunnerService()
                service.env_wrapper = mock_env

                with patch.object(service, "run_checkmesh", return_value=mock_checkmesh_record):
                    result = service.run_full(
                        case_id=32,
                        case_dir=tmp_path / "case_32",
                        db=mock_db,
                        skip_preflight=True,
                        skip_mesh_validation=True,  # skip mesh validation
                    )

        # Should have proceeded to solver even with bad mesh metrics
        assert result["proceeded_to_solver"] is True
        assert result["blocked_reason"] is None
        # mesh_validation should be None (skipped)
        assert result["mesh_validation"] is None
        assert result["solver"] is not None
