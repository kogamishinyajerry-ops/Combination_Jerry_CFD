"""Cross-repo simple-geometry regression lane for MVP fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Iterable, Type

from .backward_facing_step_mvp import BackwardFacingStepMVPService
from .elbow_duct_mvp import ElbowDuctMVPService
from .nozzle_mvp import NozzleMVPService
from .schemas import (
    SimpleGeometryMVPReport,
    SimpleGeometryRegressionFixtureResult,
    SimpleGeometryRegressionReport,
)
from .simple_airfoil_extrusion_mvp import SimpleAirfoilExtrusionMVPService
from .simple_bluff_body_mvp import SimpleBluffBodyMVPService
from .straight_pipe_mvp import StraightPipeMVPService


REQUIRED_BUNDLE_FILES = (
    "geometry_semantics.json",
    "repair_plan.json",
    "mesh_strategy.json",
    "bc_strategy.json",
    "initial_field_priors.json",
)

BASELINE_MESH_PROFILE = "baseline"
DEMO_GRADE_MESH_PROFILE = "demo_grade_v1"
SUPPORTED_MESH_PROFILES = frozenset({BASELINE_MESH_PROFILE, DEMO_GRADE_MESH_PROFILE})

DEMO_MESH_PROFILE_OVERRIDES: dict[str, dict[str, object]] = {
    "straight_pipe": {
        "global_strategy": "straight_pipe_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay raises structured pipe resolution for clearer velocity-profile rendering.",
            "This overlay is for stage visibility only and is not a fidelity sign-off or wall-resolution study.",
        ],
        "block_mesh": {
            "axial_cells": 72,
            "radial_cells": 12,
            "circumferential_cells": 12,
        },
    },
    "elbow_duct": {
        "global_strategy": "elbow_duct_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay densifies the bend and post-turn leg so turning-flow redistribution reads clearly on stage.",
            "This overlay remains a structured MVP proxy and is not an industrial elbow validation mesh.",
        ],
        "block_mesh": {
            "inlet_leg_cells": 32,
            "bend_cells": 14,
            "outlet_leg_cells": 36,
            "transverse_cells": 10,
        },
    },
    "nozzle": {
        "global_strategy": "nozzle_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay increases axial and transverse resolution through the contraction for clearer acceleration visuals.",
            "The outlet-biased grading is a display-oriented refinement, not a convergence or throat-fidelity claim.",
        ],
        "block_mesh": {
            "axial_cells": 84,
            "radial_cells": 14,
            "circumferential_cells": 14,
            "axial_grading": 0.55,
        },
    },
    "backward_facing_step": {
        "global_strategy": "backward_facing_step_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay concentrates cells around the step edge and early downstream redevelopment zone.",
            "The denser sudden-expansion proxy improves visibility of separation structure without claiming mesh convergence.",
        ],
        "block_mesh": {
            "upstream_cells": 32,
            "downstream_cells": 88,
            "lower_channel_cells": 14,
            "upper_channel_cells": 18,
            "spanwise_cells": 8,
            "upstream_grading": 0.45,
            "downstream_lower_grading": 2.0,
            "downstream_upper_grading": 2.0,
        },
    },
    "simple_bluff_body": {
        "global_strategy": "simple_bluff_body_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay densifies the body-adjacent region and early wake so shear-layer and velocity-deficit structure are easier to read.",
            "The outer domain remains runtime-owned and this structured proxy is still a stage-visibility mesh, not a bluff-body fidelity study.",
        ],
        "block_mesh": {
            "upstream_cells": 40,
            "body_cells": 18,
            "downstream_cells": 88,
            "outer_cross_stream_cells": 32,
            "body_cross_stream_cells": 16,
            "spanwise_cells": 1,
            "upstream_x_grading": 0.45,
            "body_x_grading": 1.0,
            "downstream_x_grading": 2.4,
            "lower_outer_y_grading": 0.55,
            "body_y_grading": 1.0,
            "upper_outer_y_grading": 1.8,
        },
    },
    "simple_airfoil_extrusion": {
        "global_strategy": "simple_airfoil_extrusion_blockmesh_demo_grade_v1",
        "assumptions": [
            "Demo-grade replay increases leading-edge, surface-adjacent, and wake-adjacent resolution for clearer airfoil-like outer-flow structure.",
            "This remains a thin-airfoil proxy for stage visibility and is not an aerodynamic validation mesh.",
        ],
        "block_mesh": {
            "upstream_cells": 44,
            "chord_cells": 24,
            "downstream_cells": 96,
            "outer_cross_stream_cells": 28,
            "body_cross_stream_cells": 14,
            "spanwise_cells": 1,
            "upstream_x_grading": 0.42,
            "chord_x_grading": 0.85,
            "downstream_x_grading": 2.6,
            "lower_outer_y_grading": 0.6,
            "body_y_grading": 1.0,
            "upper_outer_y_grading": 1.6,
        },
    },
}


@dataclass(frozen=True)
class RegressionFixtureDefinition:
    """Definition for one regression-lane fixture."""

    fixture_name: str
    service_class: Type


class SimpleGeometryRegressionLane:
    """Replay canonical producer -> consumer -> runtime MVP paths for regression."""

    EXTERNAL_FLOW_FIXTURES = frozenset({"simple_bluff_body", "simple_airfoil_extrusion"})

    # The canonical ordered list of fixtures that form the "contract-stable baseline".
    # All 6 must pass for the baseline to be considered green.
    BASELINE_FIXTURES = (
        "straight_pipe",
        "elbow_duct",
        "nozzle",
        "backward_facing_step",
        "simple_bluff_body",
        "simple_airfoil_extrusion",
    )

    FIXTURE_REGISTRY = {
        "straight_pipe": RegressionFixtureDefinition(
            fixture_name="straight_pipe",
            service_class=StraightPipeMVPService,
        ),
        "elbow_duct": RegressionFixtureDefinition(
            fixture_name="elbow_duct",
            service_class=ElbowDuctMVPService,
        ),
        "nozzle": RegressionFixtureDefinition(
            fixture_name="nozzle",
            service_class=NozzleMVPService,
        ),
        "backward_facing_step": RegressionFixtureDefinition(
            fixture_name="backward_facing_step",
            service_class=BackwardFacingStepMVPService,
        ),
        "simple_bluff_body": RegressionFixtureDefinition(
            fixture_name="simple_bluff_body",
            service_class=SimpleBluffBodyMVPService,
        ),
        "simple_airfoil_extrusion": RegressionFixtureDefinition(
            fixture_name="simple_airfoil_extrusion",
            service_class=SimpleAirfoilExtrusionMVPService,
        ),
    }

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        producer_repo_root: Path | None = None,
        container_name: str = "cfd-openfoam",
    ) -> None:
        self.repo_root = Path(repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.producer_repo_root = self._resolve_producer_repo_root(producer_repo_root)
        self.container_name = container_name

    @classmethod
    def available_fixtures(cls) -> list[str]:
        """Return the current regression-lane fixture order."""

        return list(cls.FIXTURE_REGISTRY)

    def run_baseline(
        self,
        *,
        output_root: str | Path | None = None,
    ) -> SimpleGeometryRegressionReport:
        """Run the canonical 6-fixture mixed-flow baseline.

        This is a convenience method equivalent to
        ``run(fixtures=BASELINE_FIXTURES, output_root=output_root)``.
        Use this for the formal dev/CI baseline target.
        """
        return self.run(
            fixtures=self.BASELINE_FIXTURES,
            output_root=output_root,
            mesh_profile=BASELINE_MESH_PROFILE,
        )

    def run(
        self,
        *,
        fixtures: Iterable[str] | None = None,
        output_root: str | Path | None = None,
        mesh_profile: str = BASELINE_MESH_PROFILE,
    ) -> SimpleGeometryRegressionReport:
        """Run the cross-repo regression lane and persist one summary report."""

        started_at = datetime.utcnow()
        self._validate_mesh_profile(mesh_profile)
        requested = list(fixtures or self.available_fixtures())
        run_root = Path(output_root or self._default_output_root(started_at, mesh_profile)).resolve()
        run_root.mkdir(parents=True, exist_ok=True)

        fixture_results: list[SimpleGeometryRegressionFixtureResult] = []
        warnings: list[str] = []

        for fixture_name in requested:
            fixture_dir = run_root / fixture_name
            fixture_dir.mkdir(parents=True, exist_ok=True)
            bundle_dir = fixture_dir / "bundle"
            bundle_files_present = {name: False for name in REQUIRED_BUNDLE_FILES}

            try:
                export_summary = self._export_bundle(fixture_name=fixture_name, output_dir=bundle_dir)
                self._apply_mesh_profile_overlay(
                    fixture_name=fixture_name,
                    bundle_dir=bundle_dir,
                    mesh_profile=mesh_profile,
                )
                bundle_files_present = self._collect_bundle_file_presence(bundle_dir)
                report = self._run_fixture_service(
                    fixture_name=fixture_name,
                    bundle_dir=bundle_dir,
                    fixture_dir=fixture_dir,
                )
                fixture_results.append(
                    self._build_success_result(
                        fixture_name=fixture_name,
                        bundle_dir=bundle_dir,
                        bundle_files_present=bundle_files_present,
                        report=report,
                        export_summary=export_summary,
                        mesh_profile=mesh_profile,
                    )
                )
            except Exception as exc:
                fixture_results.append(
                    SimpleGeometryRegressionFixtureResult(
                        fixture_name=fixture_name,
                        bundle_path=str(bundle_dir),
                        bundle_files_present=bundle_files_present,
                        bundle_files_complete=all(bundle_files_present.values()),
                        success=False,
                        error_message=str(exc),
                    )
                )

        finished_at = datetime.utcnow()
        passed = sum(1 for result in fixture_results if result.success)
        failed = len(fixture_results) - passed
        report_path = run_root / "simple_geometry_regression_report.json"
        report = SimpleGeometryRegressionReport(
            started_at=started_at,
            finished_at=finished_at,
            producer_repo_root=str(self.producer_repo_root),
            consumer_repo_root=str(self.repo_root),
            output_root=str(run_root),
            report_path=str(report_path),
            fixtures_requested=requested,
            fixtures=fixture_results,
            total_fixtures=len(fixture_results),
            passed_fixtures=passed,
            failed_fixtures=failed,
            success=(failed == 0 and len(fixture_results) == len(requested)),
            warnings=warnings,
            metadata={
                "required_bundle_files": list(REQUIRED_BUNDLE_FILES),
                "container_name": self.container_name,
                "mesh_profile": mesh_profile,
                "flow_regime_summary": self._build_flow_regime_summary(fixture_results),
            },
        )
        report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        self._write_baseline_info_if_applicable(
            run_root=run_root,
            requested=requested,
            passed=passed,
            fixture_results=fixture_results,
            started_at=started_at,
            finished_at=finished_at,
            mesh_profile=mesh_profile,
        )
        self._update_latest_symlink(run_root)
        self._print_console_summary(report)
        return report

    def _write_baseline_info_if_applicable(
        self,
        *,
        run_root: Path,
        requested: list[str],
        passed: int,
        fixture_results: list[SimpleGeometryRegressionFixtureResult],
        started_at: datetime,
        finished_at: datetime,
        mesh_profile: str,
    ) -> None:
        """Write baseline_info.json when the run is exactly the canonical 6-fixture baseline."""
        if tuple(requested) != self.BASELINE_FIXTURES or mesh_profile != BASELINE_MESH_PROFILE:
            return

        info = {
            "baseline_version": "1.0",
            "fixture_list": list(self.BASELINE_FIXTURES),
            "total_fixtures": len(self.BASELINE_FIXTURES),
            "passed_fixtures": passed,
            "failed_fixtures": len(self.BASELINE_FIXTURES) - passed,
            "all_passed": passed == len(self.BASELINE_FIXTURES),
            "baseline_run_started_at": started_at.isoformat(),
            "baseline_run_finished_at": finished_at.isoformat(),
            "output_root": str(run_root),
            "mesh_profile": mesh_profile,
            "fixtures": [
                {
                    "fixture_name": f.fixture_name,
                    "flow_regime": f.metadata.get("flow_regime"),
                    "outer_domain_owner": f.metadata.get("outer_domain_owner"),
                    "success": f.success,
                }
                for f in fixture_results
            ],
        }
        (run_root / "baseline_info.json").write_text(
            json.dumps(info, indent=2), encoding="utf-8"
        )

    def _update_latest_symlink(self, run_root: Path) -> None:
        """Update the 'latest' symlink in the regression output root."""
        parent_dir = run_root.parent
        latest_link = parent_dir / "latest"
        try:
            if latest_link.is_symlink():
                latest_link.unlink()
            elif latest_link.exists():
                # Preserve legacy real directories instead of failing the whole lane.
                return
            latest_link.symlink_to(run_root.name)
        except OSError:
            pass

    def _build_flow_regime_summary(
        self, fixture_results: list[SimpleGeometryRegressionFixtureResult]
    ) -> dict[str, dict[str, int]]:
        """Compute per-flow-regime pass/fail counts for the report metadata."""
        summary: dict[str, dict[str, int]] = {}
        for regime in ("internal_flow", "external_flow"):
            results = [
                f for f in fixture_results if f.metadata.get("flow_regime") == regime
            ]
            summary[regime] = {
                "total": len(results),
                "passed": sum(1 for f in results if f.success),
                "failed": sum(1 for f in results if not f.success),
            }
        return summary

    def _print_console_summary(self, report: SimpleGeometryRegressionReport) -> None:
        """Print a human-readable summary to stderr so stdout stays clean for JSON."""
        import sys

        sep = "=" * 60
        lines = [
            "",
            sep,
            "SIMPLE-GEOMETRY REGRESSION LANE SUMMARY",
            sep,
            f"  Report:   {report.report_path}",
            f"  Output:   {report.output_root}",
            f"  Producer: {report.producer_repo_root}",
            f"  Consumer: {report.consumer_repo_root}",
            "",
            f"  Fixtures: {report.passed_fixtures}/{report.total_fixtures} passed",
            f"  Mesh profile: {report.metadata.get('mesh_profile', BASELINE_MESH_PROFILE)}",
        ]

        def _fixture_lines(
            fixtures: list[SimpleGeometryRegressionFixtureResult], regime_label: str
        ) -> list[str]:
            out: list[str] = []
            regime_summary = {
                "internal_flow": "internal-flow",
                "external_flow": "external-flow",
            }.get(regime_label, regime_label)
            passed = sum(1 for f in fixtures if f.success)
            out.append(f"  [{regime_label}] {regime_summary} ({passed}/{len(fixtures)} passed)")
            for fixture in fixtures:
                status = "PASS" if fixture.success else "FAIL"
                outer = fixture.metadata.get("outer_domain_owner")
                tag = f" [{outer}]" if outer else ""
                out.append(f"    [{status}]{tag} {fixture.fixture_name}")
                if not fixture.success and fixture.error_message:
                    out.append(f"         Error: {fixture.error_message}")
                elif not fixture.success:
                    checks = []
                    if not fixture.preflight_passed:
                        checks.append("preflight")
                    if not fixture.mesh_validation_passed:
                        checks.append("mesh")
                    if not fixture.numerics_can_proceed:
                        checks.append("numerics")
                    if not fixture.physics_can_proceed:
                        checks.append("physics")
                    if not fixture.solver_success:
                        checks.append("solver")
                    if checks:
                        out.append(f"         Failed: {', '.join(checks)}")
            return out

        internal = [
            f for f in report.fixtures if f.metadata.get("flow_regime") == "internal_flow"
        ]
        external = [
            f for f in report.fixtures if f.metadata.get("flow_regime") == "external_flow"
        ]
        if internal:
            lines.extend(_fixture_lines(internal, "internal_flow"))
        if external:
            lines.extend(_fixture_lines(external, "external_flow"))

        if report.warnings:
            lines.append("")
            lines.append("  Warnings:")
            for warning in report.warnings:
                lines.append(f"    - {warning}")
        lines.append(sep)
        lines.append("")
        sys.stderr.write("\n".join(lines) + "\n")

    def _run_fixture_service(
        self,
        *,
        fixture_name: str,
        bundle_dir: Path,
        fixture_dir: Path,
    ) -> SimpleGeometryMVPReport:
        fixture = self._get_fixture_definition(fixture_name)
        self._reset_fixture_db(fixture_name=fixture_name, fixture_dir=fixture_dir)
        service = fixture.service_class(
            repo_root=self.repo_root,
            container_name=self.container_name,
        )
        return service.run(
            bundle_path=bundle_dir,
            db_path=fixture_dir / f"{fixture_name}.db",
        )

    def _reset_fixture_db(self, *, fixture_name: str, fixture_dir: Path) -> None:
        """Remove per-fixture SQLite DB so a rerun with the same output_root starts clean."""
        db_path = fixture_dir / f"{fixture_name}.db"
        if db_path.exists():
            try:
                db_path.unlink()
            except OSError:
                pass

    def _reset_bundle_dir(self, *, output_dir: Path) -> None:
        """Remove and recreate bundle output directory for clean export.

        The producer export script writes into the given output_dir without
        cleaning first.  Removing the directory before calling the script
        prevents stale JSON files from a previous run from contaminating the
        current run's bundle.
        """
        import shutil

        if output_dir.exists():
            try:
                shutil.rmtree(output_dir)
            except OSError:
                pass
        output_dir.mkdir(parents=True, exist_ok=True)

    def _export_bundle(self, *, fixture_name: str, output_dir: Path) -> dict[str, object]:
        script_path = self.producer_repo_root / "scripts" / "export_simple_geometry_bundle.py"
        if not script_path.exists():
            raise FileNotFoundError(f"Producer export script not found: {script_path}")

        self._reset_bundle_dir(output_dir=output_dir)
        command = [
            sys.executable,
            str(script_path),
            "--fixture-name",
            fixture_name,
            "--output-dir",
            str(output_dir),
        ]
        completed = subprocess.run(
            command,
            cwd=str(self.producer_repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "Bundle export failed for "
                f"{fixture_name}: {completed.stderr.strip() or completed.stdout.strip()}"
            )
        stdout = completed.stdout.strip()
        return json.loads(stdout) if stdout else {}

    def _apply_mesh_profile_overlay(
        self,
        *,
        fixture_name: str,
        bundle_dir: Path,
        mesh_profile: str,
    ) -> None:
        if mesh_profile == BASELINE_MESH_PROFILE:
            return
        if mesh_profile != DEMO_GRADE_MESH_PROFILE:
            raise ValueError(f"Unsupported mesh profile: {mesh_profile}")

        overrides = DEMO_MESH_PROFILE_OVERRIDES.get(fixture_name)
        if overrides is None:
            raise KeyError(f"No demo mesh overrides registered for fixture '{fixture_name}'")

        mesh_strategy_path = bundle_dir / "mesh_strategy.json"
        payload = json.loads(mesh_strategy_path.read_text(encoding="utf-8"))
        payload["global_strategy"] = overrides["global_strategy"]
        payload["assumptions"] = list(dict.fromkeys([*payload.get("assumptions", []), *overrides["assumptions"]]))

        metadata = payload.setdefault("metadata", {})
        simple_geometry = metadata.setdefault("simple_geometry", {})
        block_mesh = simple_geometry.setdefault("block_mesh", {})
        block_mesh.update(overrides["block_mesh"])

        metadata["demo_mesh_profile"] = mesh_profile
        metadata["demo_mesh_role"] = "stage_visibility_only"
        metadata["demo_mesh_overlay_applied"] = True
        metadata["runtime_overlay"] = {
            "applied_by": "simple_geometry_regression_lane",
            "mesh_profile": mesh_profile,
            "overlay_role": "demo_stage_visibility",
            "note": "Runtime-owned replay overlay for clearer demo figures. Not part of the canonical upstream bundle contract.",
        }
        mesh_strategy_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _build_success_result(
        self,
        *,
        fixture_name: str,
        bundle_dir: Path,
        bundle_files_present: dict[str, bool],
        report: SimpleGeometryMVPReport,
        export_summary: dict[str, object],
        mesh_profile: str,
    ) -> SimpleGeometryRegressionFixtureResult:
        intake_report_path = report.planning_artifacts.get("geometry_intake_report")
        case_generation_report_path = report.planning_artifacts.get("case_generation_report")
        demo_report_path = report.report_path
        generated_case_path = report.generated_case_path
        qa_summary = report.qa_summary

        intake_succeeded = bool(intake_report_path and Path(intake_report_path).exists())
        case_generation_succeeded = bool(
            case_generation_report_path
            and Path(case_generation_report_path).exists()
            and generated_case_path
            and Path(generated_case_path).exists()
        )
        demo_report_exists = bool(demo_report_path and Path(demo_report_path).exists())
        preflight_passed = bool(qa_summary.get("preflight_passed"))
        mesh_validation_passed = bool(qa_summary.get("mesh_validation_passed"))
        numerics_can_proceed = bool(qa_summary.get("numerics_can_proceed"))
        physics_can_proceed = bool(qa_summary.get("physics_can_proceed"))
        solver_success = bool(report.solver.get("success"))
        external_flow_fixtures = self.EXTERNAL_FLOW_FIXTURES
        success = all(
            [
                all(bundle_files_present.values()),
                intake_succeeded,
                case_generation_succeeded,
                demo_report_exists,
                preflight_passed,
                mesh_validation_passed,
                numerics_can_proceed,
                physics_can_proceed,
                solver_success,
            ]
        )

        return SimpleGeometryRegressionFixtureResult(
            fixture_name=fixture_name,
            bundle_path=str(bundle_dir),
            bundle_files_present=bundle_files_present,
            bundle_files_complete=all(bundle_files_present.values()),
            intake_report_path=intake_report_path,
            intake_succeeded=intake_succeeded,
            case_generation_report_path=case_generation_report_path,
            case_generation_succeeded=case_generation_succeeded,
            generated_case_path=generated_case_path,
            demo_report_path=demo_report_path,
            demo_report_exists=demo_report_exists,
            preflight_passed=preflight_passed,
            mesh_validation_passed=mesh_validation_passed,
            numerics_can_proceed=numerics_can_proceed,
            physics_can_proceed=physics_can_proceed,
            solver_success=solver_success,
            success=success,
            warnings=list(dict.fromkeys(report.warnings)),
            metadata={
                "export_summary": export_summary,
                "report_fixture_name": report.fixture_name,
                "mesh_profile": mesh_profile,
                "flow_regime": (
                    "external_flow"
                    if fixture_name in external_flow_fixtures
                    else "internal_flow"
                ),
                "outer_domain_owner": (
                    "runtime_harness"
                    if fixture_name in external_flow_fixtures
                    else None
                ),
            },
        )

    @staticmethod
    def _validate_mesh_profile(mesh_profile: str) -> None:
        if mesh_profile not in SUPPORTED_MESH_PROFILES:
            supported = ", ".join(sorted(SUPPORTED_MESH_PROFILES))
            raise ValueError(
                f"Unsupported mesh_profile '{mesh_profile}'. Supported values: {supported}"
            )

    @staticmethod
    def _collect_bundle_file_presence(bundle_dir: Path) -> dict[str, bool]:
        return {name: (bundle_dir / name).exists() for name in REQUIRED_BUNDLE_FILES}

    @classmethod
    def _get_fixture_definition(cls, fixture_name: str) -> RegressionFixtureDefinition:
        try:
            return cls.FIXTURE_REGISTRY[fixture_name]
        except KeyError as exc:
            known = ", ".join(sorted(cls.FIXTURE_REGISTRY))
            raise KeyError(
                f"Unknown regression fixture '{fixture_name}'. Known fixtures: {known}"
            ) from exc

    def _default_output_root(self, started_at: datetime, mesh_profile: str) -> Path:
        timestamp = started_at.strftime("%Y%m%d_%H%M%S")
        if mesh_profile == DEMO_GRADE_MESH_PROFILE:
            return self.repo_root / "workspace" / "simple_geometry_regression" / "demo_mesh" / timestamp
        return self.repo_root / "workspace" / "simple_geometry_regression" / timestamp

    @staticmethod
    def _resolve_producer_repo_root(producer_repo_root: Path | None) -> Path:
        if producer_repo_root is not None:
            return Path(producer_repo_root).resolve()

        env_path = None
        if "AIRCRAFT_CAD_REPORT_ROOT" in os.environ:
            env_path = Path(os.environ["AIRCRAFT_CAD_REPORT_ROOT"]).expanduser()
            if env_path.exists():
                return env_path.resolve()

        desktop_default = Path.home() / "Desktop" / "aircraft-cad-report"
        if desktop_default.exists():
            return desktop_default.resolve()

        raise FileNotFoundError(
            "Could not resolve aircraft-cad-report repo root. Pass producer_repo_root "
            "explicitly or set AIRCRAFT_CAD_REPORT_ROOT."
        )
