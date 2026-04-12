"""
并行计算模块

提供 MPI 并行计算支持和作业调度。
"""

from .mpi import (
    MPIBackend,
    SchedulerType,
    NodeInfo,
    MPIJobConfig,
    MPIJobStatus,
    MPIEnvironment,
    MPIJobScheduler,
    create_mpi_job,
    run_openfoam_parallel,
)

__all__ = [
    "MPIBackend",
    "SchedulerType",
    "NodeInfo",
    "MPIJobConfig",
    "MPIJobStatus",
    "MPIEnvironment",
    "MPIJobScheduler",
    "create_mpi_job",
    "run_openfoam_parallel",
]
