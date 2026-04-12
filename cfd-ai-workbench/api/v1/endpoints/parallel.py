"""
并行计算 API 端点

提供 MPI 并行作业管理和监控的 API。
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from core.parallel import (
    MPIEnvironment,
    MPIJobScheduler,
    MPIJobConfig,
    MPIJobStatus,
    MPIBackend,
    SchedulerType,
    NodeInfo,
    run_openfoam_parallel,
)
from core.permissions import User, require_permission, Permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/parallel", tags=["Parallel Computing"])


# =============================================================================
# Storage
# =============================================================================

_scheduler: Optional[MPIJobScheduler] = None
_environment: Optional[MPIEnvironment] = None


def get_scheduler() -> MPIJobScheduler:
    """获取作业调度器"""
    global _scheduler
    if _scheduler is None:
        _environment = MPIEnvironment()
        _environment.detect_mpi_installations()
        _scheduler = MPIJobScheduler(_environment)
    return _scheduler


def get_environment() -> MPIEnvironment:
    """获取 MPI 环境"""
    global _environment
    if _environment is None:
        _environment = MPIEnvironment()
        _environment.detect_mpi_installations()
    return _environment


# =============================================================================
# Request/Response Models
# =============================================================================

class JobSubmitRequest(BaseModel):
    """作业提交请求"""
    executable: str
    arguments: List[str] = []
    working_dir: str = "."
    num_processes: int = 1
    processes_per_node: int = 1
    num_nodes: int = 1
    mpi_backend: str = "openmpi"
    scheduler: str = "local"
    wall_time: Optional[str] = None  # HH:MM:SS
    memory_per_core_mb: Optional[int] = None
    output_file: Optional[str] = None
    error_file: Optional[str] = None


class OpenFOAMJobRequest(BaseModel):
    """OpenFOAM 并行作业请求"""
    case_path: str
    solver: str = "simpleFoam"
    num_cores: int = 4
    decomposer: str = "scotch"
    copy_case: bool = True


class JobResponse(BaseModel):
    """作业响应"""
    job_id: str
    status: str
    num_processes: int
    submit_time: str
    start_time: Optional[str]
    end_time: Optional[str]
    nodes: List[str]
    exit_code: Optional[int]
    error_message: Optional[str]


class EnvironmentInfo(BaseModel):
    """环境信息"""
    mpi_backends: List[Dict[str, str]]
    available_cores: int
    nodes: List[Dict[str, Any]]
    scheduler_type: Optional[str]


# =============================================================================
# API Endpoints
# =============================================================================

@router.get("/environment", response_model=EnvironmentInfo)
async def get_environment_info(
    current_user: User = Depends(lambda: None),
):
    """
    获取 MPI 环境信息

    返回已安装的 MPI 后端、可用核心数和计算节点信息。
    """
    env = get_environment()

    # 检测 MPI 安装
    backends = env.detect_mpi_installations()

    # 检测核心数
    cores = env.detect_available_cores()

    # 检测节点
    nodes = env.detect_cluster_nodes()

    return EnvironmentInfo(
        mpi_backends=[
            {"name": backend.value, "path": str(path)}
            for backend, path in backends.items()
        ],
        available_cores=cores,
        nodes=[
            {
                "name": n.name,
                "cores": n.cores,
                "memory_gb": n.memory_gb,
                "available": n.available,
            }
            for n in nodes
        ],
        scheduler_type=None,
    )


@router.post("/jobs/submit", response_model=JobResponse)
async def submit_job(
    request: JobSubmitRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(lambda: None),
):
    """
    提交 MPI 作业

    提交并行计算作业到调度器。
    """
    scheduler = get_scheduler()

    # 构建作业配置
    config = MPIJobConfig(
        executable=request.executable,
        arguments=request.arguments,
        working_dir=request.working_dir,
        num_processes=request.num_processes,
        processes_per_node=request.processes_per_node,
        num_nodes=request.num_nodes,
        mpi_backend=MPIBackend(request.mpi_backend),
        scheduler=SchedulerType(request.scheduler),
        wall_time=request.wall_time,
        memory_per_core_mb=request.memory_per_core_mb,
        output_file=request.output_file,
        error_file=request.error_file,
    )

    # 提交作业
    try:
        job_id = scheduler.submit_job(config, SchedulerType(request.scheduler))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Job submission failed: {str(e)}")

    job_status = scheduler.get_job_status(job_id)

    return JobResponse(
        job_id=job_id,
        status=job_status.status if job_status else "unknown",
        num_processes=config.num_processes,
        submit_time=job_status.submit_time.isoformat() if job_status else datetime.utcnow().isoformat(),
        start_time=job_status.start_time.isoformat() if job_status and job_status.start_time else None,
        end_time=job_status.end_time.isoformat() if job_status and job_status.end_time else None,
        nodes=job_status.nodes,
        exit_code=job_status.exit_code,
        error_message=job_status.error_message,
    )


@router.post("/jobs/openfoam", response_model=JobResponse)
async def submit_openfoam_job(
    request: OpenFOAMJobRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(lambda: None),
):
    """
    提交 OpenFOAM 并行作业

    自动处理域分解、并行求解和结果重构。
    """
    scheduler = get_scheduler()

    # 生成 MPI 配置
    config = run_openfoam_parallel(
        case_path=request.case_path,
        solver=request.solver,
        num_cores=request.num_cores,
        decomposer=request.decomposer,
    )

    # 提交作业
    job_id = scheduler.submit_job(config)

    job_status = scheduler.get_job_status(job_id)

    return JobResponse(
        job_id=job_id,
        status=job_status.status if job_status else "unknown",
        num_processes=config.num_processes,
        submit_time=job_status.submit_time.isoformat() if job_status else datetime.utcnow().isoformat(),
        nodes=job_status.nodes,
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job_status(
    job_id: str,
    current_user: User = Depends(lambda: None),
):
    """
    获取作业状态

    返回指定作业的当前状态。
    """
    scheduler = get_scheduler()
    job_status = scheduler.get_job_status(job_id)

    if not job_status:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobResponse(
        job_id=job_status.job_id,
        status=job_status.status,
        num_processes=job_status.num_processes,
        submit_time=job_status.submit_time.isoformat(),
        start_time=job_status.start_time.isoformat() if job_status.start_time else None,
        end_time=job_status.end_time.isoformat() if job_status.end_time else None,
        nodes=job_status.nodes,
        exit_code=job_status.exit_code,
        error_message=job_status.error_message,
    )


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: str,
    current_user: User = Depends(lambda: None),
):
    """
    取消作业

    尝试取消正在运行或排队的作业。
    """
    scheduler = get_scheduler()

    success = scheduler.cancel_job(job_id)

    if not success:
        raise HTTPException(status_code=400, detail="Failed to cancel job")

    return {"job_id": job_id, "status": "cancelled"}


@router.get("/jobs")
async def list_jobs(
    status: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(lambda: None),
):
    """
    列出所有作业

    返回所有或按状态过滤的作业列表。
    """
    scheduler = get_scheduler()
    jobs = scheduler.list_jobs()

    # 过滤
    if status:
        jobs = [j for j in jobs if j.status == status]

    return {
        "total": len(jobs),
        "jobs": [
            JobResponse(
                job_id=j.job_id,
                status=j.status,
                num_processes=j.num_processes,
                submit_time=j.submit_time.isoformat(),
                start_time=j.start_time.isoformat() if j.start_time else None,
                end_time=j.end_time.isoformat() if j.end_time else None,
                nodes=j.nodes,
                exit_code=j.exit_code,
                error_message=j.error_message,
            )
            for j in jobs[:limit]
        ],
    }


@router.get("/nodes")
async def list_nodes(
    current_user: User = Depends(lambda: None),
):
    """
    列出计算节点

    返回集群中可用的计算节点信息。
    """
    env = get_environment()
    nodes = env.detect_cluster_nodes()

    return {
        "nodes": [
            {
                "name": n.name,
                "cores": n.cores,
                "memory_gb": n.memory_gb,
                "available": n.available,
                "properties": n.properties,
            }
            for n in nodes
        ],
        "total_cores": sum(n.cores for n in nodes),
        "available_cores": sum(n.cores for n in nodes if n.available),
    }


@router.post("/hostfile")
async def create_hostfile(
    nodes: List[str],
    path: str,
    current_user: User = Depends(lambda: None),
):
    """
    创建 MPI hostfile

    为指定的节点列表创建 hostfile。
    """
    env = get_environment()

    hostfile_path = Path(path)
    hostfile_path.parent.mkdir(parents=True, exist_ok=True)

    # 获取节点信息
    all_nodes = {n.name: n for n in env.detect_cluster_nodes()}

    with open(hostfile_path, "w") as f:
        for node_name in nodes:
            if node_name in all_nodes:
                node = all_nodes[node_name]
                f.write(f"{node_name} slots={node.cores}\n")
            else:
                f.write(f"{node_name} slots=1\n")

    return {
        "path": str(hostfile_path),
        "nodes": nodes,
    }
