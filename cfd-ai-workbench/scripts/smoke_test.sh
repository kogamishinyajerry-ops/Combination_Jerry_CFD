#!/bin/bash
# Smoke test script for CFD-AI Workbench

set -e

echo "=========================================="
echo "CFD-AI Workbench - Smoke Test"
echo "=========================================="
echo ""

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "1. Checking Python version..."
PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
echo "   Python version: $PYTHON_VERSION"
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 11 ]); then
    echo -e "${RED}FAIL: Python 3.11+ required${NC}"
    exit 1
fi
echo -e "${GREEN}PASS: Python version OK${NC}"
echo ""

echo "2. Checking configuration..."
if [ ! -f .env ]; then
    echo -e "${YELLOW}WARNING: .env file not found, creating from .env.example${NC}"
    cp .env.example .env
fi
echo -e "${GREEN}PASS: Configuration OK${NC}"
echo ""

echo "3. Initializing database..."
python scripts/init_db.py
echo -e "${GREEN}PASS: Database initialized${NC}"
echo ""

echo "4. Running API smoke tests..."
python -m pytest tests/test_api/test_health.py -v
python -m pytest tests/test_api/test_projects.py -v
python -m pytest tests/test_api/test_cases.py -v
python -m pytest tests/test_api/test_quality.py -v
python -m pytest tests/test_api/test_healing.py tests/test_api/test_domain.py tests/test_api/test_step3_persistence.py -v
python -m pytest tests/mesh_builder/test_service.py tests/test_api/test_mesh.py tests/test_api/test_step4_persistence.py -v
python -m pytest tests/case_planner/test_case_planner_service.py tests/foam_case_generator/test_foam_case_generator_service.py tests/test_api/test_case_generator.py tests/test_api/test_step5_persistence.py -v
echo -e "${GREEN}PASS: API and Step 5 tests passed${NC}"
echo ""

echo "5. Checking workspace structure..."
if [ -d "workspace/projects" ]; then
    echo -e "${GREEN}PASS: workspace/projects exists${NC}"
else
    echo -e "${RED}FAIL: workspace/projects not found${NC}"
    exit 1
fi
echo ""

echo "=========================================="
echo -e "${GREEN}All smoke tests passed!${NC}"
echo "=========================================="
