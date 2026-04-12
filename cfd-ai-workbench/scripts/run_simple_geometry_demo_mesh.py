#!/usr/bin/env python3
"""Run a demo-grade rerun of the 6-case simple-geometry baseline.

This entry point keeps the contract-stable baseline mesh untouched while replaying
all 6 fixtures with a runtime-owned demo mesh overlay. Use it for stage/demo
visibility assets, not for baseline regression sign-off.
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
from services.simple_geometry.regression_lane import DEMO_GRADE_MESH_PROFILE  # noqa: E402


DEMO_FIXTURES = SimpleGeometryRegressionLane.BASELINE_FIXTURES


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the 6-case simple-geometry demo mesh replay.",
        epilog="""\
This command keeps the formal baseline mesh untouched and replays all 6 fixtures
with a runtime-owned demo mesh overlay for clearer stage visuals.

The demo-grade replay is:
  - not a replacement for the contract-stable baseline
  - not a mesh-convergence study
  - not an industrial fidelity sign-off

Fixtures:
  1. straight_pipe
  2. elbow_duct
  3. nozzle
  4. backward_facing_step
  5. simple_bluff_body
  6. simple_airfoil_extrusion

Exit codes:
  0 - All 6 demo-grade reruns passed
  1 - One or more fixtures failed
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
        help="Directory for the demo-grade rerun output. "
        "Defaults to workspace/simple_geometry_regression/demo_mesh/<timestamp>/.",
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
    return REPO_ROOT / "workspace" / "simple_geometry_regression" / "demo_mesh" / timestamp


def main() -> int:
    args = _build_parser().parse_args()
    producer_repo_root = Path(args.producer_repo_root).expanduser().resolve() if args.producer_repo_root else None
    output_root = Path(args.output_root) if args.output_root else _default_output_root()

    lane = SimpleGeometryRegressionLane(
        repo_root=REPO_ROOT,
        producer_repo_root=producer_repo_root,
        container_name=args.container_name,
    )

    print("Running demo-grade simple-geometry rerun (6 fixtures)...", file=sys.stderr)
    print(f"  fixtures: {' / '.join(DEMO_FIXTURES)}", file=sys.stderr)
    print(f"  mesh_profile: {DEMO_GRADE_MESH_PROFILE}", file=sys.stderr)
    print(f"  output:       {output_root}", file=sys.stderr)
    print(f"  producer:     {lane.producer_repo_root}", file=sys.stderr)
    print(file=sys.stderr)

    report = lane.run(
        fixtures=DEMO_FIXTURES,
        output_root=output_root,
        mesh_profile=DEMO_GRADE_MESH_PROFILE,
    )

    print(
        json.dumps(
            {
                "report_path": report.report_path,
                "success": report.success,
                "mesh_profile": report.metadata.get("mesh_profile", DEMO_GRADE_MESH_PROFILE),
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
                        "mesh_profile": fixture.metadata.get("mesh_profile"),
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
