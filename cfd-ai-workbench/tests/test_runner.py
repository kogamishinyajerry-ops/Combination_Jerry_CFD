"""Tests for Runner Service"""

from __future__ import annotations

import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch

from services.runner import RunnerService, RunConfig, RunPhase, RunStatus
from services.runner.schemas import RunSession, RuntimeStatus, ResidualSummary
from services.runner.environment import ExecutionResult


@pytest.fixture
def mock_config():
    """Create a mock runner config"""
    with patch("services.runner.config.RunnerConfig") as mock:
        config = Mock()
        config.openfoam.checkmesh_command = "checkMesh"
        config.openfoam.simplefoam_command = "simpleFoam"
        config.openfoam.pimplefoam_command = "pimpleFoam"
        mock.return_value = config
        yield config


@pytest.fixture
def mock_env_wrapper():
    """Create a mock environment wrapper"""
    with patch("services.runner.environment.create_environment_wrapper") as mock:
        wrapper = Mock()
        wrapper.is_available.return_value = True
        mock.return_value = wrapper
        yield wrapper


@pytest.fixture
def sample_checkmesh_output():
    """Sample checkMesh output"""
    return """Mesh stats
    points:           1000
    faces:            3000
    cells:            2000
    Mesh OK.
    """


@pytest.fixture
def sample_solver_output():
    """Sample solver output"""
    return """Starting simpleFoam
    Create mesh
    SIMPLE iteration 1
    solving for Ux, Initial residual = 0.01
    solving for Uy, Initial residual = 0.01
    solving for p, Initial residual = 0.1
    SIMPLE iteration 2
    solving for Ux, Initial residual = 0.001
    solving for Uy, Initial residual = 0.001
    solving for p, Initial residual = 0.01
    SIMPLE iteration 3
    solving for Ux, Initial residual = 0.0001
    solving for Uy, Initial residual = 0.0001
    solving for p, Initial residual = 0.001
    End
    ExecutionTime = 10.5 s
    """


class TestRunnerService:
    """Test RunnerService"""

    @pytest.fixture
    def runner_service(self, mock_config, mock_env_wrapper):
        """Create a runner service instance"""
        with patch("services.runner.service.RuntimeMonitor"):
            return RunnerService()

    def test_init(self, runner_service):
        """Test service initialization"""
        assert runner_service is not None
        assert runner_service._sessions == {}

    def test_run_checkmesh_success(
        self,
        runner_service,
        mock_env_wrapper,
        sample_checkmesh_output,
        tmp_path
    ):
        """Test successful checkMesh execution"""
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Mock the execute result
        result = ExecutionResult(
            command="checkMesh",
            exit_code=0,
            stdout=sample_checkmesh_output,
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )
        mock_env_wrapper.return_value.execute.return_value = result

        # Run checkMesh
        record = runner_service.run_checkmesh(
            case_id=1,
            case_dir=case_dir,
        )

        # Verify
        assert record.session_id is not None
        assert record.case_id == 1
        assert record.run_session.phase == RunPhase.CHECKMESH
        assert record.run_session.status == RunStatus.SUCCESS
        assert record.metadata.get("mesh_quality", {}).get("mesh_ok") is True

    def test_run_solver_success(
        self,
        runner_service,
        mock_env_wrapper,
        sample_solver_output,
        tmp_path
    ):
        """Test successful solver execution"""
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Mock the execute result
        result = ExecutionResult(
            command="simpleFoam",
            exit_code=0,
            stdout=sample_solver_output,
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )
        mock_env_wrapper.return_value.execute.return_value = result

        # Run solver
        record = runner_service.run_solver(
            case_id=1,
            case_dir=case_dir,
            solver_name="simpleFoam",
        )

        # Verify
        assert record.session_id is not None
        assert record.case_id == 1
        assert record.run_session.phase == RunPhase.SOLVER
        assert record.run_session.status == RunStatus.SUCCESS
        assert record.runtime_status is not None
        assert record.residual_summary is not None

    def test_run_full_with_mesh_ok(
        self,
        runner_service,
        mock_env_wrapper,
        sample_checkmesh_output,
        sample_solver_output,
        tmp_path
    ):
        """Test full run with OK mesh"""
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Mock checkMesh result
        checkmesh_result = ExecutionResult(
            command="checkMesh",
            exit_code=0,
            stdout=sample_checkmesh_output,
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )

        # Mock solver result
        solver_result = ExecutionResult(
            command="simpleFoam",
            exit_code=0,
            stdout=sample_solver_output,
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )

        mock_env_wrapper.return_value.execute.side_effect = [
            checkmesh_result,
            solver_result,
        ]

        # Run full
        result = runner_service.run_full(
            case_id=1,
            case_dir=case_dir,
            solver_name="simpleFoam",
        )

        # Verify
        assert result["proceeded_to_solver"] is True
        assert result["checkmesh"] is not None
        assert result["solver"] is not None
        assert result["blocked_reason"] is None

    def test_run_full_with_mesh_failure(
        self,
        runner_service,
        mock_env_wrapper,
        tmp_path
    ):
        """Test full run with mesh failure"""
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Mock checkMesh result with failure
        checkmesh_result = ExecutionResult(
            command="checkMesh",
            exit_code=1,
            stdout="Mesh failed",
            stderr="Error: bad mesh",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )

        mock_env_wrapper.return_value.execute.return_value = checkmesh_result

        # Run full
        result = runner_service.run_full(
            case_id=1,
            case_dir=case_dir,
            solver_name="simpleFoam",
        )

        # Verify
        assert result["proceeded_to_solver"] is False
        assert result["checkmesh"] is not None
        assert result["solver"] is None
        assert result["blocked_reason"] is not None

    def test_get_session(self, runner_service):
        """Test getting a session by ID"""
        # Add a mock session
        session = RunSession(
            session_id="test_session",
            case_id=1,
            phase=RunPhase.CHECKMESH,
            command="checkMesh",
            working_dir="/tmp",
            started_at=datetime.utcnow(),
            status=RunStatus.SUCCESS,
        )
        runner_service._sessions["test_session"] = Mock(
            session_id="test_session",
            case_id=1,
            run_session=session,
        )

        # Get session
        record = runner_service.get_session("test_session")
        assert record is not None
        assert record.session_id == "test_session"

    def test_get_sessions_for_case(self, runner_service):
        """Test getting all sessions for a case"""
        # Add mock sessions
        for i in range(3):
            session = RunSession(
                session_id=f"session_{i}",
                case_id=1,
                phase=RunPhase.SOLVER,
                command="simpleFoam",
                working_dir="/tmp",
                started_at=datetime.utcnow(),
                status=RunStatus.SUCCESS,
            )
            runner_service._sessions[f"session_{i}"] = Mock(
                session_id=f"session_{i}",
                case_id=1,
                run_session=session,
            )

        # Get sessions for case
        sessions = runner_service.get_sessions_for_case(1)
        assert len(sessions) == 3

    def test_is_environment_available(self, runner_service, mock_env_wrapper):
        """Test checking environment availability"""
        available = runner_service.is_environment_available()
        assert available is True


class TestRuntimeMonitor:
    """Test RuntimeMonitor"""

    def test_init(self):
        """Test monitor initialization"""
        from services.runner.monitor import RuntimeMonitor
        monitor = RuntimeMonitor()
        assert monitor is not None
        assert monitor.field_records == {}

    def test_analyze_log_success(self):
        """Test successful log analysis"""
        from services.runner.monitor import RuntimeMonitor
        monitor = RuntimeMonitor()

        log_content = """Starting simpleFoam
        SIMPLE iteration 1
        solving for Ux, Initial residual = 0.01
        SIMPLE iteration 2
        solving for Ux, Initial residual = 0.001
        End
        """

        runtime_status, residual_summary = monitor.analyze_log(
            log_content=log_content,
            session_id="test_session",
            case_id=1,
        )

        assert runtime_status is not None
        assert runtime_status.solver_started is True
        assert runtime_status.solver_completed is True
        assert residual_summary is not None
        assert len(residual_summary.field_records) > 0

    def test_check_mesh_quality_ok(self):
        """Test mesh quality check with OK mesh"""
        from services.runner.monitor import RuntimeMonitor
        monitor = RuntimeMonitor()

        log_content = """Mesh stats
        points: 1000
        faces: 3000
        cells: 2000
        Mesh OK.
        """

        mesh_quality = monitor.check_mesh_quality(log_content)

        assert mesh_quality["mesh_ok"] is True
        assert mesh_quality["n_cells"] == 2000
        assert mesh_quality["n_points"] == 1000
        assert mesh_quality["n_faces"] == 3000


class TestSchemas:
    """Test Pydantic schemas"""

    def test_run_session_schema(self):
        """Test RunSession schema"""
        session = RunSession(
            session_id="test_session",
            case_id=1,
            phase=RunPhase.SOLVER,
            solver_name="simpleFoam",
            command="simpleFoam",
            working_dir="/tmp/test",
            started_at=datetime.utcnow(),
            status=RunStatus.RUNNING,
        )

        assert session.session_id == "test_session"
        assert session.case_id == 1
        assert session.phase == RunPhase.SOLVER
        assert session.solver_name == "simpleFoam"

    def test_runtime_status_schema(self):
        """Test RuntimeStatus schema"""
        status = RuntimeStatus(
            case_id=1,
            session_id="test_session",
            startup_status="startup_success",
            solver_started=True,
            solver_completed=True,
        )

        assert status.case_id == 1
        assert status.solver_started is True

    def test_residual_summary_schema(self):
        """Test ResidualSummary schema"""
        from services.runner.schemas import ResidualFieldRecord

        field_record = ResidualFieldRecord(
            field_name="Ux",
            initial_residual=0.01,
            final_residual=0.0001,
        )

        summary = ResidualSummary(
            case_id=1,
            session_id="test_session",
            field_records=[field_record],
            total_iterations=10,
        )

        assert summary.case_id == 1
        assert len(summary.field_records) == 1
        assert summary.total_iterations == 10


class TestEnvironmentWrapper:
    """Test environment wrapper"""

    def test_wsl_path_conversion(self):
        """Test Windows to WSL path conversion"""
        from services.runner.environment import WSLWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment()
        wrapper = WSLWrapper(config)

        # Test Windows path conversion
        wsl_path = wrapper._windows_to_wsl_path(Path("C:\\Users\\test\\case"))
        assert wsl_path == "/mnt/c/Users/test/case"

        # Test relative path
        rel_path = wrapper._windows_to_wsl_path(Path("relative/path"))
        assert rel_path == "relative/path"


class TestRunConfig:
    """Test RunConfig"""

    def test_default_config(self):
        """Test default run configuration"""
        config = RunConfig()

        assert config.run_phase == RunPhase.SOLVER
        assert config.checkmesh_timeout_seconds == 300
        assert config.solver_timeout_seconds == 3600
        assert config.allow_auto_retry is True
        assert config.max_retry_count == 1

    def test_custom_config(self):
        """Test custom run configuration"""
        config = RunConfig(
            checkmesh_timeout_seconds=600,
            solver_timeout_seconds=7200,
            allow_auto_retry=False,
            force_run_when_not_ready=True,
        )

        assert config.checkmesh_timeout_seconds == 600
        assert config.solver_timeout_seconds == 7200
        assert config.allow_auto_retry is False
        assert config.force_run_when_not_ready is True
