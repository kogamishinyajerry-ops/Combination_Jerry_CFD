"""Smoke tests for Step 6: Runner + Reviewer/Corrector"""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock


class TestStep6Smoke:
    """Smoke tests for Step 6 integration"""

    def test_runner_service_exists(self):
        """Test that RunnerService can be imported"""
        from services.runner import RunnerService
        assert RunnerService is not None

    def test_reviewer_service_exists(self):
        """Test that ReviewerCorrectorService can be imported"""
        from services.reviewer_corrector import ReviewerCorrectorService
        assert ReviewerCorrectorService is not None

    def test_log_classifier_exists(self):
        """Test that LogClassifier can be imported"""
        from services.reviewer_corrector import LogClassifier
        assert LogClassifier is not None

    def test_environment_wrapper_exists(self):
        """Test that environment wrappers can be imported"""
        from services.runner.environment import (
            EnvironmentWrapper,
            WSLWrapper,
            LinuxWrapper,
        )
        assert EnvironmentWrapper is not None
        assert WSLWrapper is not None
        assert LinuxWrapper is not None

    def test_runtime_monitor_exists(self):
        """Test that RuntimeMonitor can be imported"""
        from services.runner.monitor import RuntimeMonitor
        assert RuntimeMonitor is not None

    def test_runner_api_routes_exist(self):
        """Test that runner API routes can be imported"""
        from apps.api.routes import runner
        assert runner.router is not None

    def test_reviewer_api_routes_exist(self):
        """Test that reviewer API routes can be imported"""
        from apps.api.routes import reviewer
        assert reviewer.router is not None

    def test_error_types_defined(self):
        """Test that all error types are defined"""
        from services.reviewer_corrector import ErrorType

        error_types = [
            ErrorType.MESH_QUALITY_ISSUE,
            ErrorType.BOUNDARY_CONDITION_ISSUE,
            ErrorType.DICTIONARY_SYNTAX_ISSUE,
            ErrorType.SOLVER_SETUP_ISSUE,
            ErrorType.NUMERICAL_INSTABILITY,
            ErrorType.FILE_PATH_ISSUE,
            ErrorType.RUNTIME_SYSTEM_ISSUE,
            ErrorType.UNKNOWN,
        ]
        assert len(error_types) == 8

    def test_patch_types_defined(self):
        """Test that all patch types are defined"""
        from services.reviewer_corrector import PatchType

        patch_types = [
            PatchType.BOUNDARY_PATCH,
            PatchType.DICTIONARY_PATCH,
            PatchType.TURBULENCE_PATCH,
            PatchType.FILE_CREATION_PATCH,
        ]
        assert len(patch_types) == 4

    def test_run_phases_defined(self):
        """Test that all run phases are defined"""
        from services.runner import RunPhase

        phases = [RunPhase.CHECKMESH, RunPhase.SOLVER]
        assert len(phases) == 2

    def test_run_statuses_defined(self):
        """Test that all run statuses are defined"""
        from services.runner import RunStatus

        statuses = [
            RunStatus.PENDING,
            RunStatus.RUNNING,
            RunStatus.SUCCESS,
            RunStatus.FAILED,
            RunStatus.TIMEOUT,
            RunStatus.INTERRUPTED,
        ]
        assert len(statuses) == 6

    def test_runner_schemas_exist(self):
        """Test that runner schemas are defined"""
        from services.runner import (
            RunSession,
            RuntimeStatus,
            ResidualSummary,
            RunConfig,
            RunSessionRecord,
        )
        assert RunSession is not None
        assert RuntimeStatus is not None
        assert ResidualSummary is not None
        assert RunConfig is not None
        assert RunSessionRecord is not None

    def test_reviewer_schemas_exist(self):
        """Test that reviewer schemas are defined"""
        from services.reviewer_corrector import (
            ReviewReport,
            RetryDecision,
            PatchRecord,
            FinalRunOutcome,
        )
        assert ReviewReport is not None
        assert RetryDecision is not None
        assert PatchRecord is not None
        assert FinalRunOutcome is not None

    def test_patcher_registry_exists(self):
        """Test that PatcherRegistry can be imported"""
        from services.reviewer_corrector.patchers.base import PatcherRegistry
        assert PatcherRegistry is not None

    def test_all_patchers_registered(self):
        """Test that all patchers are registered"""
        from services.reviewer_corrector.patchers.base import PatcherRegistry
        from services.reviewer_corrector import PatchType

        # Check that all expected patchers are registered
        all_patchers = PatcherRegistry.get_all_patchers()
        patcher_types = [p.patch_type for p in all_patchers]

        expected_types = [
            PatchType.BOUNDARY_PATCH,
            PatchType.DICTIONARY_PATCH,
            PatchType.TURBULENCE_PATCH,
        ]

        for expected_type in expected_types:
            assert expected_type in patcher_types

    def test_openfoam_adapters_exist(self):
        """Test that OpenFOAM adapters can be imported"""
        from adapters.openfoam import (
            OpenFOAMCommands,
            OpenFOAMLogParser,
            ProcessManager,
        )
        assert OpenFOAMCommands is not None
        assert OpenFOAMLogParser is not None
        assert ProcessManager is not None


class TestEndToEndMockFlow:
    """Mock end-to-end flow tests"""

    @patch("services.runner.environment.create_environment_wrapper")
    @patch("services.runner.service.RuntimeMonitor")
    def test_mock_runner_flow(
        self,
        mock_monitor_class,
        mock_env_wrapper_class,
        tmp_path
    ):
        """Test mock runner flow from case directory to run session"""
        from services.runner import RunnerService, RunPhase, RunStatus
        from services.runner.environment import ExecutionResult
        from datetime import datetime

        # Setup mocks
        mock_wrapper = Mock()
        mock_env_wrapper_class.return_value = mock_wrapper

        mock_monitor = Mock()
        mock_monitor_class.return_value = mock_monitor
        mock_monitor.check_mesh_quality.return_value = {"mesh_ok": True}
        mock_monitor.analyze_log.return_value = (Mock(), Mock())

        # Create test case directory
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Mock execution result
        result = ExecutionResult(
            command="checkMesh",
            exit_code=0,
            stdout="Mesh OK.",
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )
        mock_wrapper.execute.return_value = result

        # Create service and run
        service = RunnerService()
        record = service.run_checkmesh(case_id=1, case_dir=case_dir)

        # Verify
        assert record.session_id is not None
        assert record.case_id == 1
        assert record.run_session.phase == RunPhase.CHECKMESH
        assert record.run_session.status == RunStatus.SUCCESS

    def test_mock_reviewer_flow(self):
        """Test mock reviewer flow from error log to review report"""
        from services.reviewer_corrector import (
            ReviewerCorrectorService,
            ErrorType,
            RetryableStatus,
        )

        # Create error log
        error_log = """--> FOAM FATAL IO ERROR:
        Cannot find patchEntry for patch inlet
        unknown patch outlet in boundary field
        """

        # Create service and review
        service = ReviewerCorrectorService()
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=error_log,
        )

        # Verify
        assert report.case_id == 1
        assert report.session_id == "test_session"
        assert report.primary_error_type == ErrorType.BOUNDARY_CONDITION_ISSUE
        assert report.retryable == RetryableStatus.YES

    @patch("services.runner.environment.create_environment_wrapper")
    @patch("services.runner.service.RuntimeMonitor")
    def test_mock_full_flow(
        self,
        mock_monitor_class,
        mock_env_wrapper_class,
        tmp_path
    ):
        """Test mock full flow: run → review → retry decision"""
        from services.runner import RunnerService, RunStatus
        from services.reviewer_corrector import ReviewerCorrectorService
        from services.runner.environment import ExecutionResult
        from datetime import datetime

        # Setup runner mocks
        mock_wrapper = Mock()
        mock_env_wrapper_class.return_value = mock_wrapper

        mock_monitor = Mock()
        mock_monitor_class.return_value = mock_monitor
        mock_monitor.check_mesh_quality.return_value = {"mesh_ok": True}
        mock_monitor.analyze_log.return_value = (Mock(), Mock())

        # Create test case directory
        case_dir = tmp_path / "test_case"
        case_dir.mkdir()

        # Step 1: Run checkMesh (success)
        checkmesh_result = ExecutionResult(
            command="checkMesh",
            exit_code=0,
            stdout="Mesh OK.",
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )
        mock_wrapper.execute.return_value = checkmesh_result

        runner = RunnerService()
        checkmesh_record = runner.run_checkmesh(case_id=1, case_dir=case_dir)
        assert checkmesh_record.run_session.status == RunStatus.SUCCESS

        # Step 2: Run solver (simulated failure)
        solver_log = """--> FOAM FATAL IO ERROR:
        Cannot find patchEntry for patch inlet
        """

        solver_result = ExecutionResult(
            command="simpleFoam",
            exit_code=1,
            stdout=solver_log,
            stderr="",
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            working_dir=str(case_dir),
        )
        mock_wrapper.execute.return_value = solver_result

        solver_record = runner.run_solver(case_id=1, case_dir=case_dir)
        assert solver_record.run_session.status == RunStatus.FAILED

        # Step 3: Review the failure
        reviewer = ReviewerCorrectorService()
        report = reviewer.review(
            case_id=1,
            session_id=solver_record.session_id,
            run_log=solver_log,
        )
        assert report.primary_error_type.value == "boundary_condition_issue"

        # Step 4: Make retry decision
        decision = reviewer.decide_retry(
            case_id=1,
            session_id=solver_record.session_id,
            review_report=report,
            retry_count=0,
        )
        assert decision.should_retry is True

        # Verify full flow
        assert checkmesh_record.session_id != solver_record.session_id
        assert report.session_id == solver_record.session_id


class TestAPIIntegration:
    """API integration smoke tests"""

    def test_runner_router_defined(self):
        """Test that runner router has correct endpoints"""
        from apps.api.routes.runner import router

        routes = [route.path for route in router.routes]
        expected_routes = [
            "/cases/{case_id}/run",
            "/cases/{case_id}/run-session",
            "/cases/{case_id}/runtime-status",
            "/cases/{case_id}/residual-summary",
        ]

        for expected in expected_routes:
            assert any(expected in route for route in routes)

    def test_reviewer_router_defined(self):
        """Test that reviewer router has correct endpoints"""
        from apps.api.routes.reviewer import router

        routes = [route.path for route in router.routes]
        expected_routes = [
            "/cases/{case_id}/review-report",
            "/cases/{case_id}/retry-decision",
            "/cases/{case_id}/retry",
            "/cases/{case_id}/final-outcome",
        ]

        for expected in expected_routes:
            assert any(expected in route for route in routes)


class TestConfiguration:
    """Configuration smoke tests"""

    def test_runner_config_exists(self):
        """Test that RunnerConfig can be created"""
        from services.runner import RunnerConfig

        config = RunnerConfig()
        assert config is not None
        assert config.openfoam is not None

    def test_openfoam_environment_config(self):
        """Test that OpenFOAMEnvironment can be configured"""
        from services.runner.config import OpenFOAMEnvironment

        env = OpenFOAMEnvironment(
            installation_type="wsl",
            wsl_distribution="Ubuntu-22.04",
        )
        assert env.installation_type == "wsl"
        assert env.wsl_distribution == "Ubuntu-22.04"

    def test_wsl_path_conversion(self):
        """Test WSL path conversion logic"""
        from services.runner.environment import WSLWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment()
        wrapper = WSLWrapper(config)

        # Test various path formats
        test_cases = [
            (Path("C:\\Users\\test\\case"), "/mnt/c/Users/test/case"),
            (Path("D:\\Projects\\cfd"), "/mnt/d/Projects/cfd"),
            (Path("relative/path"), "relative/path"),
        ]

        for input_path, expected_output in test_cases:
            result = wrapper._windows_to_wsl_path(input_path)
            assert result == expected_output
