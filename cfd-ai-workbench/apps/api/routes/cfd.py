"""
CFD API Routes - CFD-specific endpoints

Provides REST API for CFD simulation operations.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from services.runner.adapters import get_default_runner_adapter
from services.mesh_builder.adapters import get_default_mesh_adapter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cfd", tags=["CFD"])


# Request/Response Models
class RunCaseRequest(BaseModel):
    case_name: str
    solver: str = "simpleFoam"
    check_mesh: bool = True


class MeshRequest(BaseModel):
    case_name: str
    mesh_type: str = "blockMesh"


class CaseResponse(BaseModel):
    success: bool
    case_name: str
    message: str
    details: Optional[dict] = None


class MeshResponse(BaseModel):
    success: bool
    case_name: str
    mesh_type: str
    cell_count: int = 0
    quality: Optional[dict] = None
    message: str


class StatusResponse(BaseModel):
    case_name: str
    exists: bool
    has_mesh: bool
    has_system: bool
    log_files: list[str] = []


# Initialize adapters
runner_adapter = get_default_runner_adapter()
mesh_adapter = get_default_mesh_adapter()


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    docker_available = mesh_adapter.is_available()
    return {
        "status": "healthy" if docker_available else "degraded",
        "docker_available": docker_available,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/cases")
async def list_cases():
    """List available cases"""
    workspace = mesh_adapter.client.workspace_host
    if not workspace.exists():
        return {"cases": []}

    cases = []
    for item in workspace.iterdir():
        if item.is_dir():
            cases.append({
                "name": item.name,
                "has_mesh": (item / "constant" / "polyMesh").exists(),
                "has_system": (item / "system").exists(),
                "log_files": [f.name for f in item.glob("log.*")],
            })

    return {"cases": cases, "count": len(cases)}


@router.get("/cases/{case_name}")
async def get_case(case_name: str):
    """Get case information"""
    try:
        status = runner_adapter.check_status(case_name)
        return StatusResponse(
            case_name=case_name,
            exists=status.get("exists", False),
            has_mesh=status.get("has_mesh", False),
            has_system=status.get("has_system", False),
            log_files=[f.name for f in status.get("log_files", [])],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cases/{case_name}/run", response_model=CaseResponse)
async def run_case(case_name: str, request: RunCaseRequest):
    """Run a CFD case"""
    try:
        logger.info(f"Starting CFD run for case: {case_name}")

        result = runner_adapter.run_case(
            case_name=case_name,
            solver=request.solver,
            check_mesh_first=request.check_mesh,
        )

        if result.get("success"):
            return CaseResponse(
                success=True,
                case_name=case_name,
                message=f"Case {case_name} completed successfully",
                details={
                    "solver": request.solver,
                    "duration": result.get("solver_result", {}).get("duration", 0),
                },
            )
        else:
            return CaseResponse(
                success=False,
                case_name=case_name,
                message=f"Case {case_name} failed",
                details={"error": result.get("error", "Unknown error")},
            )

    except Exception as e:
        logger.error(f"Error running case: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cases/{case_name}/mesh", response_model=MeshResponse)
async def generate_mesh(case_name: str, request: MeshRequest):
    """Generate mesh for a case"""
    try:
        logger.info(f"Generating mesh for case: {case_name}")

        if request.mesh_type == "blockMesh":
            result = mesh_adapter.run_blockMesh(case_name)

            return MeshResponse(
                success=result.success,
                case_name=case_name,
                mesh_type="blockMesh",
                cell_count=result.cell_count,
                quality=result.quality_metrics,
                message="Mesh generated successfully" if result.success else "Mesh generation failed",
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported mesh type: {request.mesh_type}")

    except Exception as e:
        logger.error(f"Error generating mesh: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cases/{case_name}/mesh/quality")
async def check_mesh_quality(case_name: str):
    """Check mesh quality"""
    try:
        quality = mesh_adapter.run_checkMesh(case_name)
        return {
            "case_name": case_name,
            "quality": quality,
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cases/{case_name}/workflow")
async def run_full_workflow(case_name: str, solver: str = "simpleFoam"):
    """Run complete workflow (mesh + solver)"""
    try:
        logger.info(f"Starting full workflow for case: {case_name}")

        # Use the Docker adapter directly for full workflow
        docker_adapter = runner_adapter._adapter
        result = docker_adapter.run_full_workflow(case_name, solver=solver)

        return {
            "success": result.get("success", False),
            "case_name": case_name,
            "solver": solver,
            "started_at": result.get("started_at"),
            "completed_at": result.get("completed_at"),
            "steps": result.get("steps", {}),
            "solver_results": result.get("solver_results", {}),
        }

    except Exception as e:
        logger.error(f"Error running workflow: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/system/info")
async def system_info():
    """Get system information"""
    return {
        "docker_available": mesh_adapter.is_available(),
        "workspace": str(mesh_adapter.client.workspace_host),
        "container": mesh_adapter.client.container_name,
        "openfoam_version": "v10",
    }
