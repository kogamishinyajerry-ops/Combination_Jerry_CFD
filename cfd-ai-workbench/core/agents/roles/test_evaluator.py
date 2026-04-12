#!/usr/bin/env python3
"""
Test runner for CAD+Simulation acceptance tests.
"""

import sys
import asyncio
from pathlib import Path

# Add workbench root to path
WORKBENCH_ROOT = Path("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench")
sys.path.insert(0, str(WORKBENCH_ROOT))

from core.agents.roles.evaluator import ScoreCADSimulationAction


async def main():
    print("Running CAD+Simulation Acceptance Tests...")
    print("=" * 70)

    action = ScoreCADSimulationAction()
    result = await action.run()

    print(result.content)
    print("=" * 70)

    # Check if all tests passed
    instruct = result.instruct_content
    all_passed = instruct.get("all_passed", False)
    total_score = instruct.get("total_score", 0)

    print(f"\nFinal Status: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    print(f"Overall Score: {total_score:.1f}%")

    return 0 if all_passed else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
