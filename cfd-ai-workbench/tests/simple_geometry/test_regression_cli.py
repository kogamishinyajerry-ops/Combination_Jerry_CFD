"""CLI entrypoint and schema coverage for the simple-geometry regression lane."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# tests/simple_geometry/ -> tests/ -> cfd-ai-workbench/
REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_simple_geometry_regression.py"


# ------------------------------------------------------------------
# Schema loader (avoids triggering full package import chain)
# ------------------------------------------------------------------

def _load_schemas_module():
    """Load schemas.py as an isolated module without the package __init__.

    Uses a two-phase load so pydantic can resolve forward refs:
    1. Execute the module with basic types pre-injected so annotations resolve
    2. Rebuild both model classes with cross-references resolved
    """
    import datetime as dt_module
    from typing import Any, Dict, List, Optional
    from pydantic import Field

    schema_path = REPO_ROOT / "services" / "simple_geometry" / "schemas.py"
    spec = importlib.util.spec_from_file_location("_schemas", schema_path)
    module = importlib.util.module_from_spec(spec)

    # Phase 1: load with basic types available in module namespace
    module.__dict__.update({
        "datetime": dt_module.datetime,
        "Any": Any, "Dict": Dict, "List": List, "Optional": Optional, "Field": Field,
    })
    spec.loader.exec_module(module)

    # Phase 2: rebuild with both model classes in namespace (handles cross-refs)
    ns = {
        "datetime": dt_module.datetime,
        "Any": Any, "Dict": Dict, "List": List, "Optional": Optional, "Field": Field,
        "SimpleGeometryRegressionReport": module.SimpleGeometryRegressionReport,
        "SimpleGeometryRegressionFixtureResult": module.SimpleGeometryRegressionFixtureResult,
    }
    module.SimpleGeometryRegressionReport.model_rebuild(_types_namespace=ns)
    module.SimpleGeometryRegressionFixtureResult.model_rebuild(_types_namespace=ns)
    return module


# ------------------------------------------------------------------
# Test: CLI --help output
# ------------------------------------------------------------------

def test_help_displays_epilog_examples() -> None:
    """--help must display usage examples."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"stderr: {result.stderr}"
    assert "Examples:" in result.stdout
    assert "python scripts/run_simple_geometry_regression.py" in result.stdout


def test_help_documents_exit_codes() -> None:
    """--help must document exit code meanings."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "Exit codes:" in result.stdout
    assert "0 - All fixtures passed" in result.stdout
    assert "1 - One or more fixtures failed" in result.stdout


def test_help_lists_available_fixtures() -> None:
    """--help must list the current six-fixture MVP baseline."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "straight_pipe" in result.stdout
    assert "elbow_duct" in result.stdout
    assert "nozzle" in result.stdout
    assert "backward_facing_step" in result.stdout
    assert "simple_bluff_body" in result.stdout
    assert "simple_airfoil_extrusion" in result.stdout


def test_help_describes_output_root_option() -> None:
    """--help must describe --output-root and its default behaviour."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "--output-root" in result.stdout
    assert "workspace" in result.stdout.lower() or "directory" in result.stdout.lower()


def test_help_describes_producer_repo_root_option() -> None:
    """--help must describe --producer-repo-root."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "--producer-repo-root" in result.stdout


# ------------------------------------------------------------------
# Test: Baseline script entry point
# ------------------------------------------------------------------

BASELINE_SCRIPT_PATH = REPO_ROOT / "scripts" / "run_simple_geometry_baseline.py"
DEMO_MESH_SCRIPT_PATH = REPO_ROOT / "scripts" / "run_simple_geometry_demo_mesh.py"


def test_baseline_script_help_shows_six_fixtures() -> None:
    """--help must list all 6 baseline fixtures and their flow regimes."""
    result = subprocess.run(
        [sys.executable, str(BASELINE_SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"stderr: {result.stderr}"
    assert "straight_pipe" in result.stdout
    assert "elbow_duct" in result.stdout
    assert "nozzle" in result.stdout
    assert "backward_facing_step" in result.stdout
    assert "simple_bluff_body" in result.stdout
    assert "simple_airfoil_extrusion" in result.stdout
    # Flow regime labels must appear
    assert "internal flow" in result.stdout
    assert "external flow" in result.stdout
    assert "runtime_harness" in result.stdout


def test_baseline_script_help_documents_exit_codes() -> None:
    """--help must document baseline exit code semantics."""
    result = subprocess.run(
        [sys.executable, str(BASELINE_SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "Exit codes:" in result.stdout
    assert "0 - All 6 baseline fixtures passed" in result.stdout
    assert "1 - One or more fixtures failed" in result.stdout


def test_baseline_script_help_describes_output_root_option() -> None:
    """--help must describe --output-root."""
    result = subprocess.run(
        [sys.executable, str(BASELINE_SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    assert "--output-root" in result.stdout


def test_demo_mesh_script_help_describes_demo_grade_rerun() -> None:
    """The demo mesh script must clearly describe its non-baseline purpose."""
    result = subprocess.run(
        [sys.executable, str(DEMO_MESH_SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"stderr: {result.stderr}"
    assert "demo mesh" in result.stdout.lower() or "demo-grade" in result.stdout.lower()
    assert "not a replacement for the contract-stable baseline" in result.stdout
    assert "not a mesh-convergence study" in result.stdout


def test_demo_mesh_script_help_lists_all_six_fixtures() -> None:
    """The demo mesh rerun should still operate over the full six-fixture evidence surface."""
    result = subprocess.run(
        [sys.executable, str(DEMO_MESH_SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0
    for fixture in [
        "straight_pipe",
        "elbow_duct",
        "nozzle",
        "backward_facing_step",
        "simple_bluff_body",
        "simple_airfoil_extrusion",
    ]:
        assert fixture in result.stdout


# ------------------------------------------------------------------
# Test: RegressionReport schema structure
# ------------------------------------------------------------------

class TestRegressionReportSchema:
    """Validate SimpleGeometryRegressionReport field structure."""

    def test_report_top_level_fields_present(self) -> None:
        """RegressionReport must expose all required top-level fields."""
        schemas = _load_schemas_module()
        R = schemas.SimpleGeometryRegressionReport

        required = [
            "report_type",
            "started_at",
            "finished_at",
            "producer_repo_root",
            "consumer_repo_root",
            "output_root",
            "report_path",
            "fixtures_requested",
            "fixtures",
            "total_fixtures",
            "passed_fixtures",
            "failed_fixtures",
            "success",
            "warnings",
            "metadata",
        ]
        r = R(
            started_at="2026-01-01T00:00:00",
            finished_at="2026-01-01T00:01:00",
            producer_repo_root="/p",
            consumer_repo_root="/c",
            output_root="/o",
            report_path="/o/report.json",
            fixtures_requested=["straight_pipe"],
            fixtures=[],
            total_fixtures=1,
            passed_fixtures=1,
            failed_fixtures=0,
            success=True,
            warnings=[],
            metadata={},
        )
        d = r.model_dump()
        for f in required:
            assert f in d, f"Missing field: {f}"

    def test_fixture_result_all_required_fields_present(self) -> None:
        """RegressionFixtureResult must expose all required fields."""
        schemas = _load_schemas_module()
        FR = schemas.SimpleGeometryRegressionFixtureResult

        required = [
            "fixture_name",
            "bundle_path",
            "bundle_files_present",
            "bundle_files_complete",
            "intake_report_path",
            "intake_succeeded",
            "case_generation_report_path",
            "case_generation_succeeded",
            "generated_case_path",
            "demo_report_path",
            "demo_report_exists",
            "preflight_passed",
            "mesh_validation_passed",
            "numerics_can_proceed",
            "physics_can_proceed",
            "solver_success",
            "success",
            "warnings",
            "metadata",
            "error_message",
        ]
        fr = FR(
            fixture_name="straight_pipe",
            bundle_path="/b",
            bundle_files_present={
                "geometry_semantics.json": True,
                "repair_plan.json": True,
                "mesh_strategy.json": True,
                "bc_strategy.json": True,
                "initial_field_priors.json": True,
            },
            bundle_files_complete=True,
            success=True,
        )
        d = fr.model_dump()
        for f in required:
            assert f in d, f"Missing field: {f}"

    def test_report_success_true_when_all_pass(self) -> None:
        """success=True only when all fixtures pass."""
        schemas = _load_schemas_module()
        R = schemas.SimpleGeometryRegressionReport
        FR = schemas.SimpleGeometryRegressionFixtureResult

        fixture = FR(
            fixture_name="straight_pipe",
            bundle_path="/b",
            bundle_files_present={
                "geometry_semantics.json": True,
                "repair_plan.json": True,
                "mesh_strategy.json": True,
                "bc_strategy.json": True,
                "initial_field_priors.json": True,
            },
            bundle_files_complete=True,
            success=True,
        )
        report = R(
            started_at="2026-01-01T00:00:00",
            finished_at="2026-01-01T00:01:00",
            producer_repo_root="/p",
            consumer_repo_root="/c",
            output_root="/o",
            report_path="/o/report.json",
            fixtures_requested=["straight_pipe"],
            fixtures=[fixture],
            total_fixtures=1,
            passed_fixtures=1,
            failed_fixtures=0,
            success=True,
            warnings=[],
            metadata={},
        )
        assert report.success is True

    def test_report_success_false_when_one_fails(self) -> None:
        """success=False when any fixture fails."""
        schemas = _load_schemas_module()
        R = schemas.SimpleGeometryRegressionReport
        FR = schemas.SimpleGeometryRegressionFixtureResult

        passing = FR(
            fixture_name="straight_pipe",
            bundle_path="/b",
            bundle_files_present={
                "geometry_semantics.json": True,
                "repair_plan.json": True,
                "mesh_strategy.json": True,
                "bc_strategy.json": True,
                "initial_field_priors.json": True,
            },
            bundle_files_complete=True,
            success=True,
        )
        failing = FR(
            fixture_name="elbow_duct",
            bundle_path="/b2",
            bundle_files_present={
                "geometry_semantics.json": True,
                "repair_plan.json": True,
                "mesh_strategy.json": True,
                "bc_strategy.json": True,
                "initial_field_priors.json": False,
            },
            bundle_files_complete=False,
            success=False,
            error_message="Bundle export failed",
        )
        report = R(
            started_at="2026-01-01T00:00:00",
            finished_at="2026-01-01T00:01:00",
            producer_repo_root="/p",
            consumer_repo_root="/c",
            output_root="/o",
            report_path="/o/report.json",
            fixtures_requested=["straight_pipe", "elbow_duct"],
            fixtures=[passing, failing],
            total_fixtures=2,
            passed_fixtures=1,
            failed_fixtures=1,
            success=False,
            warnings=[],
            metadata={},
        )
        assert report.success is False

    def test_report_serializes_to_json_with_correct_report_type(self) -> None:
        """RegressionReport must JSON-serialize with correct report_type."""
        schemas = _load_schemas_module()
        R = schemas.SimpleGeometryRegressionReport
        FR = schemas.SimpleGeometryRegressionFixtureResult

        fixture = FR(
            fixture_name="straight_pipe",
            bundle_path="/b",
            bundle_files_present={
                "geometry_semantics.json": True,
                "repair_plan.json": True,
                "mesh_strategy.json": True,
                "bc_strategy.json": True,
                "initial_field_priors.json": True,
            },
            bundle_files_complete=True,
            success=True,
        )
        report = R(
            started_at="2026-01-01T00:00:00",
            finished_at="2026-01-01T00:01:00",
            producer_repo_root="/p",
            consumer_repo_root="/c",
            output_root="/o",
            report_path="/o/report.json",
            fixtures_requested=["straight_pipe"],
            fixtures=[fixture],
            total_fixtures=1,
            passed_fixtures=1,
            failed_fixtures=0,
            success=True,
            warnings=[],
            metadata={},
        )
        parsed = json.loads(report.model_dump_json(indent=2))
        assert parsed["report_type"] == "simple_geometry_regression_lane"
        assert parsed["success"] is True
        assert len(parsed["fixtures"]) == 1


# ------------------------------------------------------------------
# Test: Fixture registry
# ------------------------------------------------------------------

class TestRegressionLaneFixtures:
    """Validate fixture registry structure via direct module load."""

    def _load_rl(self):
        """Load regression_lane.py with parent package set up for relative imports."""
        from importlib.machinery import ModuleSpec, SourceFileLoader

        rl_path = REPO_ROOT / "services" / "simple_geometry" / "regression_lane.py"

        # Set up the parent package hierarchy so relative imports work
        for mod_name in ["services", "services.simple_geometry"]:
            if mod_name not in sys.modules:
                sys.modules[mod_name] = types.ModuleType(mod_name)

        # Mock the MVP service modules with minimal class stubs
        for mod_name, cls_name in [
            ("services.simple_geometry.backward_facing_step_mvp", "BackwardFacingStepMVPService"),
            ("services.simple_geometry.elbow_duct_mvp", "ElbowDuctMVPService"),
            ("services.simple_geometry.straight_pipe_mvp", "StraightPipeMVPService"),
            ("services.simple_geometry.nozzle_mvp", "NozzleMVPService"),
            ("services.simple_geometry.simple_bluff_body_mvp", "SimpleBluffBodyMVPService"),
            ("services.simple_geometry.simple_airfoil_extrusion_mvp", "SimpleAirfoilExtrusionMVPService"),
        ]:
            if mod_name not in sys.modules:
                mock_mod = types.ModuleType(mod_name)
                setattr(mock_mod, cls_name, MagicMock())
                sys.modules[mod_name] = mock_mod

        # Provide schemas with rebuilt models
        schemas_mock = types.ModuleType("services.simple_geometry.schemas")
        schemas_real = _load_schemas_module()
        for attr in dir(schemas_real):
            if not attr.startswith("_"):
                setattr(schemas_mock, attr, getattr(schemas_real, attr))
        sys.modules["services.simple_geometry.schemas"] = schemas_mock

        # Create spec with proper parent for relative imports
        loader = SourceFileLoader("services.simple_geometry.regression_lane", str(rl_path))
        spec = ModuleSpec(
            name="services.simple_geometry.regression_lane",
            loader=loader,
            origin=str(rl_path),
        )
        spec.submodule_search_locations = []
        spec.has_location = True

        module = importlib.util.module_from_spec(spec)
        module.__package__ = "services.simple_geometry"
        # SourceFileLoader.exec_module doesn't auto-register in sys.modules
        sys.modules["services.simple_geometry.regression_lane"] = module
        loader.exec_module(module)
        return module

    def test_registry_contains_internal_flow_entries(self) -> None:
        """FIXTURE_REGISTRY must include the internal-flow MVP fixtures."""
        rl = self._load_rl()
        registry = rl.SimpleGeometryRegressionLane.FIXTURE_REGISTRY
        assert "straight_pipe" in registry
        assert "elbow_duct" in registry
        assert "nozzle" in registry
        assert "backward_facing_step" in registry
        assert registry["straight_pipe"].fixture_name == "straight_pipe"
        assert registry["elbow_duct"].fixture_name == "elbow_duct"
        assert registry["nozzle"].fixture_name == "nozzle"
        assert registry["backward_facing_step"].fixture_name == "backward_facing_step"

    def test_unknown_fixture_key_error_mentions_known_fixtures(self) -> None:
        """Requesting an unknown fixture raises KeyError that lists known fixtures."""
        rl = self._load_rl()
        with pytest.raises(KeyError) as exc_info:
            rl.SimpleGeometryRegressionLane._get_fixture_definition("nozzle_v2")
        msg = str(exc_info.value)
        assert "nozzle_v2" in msg
        assert "straight_pipe" in msg
        assert "elbow_duct" in msg

    def test_available_fixtures_returns_list(self) -> None:
        """available_fixtures() returns the six-fixture MVP baseline."""
        rl = self._load_rl()
        fixtures = rl.SimpleGeometryRegressionLane.available_fixtures()
        assert isinstance(fixtures, list)
        assert "straight_pipe" in fixtures
        assert "elbow_duct" in fixtures
        assert "nozzle" in fixtures
        assert "backward_facing_step" in fixtures
        assert "simple_bluff_body" in fixtures
        assert "simple_airfoil_extrusion" in fixtures
