#!/usr/bin/env python3
"""
Direct Phase 5 execution script.

This script directly invokes the Coder to generate test infrastructure
without going through the full multi-agent message loop.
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

from core.agents.messages import ConversationContext
from core.agents.roles.coder import Coder


async def main():
    """Generate Phase 5 test infrastructure"""
    print("=" * 70)
    print("Phase 5: Generating Test Infrastructure")
    print("=" * 70)
    print()

    # Create context
    context = ConversationContext()
    context.phase = "Phase 5: Testing & QA"
    context.spec = """
Phase 5: Testing & QA

Create comprehensive test infrastructure for CFD Workbench:
1. pytest configuration
2. Unit tests for core modules
3. Unit tests for services
4. Integration tests
5. CI/CD pipeline
"""

    # Create coder
    coder = Coder(context)

    # Files to generate
    files = [
        # Config files
        ("pytest.ini", "pytest configuration"),
        ("conftest.py", "test fixtures"),
        # Unit tests - core
        ("tests/unit/core/test_orchestrator.py", "orchestrator tests"),
        ("tests/unit/core/test_storage.py", "storage tests"),
        ("tests/unit/core/test_cache.py", "cache tests"),
        # Unit tests - services
        ("tests/unit/services/test_case_planner.py", "case planner tests"),
        ("tests/unit/services/test_foam_generator.py", "foam generator tests"),
        ("tests/unit/services/test_runner.py", "runner tests"),
        # Unit tests - apps
        ("tests/unit/apps/web/test_paraview_client.py", "paraview client tests"),
        ("tests/unit/apps/web/test_residual_monitor.py", "residual monitor tests"),
        # Integration tests
        ("tests/integration/test_api.py", "API integration tests"),
        # CI/CD
        (".github/workflows/ci.yml", "GitHub Actions workflow"),
    ]

    print(f"Generating {len(files)} files...")
    print()

    for i, (filename, description) in enumerate(files, 1):
        try:
            # Create action
            from core.agents.roles.coder import WriteCodeAction

            action = WriteCodeAction(
                spec=context.spec,
                task_id=f"write_{filename.replace('/', '_').replace('.', '_')}",
                filename=filename,
                context=context,
            )

            # Run action
            result = await action.run()

            # Check if file was written
            file_path = project_root / filename
            if file_path.exists():
                size = len(file_path.read_text())
                print(f"  [{i:2d}/{len(files)}] ✅ {filename} ({size} bytes)")
            else:
                print(f"  [{i:2d}/{len(files)}] ❌ {filename} (NOT CREATED)")

            # Store in context
            context.code_changes[filename] = result.content

        except Exception as e:
            print(f"  [{i:2d}/{len(files)}] ❌ {filename} ERROR: {e}")

    print()
    print("=" * 70)
    print("Generation Complete!")
    print("=" * 70)
    print()

    # List what was created
    created = []
    for filename, _ in files:
        file_path = project_root / filename
        if file_path.exists():
            created.append(filename)

    print(f"Files created: {len(created)}/{len(files)}")
    print()

    if created:
        print("Created files:")
        for f in created:
            print(f"  - {f}")
    else:
        print("No files were created!")

    print()
    print("Next steps:")
    print("  1. Review generated files")
    print("  2. Run: pytest tests/ -v")
    print("  3. Add more test cases as needed")
    print()


if __name__ == "__main__":
    asyncio.run(main())
