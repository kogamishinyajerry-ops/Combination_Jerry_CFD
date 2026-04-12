#!/usr/bin/env python3
"""Run the paper-aligned backward-facing-step benchmark case end-to-end."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.benchmark.comparison import BenchmarkSuite  # noqa: E402
from scripts import generate_demo_visual_assets as demo_assets  # noqa: E402
from services.simple_geometry import BackwardFacingStepBenchmarkMVPService  # noqa: E402


FIXTURE_NAME = "backward_facing_step_benchmark"
DOCS_ASSET_DIR = REPO_ROOT / "docs" / "demo_assets" / "generated"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the paper-aligned backward-facing-step benchmark case.",
    )
    parser.add_argument(
        "--producer-repo-root",
        default=str(Path.home() / "Desktop" / "aircraft-cad-report"),
        help="Path to aircraft-cad-report.",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Run output root. Defaults to workspace/simple_geometry_benchmarks/<timestamp>/.",
    )
    parser.add_argument(
        "--container-name",
        default="cfd-openfoam",
        help="OpenFOAM Docker container name.",
    )
    return parser


def _default_output_root() -> Path:
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return REPO_ROOT / "workspace" / "simple_geometry_benchmarks" / timestamp


def _export_bundle(producer_repo_root: Path, output_dir: Path) -> dict[str, object]:
    script_path = producer_repo_root / "scripts" / "export_simple_geometry_bundle.py"
    completed = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--fixture-name",
            FIXTURE_NAME,
            "--output-dir",
            str(output_dir),
        ],
        cwd=str(producer_repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Bundle export failed: {completed.stderr.strip() or completed.stdout.strip()}"
        )
    return json.loads(completed.stdout)


def _build_case_asset_source(report_path: Path) -> demo_assets.CaseAssetSource:
    report = demo_assets.load_json(report_path)
    case_dir = Path(report["generated_case_path"])
    time_dirs = demo_assets.numeric_time_dirs(case_dir)
    if not time_dirs:
        raise FileNotFoundError(f"No numeric time directories found in {case_dir}")
    final_time_dir = time_dirs[-1]
    return demo_assets.CaseAssetSource(
        fixture_name=report["fixture_name"],
        flow_regime="internal",
        outer_domain_owner=None,
        demo_report_path=report_path,
        case_dir=case_dir,
        checkmesh_log=Path(report["runtime_artifacts"]["checkmesh_log"]),
        solver_log=Path(report["runtime_artifacts"]["solver_log"]),
        residuals_path=case_dir / "postProcessing" / "residuals" / "0" / "residuals.dat",
        final_time_dir=final_time_dir,
    )


def _compute_benchmark_payloads(report_path: Path) -> tuple[dict[str, object], dict[str, object]]:
    report = demo_assets.load_json(report_path)
    source = _build_case_asset_source(report_path)
    geometry = demo_assets.load_json(Path(report["bundle_path"]) / "geometry_semantics.json")
    case_plan = demo_assets.load_json(Path(report["planning_artifacts"]["case_plan"]))
    mesh_report = demo_assets.load_json(Path(report["runtime_artifacts"]["mesh_validation_report"]))
    numerics_report = demo_assets.load_json(Path(report["runtime_artifacts"]["numerics_validation_report"]))
    physics_report = demo_assets.load_json(Path(report["runtime_artifacts"]["physics_validation_report"]))
    benchmark = BenchmarkSuite().get_benchmark("backward_facing_step_armaly_1983_re100")
    if benchmark is None:
        raise RuntimeError("Benchmark metadata 'backward_facing_step_armaly_1983_re100' not found")

    simple_geometry = geometry.get("metadata", {}).get("simple_geometry", {})
    benchmark_alignment = simple_geometry.get("benchmark_alignment", {})
    step_height = float(simple_geometry["step_height_m"])
    inlet_height = float(simple_geometry["inlet_channel_height_m"])
    total_height = float(simple_geometry["total_channel_height_m"])
    inlet_velocity = next(
        (
            float(item.get("value"))
            for item in case_plan.get("boundary_conditions", [])
            if item.get("patch_name") == "inlet" and item.get("field_name") == "U"
        ),
        0.0,
    )
    density = float(case_plan.get("physical_properties", {}).get("density", 1.225))
    nu = float(case_plan.get("physical_properties", {}).get("kinematic_viscosity", 1.5e-5))
    re_h = inlet_velocity * step_height / nu
    phi_path = source.final_time_dir / "phi"
    inlet_phi = demo_assets.parse_openfoam_boundary_scalar_values(phi_path, "inlet")
    outlet_phi = demo_assets.parse_openfoam_boundary_scalar_values(phi_path, "outlet")
    inlet_flow = abs(float(inlet_phi.sum()))
    outlet_flow = abs(float(outlet_phi.sum()))
    imbalance = abs(inlet_flow - outlet_flow) / max(inlet_flow, 1e-12)
    reattachment = demo_assets.estimate_bfs_reattachment(
        source,
        step_x=float(simple_geometry["upstream_length_m"]),
        step_height=step_height,
    )
    profiles = demo_assets.extract_bfs_velocity_profiles(
        source,
        step_x=float(simple_geometry["upstream_length_m"]),
        step_height=step_height,
        inlet_velocity=inlet_velocity,
    )

    summary = {
        "fixture_name": FIXTURE_NAME,
        "case_role": "benchmark_case",
        "report_path": str(report_path),
        "bundle_path": report["bundle_path"],
        "generated_case_path": report["generated_case_path"],
        "benchmark_reference": {
            "benchmark_id": "backward_facing_step_armaly_1983_re100",
            "citation": benchmark.name,
            "description": benchmark.description,
            "reference_url": benchmark.reference_url,
            "metadata": benchmark.metadata,
        },
        "alignment": benchmark_alignment,
        "current_case_definition": {
            "solver": report["solver"]["solver_name"],
            "turbulence_model": case_plan.get("turbulence_model"),
            "inlet_velocity_m_s": inlet_velocity,
            "kinematic_viscosity_m2_s": nu,
            "density_kg_m3": density,
            "step_height_m": step_height,
            "inlet_channel_height_m": inlet_height,
            "total_channel_height_m": total_height,
            "expansion_ratio": total_height / inlet_height,
            "upstream_length_m": float(simple_geometry["upstream_length_m"]),
            "downstream_length_m": float(simple_geometry["downstream_length_m"]),
            "spanwise_width_m": float(simple_geometry["spanwise_width_m"]),
            "re_h": re_h,
        },
        "mesh_solver_qa": {
            "mesh_validation_report": report["runtime_artifacts"]["mesh_validation_report"],
            "numerics_validation_report": report["runtime_artifacts"]["numerics_validation_report"],
            "physics_validation_report": report["runtime_artifacts"]["physics_validation_report"],
            "checkmesh_log": report["runtime_artifacts"]["checkmesh_log"],
            "solver_log": report["runtime_artifacts"]["solver_log"],
            "qa_summary": report["qa_summary"],
            "mesh_cells": mesh_report.get("metrics", {}).get("n_cells"),
            "mass_imbalance_ratio": imbalance,
        },
    }

    comparison_input = {
        "fixture_name": FIXTURE_NAME,
        "case_role": "benchmark_case",
        "benchmark_reference": summary["benchmark_reference"],
        "alignment": benchmark_alignment,
        "current_metrics": {
            "re_h": re_h,
            "mass_balance": {
                "volumetric_flow_in_m3_s": inlet_flow,
                "volumetric_flow_out_m3_s": outlet_flow,
                "mass_imbalance_ratio": imbalance,
            },
            "reattachment_proxy": reattachment,
            "velocity_profiles": profiles,
            "mesh_cells": mesh_report.get("metrics", {}).get("n_cells"),
            "mesh_max_aspect_ratio": mesh_report.get("metrics", {}).get("max_aspect_ratio"),
            "mesh_max_non_orthogonality": mesh_report.get("metrics", {}).get("max_non_orthogonality"),
            "numerics_convergence_hint": numerics_report.get("convergence_metrics", {}).get("convergence_hint"),
            "physics_can_proceed": physics_report.get("can_proceed"),
        },
        "reference_slots": {
            "x_r_over_h": {
                "status": "pending_curated_numeric_reference",
                "source_note": "Armaly et al. 1983 is now geometry- and Reynolds-aligned, but curated x_r/h literature value is not filled in this round.",
            },
            "velocity_profiles": {
                "status": "pending_curated_profile_digitization",
                "source_note": "Current profiles are extracted from the new benchmark case, but paper-matched profile stations and digitized reference curves are still pending.",
            },
        },
        "honesty_boundary": {
            "full_validation_closure": False,
            "note": "This paper-aligned case establishes a better validation anchor, but it still does not complete grid convergence, formal literature digitization, or high-fidelity sign-off.",
        },
    }
    return summary, comparison_input


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _publish_demo_assets(summary: dict[str, object], comparison_input: dict[str, object]) -> dict[str, str]:
    ensure = DOCS_ASSET_DIR
    ensure.mkdir(parents=True, exist_ok=True)
    summary_path = ensure / "bfs_benchmark_case_summary.json"
    comparison_path = ensure / "bfs_benchmark_comparison_input.json"
    _write_json(summary_path, summary)
    _write_json(comparison_path, comparison_input)
    return {
        "bfs_benchmark_case_summary": str(summary_path),
        "bfs_benchmark_comparison_input": str(comparison_path),
    }


def main() -> int:
    args = _build_parser().parse_args()
    producer_repo_root = Path(args.producer_repo_root).expanduser().resolve()
    output_root = Path(args.output_root).expanduser().resolve() if args.output_root else _default_output_root()
    output_root.mkdir(parents=True, exist_ok=True)
    bundle_dir = output_root / "bundle"

    export_summary = _export_bundle(producer_repo_root, bundle_dir)
    service = BackwardFacingStepBenchmarkMVPService(
        repo_root=REPO_ROOT,
        container_name=args.container_name,
    )
    report = service.run(
        bundle_path=bundle_dir,
        db_path=output_root / "backward_facing_step_benchmark.db",
    )

    summary, comparison_input = _compute_benchmark_payloads(Path(report.report_path))
    benchmark_asset_dir = output_root / "benchmark_assets"
    benchmark_asset_dir.mkdir(parents=True, exist_ok=True)
    run_summary_path = benchmark_asset_dir / "bfs_benchmark_case_summary.json"
    run_comparison_path = benchmark_asset_dir / "bfs_benchmark_comparison_input.json"
    _write_json(run_summary_path, summary)
    _write_json(run_comparison_path, comparison_input)
    published = _publish_demo_assets(summary, comparison_input)

    print(
        json.dumps(
            {
                "fixture_name": FIXTURE_NAME,
                "export_summary": export_summary,
                "demo_report_path": report.report_path,
                "benchmark_case_summary_path": str(run_summary_path),
                "benchmark_comparison_input_path": str(run_comparison_path),
                "published_demo_assets": published,
                "qa_summary": report.qa_summary,
                "alignment_status": summary["alignment"]["alignment_status"],
                "reattachment_status": comparison_input["current_metrics"]["reattachment_proxy"]["status"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
