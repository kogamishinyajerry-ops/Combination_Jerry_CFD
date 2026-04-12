"""
Unit tests for services/preflight/* modules.
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


class TestPreflightSchemas:
    """Test harness preflight schema contracts."""

    def test_physics_plan_schema_round_trip(self):
        from services.preflight.schemas import PhysicsPlanArtifact

        payload = {
            "case_id": 7,
            "solver": "simpleFoam",
            "turbulence_model": "kOmegaSST",
            "flow_regime": "subsonic",
            "boundary_strategy": "external_aircraft_default",
            "mesh_strategy": "snappy_with_wake_refinement",
        }

        model = PhysicsPlanArtifact.model_validate(payload)
        assert model.case_id == 7
        assert model.solver == "simpleFoam"

    def test_case_manifest_schema_round_trip(self):
        from services.preflight.schemas import CaseManifestArtifact

        payload = {
            "case_id": 7,
            "case_directory": "/tmp/case_7",
            "solver": "simpleFoam",
            "required_files": ["system/controlDict", "0/U"],
        }

        model = CaseManifestArtifact.model_validate(payload)
        assert model.case_directory == "/tmp/case_7"
        assert "system/controlDict" in model.required_files


class TestPreflightService:
    """Test preflight service behavior."""

    def _write_case_layout(self, case_dir: Path) -> None:
        for relative_path in [
            "system/controlDict",
            "system/fvSchemes",
            "system/fvSolution",
            "constant/transportProperties",
            "0/U",
            "0/p",
        ]:
            target = case_dir / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("// test\n", encoding="utf-8")

    def _write_canonical_contract_artifacts(self, case_id: int, case_dir: Path) -> None:
        (case_dir.parent / "physics_plan.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "solver": "simpleFoam",
                    "turbulence_model": "kOmegaSST",
                    "flow_regime": "subsonic",
                    "boundary_strategy": "external_aircraft_default",
                    "mesh_strategy": "snappy_with_wake_refinement",
                }
            ),
            encoding="utf-8",
        )
        (case_dir.parent / "case_manifest.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "case_directory": str(case_dir),
                    "solver": "simpleFoam",
                    "required_files": ["system/controlDict", "0/U", "0/p"],
                }
            ),
            encoding="utf-8",
        )

    def test_preflight_passes_for_minimal_valid_case(self, tmp_path: Path):
        from services.preflight.service import PreflightService

        case_dir = tmp_path / "case_7"
        self._write_case_layout(case_dir)

        physics_plan_path = tmp_path / "physics_plan.json"
        physics_plan_path.write_text(
            json.dumps(
                {
                    "case_id": 7,
                    "solver": "simpleFoam",
                    "turbulence_model": "kOmegaSST",
                    "flow_regime": "subsonic",
                    "boundary_strategy": "external_aircraft_default",
                    "mesh_strategy": "snappy_with_wake_refinement",
                }
            ),
            encoding="utf-8",
        )

        case_manifest_path = tmp_path / "case_manifest.json"
        case_manifest_path.write_text(
            json.dumps(
                {
                    "case_id": 7,
                    "case_directory": str(case_dir),
                    "solver": "simpleFoam",
                    "required_files": ["system/controlDict", "0/U", "0/p"],
                }
            ),
            encoding="utf-8",
        )

        service = PreflightService()
        report = service.run(
            case_id=7,
            case_status="ready_to_run",
            case_directory=case_dir,
            physics_plan_path=physics_plan_path,
            case_manifest_path=case_manifest_path,
        )

        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert report.report_type == "preflight"

    def test_preflight_fails_when_required_file_is_missing(self, tmp_path: Path):
        from services.preflight.service import PreflightService

        case_dir = tmp_path / "case_8"
        self._write_case_layout(case_dir)
        self._write_canonical_contract_artifacts(8, case_dir)
        (case_dir / "system" / "fvSolution").unlink()

        service = PreflightService()
        report = service.run(
            case_id=8,
            case_status="ready_to_run",
            case_directory=case_dir,
        )

        assert report.can_proceed is False
        assert report.blocking_failures >= 1
        assert any(check.check_id == "PREFLIGHT-FILE-system/fvSolution" for check in report.checks)

    def test_preflight_auto_discovers_canonical_step5_artifacts(self, tmp_path: Path):
        from services.preflight.service import PreflightService

        case_dir = tmp_path / "artifacts" / "case_generation" / "openfoam_case"
        self._write_case_layout(case_dir)
        self._write_canonical_contract_artifacts(17, case_dir)

        report = PreflightService().run(
            case_id=17,
            case_status="ready_to_run",
            case_directory=case_dir,
        )

        assert report.can_proceed is True
        assert report.metadata["artifact_sources"]["physics_plan"] == "canonical"
        assert report.metadata["artifact_sources"]["case_manifest"] == "canonical"
        assert any(
            artifact.artifact_type == "physics_plan" and artifact.exists is True
            for artifact in report.artifacts
        )
        assert any(
            artifact.artifact_type == "case_manifest" and artifact.exists is True
            for artifact in report.artifacts
        )

    def test_preflight_fails_with_clear_message_when_canonical_artifact_missing(self, tmp_path: Path):
        from services.preflight.service import PreflightService

        case_dir = tmp_path / "artifacts" / "case_generation" / "openfoam_case"
        self._write_case_layout(case_dir)

        report = PreflightService().run(
            case_id=18,
            case_status="ready_to_run",
            case_directory=case_dir,
        )

        assert report.can_proceed is False
        assert any(
            check.check_id == "PREFLIGHT-ARTIFACT-PHYSICS_PLAN"
            and "no canonical physics_plan artifact" in check.message.lower()
            for check in report.checks
        )

    def test_preflight_report_can_be_saved(self, tmp_path: Path):
        from services.preflight.schemas import PreflightReport
        from services.preflight.service import PreflightService

        service = PreflightService()
        report = PreflightReport(case_id=9, case_status="ready_to_run", can_proceed=True)
        output_path = service.save_report(9, report, tmp_path / "preflight_report.json")

        assert output_path.exists()
        saved = json.loads(output_path.read_text(encoding="utf-8"))
        assert saved["report_type"] == "preflight"


class TestHarnessEnumExtensions:
    """Test the new harness-oriented enum values exist."""

    def test_new_case_status_values_exist(self):
        from core.domain.enums import CaseStatus

        assert CaseStatus.PREFLIGHT_PASSED.value == "preflight_passed"
        assert CaseStatus.NUMERICALLY_VALID.value == "numerically_valid"
        assert CaseStatus.PHYSICALLY_VALID.value == "physically_valid"
        assert CaseStatus.GENERATED.value == "case_generated"

    def test_new_artifact_and_event_values_exist(self):
        from core.domain.enums import ArtifactType, EventType

        assert ArtifactType.PHYSICS_PLAN.value == "physics_plan"
        assert ArtifactType.CASE_MANIFEST.value == "case_manifest"
        assert ArtifactType.PREFLIGHT_REPORT.value == "preflight_report"
        assert EventType.PREFLIGHT_STARTED.value == "preflight_started"
        assert EventType.PHYSICS_VALIDATION_COMPLETED.value == "physics_validation_completed"


class TestArtifactStorePreflightMethods:
    """Test ArtifactStore extension for preflight artifacts."""

    def test_save_and_load_preflight_report(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.preflight.schemas import PreflightReport

        store = ArtifactStore(tmp_path / "artifacts")
        report = PreflightReport(
            case_id=42,
            case_status="ready_to_run",
            can_proceed=True,
            blocking_failures=0,
            checks=[],
            artifacts=[],
            warnings=[],
            recommendations=[],
        )

        path = store.save_preflight_report(42, report)
        assert path.exists()
        assert "case_42" in str(path)
        assert "preflight_report.json" in str(path)

        loaded = store.load_preflight_report(42, PreflightReport)
        assert loaded is not None
        assert loaded.case_id == 42
        assert loaded.can_proceed is True

    def test_load_preflight_report_returns_none_when_missing(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.preflight.schemas import PreflightReport

        store = ArtifactStore(tmp_path / "artifacts")
        result = store.load_preflight_report(999, PreflightReport)
        assert result is None

    def test_save_and_load_physics_plan(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.preflight.schemas import PhysicsPlanArtifact

        store = ArtifactStore(tmp_path / "artifacts")
        plan = PhysicsPlanArtifact(
            case_id=7,
            solver="simpleFoam",
            turbulence_model="kOmegaSST",
            flow_regime="subsonic",
            boundary_strategy="external_aircraft_default",
            mesh_strategy="snappy_with_wake_refinement",
        )

        path = store.save_physics_plan(7, plan)
        assert path.exists()

        loaded = store.load_physics_plan(7, PhysicsPlanArtifact)
        assert loaded is not None
        assert loaded.solver == "simpleFoam"
        assert loaded.turbulence_model == "kOmegaSST"

    def test_save_and_load_case_manifest(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.preflight.schemas import CaseManifestArtifact

        store = ArtifactStore(tmp_path / "artifacts")
        manifest = CaseManifestArtifact(
            case_id=7,
            case_directory="/tmp/case_7",
            solver="simpleFoam",
            required_files=["system/controlDict", "0/U"],
        )

        path = store.save_case_manifest(7, manifest)
        assert path.exists()

        loaded = store.load_case_manifest(7, CaseManifestArtifact)
        assert loaded is not None
        assert loaded.case_directory == "/tmp/case_7"
        assert "system/controlDict" in loaded.required_files


class TestGovernancePreflightMapping:
    """Test preflight step in governance STEP_EVENT_MAPPING."""

    def test_preflight_events_in_mapping(self):
        from core.persistence.governance import STEP_EVENT_MAPPING
        from core.domain.enums import EventType

        assert "preflight" in STEP_EVENT_MAPPING
        mapping = STEP_EVENT_MAPPING["preflight"]
        assert mapping["started"] == EventType.PREFLIGHT_STARTED
        assert mapping["completed"] == EventType.PREFLIGHT_COMPLETED
        assert mapping["failed"] == EventType.PREFLIGHT_FAILED


class TestRunnerPreflightIntegration:
    """Test preflight gate wiring into RunnerService."""

    def _write_minimal_case(self, case_dir: Path) -> None:
        for relative_path in [
            "system/controlDict",
            "system/fvSchemes",
            "system/fvSolution",
            "constant/transportProperties",
            "0/U",
            "0/p",
        ]:
            target = case_dir / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("// test\n", encoding="utf-8")

    def _write_canonical_contract_artifacts(self, case_id: int, case_dir: Path) -> None:
        (case_dir.parent / "physics_plan.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "solver": "simpleFoam",
                    "turbulence_model": "kOmegaSST",
                    "flow_regime": "subsonic",
                    "boundary_strategy": "external_aircraft_default",
                    "mesh_strategy": "snappy_with_wake_refinement",
                }
            ),
            encoding="utf-8",
        )
        (case_dir.parent / "case_manifest.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "case_directory": str(case_dir),
                    "solver": "simpleFoam",
                    "required_files": [
                        "system/controlDict",
                        "system/fvSchemes",
                        "system/fvSolution",
                        "constant/transportProperties",
                        "0/U",
                        "0/p",
                    ],
                }
            ),
            encoding="utf-8",
        )

    def _create_case(self, db_session, *, status: str = "ready_to_run"):
        from core.domain.models import Case, Project

        project = Project(name=f"Preflight Project {status}", description="runner preflight tests")
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Preflight Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    def test_run_preflight_persists_to_artifact_store(self, tmp_path: Path, db_session):
        """RunnerService.run_preflight persists report to artifact store."""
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

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)

        from core.storage.artifact_store import ArtifactStore

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        report = service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        # Verify artifact store was called
        assert service._artifact_store is not None
        expected_path = service._artifact_store.get_preflight_report_path(case.id)
        assert expected_path.exists()
        assert report.metadata["artifact_paths"]["preflight_report"] == str(expected_path)
        loaded = service._artifact_store.load_preflight_report(case.id, type(report))
        assert loaded is not None
        assert loaded.case_id == case.id
        assert loaded.can_proceed is True

    def _mock_docker_and_import_runner(self):
        """Helper to mock docker before importing RunnerService."""
        import sys
        from unittest.mock import MagicMock
        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()
        from services.runner.service import RunnerService
        return RunnerService

    def test_run_preflight_emits_governance_events(self, tmp_path: Path, db_session):
        """RunnerService.run_preflight emits one started event and one completion event."""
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

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)

        from core.storage.artifact_store import ArtifactStore

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.PREFLIGHT_STARTED.value) == 1
        assert event_types.count(EventType.PREFLIGHT_COMPLETED.value) == 1
        assert event_types.count(EventType.PREFLIGHT_FAILED.value) == 0

    def test_run_preflight_records_artifact_db_entry(self, tmp_path: Path, db_session):
        """RunnerService.run_preflight upserts a single canonical preflight artifact record."""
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

        from core.domain.enums import ArtifactType
        from core.domain.models import Artifact
        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )
        db_session.refresh(case)
        service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.PREFLIGHT_REPORT.value,
            )
            .all()
        )
        assert len(artifacts) == 1
        assert artifacts[0].file_path == str(service._artifact_store.get_preflight_report_path(case.id))
        assert artifacts[0].relative_path == f"case_{case.id}/preflight/preflight_report.json"

    def test_run_solver_blocks_when_preflight_fails(self, tmp_path: Path):
        """RunnerService.run_solver raises RuntimeError when preflight fails."""
        from services.runner.service import RunnerService
        from unittest.mock import MagicMock, patch

        case_dir = tmp_path / "case_14"
        self._write_minimal_case(case_dir)
        # Remove a required file to make preflight fail
        (case_dir / "system" / "fvSchemes").unlink()

        mock_db = MagicMock()
        # Mock case query
        mock_case = MagicMock()
        mock_case.status = "ready_to_run"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        with patch("services.runner.service.get_governance"):
            service = RunnerService()
            # run_solver with skip_preflight=False (default) should fail on preflight
            with pytest.raises(RuntimeError, match="Preflight failed"):
                service.run_solver(
                    case_id=14,
                    case_dir=case_dir,
                    db=mock_db,
                    skip_preflight=False,
                )

    def test_run_solver_skips_preflight_when_requested(self, tmp_path: Path):
        """RunnerService.run_solver skips preflight when skip_preflight=True."""
        import sys
        from unittest.mock import MagicMock, patch

        # Mock docker module before importing RunnerService to avoid import errors
        mock_docker_container = MagicMock()
        sys.modules['docker'] = MagicMock()
        sys.modules['docker.models'] = MagicMock()
        sys.modules['docker.models.containers'] = MagicMock()
        sys.modules['docker.models.containers'].Container = mock_docker_container

        try:
            from services.runner.service import RunnerService
            from services.runner.environment import ExecutionResult
        finally:
            # Clean up mock so it doesn't pollute other tests
            for mod in ['docker', 'docker.models', 'docker.models.containers']:
                if mod in sys.modules:
                    del sys.modules[mod]

        case_dir = tmp_path / "case_15"
        self._write_minimal_case(case_dir)

        mock_db = MagicMock()
        mock_case = MagicMock()
        mock_case.status = "ready_to_run"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        # Mock environment wrapper to avoid actual solver execution
        mock_result = MagicMock(spec=ExecutionResult)
        mock_result.exit_code = 0
        mock_result.timed_out = False
        mock_result.interrupted = False
        mock_result.stdout = ""
        mock_result.stderr = ""

        with patch("services.runner.service.get_governance"):
            service = RunnerService()
            # Replace the instance env_wrapper with a mock
            service.env_wrapper = MagicMock()
            service.env_wrapper.execute.return_value = mock_result
            service.env_wrapper.is_available.return_value = True

            # Should not raise even though preflight would fail
            # (skip_preflight=True bypasses the gate)
            service.run_solver(
                case_id=15,
                case_dir=case_dir,
                db=mock_db,
                skip_preflight=True,
            )

            # env_wrapper.execute should have been called (solver ran)
            assert service.env_wrapper.execute.called

    def test_run_preflight_returns_report(self, tmp_path: Path, db_session):
        """RunnerService.run_preflight returns a PreflightReport."""
        import sys
        from unittest.mock import MagicMock

        # Mock docker module before importing RunnerService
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
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        report = service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        assert report is not None
        assert report.can_proceed is True
        assert report.case_id == case.id


class TestPreflightCorrectnessFixes:
    """Targeted correctness tests for the 3 preflight wiring fixes."""

    def _write_minimal_case(self, case_dir: Path) -> None:
        for relative_path in [
            "system/controlDict",
            "system/fvSchemes",
            "system/fvSolution",
            "constant/transportProperties",
            "0/U",
            "0/p",
        ]:
            target = case_dir / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("// test\n", encoding="utf-8")

    def _write_canonical_contract_artifacts(self, case_id: int, case_dir: Path) -> None:
        (case_dir.parent / "physics_plan.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "solver": "simpleFoam",
                    "turbulence_model": "kOmegaSST",
                    "flow_regime": "subsonic",
                    "boundary_strategy": "external_aircraft_default",
                    "mesh_strategy": "snappy_with_wake_refinement",
                }
            ),
            encoding="utf-8",
        )
        (case_dir.parent / "case_manifest.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "case_directory": str(case_dir),
                    "solver": "simpleFoam",
                    "required_files": [
                        "system/controlDict",
                        "system/fvSchemes",
                        "system/fvSolution",
                        "constant/transportProperties",
                        "0/U",
                        "0/p",
                    ],
                }
            ),
            encoding="utf-8",
        )

    def _create_case(self, db_session, *, status: str = "ready_to_run"):
        from core.domain.models import Case, Project

        project = Project(name=f"Preflight Correctness {status}", description="preflight correctness")
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Correctness Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        return case

    # --- Fix 1: project_id from case object, not hardcoded ---

    def test_preflight_api_resolves_project_id_from_case(self):
        """
        Fix 1: _get_case_status_and_dir reads case.project_id, not hardcoded 1.
        """
        import sys
        from unittest.mock import MagicMock, patch

        # Mock ALL problematic modules before any imports
        # The import chain: preflight → routes.__init__ → case_generator →
        # foam_case_generator → core.utils.logging → core.utils.cache → redis
        for mod in [
            'docker', 'docker.models', 'docker.models.containers',
            'celery', 'celery.app', 'celery.app.task',
            'redis',
        ]:
            sys.modules[mod] = MagicMock()
        # Mock core.utils AND its sub-module core.utils.logging separately
        # core.utils is a single file (not a package), so submodules must be
        # registered independently
        mock_core_utils = MagicMock()
        mock_core_utils.logging = MagicMock()
        mock_core_utils.logging.get_logger = MagicMock()
        sys.modules['core.utils'] = mock_core_utils
        sys.modules['core.utils.logging'] = mock_core_utils.logging

        try:
            from apps.api.routes.preflight import _get_case_status_and_dir
        finally:
            for mod in [
                'docker', 'docker.models', 'docker.models.containers',
                'celery', 'celery.app', 'celery.app.task',
                'redis', 'core.utils', 'core.utils.logging',
            ]:
                if mod in sys.modules:
                    del sys.modules[mod]

        # Mock the db query to return a case with project_id=42
        mock_case = MagicMock()
        mock_case.status = "ready_to_run"
        mock_case.project_id = 42

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_case

        mock_case_dir = MagicMock()
        mock_case_dir.exists.return_value = True

        # get_db_sync is imported from core.storage.database inside the function,
        # so patch it at the source module. CasePlannerService is also imported
        # inside the function, so patch get_report_paths at source too.
        with patch("core.storage.database.get_db_sync", return_value=mock_db):
            with patch("services.case_planner.service.CasePlannerService") as mock_planner_cls:
                mock_planner_cls.get_report_paths.return_value = {
                    "foam_case_dir": mock_case_dir,
                }

                # Verify project_id 42 is passed, not 1
                case_status, case_dir, project_id = _get_case_status_and_dir(case_id=99)

                # Check that get_report_paths was called with project_id=42
                call_args = mock_planner_cls.get_report_paths.call_args
                assert call_args[1]["project_id"] == 42, (
                    f"Expected project_id=42, got {call_args[1]['project_id']}"
                )
                assert project_id == 42

    # --- Fix 2: emit_failed not emit_completed when preflight fails ---

    def test_preflight_fail_emits_failed_not_completed(self, tmp_path: Path, db_session):
        """
        Fix 2: When preflight fails, the integrated path emits PREFLIGHT_FAILED,
        not PREFLIGHT_COMPLETED.
        """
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
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)
        (case_dir / "system" / "fvSchemes").unlink()

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        event_types = [
            event.event_type
            for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
        ]
        assert event_types.count(EventType.PREFLIGHT_FAILED.value) == 1
        assert event_types.count(EventType.PREFLIGHT_COMPLETED.value) == 0

    # --- Fix 3: needs_review not FAILED when preflight fails ---

    def test_preflight_fail_transitions_to_needs_review_not_failed(self, tmp_path: Path, db_session):
        """
        Fix 3: When preflight fails, case.status = NEEDS_REVIEW, not FAILED.
        Preflight failure is recoverable, not terminal.
        """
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

        from core.storage.artifact_store import ArtifactStore

        case = self._create_case(db_session)
        case_dir = tmp_path / "case_generation" / "openfoam_case"
        self._write_minimal_case(case_dir)
        self._write_canonical_contract_artifacts(case.id, case_dir)
        (case_dir / "system" / "fvSchemes").unlink()

        service = RunnerService()
        service._artifact_store = ArtifactStore(tmp_path / "runner_artifacts")
        service.run_preflight(
            case_id=case.id,
            case_dir=case_dir,
            db=db_session,
            case_status=case.status,
        )

        from core.domain.enums import CaseStatus
        db_session.refresh(case)
        assert case.status == CaseStatus.NEEDS_REVIEW.value
