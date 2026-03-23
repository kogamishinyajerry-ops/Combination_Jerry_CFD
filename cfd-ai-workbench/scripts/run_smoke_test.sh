#!/bin/bash
# run_smoke_test.sh - Run smoke tests for CFD-AI Workbench
#
# Usage:
#   ./scripts/run_smoke_test.sh           # Run all smoke tests
#   ./scripts/run_smoke_test.sh -v        # Run with verbose output
#   ./scripts/run_smoke_test.sh -k        # Keep test database

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT" || exit 1

VERBOSE=""
KEEP_DB=""

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -v|--verbose)
            VERBOSE="-v"
            shift
            ;;
        -k|--keep)
            KEEP_DB="--keep-db"
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [-v|--verbose] [-k|--keep]"
            echo "  -v, --verbose  Verbose output"
            echo "  -k, --keep     Keep test database after run"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "================================================"
echo "CFD-AI Workbench - Smoke Tests"
echo "================================================"
echo ""

# Check Python
if ! command -v python &> /dev/null; then
    echo "ERROR: Python not found"
    exit 1
fi

# Check pytest
if ! python -c "import pytest" 2>/dev/null; then
    echo "ERROR: pytest not installed"
    echo "Install with: pip install pytest"
    exit 1
fi

echo "Running smoke tests..."
echo ""

# Run smoke tests
python -m pytest tests/smoke/ $VERBOSE --tb=short -q

RESULT=$?

echo ""
echo "================================================"
if [ $RESULT -eq 0 ]; then
    echo "SMOKE TESTS PASSED"
else
    echo "SMOKE TESTS FAILED (exit code: $RESULT)"
fi
echo "================================================"

exit $RESULT
