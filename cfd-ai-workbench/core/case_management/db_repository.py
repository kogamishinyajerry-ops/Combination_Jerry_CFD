"""
优化案例管理模块 - 数据库版本

提供优化历史的保存、加载、版本管理和数据库持久化存储。
"""

from __future__ import annotations

import logging
import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from core.domain.models import (
    OptimizationCase as DBOptimizationCase,
    OptimizationCaseStatus,
)
from core.parametric import (
    OptimizationResult,
)
from core.benchmark import CaseResult, ComparisonMetric

logger = logging.getLogger(__name__)


class CaseStatus(Enum):
    """案例状态"""
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


@dataclass
class OptimizationCase:
    """
    优化案例 (领域模型)

    包含参数化研究、优化任务和结果。
    """
    case_id: str
    name: str
    description: str = ""
    status: CaseStatus = CaseStatus.DRAFT
    created_at: datetime = None
    updated_at: datetime = None
    created_by: str = ""

    # 参数化研究数据
    parameters: List[Dict[str, Any]] = None
    objectives: List[Dict[str, Any]] = None
    constraints: List[Dict[str, Any]] = None

    # 优化配置
    optimization_method: str = "genetic"
    optimization_config: Dict[str, Any] = None

    # 结果数据
    study_id: Optional[str] = None
    optimization_result: Optional[Dict[str, Any]] = None
    case_results: List[str] = None

    # 元数据
    tags: List[str] = None
    parent_case_id: Optional[str] = None
    version: int = 1
    is_favorite: bool = False

    # Internal DB reference
    _db_id: Optional[int] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()
        if self.parameters is None:
            self.parameters = []
        if self.objectives is None:
            self.objectives = []
        if self.constraints is None:
            self.constraints = []
        if self.optimization_config is None:
            self.optimization_config = {}
        if self.case_results is None:
            self.case_results = []
        if self.tags is None:
            self.tags = []

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "case_id": self.case_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value if isinstance(self.status, CaseStatus) else self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_by": self.created_by,
            "parameters": self.parameters,
            "objectives": self.objectives,
            "constraints": self.constraints,
            "optimization_method": self.optimization_method,
            "optimization_config": self.optimization_config,
            "study_id": self.study_id,
            "optimization_result": self.optimization_result,
            "case_results": self.case_results,
            "tags": self.tags,
            "parent_case_id": self.parent_case_id,
            "version": self.version,
            "is_favorite": self.is_favorite,
        }

    def get_hash(self) -> str:
        """计算案例内容的哈希（用于检测变更）"""
        import hashlib
        content = f"{self.name}{self.parameters}{self.objectives}"
        return hashlib.md5(content.encode()).hexdigest()[:16]


def _db_to_domain(db_case: DBOptimizationCase) -> OptimizationCase:
    """将数据库模型转换为领域模型"""
    return OptimizationCase(
        case_id=db_case.case_id,
        name=db_case.name,
        description=db_case.description or "",
        status=CaseStatus(db_case.status),
        created_at=db_case.created_at,
        updated_at=db_case.updated_at,
        created_by=db_case.created_by or "",
        parameters=db_case.parameters or [],
        objectives=db_case.objectives or [],
        constraints=db_case.constraints or [],
        optimization_method=db_case.optimization_method,
        optimization_config=db_case.optimization_config or {},
        study_id=db_case.study_id,
        optimization_result=db_case.optimization_result,
        tags=db_case.tags or [],
        parent_case_id=db_case.parent_case_id,
        version=db_case.version,
        is_favorite=db_case.is_favorite,
        _db_id=db_case.id,
    )


def _domain_to_db(domain_case: OptimizationCase) -> DBOptimizationCase:
    """将领域模型转换为数据库模型"""
    return DBOptimizationCase(
        id=domain_case._db_id,
        case_id=domain_case.case_id,
        name=domain_case.name,
        description=domain_case.description,
        status=domain_case.status.value if isinstance(domain_case.status, CaseStatus) else domain_case.status,
        created_by=domain_case.created_by,
        parameters=domain_case.parameters,
        objectives=domain_case.objectives,
        constraints=domain_case.constraints,
        optimization_method=domain_case.optimization_method,
        optimization_config=domain_case.optimization_config,
        study_id=domain_case.study_id,
        optimization_result=domain_case.optimization_result,
        tags=domain_case.tags,
        parent_case_id=domain_case.parent_case_id,
        version=domain_case.version,
        is_favorite=domain_case.is_favorite,
        created_at=domain_case.created_at,
        updated_at=domain_case.updated_at,
    )


class DatabaseCaseRepository:
    """
    数据库案例仓库

    使用 SQLAlchemy 管理优化案例的持久化存储和检索。
    """

    def __init__(self, session: Session):
        self.session = session

    def save(self, case: OptimizationCase) -> OptimizationCase:
        """
        保存案例

        Args:
            case: 优化案例

        Returns:
            保存后的案例
        """
        case.updated_at = datetime.utcnow()

        # 查找是否已存在
        db_case = self.session.query(DBOptimizationCase).filter(
            DBOptimizationCase.case_id == case.case_id
        ).first()

        if db_case:
            # 更新现有记录
            db_case.name = case.name
            db_case.description = case.description
            db_case.status = case.status.value if isinstance(case.status, CaseStatus) else case.status
            db_case.updated_at = case.updated_at
            db_case.created_by = case.created_by
            db_case.parameters = case.parameters
            db_case.objectives = case.objectives
            db_case.constraints = case.constraints
            db_case.optimization_method = case.optimization_method
            db_case.optimization_config = case.optimization_config
            db_case.study_id = case.study_id
            db_case.optimization_result = case.optimization_result
            db_case.tags = case.tags
            db_case.parent_case_id = case.parent_case_id
            db_case.version = case.version
            db_case.is_favorite = case.is_favorite
        else:
            # 创建新记录
            db_case = _domain_to_db(case)
            self.session.add(db_case)

        self.session.flush()
        case._db_id = db_case.id

        logger.info(f"Saved optimization case: {case.case_id}")
        return case

    def load(self, case_id: str) -> Optional[OptimizationCase]:
        """
        加载案例

        Args:
            case_id: 案例 ID

        Returns:
            OptimizationCase 或 None
        """
        db_case = self.session.query(DBOptimizationCase).filter(
            DBOptimizationCase.case_id == case_id
        ).first()

        if not db_case:
            return None

        return _db_to_domain(db_case)

    def list(
        self,
        status: Optional[CaseStatus] = None,
        tags: Optional[List[str]] = None,
        created_by: Optional[str] = None,
        favorites_only: bool = False,
        limit: int = 100,
    ) -> List[OptimizationCase]:
        """
        列出案例

        Args:
            status: 按状态过滤
            tags: 按标签过滤
            created_by: 按创建者过滤
            favorites_only: 仅显示收藏
            limit: 限制数量

        Returns:
            案例列表
        """
        query = self.session.query(DBOptimizationCase)

        # 状态过滤
        if status:
            query = query.filter(DBOptimizationCase.status == status.value)

        # 标签过滤 (JSON contains)
        if tags:
            for tag in tags:
                query = query.filter(DBOptimizationCase.tags.contains(tag))

        # 创建者过滤
        if created_by:
            query = query.filter(DBOptimizationCase.created_by == created_by)

        # 收藏过滤
        if favorites_only:
            query = query.filter(DBOptimizationCase.is_favorite == True)

        # 排序和限制
        query = query.order_by(DBOptimizationCase.created_at.desc()).limit(limit)

        return [_db_to_domain(db_case) for db_case in query.all()]

    def delete(self, case_id: str) -> bool:
        """
        删除案例

        Args:
            case_id: 案例 ID

        Returns:
            是否删除成功
        """
        db_case = self.session.query(DBOptimizationCase).filter(
            DBOptimizationCase.case_id == case_id
        ).first()

        if not db_case:
            return False

        self.session.delete(db_case)
        logger.info(f"Deleted optimization case: {case_id}")
        return True

    def create_version(
        self,
        case_id: str,
        changes: Dict[str, Any],
    ) -> OptimizationCase:
        """
        创建案例新版本

        Args:
            case_id: 原案例 ID
            changes: 要更改的字段

        Returns:
            新版本案例
        """
        original = self.load(case_id)
        if not original:
            raise ValueError(f"Case {case_id} not found")

        # 创建新版本
        new_case_id = f"{case_id}-v{original.version + 1}"

        # 获取原版本的版本号
        db_case = self.session.query(DBOptimizationCase).filter(
            DBOptimizationCase.case_id == case_id
        ).first()

        new_version = db_case.version + 1 if db_case else original.version + 1

        new_case = OptimizationCase(
            case_id=new_case_id,
            name=original.name,
            description=original.description,
            created_by=original.created_by,
            tags=original.tags.copy(),
            parent_case_id=case_id,
            version=new_version,
            parameters=original.parameters.copy(),
            objectives=original.objectives.copy(),
            constraints=original.constraints.copy() if original.constraints else [],
            optimization_method=original.optimization_method,
            optimization_config=original.optimization_config.copy() if original.optimization_config else {},
        )

        # 应用更改
        for key, value in changes.items():
            if hasattr(new_case, key):
                setattr(new_case, key, value)

        return self.save(new_case)

    def get_version_history(
        self,
        case_id: str,
    ) -> List[OptimizationCase]:
        """
        获取案例版本历史

        Args:
            case_id: 案例 ID

        Returns:
            按版本顺序排列的案例列表
        """
        versions = []

        current = case_id
        while current:
            case = self.load(current)
            if case:
                versions.append(case)
                current = case.parent_case_id
            else:
                break

        return versions

    def search(
        self,
        query: str,
        limit: int = 20,
    ) -> List[OptimizationCase]:
        """
        搜索案例

        Args:
            query: 搜索关键词
            limit: 限制数量

        Returns:
            匹配的案例列表
        """
        query_lower = f"%{query.lower()}%"

        results = self.session.query(DBOptimizationCase).filter(
            or_(
                DBOptimizationCase.name.ilike(query_lower),
                DBOptimizationCase.description.ilike(query_lower),
            )
        ).limit(limit).all()

        return [_db_to_domain(r) for r in results]

    def add_tag(self, case_id: str, tag: str) -> bool:
        """添加标签"""
        case = self.load(case_id)
        if not case:
            return False

        if tag not in case.tags:
            case.tags.append(tag)
            self.save(case)

        return True

    def remove_tag(self, case_id: str, tag: str) -> bool:
        """移除标签"""
        case = self.load(case_id)
        if not case:
            return False

        if tag in case.tags:
            case.tags.remove(tag)
            self.save(case)

        return True

    def toggle_favorite(self, case_id: str) -> bool:
        """切换收藏状态"""
        case = self.load(case_id)
        if not case:
            return False

        case.is_favorite = not case.is_favorite
        self.save(case)

        return case.is_favorite


# 全局仓库实例（向后兼容）
_repository: Optional[DatabaseCaseRepository] = None


def get_repository() -> DatabaseCaseRepository:
    """获取全局案例仓库"""
    global _repository
    if _repository is None:
        # 使用默认数据库上下文
        from core.storage.database import get_db_sync
        session = get_db_sync()
        _repository = DatabaseCaseRepository(session)
    return _repository


def create_optimization_case(
    name: str,
    parameters: List[Dict[str, Any]],
    objectives: List[Dict[str, Any]],
    created_by: str = "",
    description: str = "",
) -> OptimizationCase:
    """
    创建优化案例

    Args:
        name: 案例名称
        parameters: 参数列表
        objectives: 目标列表
        created_by: 创建者 ID
        description: 描述

    Returns:
        OptimizationCase
    """
    case_id = f"opt-case-{uuid.uuid4().hex[:12]}"

    return OptimizationCase(
        case_id=case_id,
        name=name,
        description=description,
        created_by=created_by,
        parameters=parameters,
        objectives=objectives,
    )


def save_optimization_result(
    case_id: str,
    optimization_result: OptimizationResult,
) -> None:
    """
    保存优化结果

    Args:
        case_id: 案例 ID
        optimization_result: 优化结果
    """
    repository = get_repository()
    case = repository.load(case_id)

    if case:
        case.optimization_result = optimization_result.to_dict()
        case.status = CaseStatus.COMPLETED
        repository.save(case)


def load_optimization_history(
    case_id: str,
) -> Optional[Dict[str, Any]]:
    """
    加载优化历史

    Args:
        case_id: 案例 ID

    Returns:
        优化历史数据
    """
    repository = get_repository()

    # 获取版本历史
    versions = repository.get_version_history(case_id)

    if not versions:
        return None

    return {
        "case_id": case_id,
        "versions": [v.to_dict() for v in versions],
        "total_versions": len(versions),
    }
