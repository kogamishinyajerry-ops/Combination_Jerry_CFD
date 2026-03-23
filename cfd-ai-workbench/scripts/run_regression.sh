#!/bin/bash
# run_regression.sh - Run regression tests for CFD-AI Workbench
#
# Usage:
#   ./scripts/run_regression.sh           # Run all regression tests
#   ./scripts/run_regression.sh -v        # Run with verbose output
#   ./scripts/run_regression.sh --update  # Update baseline after run

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT" || exit 1

VERBOSE=""
UPDATE_BASELINE=""

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -v|--verbose)
            VERBOSE="-v"
            shift
            ;;
        --update)
            UPDATE_BASELINE="--update-baseline"
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [-v|--verbose] [--update]"
            echo "  -v, --verbose  Verbose output"
            echo "  --update       Update baseline after run"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "================================================"
echo "CFD-AI Workbench - Regression Tests"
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

# Generate baseline report timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
REPORT_DIR="workspace/regression_reports"
mkdir -p "$REPORT_DIR"

echo "Running regression tests..."
echo ""

# Run regression tests with JSON report
python -m pytest tests/regression/ $VERBOSE \
    --tb=short \
    --json-report \
    --json-report-file="$REPORT_DIR/regression_$TIMESTAMP.json" \
    -q

RESULT=$?

echo ""
echo "================================================"
if [ $RESULT -eq 0 ]; then
    echo "REGRESSION TESTS PASSED"
    echo "Report saved to: $REPORT_DIR/regression_$TIMESTAMP.json"
else
    echo "REGRESSION TESTS FAILED (exit code: $RESULT)"
fi
echo "================================================"

exit $RESULT
