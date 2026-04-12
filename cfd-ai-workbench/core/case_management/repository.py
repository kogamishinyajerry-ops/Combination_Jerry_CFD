"""
优化案例管理模块

提供优化历史的保存、加载、版本管理和持久化存储。
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import hashlib

from core.parametric import (
    ParametricStudy,
    StudyResult,
    OptimizationResult,
    Parameter,
    Objective,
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
    优化案例

    包含参数化研究、优化任务和结果。
    """
    case_id: str
    name: str
    description: str = ""
    status: CaseStatus = CaseStatus.DRAFT
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = ""

    # 参数化研究数据
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    objectives: List[Dict[str, Any]] = field(default_factory=list)
    constraints: List[Dict[str, Any]] = field(default_factory=list)

    # 优化配置
    optimization_method: str = "genetic"
    optimization_config: Dict[str, Any] = field(default_factory=dict)

    # 结果数据
    study_id: Optional[str] = None
    optimization_result: Optional[Dict[str, Any]] = None
    case_results: List[str] = field(default_factory=list)  # CaseResult IDs

    # 元数据
    tags: List[str] = field(default_factory=list)
    parent_case_id: Optional[str] = None
    version: int = 1
    is_favorite: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "case_id": self.case_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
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
        content = f"{self.name}{self.parameters}{self.objectives}"
        return hashlib.md5(content.encode()).hexdigest()[:16]


class CaseRepository:
    """
    案例仓库

    管理优化案例的持久化存储和检索。
    """

    def __init__(self, storage_path: Path = None):
        self.storage_path = storage_path or Path("workspace/optimization_cases")
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # 案例存储路径
        self.cases_dir = self.storage_path / "cases"
        self.cases_dir.mkdir(exist_ok=True)

        # 索引文件
        self.index_file = self.storage_path / "index.json"
        self.index: Dict[str, Dict[str, Any]] = {}
        self._load_index()

    def _load_index(self) -> None:
        """加载索引文件"""
        if self.index_file.exists():
            try:
                self.index = json.loads(self.index_file.read_text())
            except Exception as e:
                logger.warning(f"Failed to load index: {e}")
                self.index = {}

    def _save_index(self) -> None:
        """保存索引文件"""
        try:
            self.index_file.write_text(json.dumps(self.index, indent=2))
        except Exception as e:
            logger.error(f"Failed to save index: {e}")

    def _get_case_path(self, case_id: str) -> Path:
        """获取案例文件路径"""
        return self.cases_dir / f"{case_id}.json"

    def save(self, case: OptimizationCase) -> OptimizationCase:
        """
        保存案例

        Args:
            case: 优化案例

        Returns:
            保存后的案例
        """
        case.updated_at = datetime.utcnow()

        # 保存到文件
        case_path = self._get_case_path(case.case_id)
        case_path.write_text(json.dumps(case.to_dict(), indent=2))

        # 更新索引
        self.index[case.case_id] = {
            "case_id": case.case_id,
            "name": case.name,
            "status": case.status.value,
            "created_at": case.created_at.isoformat(),
            "updated_at": case.updated_at.isoformat(),
            "created_by": case.created_by,
            "tags": case.tags,
            "is_favorite": case.is_favorite,
            "content_hash": case.get_hash(),
        }

        self._save_index()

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
        case_path = self._get_case_path(case_id)

        if not case_path.exists():
            return None

        try:
            data = json.loads(case_path.read_text())
            return self._dict_to_case(data)
        except Exception as e:
            logger.error(f"Failed to load case {case_id}: {e}")
            return None

    def _dict_to_case(self, data: Dict[str, Any]) -> OptimizationCase:
        """从字典重建案例对象"""
        return OptimizationCase(
            case_id=data["case_id"],
            name=data["name"],
            description=data.get("description", ""),
            status=CaseStatus(data.get("status", "draft")),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            created_by=data.get("created_by", ""),
            parameters=data.get("parameters", []),
            objectives=data.get("objectives", []),
            constraints=data.get("constraints", []),
            optimization_method=data.get("optimization_method", "genetic"),
            optimization_config=data.get("optimization_config", {}),
            study_id=data.get("study_id"),
            optimization_result=data.get("optimization_result"),
            case_results=data.get("case_results", []),
            tags=data.get("tags", []),
            parent_case_id=data.get("parent_case_id"),
            version=data.get("version", 1),
            is_favorite=data.get("is_favorite", False),
        )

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
        cases = []

        for case_id, info in self.index.items():
            # 状态过滤
            if status and info.get("status") != status.value:
                continue

            # 标签过滤
            if tags:
                case_tags = set(info.get("tags", []))
                if not any(tag in case_tags for tag in tags):
                    continue

            # 创建者过滤
            if created_by and info.get("created_by") != created_by:
                continue

            # 收藏过滤
            if favorites_only and not info.get("is_favorite", False):
                continue

            cases.append(self.load(case_id))

            if len(cases) >= limit:
                break

        return cases

    def delete(self, case_id: str) -> bool:
        """
        删除案例

        Args:
            case_id: 案例 ID

        Returns:
            是否删除成功
        """
        case_path = self._get_case_path(case_id)

        if not case_path.exists():
            return False

        case_path.unlink()

        if case_id in self.index:
            del self.index[case_id]
            self._save_index()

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
        new_case = OptimizationCase(
            case_id=new_case_id,
            name=original.name,
            description=original.description,
            created_by=original.created_by,
            tags=original.tags.copy(),
            parent_case_id=case_id,
            version=original.version + 1,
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
        query_lower = query.lower()
        results = []

        for case_id, info in self.index.items():
            # 搜索名称
            if query_lower in info.get("name", "").lower():
                case = self.load(case_id)
                if case:
                    results.append(case)
                continue

            # 搜索标签
            tags = info.get("tags", [])
            if any(query_lower in tag.lower() for tag in tags):
                case = self.load(case_id)
                if case:
                    results.append(case)

            if len(results) >= limit:
                break

        return results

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


# 全局仓库实例
_repository: Optional[CaseRepository] = None


def get_repository() -> CaseRepository:
    """获取全局案例仓库"""
    global _repository
    if _repository is None:
        _repository = CaseRepository()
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
