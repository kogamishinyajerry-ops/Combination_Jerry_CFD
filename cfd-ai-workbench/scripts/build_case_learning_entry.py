#!/usr/bin/env python3
"""Build one Case Learning Loop MVP entry from existing case artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.case_learning import CaseLearningLoopService  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a structured case-learning entry from a primary case artifact and optional comparison artifact.",
    )
    parser.add_argument(
        "--case-summary",
        required=True,
        help="Path to a primary case artifact JSON. This may be a case summary, a validation metrics artifact, or a runtime report.",
    )
    parser.add_argument(
        "--comparison-artifact",
        default=None,
        help="Optional path to a comparison or validation artifact JSON.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional output path for the generated knowledge entry JSON.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    service = CaseLearningLoopService(repo_root=REPO_ROOT)
    entry = service.build_entry_from_artifacts(
        case_summary_path=args.case_summary,
        comparison_artifact_path=args.comparison_artifact,
    )
    output_path = service.save_entry(entry, output_path=args.output)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
