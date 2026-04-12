"""
参数化研究 API 端点

提供参数扫描、敏感性分析和优化相关的 API。
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from core.parametric import (
    ParametricStudy,
    StudyRunner,
    Parameter,
    ParameterType,
    Objective,
    SamplingMethod,
    StudyResult,
    ParameterSet,
    OptimizationConfig,
    minimize,
    get_optimizer,
)
from core.permissions import User, require_permission, Permission
from core.async_processing import AsyncServiceMixin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/parametric", tags=["Parametric Study"])


# =============================================================================
# Request/Response Models
# =============================================================================

class ParameterDefinition(BaseModel):
    """参数定义"""
    name: str
    type: str = Field(..., description="continuous, discrete, categorical, fixed")
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    default_value: Optional[float] = None
    values: Optional[List[Any]] = None
    description: str = ""
    units: str = ""


class ObjectiveDefinition(BaseModel):
    """优化目标定义"""
    name: str
    target: str = Field(..., description="minimize or maximize")
    weight: float = 1.0
    threshold: Optional[float] = None


class StudyCreateRequest(BaseModel):
    """创建研究请求"""
    name: str
    parameters: List[ParameterDefinition]
    objectives: List[ObjectiveDefinition] = []
    sampling_method: str = "full_factorial"
    n_samples: Optional[int] = None
    seed: Optional[int] = None
    description: str = ""


class StudyRunRequest(BaseModel):
    """运行研究请求"""
    study_id: str
    executor_config: Dict[str, Any] = {}


class OptimizationRequest(BaseModel):
    """优化请求"""
    name: str
    objective: str  # 目标函数名称或预定义函数
    parameters: Dict[str, Tuple[float, float]]  # 参数边界
    method: str = "genetic"
    config: Dict[str, Any] = {}


class SamplePreviewRequest(BaseModel):
    """样本预览请求"""
    parameters: List[ParameterDefinition]
    method: str = "full_factorial"
    n_samples: Optional[int] = None


class SensitivityAnalysisRequest(BaseModel):
    """敏感性分析请求"""
    study_id: str
    parameter_name: str
    output_name: str


# =============================================================================
# Response Models
# =============================================================================

class ParameterSetResponse(BaseModel):
    """参数集响应"""
    index: int
    parameters: Dict[str, Any]
    metadata: Dict[str, Any] = {}


class StudyResponse(BaseModel):
    """研究响应"""
    study_id: str
    name: str
    status: str
    parameters: List[ParameterDefinition]
    objectives: List[ObjectiveDefinition]
    total_runs: int = 0
    completed_runs: int = 0
    created_at: str


class StudyResultResponse(BaseModel):
    """研究结果响应"""
    result_id: str
    parameter_set: ParameterSetResponse
    success: bool
    execution_time: float
    outputs: Dict[str, Any]
    error: Optional[str]


class OptimizationResultResponse(BaseModel):
    """优化结果响应"""
    success: bool
    best_parameters: Dict[str, Any]
    best_value: float
    iterations: int
    evaluation_count: int
    history: List[Dict[str, Any]]
    execution_time: float


# =============================================================================
# In-Memory Storage (生产环境应使用数据库)
# =============================================================================

_studies: Dict[str, ParametricStudy] = {}
_study_results: Dict[str, List[StudyResult]] = {}
_optimization_jobs: Dict[str, Any] = {}


# =============================================================================
# API Endpoints
# =============================================================================

@router.post("/studies", response_model=StudyResponse)
async def create_study(
    request: StudyCreateRequest,
    current_user: User = Depends(lambda: None),
) -> StudyResponse:
    """
    创建新的参数化研究

    - **name**: 研究名称
    - **parameters**: 参数定义列表
    - **objectives**: 优化目标列表（可选）
    - **sampling_method**: 采样方法 (full_factorial, latin_hypercube, random)
    - **n_samples**: 样本数量
    """
    study_id = f"study-{uuid.uuid4().hex[:12]}"

    # 转换参数定义
    params = []
    for p_def in request.parameters:
        param_type = ParameterType(p_def.type)
        params.append(Parameter(
            name=p_def.name,
            param_type=param_type,
            min_value=p_def.min_value,
            max_value=p_def.max_value,
            values=p_def.values,
            default_value=p_def.default_value,
            description=p_def.description,
            units=p_def.units,
        ))

    # 转换目标定义
    objectives = []
    for obj_def in request.objectives:
        objectives.append(Objective(
            name=obj_def.name,
            target=obj_def.target,
            weight=obj_def.weight,
            threshold=obj_def.threshold,
        ))

    # 创建研究
    study = ParametricStudy(
        name=request.name,
        parameters=params,
        objectives=objectives,
    )

    _studies[study_id] = study
    _study_results[study_id] = []

    return StudyResponse(
        study_id=study_id,
        name=study.name,
        status="created",
        parameters=request.parameters,
        objectives=request.objectives,
        created_at=datetime.utcnow().isoformat(),
    )


@router.post("/studies/{study_id}/samples", response_model=List[ParameterSetResponse])
async def generate_samples(
    study_id: str,
    n_samples: Optional[int] = None,
    seed: Optional[int] = None,
    current_user: User = Depends(lambda: None),
) -> List[ParameterSetResponse]:
    """
    生成参数样本

    生成用于参数扫描的样本点。
    """
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]

    # 生成样本
    method = SamplingMethod.FULL_FACTORIAL
    samples = study.generate_samples(method, n_samples, seed)

    return [
        ParameterSetResponse(
            index=s.index,
            parameters=s.parameters,
            metadata=s.metadata,
        )
        for s in samples
    ]


@router.post("/studies/preview", response_model=List[ParameterSetResponse])
async def preview_samples(
    request: SamplePreviewRequest,
    current_user: User = Depends(lambda: None),
) -> List[ParameterSetResponse]:
    """
    预览参数样本（不创建研究）

    在实际创建研究前预览将要生成的样本点。
    """
    # 转换参数
    params = [
        Parameter(
            name=p.name,
            param_type=ParameterType(p.type),
            min_value=p.min_value,
            max_value=p.max_value,
            values=p.values,
        )
        for p in request.parameters
    ]

    # 创建临时研究
    temp_study = ParametricStudy(name="preview", parameters=params)

    # 生成样本
    method = SamplingMethod(request.method)
    samples = temp_study.generate_samples(method, request.n_samples)

    return [
        ParameterSetResponse(
            index=s.index,
            parameters=s.parameters,
            metadata=s.metadata,
        )
        for s in samples
    ]


@router.post("/studies/{study_id}/run")
async def run_study(
    study_id: str,
    background_tasks: BackgroundTasks,
    executor_func: Optional[str] = None,  # 预定义的执行器名称
    current_user: User = Depends(lambda: None),
):
    """
    运行参数化研究

    在后台执行所有样本的模拟。
    """
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]

    # 检查是否已在运行
    if _study_results.get(study_id) and any(
        r for r in _study_results[study_id]
        if not hasattr(r, "status") or r.status == "running"
    ):
        raise HTTPException(status_code=400, detail="Study is already running")

    # 定义执行函数（简化版）
    async def dummy_executor(params: ParameterSet) -> StudyResult:
        # 这里应该调用实际的模拟器
        await asyncio.sleep(0.1)  # 模拟

        # 模拟结果
        return StudyResult(
            parameter_set=params,
            success=True,
            execution_time=1.5,
            outputs={"lift": 0.5, "drag": 0.02},
        )

    # 在后台运行
    async def run_in_background():
        import asyncio
        runner = StudyRunner(max_concurrent=4)

        def progress_callback(current, total):
            logger.info(f"Study {study_id}: {current}/{total} completed")

        await runner.run_study(study, dummy_executor, progress_callback)

    background_tasks.add_task(run_in_background)

    return {
        "study_id": study_id,
        "status": "running",
        "message": "Study execution started in background",
    }


@router.get("/studies/{study_id}", response_model=StudyResponse)
async def get_study(
    study_id: str,
    current_user: User = Depends(lambda: None),
) -> StudyResponse:
    """获取研究详情"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]
    results = _study_results.get(study_id, [])

    return StudyResponse(
        study_id=study_id,
        name=study.name,
        status="completed" if len(results) > 0 else "created",
        parameters=[
            ParameterDefinition(
                name=p.name,
                type=p.param_type.value,
                min_value=p.min_value,
                max_value=p.max_value,
                values=p.values,
                description=p.description,
            )
            for p in study.parameters
        ],
        objectives=[
            ObjectiveDefinition(
                name=o.name,
                target=o.target,
                weight=o.weight,
                threshold=o.threshold,
            )
            for o in study.objectives
        ],
        total_runs=len(study.generate_samples(SamplingMethod.FULL_FACTORIAL)),
        completed_runs=len([r for r in results if r.success]),
        created_at=study.created_at.isoformat(),
    )


@router.get("/studies/{study_id}/results")
async def get_study_results(
    study_id: str,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(lambda: None),
):
    """获取研究结果"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    results = _study_results.get(study_id, [])

    return {
        "study_id": study_id,
        "total": len(results),
        "results": [
            StudyResultResponse(
                result_id=f"result-{i}",
                parameter_set=ParameterSetResponse(
                    index=r.parameter_set.index,
                    parameters=r.parameter_set.parameters,
                    metadata=r.parameter_set.metadata,
                ),
                success=r.success,
                execution_time=r.execution_time,
                outputs=r.outputs,
                error=r.error,
            )
            for i, r in enumerate(results[offset:offset+limit])
        ],
    }


@router.get("/studies/{study_id}/summary")
async def get_study_summary(
    study_id: str,
    current_user: User = Depends(lambda: None),
):
    """获取研究摘要统计"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]
    summary = study.get_summary()

    return summary


@router.post("/studies/{study_id}/sensitivity")
async def analyze_sensitivity(
    study_id: str,
    request: SensitivityAnalysisRequest,
    current_user: User = Depends(lambda: None),
):
    """分析参数敏感性"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]
    sensitivity = study.analyze_sensitivity(
        request.parameter_name,
        request.output_name,
    )

    return sensitivity


@router.get("/studies/{study_id}/pareto")
async def get_pareto_front(
    study_id: str,
    current_user: User = Depends(lambda: None),
):
    """获取帕累托前沿（多目标优化）"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    study = _studies[study_id]
    pareto = study.get_pareto_front()

    return {
        "study_id": study_id,
        "pareto_front": [
            {
                "parameters": r.parameter_set.parameters,
                "outputs": r.outputs,
            }
            for r in pareto
        ],
    }


# =============================================================================
# Optimization Endpoints
# =============================================================================

@router.post("/optimize", response_model=OptimizationResultResponse)
async def run_optimization(
    request: OptimizationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(lambda: None),
):
    """
    运行优化

    使用遗传算法或贝叶斯优化进行参数优化。
    """
    # 定义目标函数（这里简化，实际应用中应该调用 CFD 模拟）
    async def objective_func(params: Dict[str, Any]) -> float:
        # 模拟 CFD 计算延迟
        await asyncio.sleep(0.01)

        # 简单的目标函数（Rastrigin 函数变种）
        x = params.get("x", 0)
        y = params.get("y", 0)
        return 10 + (x**2 - 10 * (2.718**(-0.1 * x)))**2 + (y**2 - 10 * (2.718**(-0.1 * y)))**2

    # 创建优化配置
    config = OptimizationConfig(**request.config)

    # 创建优化器
    optimizer = get_optimizer(
        method=request.method,
        objective_func=objective_func,
        parameter_bounds=request.parameters,
        config=config,
    )

    # 运行优化
    result = await optimizer.optimize()

    return OptimizationResultResponse(
        success=result.success,
        best_parameters=result.best_parameters,
        best_value=result.best_value,
        iterations=result.iterations,
        evaluation_count=result.evaluation_count,
        history=result.history,
        execution_time=result.execution_time,
    )


@router.get("/optimizers")
async def list_optimizers(current_user: User = Depends(lambda: None)):
    """列出可用的优化器"""
    return {
        "optimizers": [
            {
                "id": "genetic",
                "name": "Genetic Algorithm",
                "description": "Global optimization using selection, crossover, and mutation",
                "parameters": ["population_size", "mutation_rate", "crossover_rate", "elitism_count"],
            },
            {
                "id": "bayesian",
                "name": "Bayesian Optimization",
                "description": "Sample-efficient optimization using Gaussian process models",
                "parameters": ["n_initial", "acquisition_function"],
            },
            {
                "id": "grid",
                "name": "Grid Search",
                "description": "Systematic search over parameter space",
                "parameters": ["grid_resolution"],
            },
        ]
    }


@router.get("/sampling-methods")
async def list_sampling_methods(current_user: User = Depends(lambda: None)):
    """列出可用的采样方法"""
    return {
        "methods": [
            {
                "id": "full_factorial",
                "name": "Full Factorial",
                "description": "All combinations of parameter levels",
            },
            {
                "id": "latin_hypercube",
                "name": "Latin Hypercube",
                "description": "Stratified random sampling",
            },
            {
                "id": "random",
                "name": "Random",
                "description": "Uniform random sampling",
            },
        ]
    }


@router.delete("/studies/{study_id}")
async def delete_study(
    study_id: str,
    current_user: User = Depends(lambda: None),
):
    """删除研究"""
    if study_id not in _studies:
        raise HTTPException(status_code=404, detail="Study not found")

    del _studies[study_id]
    if study_id in _study_results:
        del _study_results[study_id]

    return {"message": "Study deleted"}


@router.get("/studies")
async def list_studies(
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(lambda: None),
):
    """列出所有研究"""
    studies_list = [
        {
            "study_id": sid,
            "name": study.name,
            "status": "running" if len(_study_results.get(sid, [])) == 0 else "completed",
            "created_at": study.created_at.isoformat(),
            "parameters_count": len(study.parameters),
        }
        for sid, study in list(_studies.items())[offset:offset+limit]
    ]

    return {
        "total": len(_studies),
        "studies": studies_list,
    }
