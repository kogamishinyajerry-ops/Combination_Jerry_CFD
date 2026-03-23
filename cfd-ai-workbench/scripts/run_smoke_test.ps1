# run_smoke_test.ps1 - Run smoke tests for CFD-AI Workbench (Windows)
#
# Usage:
#   .\scripts\run_smoke_test.ps1           # Run all smoke tests
#   .\scripts\run_smoke_test.ps1 -Verbose  # Run with verbose output

param(
    [string[]]$Arguments
)

$ScriptDir = Split-Path -Parent $PSScriptRoot
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

$Verbose = ""
$Failed = $false

# Parse arguments
foreach ($Arg in $Arguments) {
    switch ($Arg) {
        { "-v" }
        { "--verbose" }
        { "-Verbose" } {
            $Verbose = "-v"
        }
        { "-h" }
        { "--help" } {
            Write-Host "Usage: .\scripts\run_smoke_test.ps1 [-Verbose]"
            Write-Host "  -Verbose  Verbose output"
            exit 0
        }
        default {
            Write-Host "Unknown option: $Arg"
            exit 1
        }
    }
}

Write-Host "================================================"
Write-Host "CFD-AI Workbench - Smoke Tests"
Write-Host "================================================"
Write-Host ""

# Check Python
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    Write-Host "ERROR: Python not found"
    exit 1
}

# Check pytest
$PytestCheck = python -c "import pytest" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: pytest not installed"
    Write-Host "Install with: pip install pytest"
    exit 1
}

Write-Host "Running smoke tests..."
Write-Host ""

# Run smoke tests
if ($Verbose -eq "-v") {
    python -m pytest tests/smoke/ -v --tb=short -q
} else {
    python -m pytest tests/smoke/ --tb=short -q
}

$Result = $LASTEXITCODE

Write-Host ""
Write-Host "================================================"
if ($Result -eq 0) {
    Write-Host "SMOKE TESTS PASSED" -ForegroundColor Green
} else {
    Write-Host "SMOKE TESTS FAILED (exit code: $Result)" -ForegroundColor Red
}
Write-Host "================================================"

exit $Result
