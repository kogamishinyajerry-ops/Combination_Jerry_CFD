"""
参数化研究 - 数据库存储版本

使用 SQLAlchemy 替代文件存储。
"""

import logging
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import and_

from core.domain.models import (
    ParametricStudy as DBParametricStudy,
    StudySample as DBStudySample,
)


class StudyStatus(Enum):
    """研究状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class StudySample:
    """研究样本"""
    sample_id: str
    study_id: str
    sample_index: int
    parameter_values: Dict[str, float] = None
    objective_values: Dict[str, float] = None
    status: StudyStatus = StudyStatus.PENDING
    job_id: Optional[str] = None
    execution_time: Optional[float] = None
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def __post_init__(self):
        if self.parameter_values is None:
            self.parameter_values = {}
        if self.objective_values is None:
            self.objective_values = {}

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "sample_id": self.sample_id,
            "study_id": self.study_id,
            "sample_index": self.sample_index,
            "parameter_values": self.parameter_values,
            "objective_values": self.objective_values,
            "status": self.status.value if isinstance(self.status, StudyStatus) else self.status,
            "job_id": self.job_id,
            "execution_time": self.execution_time,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class ParametricStudyInfo:
    """参数化研究信息"""
    study_id: str
    name: str
    description: str = ""
    status: StudyStatus = StudyStatus.PENDING
    created_by: str = ""
    parameters: List[Dict[str, Any]] = None
    objectives: List[Dict[str, Any]] = None
    sampling_method: str = "latin_hypercube"
    num_samples: int = 10
    parallel: bool = False
    num_cores: Optional[int] = None
    samples_completed: int = 0
    samples_total: int = 0
    sensitivity_results: Optional[Dict[str, Any]] = None
    pareto_front: Optional[Dict[str, Any]] = None
    case_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def __post_init__(self):
        if self.parameters is None:
            self.parameters = []
        if self.objectives is None:
            self.objectives = []

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "study_id": self.study_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value if isinstance(self.status, StudyStatus) else self.status,
            "created_by": self.created_by,
            "parameters": self.parameters,
            "objectives": self.objectives,
            "sampling_method": self.sampling_method,
            "num_samples": self.num_samples,
            "parallel": self.parallel,
            "num_cores": self.num_cores,
            "samples_completed": self.samples_completed,
            "samples_total": self.samples_total,
            "sensitivity_results": self.sensitivity_results,
            "pareto_front": self.pareto_front,
            "case_id": self.case_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


def _db_to_study_sample(db_sample: DBStudySample) -> StudySample:
    """将数据库模型转换为 StudySample"""
    return StudySample(
        sample_id=db_sample.sample_id,
        study_id=db_sample.study_id,
        sample_index=db_sample.sample_index,
        parameter_values=db_sample.parameter_values,
        objective_values=db_sample.objective_values,
        status=StudyStatus(db_sample.status),
        job_id=db_sample.job_id,
        execution_time=db_sample.execution_time,
        error_message=db_sample.error_message,
        created_at=db_sample.created_at,
        started_at=db_sample.started_at,
        completed_at=db_sample.completed_at,
    )


def _study_sample_to_db(sample: StudySample) -> DBStudySample:
    """将 StudySample 转换为数据库模型"""
    return DBStudySample(
        sample_id=sample.sample_id,
        study_id=sample.study_id,
        sample_index=sample.sample_index,
        parameter_values=sample.parameter_values,
        objective_values=sample.objective_values,
        status=sample.status.value if isinstance(sample.status, StudyStatus) else sample.status,
        job_id=sample.job_id,
        execution_time=sample.execution_time,
        error_message=sample.error_message,
        created_at=sample.created_at,
        started_at=sample.started_at,
        completed_at=sample.completed_at,
    )


def _db_to_study_info(db_study: DBParametricStudy) -> ParametricStudyInfo:
    """将数据库模型转换为 ParametricStudyInfo"""
    return ParametricStudyInfo(
        study_id=db_study.study_id,
        name=db_study.name,
        description=db_study.description or "",
        status=StudyStatus(db_study.status),
        created_by=db_study.created_by or "",
        parameters=db_study.parameters,
        objectives=db_study.objectives,
        sampling_method=db_study.sampling_method,
        num_samples=db_study.num_samples,
        parallel=db_study.parallel,
        num_cores=db_study.num_cores,
        samples_completed=db_study.samples_completed,
        samples_total=db_study.samples_total,
        sensitivity_results=db_study.sensitivity_results,
        pareto_front=db_study.pareto_front,
        case_id=db_study.case_id,
        created_at=db_study.created_at,
        updated_at=db_study.updated_at,
        started_at=db_study.started_at,
        completed_at=db_study.completed_at,
    )


def _study_info_to_db(study: ParametricStudyInfo) -> DBParametricStudy:
    """将 ParametricStudyInfo 转换为数据库模型"""
    return DBParametricStudy(
        study_id=study.study_id,
        name=study.name,
        description=study.description,
        status=study.status.value if isinstance(study.status, StudyStatus) else study.status,
        created_by=study.created_by,
        parameters=study.parameters,
        objectives=study.objectives,
        sampling_method=study.sampling_method,
        num_samples=study.num_samples,
        parallel=study.parallel,
        num_cores=study.num_cores,
        samples_completed=study.samples_completed,
        samples_total=study.samples_total,
        sensitivity_results=study.sensitivity_results,
        pareto_front=study.pareto_front,
        case_id=study.case_id,
        created_at=study.created_at,
        updated_at=study.updated_at,
        started_at=study.started_at,
        completed_at=study.completed_at,
    )


class ParametricStudyRepository:
    """
    参数化研究仓库

    统一管理参数化研究的数据库访问。
    """

    def __init__(self, session: Session):
        self.session = session

    def create_study(
        self,
        name: str,
        parameters: List[Dict[str, Any]],
        objectives: List[Dict[str, Any]],
        created_by: str = "",
        description: str = "",
        sampling_method: str = "latin_hypercube",
        num_samples: int = 10,
        parallel: bool = False,
        num_cores: int = None,
    ) -> ParametricStudyInfo:
        """创建新的参数化研究"""
        study_id = f"study-{uuid.uuid4().hex[:12]}"

        study = DBParametricStudy(
            study_id=study_id,
            name=name,
            description=description,
            status=StudyStatus.PENDING.value,
            created_by=created_by,
            parameters=parameters,
            objectives=objectives,
            sampling_method=sampling_method,
            num_samples=num_samples,
            parallel=parallel,
            num_cores=num_cores,
            samples_completed=0,
            samples_total=num_samples,
        )

        self.session.add(study)
        self.session.flush()

        logger.info(f"Created parametric study: {study_id}")
        return _db_to_study_info(study)

    def get_study(self, study_id: str) -> Optional[ParametricStudyInfo]:
        """获取研究"""
        db_study = self.session.query(DBParametricStudy).filter(
            DBParametricStudy.study_id == study_id
        ).first()

        if not db_study:
            return None

        return _db_to_study_info(db_study)

    def list_studies(
        self,
        status: StudyStatus = None,
        created_by: str = None,
        limit: int = 100,
    ) -> List[ParametricStudyInfo]:
        """列出研究"""
        query = self.session.query(DBParametricStudy)

        if status:
            query = query.filter(DBParametricStudy.status == status.value)

        if created_by:
            query = query.filter(DBParametricStudy.created_by == created_by)

        db_studies = query.order_by(DBParametricStudy.created_at.desc()).limit(limit).all()

        return [_db_to_study_info(s) for s in db_studies]

    def update_study_status(
        self,
        study_id: str,
        status: StudyStatus,
    ) -> bool:
        """更新研究状态"""
        db_study = self.session.query(DBParametricStudy).filter(
            DBParametricStudy.study_id == study_id
        ).first()

        if not db_study:
            return False

        db_study.status = status.value if isinstance(status, StudyStatus) else status

        if status == StudyStatus.RUNNING and not db_study.started_at:
            db_study.started_at = datetime.utcnow()

        if status in [StudyStatus.COMPLETED, StudyStatus.FAILED, StudyStatus.CANCELLED]:
            db_study.completed_at = datetime.utcnow()

        db_study.updated_at = datetime.utcnow()

        logger.info(f"Updated study {study_id} status to {status.value}")
        return True

    def update_study_progress(
        self,
        study_id: str,
        samples_completed: int,
    ) -> bool:
        """更新研究进度"""
        db_study = self.session.query(DBParametricStudy).filter(
            DBParametricStudy.study_id == study_id
        ).first()

        if not db_study:
            return False

        db_study.samples_completed = samples_completed
        db_study.updated_at = datetime.utcnow()

        return True

    def delete_study(self, study_id: str) -> bool:
        """删除研究"""
        # 先删除关联的样本
        self.session.query(DBStudySample).filter(
            DBStudySample.study_id == study_id
        ).delete()

        # 删除研究
        db_study = self.session.query(DBParametricStudy).filter(
            DBParametricStudy.study_id == study_id
        ).first()

        if not db_study:
            return False

        self.session.delete(db_study)
        logger.info(f"Deleted study: {study_id}")
        return True

    # ========================================================================
    # Sample Management
    # ========================================================================

    def create_samples(
        self,
        study_id: str,
        parameter_sets: List[Dict[str, float]],
    ) -> List[StudySample]:
        """批量创建样本"""
        samples = []

        for idx, params in enumerate(parameter_sets):
            sample_id = f"{study_id}-s{idx:04d}"

            sample = DBStudySample(
                sample_id=sample_id,
                study_id=study_id,
                sample_index=idx,
                parameter_values=params,
                status=StudyStatus.PENDING.value,
            )

            self.session.add(sample)
            samples.append(sample)

        self.session.flush()

        logger.info(f"Created {len(samples)} samples for study {study_id}")
        return [_db_to_study_sample(s) for s in samples]

    def get_sample(self, sample_id: str) -> Optional[StudySample]:
        """获取样本"""
        db_sample = self.session.query(DBStudySample).filter(
            DBStudySample.sample_id == sample_id
        ).first()

        if not db_sample:
            return None

        return _db_to_study_sample(db_sample)

    def list_samples(
        self,
        study_id: str,
        status: StudyStatus = None,
    ) -> List[StudySample]:
        """列出研究的所有样本"""
        query = self.session.query(DBStudySample).filter(
            DBStudySample.study_id == study_id
        )

        if status:
            query = query.filter(DBStudySample.status == status.value)

        db_samples = query.order_by(DBStudySample.sample_index).all()

        return [_db_to_study_sample(s) for s in db_samples]

    def update_sample(
        self,
        sample_id: str,
        objective_values: Dict[str, float] = None,
        status: StudyStatus = None,
        execution_time: float = None,
        error_message: str = None,
    ) -> bool:
        """更新样本"""
        db_sample = self.session.query(DBStudySample).filter(
            DBStudySample.sample_id == sample_id
        ).first()

        if not db_sample:
            return False

        if objective_values:
            db_sample.objective_values = objective_values

        if status:
            db_sample.status = status.value if isinstance(status, StudyStatus) else status

            if status == StudyStatus.RUNNING and not db_sample.started_at:
                db_sample.started_at = datetime.utcnow()

            if status in [StudyStatus.COMPLETED, StudyStatus.FAILED]:
                db_sample.completed_at = datetime.utcnow()

        if execution_time:
            db_sample.execution_time = execution_time

        if error_message:
            db_sample.error_message = error_message

        db_sample.updated_at = datetime.utcnow()

        return True

    def get_next_pending_sample(
        self,
        study_id: str,
    ) -> Optional[StudySample]:
        """获取下一个待处理的样本"""
        db_sample = self.session.query(DBStudySample).filter(
            and_(
                DBStudySample.study_id == study_id,
                DBStudySample.status == StudyStatus.PENDING.value,
            )
        ).order_by(DBStudySample.sample_index).first()

        if not db_sample:
            return None

        return _db_to_study_sample(db_sample)


# 全局仓库实例
_study_repository: Optional[ParametricStudyRepository] = None


def get_study_repository() -> ParametricStudyRepository:
    """获取全局研究仓库"""
    global _study_repository
    if _study_repository is None:
        from core.storage.database import get_db_sync
        session = get_db_sync()
        _study_repository = ParametricStudyRepository(session)
    return _study_repository
