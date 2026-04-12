#!/usr/bin/env python3
"""
CAD + Simulation Deep Analysis Demo

Demonstrates the multi-agent team working on deep CAD semantics
and physics-based simulation configuration.

Usage:
    python core/agents/demo_cad_sim.py
"""

import asyncio
import logging
import sys
from pathlib import Path

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.agents import Team, CADParser, DomainExpert, Architect, Coder
from core.agents.messages import MessageType


async def main():
    """Run the CAD+Simulation deep analysis demo"""
    print("=" * 70)
    print("CAD + Simulation Deep Analysis Demo")
    print("=" * 70)
    print()

    # Create team with CAD+Simulation specialized roles
    team = Team()
    team.hire([
        CADParser(),
        DomainExpert(),
        Architect(),
        Coder(),
    ])

    team.invest(budget=5.0)
    team.context.phase = "CAD Semantic Analysis + Physics Mapping"

    # Case description with natural language input
    case_description = """
CAD File: aircraft_wing_naca4412.step
Case Description: 跨音速翼型仿真，马赫0.85，翼展2m，襟翼收上，攻角3度

Please:
1. Parse the CAD geometry and recognize airfoil features
2. Identify leading edge, trailing edge, upper/lower surfaces
3. Infer appropriate boundary conditions based on physics
4. Recommend turbulence model and solver settings
5. Generate OpenFOAM case configuration
"""

    print("Team roles:", team.get_role_names())
    print("Budget: $5.00")
    print()
    print("Input:")
    print(case_description.strip())
    print()
    print("-" * 70)
    print("Starting multi-agent collaboration...")
    print("-" * 70)
    print()

    # Run the team
    try:
        history = await team.run(n_round=8, idea=case_description)
    except Exception as e:
        print(f"Team run error: {e}")
        import traceback
        traceback.print_exc()
        history = team.get_history()

    print()
    print("=" * 70)
    print("Analysis Complete!")
    print("=" * 70)
    print()

    # Print summary
    summary = team.get_summary()
    print(f"Rounds executed: {summary['rounds']}")
    print(f"Budget used: ${summary['budget_used']:.2f}")
    print(f"Messages processed: {summary['messages']}")
    print()

    # Print message flow
    print("Message Flow:")
    msg_types = {}
    for msg in history:
        msg_type = msg.msg_type.value if isinstance(msg.msg_type, MessageType) else str(msg.msg_type)
        msg_types[msg_type] = msg_types.get(msg_type, 0) + 1

    for msg_type, count in sorted(msg_types.items()):
        print(f"  {msg_type}: {count}")

    print()

    # Print key messages
    print("=" * 70)
    print("Key Analysis Results")
    print("=" * 70)

    key_messages = [msg for msg in history if msg.msg_type in [MessageType.SPEC, MessageType.REPORT]]
    for i, msg in enumerate(key_messages[-6:], 1):
        content_preview = msg.content[:500].replace("\n", " ") + "..."
        print(f"\n[{msg.sent_from}]:")
        print(content_preview)

    print()
    print("=" * 70)
    print("Demo Complete!")
    print()
    print("What happened:")
    print("1. CADParser recognized airfoil features (leading/trailing edge, surfaces)")
    print("2. DomainExpert inferred boundary conditions based on physics")
    print("3. Architect designed OpenFOAM case configuration")
    print("4. Coder prepared the case files")
    print()
    print("Next steps for real implementation:")
    print("1. Integrate OpenCASCADE for actual STEP file parsing")
    print("2. Build airfoil feature recognition algorithms")
    print("3. Create OpenFOAM case template system")
    print("4. Implement geometry parameterization (flap deflection, etc.)")


if __name__ == "__main__":
    asyncio.run(main())
