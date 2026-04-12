"""
Integration Test Runner

Convenient script for running different categories of integration tests.
"""

import sys
import subprocess
from pathlib import Path
from typing import List, Optional


class IntegrationTestRunner:
    """Runner for integration tests."""

    def __init__(self, test_dir: Path = None):
        self.test_dir = test_dir or Path(__file__).parent
        self.project_root = self.test_dir.parent.parent

    def run_all(self, verbose: bool = False) -> int:
        """Run all integration tests."""
        return self._run_pytest([str(self.test_dir)], verbose)

    def run_workflow_tests(self, verbose: bool = False) -> int:
        """Run end-to-end workflow tests."""
        return self._run_pytest(
            [str(self.test_dir / "test_workflow_end_to_end.py")],
            verbose,
        )

    def run_version_compat_tests(self, verbose: bool = False) -> int:
        """Run OpenFOAM version compatibility tests."""
        return self._run_pytest(
            [str(self.test_dir / "test_openfoam_version_compat.py")],
            verbose,
        )

    def run_concurrent_tests(self, verbose: bool = False) -> int:
        """Run concurrent scenario tests."""
        return self._run_pytest(
            [str(self.test_dir / "test_concurrent_scenarios.py")],
            verbose,
        )

    def run_performance_tests(self, verbose: bool = False) -> int:
        """Run performance benchmark tests."""
        return self._run_pytest(
            [str(self.test_dir / "test_performance_benchmarks.py")],
            verbose,
        )

    def run_quick_tests(self, verbose: bool = False) -> int:
        """Run quick integration tests (excludes slow/benchmark tests)."""
        return self._run_pytest(
            [
                str(self.test_dir / "test_workflow_end_to_end.py"),
                str(self.test_dir / "test_concurrent_scenarios.py"),
                "-m", "not slow and not benchmark",
            ],
            verbose,
        )

    def run_with_coverage(self, verbose: bool = False) -> int:
        """Run integration tests with coverage report."""
        return self._run_pytest(
            [
                str(self.test_dir),
                "--cov=core",
                "--cov=services",
                "--cov-report=term-missing",
                "--cov-report=html:htmlcov",
            ],
            verbose,
        )

    def _run_pytest(self, args: List[str], verbose: bool) -> int:
        """Run pytest with given arguments."""
        cmd = [sys.executable, "-m", "pytest", "-v" if verbose else "-q"]

        # Add project root to python path
        cmd.extend([f"--rootdir={self.project_root}"] + args)

        print(f"Running: {' '.join(cmd)}")
        return subprocess.run(cmd).returncode


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Run integration tests")
    parser.add_argument(
        "category",
        nargs="?",
        choices=["all", "workflow", "version", "concurrent", "performance", "quick"],
        default="all",
        help="Test category to run",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()
    runner = IntegrationTestRunner()

    # Map category to method
    methods = {
        "all": runner.run_all,
        "workflow": runner.run_workflow_tests,
        "version": runner.run_version_compat_tests,
        "concurrent": runner.run_concurrent_tests,
        "performance": runner.run_performance_tests,
        "quick": runner.run_quick_tests,
    }

    method = methods[args.category]
    exit_code = method(verbose=args.verbose)

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
