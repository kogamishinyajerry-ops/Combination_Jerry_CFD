#!/usr/bin/env python3
"""Build a benchmark-only Armaly 1983 Re=100 numeric comparison layer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
ROOT = SCRIPT_PATH.parents[1]

import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import generate_demo_visual_assets as demo_assets  # noqa: E402


ASSET_DIR = ROOT / "docs" / "demo_assets" / "generated"
ARMALY_REFERENCE_URL = "https://courses.washington.edu/me431/handouts/armaly-jfm-83.pdf"
ARMALY_CITATION = (
    "B. F. Armaly, F. Durst, J. C. F. Pereira, B. Schonung (1983), "
    "Experimental and theoretical investigation of backward-facing step flow, "
    "Journal of Fluid Mechanics 127, 473-496."
)
FIGURE_15_STATIONS_X_OVER_H = [
    0.0,
    2.55,
    3.06,
    3.57,
    4.18,
    4.80,
    5.41,
    6.12,
    7.76,
    12.04,
    16.33,
    20.92,
    30.31,
    44.90,
]
FIGURE_14_RE100_X_R_OVER_H = 3.006
FIGURE_14_RE100_X_R_OVER_H_UNCERTAINTY = 0.10


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build Armaly 1983 Re=100 numeric comparison artifacts for the BFS benchmark case.",
    )
    parser.add_argument(
        "--summary-path",
        default=str(ASSET_DIR / "bfs_benchmark_case_summary.json"),
        help="Path to bfs_benchmark_case_summary.json",
    )
    parser.add_argument(
        "--comparison-input-path",
        default=str(ASSET_DIR / "bfs_benchmark_comparison_input.json"),
        help="Path to bfs_benchmark_comparison_input.json",
    )
    parser.add_argument(
        "--output-dir",
        default=str(ASSET_DIR),
        help="Output directory for generated benchmark comparison artifacts.",
    )
    return parser


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/SFNS.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/SFNS.ttf",
        ]
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_case_asset_source(report_path: Path) -> demo_assets.CaseAssetSource:
    report = demo_assets.load_json(report_path)
    case_dir = Path(report["generated_case_path"])
    time_dirs = demo_assets.numeric_time_dirs(case_dir)
    if not time_dirs:
        raise FileNotFoundError(f"No numeric time directories found in {case_dir}")
    return demo_assets.CaseAssetSource(
        fixture_name=report["fixture_name"],
        flow_regime="internal",
        outer_domain_owner=None,
        demo_report_path=report_path,
        case_dir=case_dir,
        checkmesh_log=Path(report["runtime_artifacts"]["checkmesh_log"]),
        solver_log=Path(report["runtime_artifacts"]["solver_log"]),
        residuals_path=case_dir / "postProcessing" / "residuals" / "0" / "residuals.dat",
        final_time_dir=time_dirs[-1],
    )


def extract_current_armaly_station_profiles(summary: dict[str, Any]) -> dict[str, Any]:
    report_path = Path(summary["report_path"])
    report = demo_assets.load_json(report_path)
    bundle_path = Path(summary["bundle_path"])
    source = build_case_asset_source(report_path)
    geometry = demo_assets.load_json(bundle_path / "geometry_semantics.json")
    case_plan = demo_assets.load_json(Path(report["planning_artifacts"]["case_plan"]))

    simple_geometry = geometry.get("metadata", {}).get("simple_geometry", {})
    step_height = float(simple_geometry["step_height_m"])
    step_x = float(simple_geometry["upstream_length_m"])
    inlet_velocity = next(
        (
            float(item.get("value"))
            for item in case_plan.get("boundary_conditions", [])
            if item.get("patch_name") == "inlet" and item.get("field_name") == "U"
        ),
        0.0,
    )

    raw_profiles = demo_assets.extract_bfs_velocity_profiles(
        source,
        step_x=step_x,
        step_height=step_height,
        inlet_velocity=inlet_velocity,
        x_over_h_targets=FIGURE_15_STATIONS_X_OVER_H,
    )

    aligned_profiles: list[dict[str, Any]] = []
    for profile in raw_profiles:
        target = float(profile["x_over_h_target"])
        actual = float(profile["x_over_h_actual"])
        delta = actual - target
        if target == 0.0:
            alignment_status = "step_plane_proxy"
            alignment_note = (
                "The paper includes a station at x/S=0.0. The current OpenFOAM field can only sample the nearest "
                "downstream cell-centre column, so this row is a step-plane proxy rather than an exact plane sample."
            )
        elif abs(delta) <= 0.25:
            alignment_status = "near_exact_station"
            alignment_note = "Current benchmark case is sampled at a station that is within 0.25h of the Armaly figure label."
        else:
            alignment_status = "offset_station"
            alignment_note = "Current extracted station is materially offset from the Armaly figure label and should not be treated as an exact overlay."
        aligned_profiles.append(
            {
                "x_over_h_target": target,
                "x_over_h_actual": actual,
                "x_over_h_delta": delta,
                "alignment_status": alignment_status,
                "alignment_note": alignment_note,
                "profile": profile,
            }
        )
    return {
        "status": "extracted",
        "reference_station_count": len(FIGURE_15_STATIONS_X_OVER_H),
        "aligned_profile_count": len(aligned_profiles),
        "stations": FIGURE_15_STATIONS_X_OVER_H,
        "profiles": aligned_profiles,
    }


def build_reference_payload(summary: dict[str, Any], comparison_input: dict[str, Any]) -> dict[str, Any]:
    return {
        "reference_id": "armaly_1983_re100",
        "fixture_name": summary["fixture_name"],
        "case_role": "benchmark_case",
        "citation": ARMALY_CITATION,
        "reference_url": ARMALY_REFERENCE_URL,
        "reference_scope": {
            "regime": "laminar",
            "target_re_h": 100.0,
            "expansion_ratio": summary["current_case_definition"]["expansion_ratio"],
            "step_height_symbol_note": "The paper uses S for step height; this comparison maps S directly to the current case h.",
            "comparison_role": "paper_aligned_numeric_reference_layer",
        },
        "reference_entries": {
            "x_r_over_h": {
                "status": "real_digitized_primary_source",
                "metric_label": "Primary reattachment length x_r/h",
                "value": FIGURE_14_RE100_X_R_OVER_H,
                "estimated_uncertainty": FIGURE_14_RE100_X_R_OVER_H_UNCERTAINTY,
                "figure": "Figure 14",
                "printed_page": 490,
                "extraction_method": (
                    "Measured-series point digitized from the Armaly 1983 primary paper after rendering the PDF page at 200 dpi "
                    "and calibrating the plot axes to Re x 10^-2 (horizontal) and x3/S (vertical)."
                ),
                "digitization_details": {
                    "render_resolution_dpi": 200,
                    "digitized_point_pixel": {"x": 153.0, "y": 505.0},
                    "calibration_axes": {
                        "re_times_1e_minus_2": [0.0, 9.0],
                        "x3_over_s": [0.0, 14.0],
                    },
                    "note": "Digitized measured point at Re=100. Conservative uncertainty keeps this as a benchmark reference, not a sign-off metric.",
                },
            },
            "velocity_profile_stations": {
                "status": "real_primary_source_station_list",
                "figure": "Figure 15",
                "printed_page": 491,
                "station_symbol_note": "The paper labels stations as x/S. In this benchmark case S maps directly to h.",
                "stations_x_over_h": FIGURE_15_STATIONS_X_OVER_H,
                "curve_digitization_status": "digitization_pending",
                "extraction_method": (
                    "Station labels read directly from Figure 15 in the Armaly 1983 primary paper and visually verified against the rendered page."
                ),
            },
        },
        "source_notes": [
            "This reference layer only curates what is directly traceable in Armaly 1983 for Re=100.",
            "Numeric overlay curves for Figure 15 are intentionally left pending until they are digitized and quality-checked.",
        ],
        "closure_status": "partial_numeric_closure",
    }


def build_comparison_payload(
    summary: dict[str, Any],
    comparison_input: dict[str, Any],
    reference_payload: dict[str, Any],
    aligned_profiles: dict[str, Any],
) -> dict[str, Any]:
    current_xr = float(comparison_input["current_metrics"]["reattachment_proxy"]["x_r_over_h"])
    reference_xr = float(reference_payload["reference_entries"]["x_r_over_h"]["value"])
    delta = current_xr - reference_xr
    rel_delta = (delta / reference_xr) * 100.0 if reference_xr else None

    profile_alignment_rows: list[dict[str, Any]] = []
    for item in aligned_profiles["profiles"]:
        profile_alignment_rows.append(
            {
                "x_over_h_reference": item["x_over_h_target"],
                "x_over_h_current_actual": item["x_over_h_actual"],
                "x_over_h_delta": item["x_over_h_delta"],
                "alignment_status": item["alignment_status"],
                "alignment_note": item["alignment_note"],
            }
        )

    near_exact_count = sum(1 for item in aligned_profiles["profiles"] if item["alignment_status"] == "near_exact_station")
    return {
        "fixture_name": summary["fixture_name"],
        "case_role": "benchmark_case",
        "comparison_target": "armaly_1983_re100",
        "comparison_status": "partial_numeric_closure",
        "current_case_summary": {
            "re_h": comparison_input["current_metrics"]["re_h"],
            "expansion_ratio": summary["current_case_definition"]["expansion_ratio"],
            "mass_imbalance_ratio": comparison_input["current_metrics"]["mass_balance"]["mass_imbalance_ratio"],
            "physics_can_proceed": comparison_input["current_metrics"]["physics_can_proceed"],
            "numerics_convergence_hint": comparison_input["current_metrics"]["numerics_convergence_hint"],
        },
        "x_r_over_h_comparison": {
            "current": {
                "value": current_xr,
                "status": "real_current_proxy",
                "method": comparison_input["current_metrics"]["reattachment_proxy"]["method"],
                "honesty_note": comparison_input["current_metrics"]["reattachment_proxy"]["honesty_note"],
            },
            "reference": reference_payload["reference_entries"]["x_r_over_h"],
            "comparison": {
                "delta_current_minus_reference": delta,
                "relative_delta_percent": rel_delta,
                "status": "real_numeric_reference_vs_proxy_current",
                "note": (
                    "Current benchmark case can now be compared against a real Armaly Re=100 numeric anchor, "
                    "but the current x_r/h remains a near-wall proxy rather than a formal wall-shear-zero extraction."
                ),
            },
        },
        "velocity_profile_comparison": {
            "current_reference_station_sampling": aligned_profiles,
            "reference_station_list": reference_payload["reference_entries"]["velocity_profile_stations"],
            "alignment_rows": profile_alignment_rows,
            "alignment_summary": {
                "near_exact_station_count": near_exact_count,
                "step_plane_proxy_count": sum(
                    1 for item in aligned_profiles["profiles"] if item["alignment_status"] == "step_plane_proxy"
                ),
                "curve_overlay_status": "digitization_pending",
                "note": (
                    "Current benchmark case is now sampled at the Armaly Figure 15 station list, but the paper's U(y) curves "
                    "are not yet digitized into numeric overlays."
                ),
            },
        },
        "source_traceability": {
            "primary_paper_url": ARMALY_REFERENCE_URL,
            "reference_artifact_role": "benchmark_only_numeric_comparison",
            "demo_case_unchanged": True,
        },
        "honesty_boundary": {
            "formal_validation_complete": False,
            "high_fidelity_signoff_complete": False,
            "note": (
                "This layer upgrades the benchmark case from paper-aligned geometry to paper-linked numeric comparison, "
                "but it is still only a partial numeric closure because the literature profile curves are not yet digitized "
                "and the current reattachment metric is a proxy."
            ),
        },
    }


def render_benchmark_validation_board(comparison: dict[str, Any], output_path: Path) -> None:
    width, height = 1800, 1180
    image = Image.new("RGB", (width, height), "#07111F")
    draw = ImageDraw.Draw(image)

    title_font = load_font(52, bold=True)
    section_font = load_font(28, bold=True)
    body_font = load_font(22)
    small_font = load_font(18)
    mono_font = load_font(20)

    draw.rectangle((0, 0, width, 130), fill="#0F172A")
    draw.text((56, 34), "Backward-Facing Step Benchmark | Armaly 1983 Re=100", font=title_font, fill="#F8FAFC")
    draw.text(
        (58, 92),
        "Benchmark case only. Separate from the live-demo backward_facing_step case. Partial numeric closure, not full validation sign-off.",
        font=body_font,
        fill="#93C5FD",
    )

    panels = {
        "current": (48, 160, 560, 820),
        "reference": (644, 160, 1156, 820),
        "comparison": (1240, 160, 1752, 820),
        "footer": (48, 860, 1752, 1120),
    }
    for box in panels.values():
        draw.rounded_rectangle(box, radius=26, fill="#0F172A", outline="#1E293B", width=2)

    def multiline(box: tuple[int, int, int, int], title: str, lines: list[str]) -> None:
        draw.text((box[0] + 28, box[1] + 22), title, font=section_font, fill="#F8FAFC")
        y = box[1] + 78
        max_width = box[2] - box[0] - 56
        for line in lines:
            wrapped = wrap_text(draw, line, body_font, max_width)
            draw.multiline_text((box[0] + 28, y), wrapped, font=body_font, fill="#CBD5E1", spacing=8)
            y += 34 * (wrapped.count("\n") + 1) + 12

    xr = comparison["x_r_over_h_comparison"]
    vel = comparison["velocity_profile_comparison"]
    current = comparison["current_case_summary"]

    multiline(
        panels["current"],
        "Current Benchmark Case",
        [
            f"Case ID: {comparison['fixture_name']}",
            f"Re_h = {current['re_h']:.0f}",
            f"Expansion ratio = {current['expansion_ratio']:.4f}",
            f"Current x_r/h proxy = {xr['current']['value']:.3f}",
            f"Mass imbalance ratio = {current['mass_imbalance_ratio']:.3e}",
            f"Numerics hint = {current['numerics_convergence_hint']}",
            "Current profile extraction is now sampled on the Armaly Figure 15 station list.",
        ],
    )
    multiline(
        panels["reference"],
        "Armaly 1983 Re=100 Reference",
        [
            f"Primary paper: Armaly et al. 1983",
            f"Figure 14 measured x_r/h = {xr['reference']['value']:.3f} ± {xr['reference']['estimated_uncertainty']:.2f}",
            "Figure 15 station list is real and explicit in the paper.",
            "Reference stations x/h:",
            ", ".join(f"{value:.2f}" for value in FIGURE_15_STATIONS_X_OVER_H),
            "Curve point digitization remains pending.",
        ],
    )
    multiline(
        panels["comparison"],
        "Comparison Status",
        [
            f"Delta x_r/h = {xr['comparison']['delta_current_minus_reference']:+.3f}",
            f"Relative delta = {xr['comparison']['relative_delta_percent']:+.1f}%",
            f"Near-exact station samples = {vel['alignment_summary']['near_exact_station_count']}/14",
            f"Step-plane proxy rows = {vel['alignment_summary']['step_plane_proxy_count']}",
            "Status = partial_numeric_closure",
            "Interpretation: numeric benchmark comparison has started to land, but profile overlays are still pending digitization.",
        ],
    )

    footer_lines = [
        "Honesty boundary",
        "1. The reference x_r/h is real and traceable, but digitized from Figure 14 rather than taken from an in-paper numeric table.",
        "2. The current x_r/h is still a near-wall proxy, not a formal wall-shear-zero post-process.",
        "3. Figure 15 station labels are real; full U(y) overlay curves remain digitization_pending.",
        "4. This board strengthens benchmark credibility for backward_facing_step_benchmark only. It does not replace the live-demo BFS case.",
    ]
    draw.text((panels["footer"][0] + 28, panels["footer"][1] + 22), footer_lines[0], font=section_font, fill="#F8FAFC")
    y = panels["footer"][1] + 76
    for line in footer_lines[1:]:
        wrapped = wrap_text(draw, line, body_font, panels["footer"][2] - panels["footer"][0] - 56)
        draw.multiline_text((panels["footer"][0] + 28, y), wrapped, font=body_font, fill="#CBD5E1", spacing=8)
        y += 34 * (wrapped.count("\n") + 1) + 10

    draw.text((width - 560, height - 52), ARMALY_REFERENCE_URL, font=mono_font, fill="#64748B")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> str:
    words = text.split()
    if not words:
        return ""
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        width = draw.textbbox((0, 0), trial, font=font)[2]
        if width <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return "\n".join(lines)


def update_comparison_input(
    comparison_input: dict[str, Any],
    reference_payload: dict[str, Any],
    comparison_payload: dict[str, Any],
    aligned_profiles: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    comparison_input["numeric_comparison_layer_status"] = "partial_numeric_closure"
    comparison_input.setdefault("current_metrics", {})["armaly_re100_profile_stations"] = aligned_profiles
    comparison_input["reference_slots"] = {
        "x_r_over_h": {
            "status": "real_digitized_primary_source",
            "value": reference_payload["reference_entries"]["x_r_over_h"]["value"],
            "estimated_uncertainty": reference_payload["reference_entries"]["x_r_over_h"]["estimated_uncertainty"],
            "figure": "Figure 14",
            "source_note": "Measured Re=100 x_r/h digitized from the Armaly 1983 primary paper.",
        },
        "velocity_profiles": {
            "status": "partial_numeric_closure",
            "reference_station_count": len(FIGURE_15_STATIONS_X_OVER_H),
            "stations_x_over_h": FIGURE_15_STATIONS_X_OVER_H,
            "curve_overlay_status": "digitization_pending",
            "source_note": "Figure 15 station list is real and current profiles are now sampled at those stations, but paper curve points are not yet digitized.",
        },
    }
    comparison_input["armaly_re100_numeric_layer"] = {
        "reference_artifact_path": str(output_dir / "bfs_armaly_re100_reference.json"),
        "comparison_artifact_path": str(output_dir / "bfs_armaly_re100_comparison.json"),
        "board_artifact_path": str(output_dir / "bfs_benchmark_validation_board.png"),
        "comparison_status": comparison_payload["comparison_status"],
    }
    comparison_input["honesty_boundary"]["note"] = (
        "This benchmark case now has a real Armaly 1983 Re=100 numeric layer for x_r/h and profile-station alignment, "
        "but it still does not complete literature curve digitization, formal wall-shear reattachment extraction, or high-fidelity sign-off."
    )
    return comparison_input


def update_summary(summary: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    summary["numeric_comparison_layer_status"] = "partial_numeric_closure"
    summary["numeric_comparison_artifacts"] = {
        "reference_artifact_path": str(output_dir / "bfs_armaly_re100_reference.json"),
        "comparison_artifact_path": str(output_dir / "bfs_armaly_re100_comparison.json"),
        "board_artifact_path": str(output_dir / "bfs_benchmark_validation_board.png"),
    }
    return summary


def update_manifest(output_dir: Path) -> None:
    manifest_path = output_dir / "demo_asset_manifest.json"
    if not manifest_path.exists():
        return
    manifest = load_json(manifest_path)
    generated_assets = manifest.setdefault("generated_assets", {})
    generated_assets["bfs_armaly_re100_reference_json"] = str(output_dir / "bfs_armaly_re100_reference.json")
    generated_assets["bfs_armaly_re100_comparison_json"] = str(output_dir / "bfs_armaly_re100_comparison.json")
    generated_assets["bfs_benchmark_validation_board_png"] = str(output_dir / "bfs_benchmark_validation_board.png")
    write_json(manifest_path, manifest)


def main() -> int:
    args = _build_parser().parse_args()
    summary_path = Path(args.summary_path).expanduser().resolve()
    comparison_input_path = Path(args.comparison_input_path).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = load_json(summary_path)
    comparison_input = load_json(comparison_input_path)
    aligned_profiles = extract_current_armaly_station_profiles(summary)
    reference_payload = build_reference_payload(summary, comparison_input)
    comparison_payload = build_comparison_payload(summary, comparison_input, reference_payload, aligned_profiles)

    reference_path = output_dir / "bfs_armaly_re100_reference.json"
    comparison_path = output_dir / "bfs_armaly_re100_comparison.json"
    board_path = output_dir / "bfs_benchmark_validation_board.png"

    write_json(reference_path, reference_payload)
    write_json(comparison_path, comparison_payload)
    render_benchmark_validation_board(comparison_payload, board_path)

    updated_comparison_input = update_comparison_input(
        comparison_input,
        reference_payload,
        comparison_payload,
        aligned_profiles,
        output_dir,
    )
    updated_summary = update_summary(summary, output_dir)
    write_json(comparison_input_path, updated_comparison_input)
    write_json(summary_path, updated_summary)
    update_manifest(output_dir)

    print(
        json.dumps(
            {
                "reference_artifact_path": str(reference_path),
                "comparison_artifact_path": str(comparison_path),
                "board_artifact_path": str(board_path),
                "comparison_status": comparison_payload["comparison_status"],
                "real_reference_entries": [
                    "x_r_over_h (Figure 14 measured point, digitized)",
                    "velocity_profile_stations_x_over_h (Figure 15 station list)",
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
