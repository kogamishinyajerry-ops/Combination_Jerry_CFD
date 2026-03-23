#!/bin/bash
# run_local.sh - Start CFD-AI Workbench locally
#
# Usage:
#   ./scripts/run_local.sh         # Start API and Web UI
#   ./scripts/run_local.sh --api   # Start only API
#   ./scripts/run_local.sh --web   # Start only Web UI

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT" || exit 1

MODE="all"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --api)
            MODE="api"
            shift
            ;;
        --web)
            MODE="web"
            shift
            ;;
        --help|-h)
            echo "Usage: $0 [--api|--web]"
            echo "  --api   Start only API server"
            echo "  --web   Start only Web UI"
            echo "  (no args) Start both"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "================================================"
echo "CFD-AI Workbench - Local Development Server"
echo "================================================"
echo ""

# Check Python
if ! command -v python &> /dev/null; then
    echo "ERROR: Python not found"
    exit 1
fi

# Initialize database if needed
if [ ! -f "workspace/cfd_ai_workbench.db" ]; then
    echo "Initializing database..."
    python scripts/init_db.py
    echo ""
fi

case $MODE in
    api)
        echo "Starting API server on http://127.0.0.1:8000"
        echo "API docs: http://127.0.0.1:8000/docs"
        echo ""
        python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --reload
        ;;
    web)
        echo "Starting Web UI on http://127.0.0.1:8501"
        echo ""
        python -m streamlit run apps/web/app.py --server.port 8501
        ;;
    all)
        echo "Starting API server on http://127.0.0.1:8000"
        echo "Starting Web UI on http://127.0.0.1:8501"
        echo ""
        echo "Press Ctrl+C to stop"
        echo ""

        # Start API in background
        python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 &
        API_PID=$!

        # Give API time to start
        sleep 2

        # Start Web UI
        python -m streamlit run apps/web/app.py --server.port 8501

        # Cleanup
        kill $API_PID 2>/dev/null
        ;;
esac
