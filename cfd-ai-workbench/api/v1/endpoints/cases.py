"""
优化案例管理 API 端点

提供优化案例的 CRUD、版本管理和标签功能。
"""

from __future__ import annotations

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from core.case_management.repository import (
    CaseRepository,
    OptimizationCase,
    CaseStatus,
    get_repository,
    create_optimization_case,
    save_optimization_result,
    load_optimization_history,
)
from core.permissions import User, require_permission, Permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cases", tags=["Case Management"])


# =============================================================================
# Request/Response Models
# =============================================================================

class CaseCreateRequest(BaseModel):
    """创建案例请求"""
    name: str
    description: str = ""
    parameters: List[Dict[str, Any]]
    objectives: List[Dict[str, Any]]
    tags: List[str] = []
    optimization_method: str = "genetic"
    optimization_config: Dict[str, Any] = {}


class CaseUpdateRequest(BaseModel):
    """更新案例请求"""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    tags: Optional[List[str]] = None


class CaseResponse(BaseModel):
    """案例响应"""
    case_id: str
    name: str
    description: str
    status: str
    created_at: str
    updated_at: str
    created_by: str
    parameters: List[Dict[str, Any]]
    objectives: List[Dict[str, Any]]
    tags: List[str]
    optimization_method: str
    version: int
    is_favorite: bool
    parent_case_id: Optional[str]
    optimization_result: Optional[Dict[str, Any]]


class CaseListResponse(BaseModel):
    """案例列表响应"""
    total: int
    cases: List[CaseResponse]


# =============================================================================
# API Endpoints
# =============================================================================

@router.post("", response_model=CaseResponse, status_code=201)
async def create_case(
    request: CaseCreateRequest,
    current_user: User = Depends(lambda: None),
) -> CaseResponse:
    """
    创建新的优化案例

    创建一个新的优化案例，包含参数定义和优化目标。
    """
    case = create_optimization_case(
        name=request.name,
        parameters=request.parameters,
        objectives=request.objectives,
        created_by=current_user.id if current_user else "",
        description=request.description,
    )

    case.tags = request.tags
    case.optimization_method = request.optimization_method
    case.optimization_config = request.optimization_config

    repository = get_repository()
    saved_case = repository.save(case)

    return CaseResponse(
        case_id=saved_case.case_id,
        name=saved_case.name,
        description=saved_case.description,
        status=saved_case.status.value,
        created_at=saved_case.created_at.isoformat(),
        updated_at=saved_case.updated_at.isoformat(),
        created_by=saved_case.created_by,
        parameters=saved_case.parameters,
        objectives=saved_case.objectives,
        tags=saved_case.tags,
        optimization_method=saved_case.optimization_method,
        version=saved_case.version,
        is_favorite=saved_case.is_favorite,
        parent_case_id=saved_case.parent_case_id,
        optimization_result=saved_case.optimization_result,
    )


@router.get("", response_model=CaseListResponse)
async def list_cases(
    status: Optional[str] = None,
    tags: Optional[List[str]] = None,
    favorites_only: bool = False,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(lambda: None),
) -> CaseListResponse:
    """
    列出优化案例

    支持按状态、标签和收藏过滤。
    """
    repository = get_repository()

    status_filter = CaseStatus(status) if status else None

    cases = repository.list(
        status=status_filter,
        tags=tags,
        favorites_only=favorites_only,
        limit=limit,
    )

    return CaseListResponse(
        total=len(repository.list()),  # 总数（未过滤）
        cases=[
            CaseResponse(
                case_id=c.case_id,
                name=c.name,
                description=c.description,
                status=c.status.value,
                created_at=c.created_at.isoformat(),
                updated_at=c.updated_at.isoformat(),
                created_by=c.created_by,
                parameters=c.parameters,
                objectives=c.objectives,
                tags=c.tags,
                optimization_method=c.optimization_method,
                version=c.version,
                is_favorite=c.is_favorite,
                parent_case_id=c.parent_case_id,
                optimization_result=c.optimization_result,
            )
            for c in cases
        ],
    )


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: str,
    current_user: User = Depends(lambda: None),
) -> CaseResponse:
    """获取案例详情"""
    repository = get_repository()
    case = repository.load(case_id)

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return CaseResponse(
        case_id=case.case_id,
        name=case.name,
        description=case.description,
        status=case.status.value,
        created_at=case.created_at.isoformat(),
        updated_at=case.updated_at.isoformat(),
        created_by=case.created_by,
        parameters=case.parameters,
        objectives=case.objectives,
        tags=case.tags,
        optimization_method=case.optimization_method,
        version=case.version,
        is_favorite=case.is_favorite,
        parent_case_id=case.parent_case_id,
        optimization_result=case.optimization_result,
    )


@router.put("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: str,
    request: CaseUpdateRequest,
    current_user: User = Depends(lambda: None),
) -> CaseResponse:
    """更新案例"""
    repository = get_repository()
    case = repository.load(case_id)

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # 更新字段
    if request.name is not None:
        case.name = request.name
    if request.description is not None:
        case.description = request.description
    if request.status is not None:
        case.status = CaseStatus(request.status)
    if request.tags is not None:
        case.tags = request.tags

    saved_case = repository.save(case)

    return CaseResponse(
        case_id=saved_case.case_id,
        name=saved_case.name,
        description=saved_case.description,
        status=saved_case.status.value,
        created_at=saved_case.created_at.isoformat(),
        updated_at=saved_case.updated_at.isoformat(),
        created_by=saved_case.created_by,
        parameters=saved_case.parameters,
        objectives=saved_case.objectives,
        tags=saved_case.tags,
        optimization_method=saved_case.optimization_method,
        version=saved_case.version,
        is_favorite=saved_case.is_favorite,
        parent_case_id=saved_case.parent_case_id,
        optimization_result=saved_case.optimization_result,
    )


@router.delete("/{case_id}")
async def delete_case(
    case_id: str,
    current_user: User = Depends(lambda: None),
):
    """删除案例"""
    repository = get_repository()

    success = repository.delete(case_id)

    if not success:
        raise HTTPException(status_code=404, detail="Case not found")

    return {"message": f"Case {case_id} deleted"}


@router.post("/{case_id}/versions")
async def create_version(
    case_id: str,
    changes: Dict[str, Any],
    current_user: User = Depends(lambda: None),
):
    """
    创建案例新版本

    基于现有案例创建新版本，保留原始案例不变。
    """
    repository = get_repository()

    try:
        new_case = repository.create_version(case_id, changes)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {
        "case_id": new_case.case_id,
        "version": new_case.version,
        "parent_case_id": new_case.parent_case_id,
        "message": "New version created",
    }


@router.get("/{case_id}/versions")
async def get_version_history(
    case_id: str,
    current_user: User = Depends(lambda: None),
):
    """
    获取案例版本历史

    返回案例的所有版本及其关系。
    """
    history = load_optimization_history(case_id)

    if not history:
        raise HTTPException(status_code=404, detail="Case not found")

    return history


@router.post("/{case_id}/favorite")
async def toggle_favorite(
    case_id: str,
    current_user: User = Depends(lambda: None),
):
    """
    切换收藏状态

    添加或移除案例的收藏标记。
    """
    repository = get_repository()
    is_favorite = repository.toggle_favorite(case_id)

    return {
        "case_id": case_id,
        "is_favorite": is_favorite,
    }


@router.post("/{case_id}/tags")
async def add_tag(
    case_id: str,
    tag: str,
    current_user: User = Depends(lambda: None),
):
    """添加标签到案例"""
    repository = get_repository()
    success = repository.add_tag(case_id, tag)

    if not success:
        raise HTTPException(status_code=404, detail="Case not found")

    return {"message": f"Tag '{tag}' added to case {case_id}"}


@router.delete("/{case_id}/tags/{tag}")
async def remove_tag(
    case_id: str,
    tag: str,
    current_user: User = Depends(lambda: None),
):
    """从案例移除标签"""
    repository = get_repository()
    success = repository.remove_tag(case_id, tag)

    if not success:
        raise HTTPException(status_code=404, detail="Case or tag not found")

    return {"message": f"Tag '{tag}' removed from case {case_id}"}


@router.get("/search")
async def search_cases(
    query: str = Query(..., description="Search query"),
    limit: int = 20,
    current_user: User = Depends(lambda: None),
):
    """
    搜索案例

    按名称和标签搜索案例。
    """
    repository = get_repository()
    cases = repository.search(query, limit)

    return {
        "query": query,
        "total": len(cases),
        "cases": [
            {
                "case_id": c.case_id,
                "name": c.name,
                "description": c.description,
                "status": c.status.value,
                "tags": c.tags,
            }
            for c in cases
        ],
    }


@router.get("/tags/summary")
async def get_tags_summary(
    current_user: User = Depends(lambda: None),
):
    """
    获取标签摘要

    返回所有标签及其使用次数。
    """
    repository = get_repository()
    all_cases = repository.list()

    tag_counts: Dict[str, int] = {}

    for case in all_cases:
        for tag in case.tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    # 按使用次数排序
    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "tags": [
            {"tag": tag, "count": count}
            for tag, count in sorted_tags
        ],
        "total_tags": len(sorted_tags),
    }
