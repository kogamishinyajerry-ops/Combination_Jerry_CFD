$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot\..

Write-Host '=========================================='
Write-Host 'CFD-AI Workbench - Smoke Test (PowerShell)'
Write-Host '=========================================='

python scripts/init_db.py
pytest tests/test_api/test_health.py -q
pytest tests/test_api/test_projects.py -q
pytest tests/test_api/test_cases.py -q
pytest tests/test_api/test_quality.py -q
pytest tests/test_api/test_healing.py -q
pytest tests/test_api/test_domain.py -q
pytest tests/test_api/test_step3_persistence.py -q
pytest tests/mesh_builder/test_service.py tests/test_api/test_mesh.py tests/test_api/test_step4_persistence.py -q
pytest tests/case_planner/test_case_planner_service.py tests/foam_case_generator/test_foam_case_generator_service.py tests/test_api/test_case_generator.py tests/test_api/test_step5_persistence.py -q

if (-not (Test-Path '.\workspace\projects')) {
    throw 'workspace/projects not found'
}

Write-Host 'All smoke tests passed.'
