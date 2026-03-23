# run_local.ps1 - Start CFD-AI Workbench locally (Windows)
#
# Usage:
#   .\scripts\run_local.ps1         # Start API and Web UI
#   .\scripts\run_local.ps1 -Api    # Start only API
#   .\scripts\run_local.ps1 -Web    # Start only Web UI

param(
    [switch]$Api,
    [switch]$Web,
    [switch]$Help
)

$ScriptDir = Split-Path -Parent $PSScriptRoot
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

if ($Help) {
    Write-Host "Usage: .\scripts\run_local.ps1 [-Api|-Web]"
    Write-Host "  -Api    Start only API server"
    Write-Host "  -Web    Start only Web UI"
    Write-Host "  (no args) Start both"
    exit 0
}

Write-Host "================================================"
Write-Host "CFD-AI Workbench - Local Development Server"
Write-Host "================================================"
Write-Host ""

# Check Python
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    Write-Host "ERROR: Python not found" -ForegroundColor Red
    exit 1
}

# Initialize database if needed
if (-not (Test-Path "workspace\cfd_ai_workbench.db")) {
    Write-Host "Initializing database..."
    python scripts\init_db.py
    Write-Host ""
}

# Determine mode
if ($Api -and -not $Web) {
    $Mode = "api"
} elseif ($Web -and -not $Api) {
    $Mode = "web"
} else {
    $Mode = "all"
}

switch ($Mode) {
    "api" {
        Write-Host "Starting API server on http://127.0.0.1:8000"
        Write-Host "API docs: http://127.0.0.1:8000/docs"
        Write-Host ""
        python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --reload
    }
    "web" {
        Write-Host "Starting Web UI on http://127.0.0.1:8501"
        Write-Host ""
        python -m streamlit run apps\web\app.py --server.port 8501
    }
    "all" {
        Write-Host "Starting API server on http://127.0.0.1:8000"
        Write-Host "Starting Web UI on http://127.0.0.1:8501"
        Write-Host ""
        Write-Host "Press Ctrl+C to stop"
        Write-Host ""

        # Start API in background
        $ApiJob = Start-Job -ScriptBlock {
            Set-Location $using:ProjectRoot
            python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
        }

        # Give API time to start
        Start-Sleep -Seconds 2

        # Start Web UI (blocking)
        try {
            python -m streamlit run apps\web\app.py --server.port 8501
        } finally {
            # Cleanup API job
            Stop-Job $ApiJob
            Remove-Job $ApiJob
        }
    }
}
