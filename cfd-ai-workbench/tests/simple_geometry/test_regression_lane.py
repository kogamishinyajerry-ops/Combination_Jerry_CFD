"""Cross-repo regression-lane coverage for simple-geometry MVP fixtures."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters.openfoam.docker_client import DockerExecutionResult
from services.simple_geometry import SimpleGeometryRegressionLane

# tests/simple_geometry/ -> tests/ -> cfd-ai-workbench/
REPO_ROOT = Path(__file__).resolve().parents[2]


def _resolve_producer_repo_root() -> Path:
    candidates: list[Path] = []
    env_value = os.environ.get("AIRCRAFT_CAD_REPORT_ROOT")
    if env_value:
        candidates.append(Path(env_value).expanduser())
    candidates.append(Path.home() / "Desktop" / "aircraft-cad-report")

    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()

    pytest.skip("aircraft-cad-report repo root is not available for cross-repo regression test")


class FakeDockerClient:
    """Shared fake for all tests in this module."""

    def __init__(self, *args, **kwargs) -> None:
        pass

    def execute(
        self,
        command: str,
        working_dir: str | None = None,
        timeout: int = 300,
        save_log: Path | None = None,
    ):
        outputs = {
            "blockMesh": "Create time\nCreating block mesh from blockMeshDict\nEnd\n",
            "checkMesh": "\n".join(
                [
                    "Mesh stats",
                    "    points:           2520",
                    "    faces:            6480",
                    "    cells:            1728",
                    "    Max aspect ratio = 6 OK.",
                    "    Mesh non-orthogonality Max: 0 average: 0",
                    "    Max skewness = 0.0 OK.",
                    "Mesh OK.",
                ]
            ),
            "simpleFoam": "\n".join(
                [
                    "Starting time loop",
                    "Time = 1",
                    "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 1e-06, No Iterations 4",
                    "smoothSolver:  Solving for Uy, Initial residual = 0.2, Final residual = 2e-05, No Iterations 3",
                    "smoothSolver:  Solving for Uz, Initial residual = 0.1, Final residual = 1e-05, No Iterations 2",
                    "GAMG:  Solving for p, Initial residual = 1, Final residual = 8e-05, No Iterations 7",
                    "ExecutionTime = 0.2 s  ClockTime = 0 s",
                    "SIMPLE solution converged in 42 iterations",
                    "End",
                ]
            ),
        }
        output = outputs[command]
        if save_log is not None:
            save_log.parent.mkdir(parents=True, exist_ok=True)
            save_log.write_text(output, encoding="utf-8")
        return DockerExecutionResult(
            success=True,
            exit_code=0,
            stdout=output,
            stderr="",
            duration_seconds=0.1,
            log_path=save_log,
        )


@pytest.fixture
def fake_docker(monkeypatch):
    """Install FakeDockerClient for all MVP service tests."""
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.OpenFOAMDockerClient",
        FakeDockerClient,
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_preflight",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_mesh_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_numerics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_physics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )
    return "ok"


def test_simple_geometry_regression_lane_happy_path(tmp_path, monkeypatch, fake_docker) -> None:
    """Full six-fixture lane succeeds on a fresh output_root."""
    producer_repo_root = _resolve_producer_repo_root()

    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    report = lane.run(
        fixtures=[
            "straight_pipe",
            "elbow_duct",
            "nozzle",
            "backward_facing_step",
            "simple_bluff_body",
            "simple_airfoil_extrusion",
        ],
        output_root=tmp_path / "regression-lane",
    )

    assert report.success is True
    assert report.total_fixtures == 6
    assert report.passed_fixtures == 6
    assert report.failed_fixtures == 0
    assert Path(report.report_path).exists()

    fixture_names = [fixture.fixture_name for fixture in report.fixtures]
    assert fixture_names == [
        "straight_pipe",
        "elbow_duct",
        "nozzle",
        "backward_facing_step",
        "simple_bluff_body",
        "simple_airfoil_extrusion",
    ]

    for fixture in report.fixtures:
        assert fixture.bundle_files_complete is True
        assert all(fixture.bundle_files_present.values()) is True
        assert fixture.intake_succeeded is True
        assert fixture.case_generation_succeeded is True
        assert fixture.preflight_passed is True
        assert fixture.mesh_validation_passed is True
        assert fixture.numerics_can_proceed is True
        assert fixture.physics_can_proceed is True
        assert fixture.demo_report_exists is True
        assert fixture.success is True
        assert fixture.error_message is None

    fixture_by_name = {fixture.fixture_name: fixture for fixture in report.fixtures}
    assert fixture_by_name["straight_pipe"].success is True
    assert fixture_by_name["elbow_duct"].success is True
    assert fixture_by_name["nozzle"].success is True
    assert fixture_by_name["backward_facing_step"].success is True
    assert fixture_by_name["simple_bluff_body"].success is True
    assert fixture_by_name["simple_airfoil_extrusion"].success is True

    bluff_body = next(fixture for fixture in report.fixtures if fixture.fixture_name == "simple_bluff_body")
    assert bluff_body.metadata["flow_regime"] == "external_flow"
    assert bluff_body.metadata["outer_domain_owner"] == "runtime_harness"

    airfoil = next(
        fixture for fixture in report.fixtures if fixture.fixture_name == "simple_airfoil_extrusion"
    )
    assert airfoil.metadata["flow_regime"] == "external_flow"
    assert airfoil.metadata["outer_domain_owner"] == "runtime_harness"

    for fixture in report.fixtures:
        if fixture.fixture_name not in {"simple_bluff_body", "simple_airfoil_extrusion"}:
            assert fixture.metadata["flow_regime"] == "internal_flow"


def test_rerun_same_output_root_succeeds(tmp_path, monkeypatch, fake_docker) -> None:
    """Replaying the same output_root twice does not fail due to stale per-fixture DB."""
    producer_repo_root = _resolve_producer_repo_root()
    output_root = tmp_path / "regression-lane"

    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    # First run — populates per-fixture SQLite DB files
    report1 = lane.run(
        fixtures=["straight_pipe", "elbow_duct"],
        output_root=output_root,
    )
    assert report1.success is True
    assert report1.passed_fixtures == 2

    # Capture first run's timestamp before second run overwrites the report file
    report1_path = Path(report1.report_path)
    first_run_timestamp = report1.started_at

    # Verify DB files were created
    straight_db = output_root / "straight_pipe" / "straight_pipe.db"
    elbow_db = output_root / "elbow_duct" / "elbow_duct.db"
    assert straight_db.exists()
    assert elbow_db.exists()

    # Second run with the SAME output_root — must not fail due to stale DB
    report2 = lane.run(
        fixtures=["straight_pipe", "elbow_duct"],
        output_root=output_root,
    )
    assert report2.success is True, f"Second run failed: {[f.error_message for f in report2.fixtures]}"
    assert report2.passed_fixtures == 2

    # Report file must still exist
    assert report1_path.exists()
    # Second run's timestamp must be strictly after the first run's
    assert report2.started_at > first_run_timestamp


def test_stale_fixture_db_is_replaced_on_rerun(tmp_path, monkeypatch, fake_docker) -> None:
    """Per-fixture SQLite DB is removed before each run so old state cannot contaminate new run."""
    producer_repo_root = _resolve_producer_repo_root()
    output_root = tmp_path / "regression-lane"

    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    # First run
    report1 = lane.run(
        fixtures=["straight_pipe"],
        output_root=output_root,
    )
    assert report1.success is True

    straight_db = output_root / "straight_pipe" / "straight_pipe.db"
    assert straight_db.exists()

    # Manually corrupt the DB to simulate stale state
    # (In real scenario this would be a partially-written DB from a crashed run)
    straight_db.write_text("CORRUPTED SQLite content", encoding="utf-8")
    assert straight_db.read_text(encoding="utf-8") == "CORRUPTED SQLite content"

    # Second run — stale DB must be replaced, not cause failure
    report2 = lane.run(
        fixtures=["straight_pipe"],
        output_root=output_root,
    )
    assert report2.success is True, f"Rerun failed with stale DB: {[f.error_message for f in report2.fixtures]}"

    # DB must exist and be a valid SQLite file (not the corrupted content)
    assert straight_db.exists()
    # SQLite files start with "SQLite format 3"
    assert straight_db.read_bytes()[:16].startswith(b"SQLite format 3")


def test_stale_bundle_extra_file_removed_on_rerun(tmp_path, monkeypatch, fake_docker) -> None:
    """Extra stale files in the bundle directory are removed before each run."""
    producer_repo_root = _resolve_producer_repo_root()
    output_root = tmp_path / "regression-lane"

    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    # First run — populates bundle directory
    report1 = lane.run(
        fixtures=["straight_pipe"],
        output_root=output_root,
    )
    assert report1.success is True

    bundle_dir = output_root / "straight_pipe" / "bundle"
    stale_file = bundle_dir / "stale_previous_run.json"
    stale_file.write_text('{"contaminant": true}', encoding="utf-8")
    assert stale_file.exists()

    # Second run — stale extra file must be removed, not cause failure
    report2 = lane.run(
        fixtures=["straight_pipe"],
        output_root=output_root,
    )
    assert report2.success is True, f"Rerun failed with stale bundle: {[f.error_message for f in report2.fixtures]}"

    # Stale file must be gone (bundle was reset before export)
    assert not stale_file.exists()
    # Required bundle files must still be present
    for fname in ["geometry_semantics.json", "repair_plan.json", "mesh_strategy.json", "bc_strategy.json", "initial_field_priors.json"]:
        assert (bundle_dir / fname).exists(), f"Required bundle file {fname} missing"


def test_available_fixtures_includes_simple_bluff_body() -> None:
    """Regression registry now spans four internal-flow and two external-flow MVP fixtures."""
    assert SimpleGeometryRegressionLane.available_fixtures() == [
        "straight_pipe",
        "elbow_duct",
        "nozzle",
        "backward_facing_step",
        "simple_bluff_body",
        "simple_airfoil_extrusion",
    ]


def test_baseline_fixtures_constant_is_ordered_six_tuple() -> None:
    """BASELINE_FIXTURES is an ordered 6-element tuple of the canonical fixtures."""
    assert isinstance(SimpleGeometryRegressionLane.BASELINE_FIXTURES, tuple)
    assert len(SimpleGeometryRegressionLane.BASELINE_FIXTURES) == 6
    assert SimpleGeometryRegressionLane.BASELINE_FIXTURES == (
        "straight_pipe",
        "elbow_duct",
        "nozzle",
        "backward_facing_step",
        "simple_bluff_body",
        "simple_airfoil_extrusion",
    )


def test_run_baseline_runs_all_six_baseline_fixtures(tmp_path, monkeypatch, fake_docker) -> None:
    """run_baseline() runs exactly the 6 canonical baseline fixtures."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    report = lane.run_baseline(output_root=tmp_path / "baseline-run")

    assert report.success is True
    assert report.total_fixtures == 6
    fixture_names = [f.fixture_name for f in report.fixtures]
    assert fixture_names == list(SimpleGeometryRegressionLane.BASELINE_FIXTURES)


def test_baseline_info_json_written_on_full_baseline_run(tmp_path, monkeypatch, fake_docker) -> None:
    """Running the full 6-fixture baseline writes baseline_info.json to the output root."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    report = lane.run_baseline(output_root=tmp_path / "baseline-run")

    assert report.success is True
    baseline_info_path = Path(report.output_root) / "baseline_info.json"
    assert baseline_info_path.exists()

    import json

    info = json.loads(baseline_info_path.read_text(encoding="utf-8"))
    assert info["baseline_version"] == "1.0"
    assert info["total_fixtures"] == 6
    assert info["passed_fixtures"] == 6
    assert info["failed_fixtures"] == 0
    assert info["all_passed"] is True
    assert info["fixture_list"] == list(SimpleGeometryRegressionLane.BASELINE_FIXTURES)
    # All 6 fixtures must be listed with their flow regimes
    assert len(info["fixtures"]) == 6
    for entry in info["fixtures"]:
        assert "fixture_name" in entry
        assert "flow_regime" in entry
        assert "outer_domain_owner" in entry
        assert "success" in entry


def test_baseline_info_json_not_written_on_subset_run(tmp_path, monkeypatch, fake_docker) -> None:
    """Running a subset (e.g. just straight_pipe) does NOT write baseline_info.json."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    report = lane.run(
        fixtures=["straight_pipe"],
        output_root=tmp_path / "subset-run",
    )

    assert report.success is True
    baseline_info_path = Path(report.output_root) / "baseline_info.json"
    assert not baseline_info_path.exists()


def test_latest_symlink_points_to_newest_run(tmp_path, monkeypatch, fake_docker) -> None:
    """The 'latest' symlink always points to the most recently written run directory."""
    producer_repo_root = _resolve_producer_repo_root()
    parent = tmp_path / "simple_geometry_regression"

    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    latest_link = parent / "latest"

    # Run A — latest must point to A
    lane.run(fixtures=["straight_pipe"], output_root=parent / "A")
    assert latest_link.is_symlink()
    assert latest_link.resolve().name == "A"

    # Run B — latest must point to B
    lane.run(fixtures=["straight_pipe"], output_root=parent / "B")
    assert latest_link.resolve().name == "B"

    # Run C — latest must point to C
    lane.run(fixtures=["straight_pipe"], output_root=parent / "C")
    assert latest_link.resolve().name == "C"

    # Replay A — latest must now point to A (most recently written)
    lane.run(fixtures=["straight_pipe"], output_root=parent / "A")
    assert latest_link.resolve().name == "A"


def test_external_fixture_flow_regime_metadata(tmp_path, monkeypatch, fake_docker) -> None:
    """External-flow fixtures expose flow_regime=external_flow and outer_domain_owner=runtime_harness."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    # Run just one external-flow fixture
    report = lane.run(
        fixtures=["simple_bluff_body"],
        output_root=tmp_path / "regression-lane",
    )
    assert report.success is True
    fixture = report.fixtures[0]
    assert fixture.fixture_name == "simple_bluff_body"
    assert fixture.metadata["flow_regime"] == "external_flow"
    assert fixture.metadata["outer_domain_owner"] == "runtime_harness"


def test_internal_fixture_flow_regime_metadata(tmp_path, monkeypatch, fake_docker) -> None:
    """Internal-flow fixtures expose flow_regime=internal_flow and outer_domain_owner=None."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    # Run just one internal-flow fixture
    report = lane.run(
        fixtures=["straight_pipe"],
        output_root=tmp_path / "regression-lane",
    )
    assert report.success is True
    fixture = report.fixtures[0]
    assert fixture.fixture_name == "straight_pipe"
    assert fixture.metadata["flow_regime"] == "internal_flow"
    assert fixture.metadata["outer_domain_owner"] is None


def test_flow_regime_summary_in_report_metadata(tmp_path, monkeypatch, fake_docker) -> None:
    """Report metadata contains a flow_regime_summary with internal and external pass/fail counts."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    # Run a mixed set
    report = lane.run(
        fixtures=["straight_pipe", "simple_bluff_body"],
        output_root=tmp_path / "regression-lane",
    )
    assert report.success is True
    summary = report.metadata.get("flow_regime_summary")
    assert summary is not None
    assert "internal_flow" in summary
    assert "external_flow" in summary
    assert summary["internal_flow"]["total"] == 1
    assert summary["internal_flow"]["passed"] == 1
    assert summary["external_flow"]["total"] == 1
    assert summary["external_flow"]["passed"] == 1


def test_demo_mesh_profile_overlays_bundle_and_report_metadata(tmp_path, monkeypatch, fake_docker) -> None:
    """demo_grade_v1 only alters the per-run bundle copy and records the mesh profile in report metadata."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    report = lane.run(
        fixtures=["nozzle"],
        output_root=tmp_path / "demo-mesh-run",
        mesh_profile="demo_grade_v1",
    )

    assert report.success is True
    assert report.metadata["mesh_profile"] == "demo_grade_v1"
    fixture = report.fixtures[0]
    assert fixture.metadata["mesh_profile"] == "demo_grade_v1"

    bundle_dir = Path(fixture.bundle_path)
    mesh_strategy = json.loads((bundle_dir / "mesh_strategy.json").read_text(encoding="utf-8"))
    assert mesh_strategy["global_strategy"] == "nozzle_blockmesh_demo_grade_v1"
    assert mesh_strategy["metadata"]["runtime_overlay"]["mesh_profile"] == "demo_grade_v1"
    assert mesh_strategy["metadata"]["demo_mesh_overlay_applied"] is True
    assert mesh_strategy["metadata"]["simple_geometry"]["block_mesh"]["axial_cells"] == 84
    assert mesh_strategy["metadata"]["simple_geometry"]["block_mesh"]["axial_grading"] == 0.55

    demo_report = json.loads(Path(fixture.demo_report_path).read_text(encoding="utf-8"))
    block_mesh_text = Path(demo_report["generated_case_path"], "system", "blockMeshDict").read_text(encoding="utf-8")
    assert "simpleGrading (0.55 1 1)" in block_mesh_text
    assert not (Path(report.output_root) / "baseline_info.json").exists()


def test_demo_mesh_profile_supports_external_flow_block_gradings(tmp_path, monkeypatch, fake_docker) -> None:
    """demo_grade_v1 writes external-flow x/y grading into the runtime-owned proxy mesh."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    report = lane.run(
        fixtures=["simple_bluff_body"],
        output_root=tmp_path / "demo-mesh-external",
        mesh_profile="demo_grade_v1",
    )

    assert report.success is True
    fixture = report.fixtures[0]
    demo_report = json.loads(Path(fixture.demo_report_path).read_text(encoding="utf-8"))
    block_mesh_text = Path(demo_report["generated_case_path"], "system", "blockMeshDict").read_text(encoding="utf-8")
    assert "simpleGrading (0.45 0.55 1)" in block_mesh_text
    assert "simpleGrading (2.4 1 1)" in block_mesh_text
    assert fixture.metadata["outer_domain_owner"] == "runtime_harness"


def test_demo_mesh_profile_full_six_fixture_run_does_not_write_baseline_info(
    tmp_path, monkeypatch, fake_docker
) -> None:
    """A full six-fixture demo-grade rerun must not masquerade as the formal baseline."""
    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )

    report = lane.run(
        fixtures=SimpleGeometryRegressionLane.BASELINE_FIXTURES,
        output_root=tmp_path / "demo-mesh-six",
        mesh_profile="demo_grade_v1",
    )

    assert report.success is True
    assert report.metadata["mesh_profile"] == "demo_grade_v1"
    assert not (Path(report.output_root) / "baseline_info.json").exists()


def test_console_summary_shows_flow_regime_grouping(tmp_path, monkeypatch, fake_docker) -> None:
    """Console summary (stderr) groups fixtures by flow regime with pass/fail counts."""
    import io
    import sys

    producer_repo_root = _resolve_producer_repo_root()
    lane = SimpleGeometryRegressionLane(
        repo_root=tmp_path,
        producer_repo_root=producer_repo_root,
    )
    # Capture stderr during a mixed fixture run
    old_stderr = sys.stderr
    captured_stderr = io.StringIO()
    sys.stderr = captured_stderr
    try:
        lane.run(
            fixtures=["straight_pipe", "simple_bluff_body"],
            output_root=tmp_path / "regression-lane",
        )
        captured = captured_stderr.getvalue()
    finally:
        sys.stderr = old_stderr

    # Console output must contain flow-regime grouping markers
    assert "[internal_flow]" in captured
    assert "[external_flow]" in captured
    # Must show pass counts per regime
    assert "internal-flow (1/1 passed)" in captured
    assert "external-flow (1/1 passed)" in captured
    # External fixtures must show outer_domain_owner tag
    assert "[runtime_harness]" in captured


def test_cli_json_output_includes_flow_regime_fields(tmp_path, monkeypatch, fake_docker) -> None:
    """CLI JSON output (stdout) includes flow_regime and outer_domain_owner per fixture."""
    import json
    import subprocess
    import sys as _sys

    producer_repo_root = _resolve_producer_repo_root()
    result = subprocess.run(
        [
            _sys.executable,
            str(REPO_ROOT / "scripts" / "run_simple_geometry_regression.py"),
            "--producer-repo-root",
            str(producer_repo_root),
            "--output-root",
            str(tmp_path / "regression-lane"),
            "straight_pipe",
            "simple_bluff_body",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"CLI failed: {result.stderr}"
    output = json.loads(result.stdout)

    fixture_names = {f["fixture_name"] for f in output["fixture_results"]}
    assert fixture_names == {"straight_pipe", "simple_bluff_body"}

    by_name = {f["fixture_name"]: f for f in output["fixture_results"]}
    assert by_name["straight_pipe"]["flow_regime"] == "internal_flow"
    assert by_name["straight_pipe"]["outer_domain_owner"] is None
    assert by_name["simple_bluff_body"]["flow_regime"] == "external_flow"
    assert by_name["simple_bluff_body"]["outer_domain_owner"] == "runtime_harness"
