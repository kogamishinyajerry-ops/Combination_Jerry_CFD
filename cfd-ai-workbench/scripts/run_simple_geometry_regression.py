#!/usr/bin/env python3
"""Run the cross-repo simple-geometry MVP regression lane."""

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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replay the simple-geometry producer -> consumer -> runtime regression lane.",
        epilog="""\
Examples:
  # Run all fixtures with auto-detected producer repo
  python scripts/run_simple_geometry_regression.py

  # Run only straight_pipe fixture
  python scripts/run_simple_geometry_regression.py straight_pipe

  # Run multiple fixtures with explicit producer repo
  python scripts/run_simple_geometry_regression.py \\
      --producer-repo-root ~/Desktop/aircraft-cad-report \\
      straight_pipe elbow_duct nozzle backward_facing_step

  # Specify custom output directory
  python scripts/run_simple_geometry_regression.py \\
      --output-root /tmp/my-regression-run

  # Specify a different Docker container name
  python scripts/run_simple_geometry_regression.py \\
      --container-name cfd-openfoam-dev

Exit codes:
  0 - All fixtures passed
  1 - One or more fixtures failed (or bundle export failed)
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--producer-repo-root",
        default=None,
        help="Path to the aircraft-cad-report repository. Defaults to AIRCRAFT_CAD_REPORT_ROOT or ~/Desktop/aircraft-cad-report when available.",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Directory where the regression lane summary should be written. "
        "Defaults to workspace/simple_geometry_regression/<timestamp>/.",
    )
    parser.add_argument(
        "--container-name",
        default="cfd-openfoam",
        help="OpenFOAM Docker container name.",
    )
    parser.add_argument(
        "fixtures",
        nargs="*",
        help="Optional subset of fixtures to run. "
        "Available fixtures: straight_pipe, elbow_duct, nozzle, backward_facing_step, simple_bluff_body, simple_airfoil_extrusion. "
        "Defaults to all registered fixtures.",
    )
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    lane = SimpleGeometryRegressionLane(
        repo_root=REPO_ROOT,
        producer_repo_root=Path(args.producer_repo_root).expanduser().resolve()
        if args.producer_repo_root
        else None,
        container_name=args.container_name,
    )
    report = lane.run(
        fixtures=args.fixtures or None,
        output_root=args.output_root,
    )
    print(
        json.dumps(
            {
                "report_path": report.report_path,
                "success": report.success,
                "fixtures_requested": report.fixtures_requested,
                "passed_fixtures": report.passed_fixtures,
                "failed_fixtures": report.failed_fixtures,
                "fixture_results": [
                    {
                        "fixture_name": fixture.fixture_name,
                        "success": fixture.success,
                        "preflight_passed": fixture.preflight_passed,
                        "mesh_validation_passed": fixture.mesh_validation_passed,
                        "numerics_can_proceed": fixture.numerics_can_proceed,
                        "physics_can_proceed": fixture.physics_can_proceed,
                        "demo_report_path": fixture.demo_report_path,
                        "flow_regime": fixture.metadata.get("flow_regime"),
                        "outer_domain_owner": fixture.metadata.get("outer_domain_owner"),
                    }
                    for fixture in report.fixtures
                ],
            },
            indent=2,
        )
    )
    return 0 if report.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
