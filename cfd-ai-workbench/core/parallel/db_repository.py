"""
MPI 并行作业 - 数据库存储版本

使用 SQLAlchemy 替代内存存储。
"""

import logging
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import and_

from core.domain.models import MPIJob


class JobStatus(Enum):
    """作业状态"""
    PENDING = "pending"
    SUBMITTED = "submitted"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class JobInfo:
    """作业信息"""
    job_id: str
    job_name: Optional[str] = None
    solver: Optional[str] = None
    case_path: Optional[str] = None
    num_cores: int = 1
    nodes: List[str] = None
    scheduler: Optional[str] = None
    status: JobStatus = JobStatus.PENDING
    submit_time: Optional[datetime] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    exit_code: Optional[int] = None
    output_path: Optional[str] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        if self.nodes is None:
            self.nodes = []

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "job_id": self.job_id,
            "job_name": self.job_name,
            "solver": self.solver,
            "case_path": self.case_path,
            "num_cores": self.num_cores,
            "nodes": self.nodes,
            "scheduler": self.scheduler,
            "status": self.status.value if isinstance(self.status, JobStatus) else self.status,
            "submit_time": self.submit_time.isoformat() if self.submit_time else None,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "exit_code": self.exit_code,
            "output_path": self.output_path,
            "error_message": self.error_message,
        }


def _db_to_job_info(db_job: MPIJob) -> JobInfo:
    """将数据库模型转换为 JobInfo"""
    return JobInfo(
        job_id=db_job.job_id,
        job_name=db_job.job_name,
        solver=db_job.solver,
        case_path=db_job.case_path,
        num_cores=db_job.num_cores,
        nodes=db_job.nodes or [],
        scheduler=db_job.scheduler,
        status=JobStatus(db_job.status),
        submit_time=db_job.submit_time,
        start_time=db_job.start_time,
        end_time=db_job.end_time,
        exit_code=db_job.exit_code,
        output_path=db_job.output_path,
        error_message=db_job.error_message,
    )


def _job_info_to_db(job_info: JobInfo) -> MPIJob:
    """将 JobInfo 转换为数据库模型"""
    return MPIJob(
        job_id=job_info.job_id,
        job_name=job_info.job_name,
        solver=job_info.solver,
        case_path=job_info.case_path,
        num_cores=job_info.num_cores,
        nodes=job_info.nodes,
        scheduler=job_info.scheduler,
        status=job_info.status.value if isinstance(job_info.status, JobStatus) else job_info.status,
        submit_time=job_info.submit_time,
        start_time=job_info.start_time,
        end_time=job_info.end_time,
        exit_code=job_info.exit_code,
        output_path=job_info.output_path,
        error_message=job_info.error_message,
    )


class DatabaseJobScheduler:
    """
    数据库版本的 MPI 作业调度器

    使用数据库存储作业状态。
    """

    def __init__(self, session: Session):
        self.session = session

    def submit_job(
        self,
        solver: str,
        case_path: str,
        num_cores: int = 1,
        nodes: List[str] = None,
        scheduler: str = None,
        job_name: str = None,
    ) -> str:
        """提交新作业"""
        job_id = f"mpi-{uuid.uuid4().hex[:12]}"

        job = MPIJob(
            job_id=job_id,
            job_name=job_name or f"MPI Job {job_id}",
            solver=solver,
            case_path=case_path,
            num_cores=num_cores,
            nodes=nodes or [],
            scheduler=scheduler,
            status=JobStatus.SUBMITTED.value,
            submit_time=datetime.utcnow(),
        )

        self.session.add(job)
        self.session.flush()

        logger.info(f"Submitted MPI job: {job_id}")
        return job_id

    def get_job_status(self, job_id: str) -> Optional[JobInfo]:
        """获取作业状态"""
        db_job = self.session.query(MPIJob).filter(
            MPIJob.job_id == job_id
        ).first()

        if not db_job:
            return None

        return _db_to_job_info(db_job)

    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        exit_code: int = None,
        error_message: str = None,
        output_path: str = None,
    ) -> bool:
        """更新作业状态"""
        db_job = self.session.query(MPIJob).filter(
            MPIJob.job_id == job_id
        ).first()

        if not db_job:
            return False

        db_job.status = status.value if isinstance(status, JobStatus) else status

        if status == JobStatus.RUNNING and not db_job.start_time:
            db_job.start_time = datetime.utcnow()

        if status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
            db_job.end_time = datetime.utcnow()

        if exit_code is not None:
            db_job.exit_code = exit_code

        if error_message:
            db_job.error_message = error_message

        if output_path:
            db_job.output_path = output_path

        logger.info(f"Updated job {job_id} status to {status.value}")
        return True

    def cancel_job(self, job_id: str) -> bool:
        """取消作业"""
        return self.update_job_status(job_id, JobStatus.CANCELLED)

    def list_jobs(
        self,
        status: JobStatus = None,
        limit: int = 100,
    ) -> List[JobInfo]:
        """列出作业"""
        query = self.session.query(MPIJob)

        if status:
            query = query.filter(MPIJob.status == status.value)

        db_jobs = query.order_by(MPIJob.created_at.desc()).limit(limit).all()

        return [_db_to_job_info(job) for job in db_jobs]

    def delete_job(self, job_id: str) -> bool:
        """删除作业记录"""
        db_job = self.session.query(MPIJob).filter(
            MPIJob.job_id == job_id
        ).first()

        if not db_job:
            return False

        self.session.delete(db_job)
        logger.info(f"Deleted job record: {job_id}")
        return True

    def get_active_jobs(self) -> List[JobInfo]:
        """获取活动作业（运行中或已提交）"""
        return self.list_jobs(status=None) + [
            job for job in self.list_jobs(status=None)
            if job.status in [JobStatus.SUBMITTED, JobStatus.RUNNING]
        ]


class MPIRepository:
    """
    MPI 作业仓库

    统一管理 MPI 作业的数据库访问。
    """

    def __init__(self, session: Session):
        self.session = session
        self.scheduler = DatabaseJobScheduler(session)

    def submit_job(
        self,
        solver: str,
        case_path: str,
        num_cores: int = 1,
        nodes: List[str] = None,
        scheduler: str = None,
        job_name: str = None,
    ) -> str:
        """提交新作业"""
        return self.scheduler.submit_job(
            solver=solver,
            case_path=case_path,
            num_cores=num_cores,
            nodes=nodes,
            scheduler=scheduler,
            job_name=job_name,
        )

    def get_job_status(self, job_id: str) -> Optional[JobInfo]:
        """获取作业状态"""
        return self.scheduler.get_job_status(job_id)

    def list_jobs(self, status: str = None, limit: int = 100) -> List[JobInfo]:
        """列出作业"""
        job_status = JobStatus(status) if status else None
        return self.scheduler.list_jobs(status=job_status, limit=limit)

    def cancel_job(self, job_id: str) -> bool:
        """取消作业"""
        return self.scheduler.cancel_job(job_id)

    def delete_job(self, job_id: str) -> bool:
        """删除作业"""
        return self.scheduler.delete_job(job_id)


# 全局仓库实例
_mpi_repository: Optional[MPIRepository] = None


def get_mpi_repository() -> MPIRepository:
    """获取全局 MPI 仓库"""
    global _mpi_repository
    if _mpi_repository is None:
        from core.storage.database import get_db_sync
        session = get_db_sync()
        _mpi_repository = MPIRepository(session)
    return _mpi_repository
