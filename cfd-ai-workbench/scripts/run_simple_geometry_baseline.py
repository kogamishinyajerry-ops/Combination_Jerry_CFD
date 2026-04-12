#!/usr/bin/env python3
"""Dedicated CI/dev entry point for the canonical 6-fixture simple-geometry baseline.

This script runs the contract-stable baseline — all 6 fixtures must pass for the
run to be considered a successful baseline replay. Exit codes:

  0 - All 6 baseline fixtures passed
  1 - One or more baseline fixtures failed (or bundle export / execution error)

Usage:
  # Run with auto-detected producer repo
  python scripts/run_simple_geometry_baseline.py

  # Run with explicit producer repo
  python scripts/run_simple_geometry_baseline.py \\
      --producer-repo-root ~/Desktop/aircraft-cad-report

  # Run with custom output directory
  python scripts/run_simple_geometry_baseline.py \\
      --output-root /tmp/baseline-run

  # Run with custom Docker container
  python scripts/run_simple_geometry_baseline.py \\
      --container-name cfd-openfoam-dev

The baseline fixtures (in order):
  1. straight_pipe        (internal flow)
  2. elbow_duct           (internal flow)
  3. nozzle               (internal flow)
  4. backward_facing_step (internal flow)
  5. simple_bluff_body    (external flow, runtime_harness outer domain)
  6. simple_airfoil_extrusion (external flow, runtime_harness outer domain)

On success, baseline_info.json is written to the output directory alongside
the regression report, formally identifying this as a baseline replay.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.simple_geometry import SimpleGeometryRegressionLane  # noqa: E402


BASELINE_VERSION = "1.0"
BASELINE_FIXTURES = SimpleGeometryRegressionLane.BASELINE_FIXTURES


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the canonical 6-fixture simple-geometry regression baseline.",
        epilog="""\
The canonical baseline fixtures (internal flow):
  1. straight_pipe
  2. elbow_duct
  3. nozzle
  4. backward_facing_step

The canonical baseline fixtures (external flow):
  5. simple_bluff_body    (outer domain: runtime_harness)
  6. simple_airfoil_extrusion (outer domain: runtime_harness)

Exit codes:
  0 - All 6 baseline fixtures passed
  1 - One or more fixtures failed (or bundle export / execution error)

On success, a baseline_info.json artifact is written to the output directory,
formally identifying this as a baseline replay.
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--producer-repo-root",
        default=None,
        help="Path to the aircraft-cad-report repository. "
        "Defaults to AIRCRAFT_CAD_REPORT_ROOT or ~/Desktop/aircraft-cad-report.",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Directory for baseline run output. "
        "Defaults to workspace/simple_geometry_regression/baseline/<timestamp>/.",
    )
    parser.add_argument(
        "--container-name",
        default="cfd-openfoam",
        help="OpenFOAM Docker container name.",
    )
    return parser


def _default_output_root() -> Path:
    from datetime import datetime

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return REPO_ROOT / "workspace" / "simple_geometry_regression" / "baseline" / timestamp


def main() -> int:
    args = _build_parser().parse_args()

    producer_repo_root = Path(args.producer_repo_root).expanduser().resolve() if args.producer_repo_root else None
    output_root = Path(args.output_root) if args.output_root else _default_output_root()

    lane = SimpleGeometryRegressionLane(
        repo_root=REPO_ROOT,
        producer_repo_root=producer_repo_root,
        container_name=args.container_name,
    )

    print(f"Running canonical baseline ({len(BASELINE_FIXTURES)} fixtures)...", file=sys.stderr)
    print(f"  fixtures: {' / '.join(BASELINE_FIXTURES)}", file=sys.stderr)
    print(f"  output:   {output_root}", file=sys.stderr)
    print(f"  producer: {lane.producer_repo_root}", file=sys.stderr)
    print(file=sys.stderr)

    report = lane.run_baseline(output_root=output_root)

    # Print a compact baseline summary to stderr
    print(file=sys.stderr)
    if report.success:
        print(
            f"BASELINE PASSED — {report.passed_fixtures}/{report.total_fixtures} fixtures passed",
            file=sys.stderr,
        )
    else:
        print(
            f"BASELINE FAILED — {report.passed_fixtures}/{report.total_fixtures} fixtures passed",
            file=sys.stderr,
        )
        for fixture in report.fixtures:
            if not fixture.success:
                print(f"  FAIL: {fixture.fixture_name}", file=sys.stderr)

    baseline_info_path = Path(report.output_root) / "baseline_info.json"
    if baseline_info_path.exists():
        print(f"Baseline info: {baseline_info_path}", file=sys.stderr)
    print(f"Regression report: {report.report_path}", file=sys.stderr)

    return 0 if report.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
