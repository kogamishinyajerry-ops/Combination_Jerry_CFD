#!/usr/bin/env python3
"""
OpenClaw Multi-Agent Team Demo

Demonstrates the multi-agent team working on "Phase 5: Testing & QA"

Usage:
    python core/agents/demo_team.py
"""

import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.agents import Team, ProjectManager, Architect, Coder, Evaluator
from core.agents.messages import MessageType

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """Run the multi-agent team demo"""
    print("=" * 70)
    print("OpenClaw Multi-Agent Team Demo - Phase 5: Testing & QA")
    print("=" * 70)
    print()

    # Create team with all roles
    team = Team()
    team.hire([
        ProjectManager(),
        Architect(),
        Coder(),
        Evaluator(),
    ])

    # Set investment budget
    team.invest(budget=5.0)

    # Set phase context
    team.context.phase = "Phase 5: Testing & QA"

    # Define requirements for Phase 5
    requirements = """
Phase 5: Testing & QA

Create a comprehensive testing framework for the CFD Workbench:

1. Unit Tests:
   - Test core/orchestrator modules (task_queue.py, tasks.py, worker.py)
   - Test services/* modules (case_planner, foam_case_generator, runner)
   - Test apps/web/components/* modules (paraview_client.py, residual_monitor.py)

2. Integration Tests:
   - Test API endpoints with FastAPI TestClient
   - Test Docker adapter integration
   - Test full workflow from case creation to results

3. Test Infrastructure:
   - pytest configuration (pytest.ini, conftest.py)
   - pytest-asyncio for async tests
   - pytest-cov for coverage reports
   - Mock fixtures for Docker and Redis

4. CI/CD Pipeline:
   - GitHub Actions workflow
   - Automated test runs on PR
   - Coverage reporting
    """

    print("Team roles:", team.get_role_names())
    print("Budget: $5.00")
    print()
    print("Starting multi-agent collaboration...")
    print("-" * 70)
    print()

    # Run the team
    try:
        history = await team.run(n_round=10, idea=requirements)
    except Exception as e:
        print(f"Team run error: {e}")
        history = team.get_history()

    print()
    print("-" * 70)
    print()
    print("Team Run Complete")
    print("=" * 70)
    print()

    # Print summary
    summary = team.get_summary()
    print(f"Rounds executed: {summary['rounds']}")
    print(f"Budget used: ${summary['budget_used']:.2f}")
    print(f"Messages processed: {summary['messages']}")
    print(f"Tasks completed: {summary['tasks_completed']}/{summary['tasks_total']}")
    print(f"Issues found: {summary['issues']}")
    print()

    # Print message history summary
    print("Message Flow:")
    msg_types = {}
    for msg in history:
        msg_type = msg.msg_type.value if isinstance(msg.msg_type, MessageType) else str(msg.msg_type)
        msg_types[msg_type] = msg_types.get(msg_type, 0) + 1

    for msg_type, count in sorted(msg_types.items()):
        print(f"  {msg_type}: {count}")

    print()

    # Print final messages
    print("Final Messages:")
    for msg in history[-5:]:
        content_preview = msg.content[:100].replace("\n", " ") + "..." if len(msg.content) > 100 else msg.content
        print(f"  [{msg.sent_from} -> {msg.send_to or 'broadcast'}] {msg.msg_type}: {content_preview}")

    print()
    print("=" * 70)
    print("Demo complete!")
    print()
    print("To run the team in your own code:")
    print("""
    from core.agents import Team, ProjectManager, Architect, Coder, Evaluator

    team = Team()
    team.hire([ProjectManager(), Architect(), Coder(), Evaluator()])
    team.invest(budget=10.0)
    team.context.phase = "Phase 5: Testing & QA"

    history = await team.run(n_round=15, idea=requirements)
    """)


if __name__ == "__main__":
    asyncio.run(main())
