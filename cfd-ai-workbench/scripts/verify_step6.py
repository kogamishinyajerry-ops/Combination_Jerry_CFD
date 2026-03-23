#!/usr/bin/env python
"""Verification script for Step 6 implementation"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def check_imports():
    """Check that all modules can be imported"""
    print("Checking imports...")

    try:
        # Runner module
        from services.runner import (
            RunnerService,
            RunPhase,
            RunStatus,
            RunConfig,
            RuntimeStatus,
            ResidualSummary,
            RunSessionRecord,
        )
        print("  [OK] RunnerService imported")

        # Reviewer module
        from services.reviewer_corrector import (
            ReviewerCorrectorService,
            LogClassifier,
            ErrorType,
            PatchType,
            RetryableStatus,
            ReviewReport,
            RetryDecision,
            PatchRecord,
            FinalRunOutcome,
        )
        print("  [OK] ReviewerCorrectorService imported")

        # Environment wrappers
        from services.runner.environment import (
            EnvironmentWrapper,
            WSLWrapper,
            LinuxWrapper,
        )
        print("  [OK] Environment wrappers imported")

        # Monitor
        from services.runner.monitor import RuntimeMonitor
        print("  [OK] RuntimeMonitor imported")

        # Adapters
        from adapters.openfoam import (
            OpenFOAMCommands,
            OpenFOAMLogParser,
            ProcessManager,
        )
        print("  [OK] OpenFOAM adapters imported")

        # API routes
        from apps.api.routes import runner, reviewer
        print("  [OK] API routes imported")

        return True

    except ImportError as e:
        print(f"  [FAIL] Import failed: {e}")
        return False


def check_schemas():
    """Check that schemas are properly defined"""
    print("\nChecking schemas...")

    try:
        from services.reviewer_corrector import ErrorType, PatchType

        # Check error types
        error_types = [
            ErrorType.MESH_QUALITY_ISSUE,
            ErrorType.BOUNDARY_CONDITION_ISSUE,
            ErrorType.DICTIONARY_SYNTAX_ISSUE,
            ErrorType.SOLVER_SETUP_ISSUE,
            ErrorType.NUMERICAL_INSTABILITY,
            ErrorType.FILE_PATH_ISSUE,
            ErrorType.RUNTIME_SYSTEM_ISSUE,
            ErrorType.UNKNOWN,
        ]
        print(f"  [OK] {len(error_types)} error types defined")

        # Check patch types
        patch_types = [
            PatchType.BOUNDARY_PATCH,
            PatchType.DICTIONARY_PATCH,
            PatchType.TURBULENCE_PATCH,
            PatchType.FILE_CREATION_PATCH,
        ]
        print(f"  [OK] {len(patch_types)} patch types defined")

        return True

    except Exception as e:
        print(f"  [FAIL] Schema check failed: {e}")
        return False


def check_patchers():
    """Check that patchers are registered"""
    print("\nChecking patchers...")

    try:
        from services.reviewer_corrector.patchers.base import PatcherRegistry
        from services.reviewer_corrector import PatchType

        all_patchers = PatcherRegistry.get_all_patchers()
        patcher_types = [p.patch_type for p in all_patchers]

        expected = [
            PatchType.BOUNDARY_PATCH,
            PatchType.DICTIONARY_PATCH,
            PatchType.TURBULENCE_PATCH,
        ]

        for patch_type in expected:
            if patch_type in patcher_types:
                print(f"  [OK] {patch_type.value} registered")
            else:
                print(f"  [FAIL] {patch_type.value} NOT registered")
                return False

        return True

    except Exception as e:
        print(f"  [FAIL] Patcher check failed: {e}")
        return False


def check_service_creation():
    """Check that services can be instantiated"""
    print("\nChecking service creation...")

    try:
        from services.runner import RunnerService
        from services.reviewer_corrector import ReviewerCorrectorService

        runner = RunnerService()
        print("  [OK] RunnerService created")

        reviewer = ReviewerCorrectorService()
        print("  [OK] ReviewerCorrectorService created")

        return True

    except Exception as e:
        print(f"  [FAIL] Service creation failed: {e}")
        return False


def check_api_routes():
    """Check that API routes are defined"""
    print("\nChecking API routes...")

    try:
        from apps.api.routes import runner, reviewer

        runner_routes = [r.path for r in runner.router.routes]
        reviewer_routes = [r.path for r in reviewer.router.routes]

        print(f"  [OK] Runner has {len(runner_routes)} routes")
        print(f"  [OK] Reviewer has {len(reviewer_routes)} routes")

        return True

    except Exception as e:
        print(f"  [FAIL] API route check failed: {e}")
        return False


def check_files():
    """Check that required files exist"""
    print("\nChecking files...")

    required_files = [
        "services/runner/__init__.py",
        "services/runner/service.py",
        "services/runner/monitor.py",
        "services/runner/environment.py",
        "services/runner/config.py",
        "services/runner/schemas.py",
        "services/reviewer_corrector/__init__.py",
        "services/reviewer_corrector/service.py",
        "services/reviewer_corrector/log_classifier.py",
        "services/reviewer_corrector/schemas.py",
        "services/reviewer_corrector/patchers/base.py",
        "services/reviewer_corrector/patchers/boundary_patch.py",
        "services/reviewer_corrector/patchers/dictionary_patch.py",
        "services/reviewer_corrector/patchers/turbulence_patch.py",
        "adapters/openfoam/runtime_commands.py",
        "adapters/openfoam/log_parsers.py",
        "adapters/openfoam/process_utils.py",
        "apps/api/routes/runner.py",
        "apps/api/routes/reviewer.py",
        "tests/test_runner.py",
        "tests/test_reviewer.py",
        "tests/test_smoke.py",
    ]

    all_exist = True
    for file_path in required_files:
        full_path = project_root / file_path
        if full_path.exists():
            print(f"  [OK] {file_path}")
        else:
            print(f"  [FAIL] {file_path} NOT FOUND")
            all_exist = False

    return all_exist


def main():
    """Run all verification checks"""
    print("=" * 60)
    print("Step 6 Implementation Verification")
    print("=" * 60)

    results = {
        "Files": check_files(),
        "Imports": check_imports(),
        "Schemas": check_schemas(),
        "Patchers": check_patchers(),
        "Services": check_service_creation(),
        "API Routes": check_api_routes(),
    }

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)

    all_passed = True
    for check, result in results.items():
        status = "[OK] PASS" if result else "[FAIL] FAIL"
        print(f"  {check}: {status}")
        if not result:
            all_passed = False

    print("=" * 60)

    if all_passed:
        print("\n[OK] All checks passed! Step 6 implementation is complete.")
        return 0
    else:
        print("\n[FAIL] Some checks failed. Please review the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
