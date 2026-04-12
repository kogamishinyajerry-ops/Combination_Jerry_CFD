"""
基准测试与结果对比 API 端点
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.benchmark import (
    ResultComparator,
    CaseResult,
    ComparisonMetric,
    BenchmarkData,
    BenchmarkSuite,
    ReportGenerator,
    create_report_from_results,
)
from core.benchmark.db_repository import get_benchmark_repository
from core.permissions import User, require_permission, Permission
from core.storage.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/benchmark", tags=["Benchmarking"])


# =============================================================================
# Storage
# =============================================================================

# 使用数据库仓库
def get_benchmark_repo(db: Session = Depends(get_db)):
    """获取基准测试仓库"""
    from core.benchmark.db_repository import BenchmarkRepository
    return BenchmarkRepository(db)


_suite: BenchmarkSuite = BenchmarkSuite()


# =============================================================================
# Request/Response Models
# =============================================================================

class CaseResultUpload(BaseModel):
    """案例结果上传"""
    case_id: str
    case_name: str
    parameters: Dict[str, Any]
    outputs: Dict[str, float]
    execution_time: float = 0.0
    mesh_info: Dict[str, Any] = {}
    solver_info: Dict[str, Any] = {}
    status: str = "completed"


class ComparisonRequest(BaseModel):
    """对比请求"""
    baseline_id: str
    comparison_ids: List[str]
    metrics: List[str]


class BenchmarkValidationRequest(BaseModel):
    """基准验证请求"""
    case_ids: List[str]
    benchmark_names: List[str]


class ComparisonResponse(BaseModel):
    """对比响应"""
    metric: str
    baseline_case: str
    baseline_value: float
    comparisons: List[Dict[str, Any]]


# =============================================================================
# Result Management Endpoints
# =============================================================================

@router.post("/results")
async def upload_result(
    request: CaseResultUpload,
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """
    上传案例结果

    将模拟结果存储到对比系统中。
    """
    case_id = repo.upload_result(
        case_id=request.case_id,
        case_name=request.case_name,
        parameters=request.parameters,
        outputs=request.outputs,
        execution_time=request.execution_time,
        mesh_info=request.mesh_info,
        solver_info=request.solver_info,
        status=request.status,
    )

    return {
        "case_id": case_id,
        "status": "uploaded",
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.post("/results/batch")
async def upload_results_batch(
    results: List[CaseResultUpload],
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """批量上传案例结果"""
    uploaded_ids = []

    for request in results:
        case_id = repo.upload_result(
            case_id=request.case_id,
            case_name=request.case_name,
            parameters=request.parameters,
            outputs=request.outputs,
            execution_time=request.execution_time,
            mesh_info=request.mesh_info,
            solver_info=request.solver_info,
            status=request.status,
        )
        uploaded_ids.append(case_id)

    return {
        "uploaded": len(uploaded_ids),
        "case_ids": uploaded_ids,
    }


@router.get("/results/{case_id}")
async def get_result(
    case_id: str,
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """获取案例结果"""
    result = repo.get_result(case_id)
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")

    return result.to_dict()


@router.get("/results")
async def list_results(
    limit: int = 100,
    offset: int = 0,
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """列出所有案例结果"""
    total, results = repo.list_results(limit=limit, offset=offset)

    return {
        "total": total,
        "results": [r.to_dict() for r in results],
    }


@router.delete("/results/{case_id}")
async def delete_result(
    case_id: str,
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """删除案例结果"""
    success = repo.delete_result(case_id)
    if not success:
        raise HTTPException(status_code=404, detail="Result not found")

    return {"message": f"Result {case_id} deleted"}


# =============================================================================
# Comparison Endpoints
# =============================================================================

@router.post("/compare", response_model=List[ComparisonResponse])
async def compare_results(
    request: ComparisonRequest,
    repo=Depends(get_benchmark_repo),
    current_user: User = Depends(lambda: None),
):
    """
    对比案例结果

    计算基准案例与对比案例之间的差异。
    """
    results = repo.compare(
        baseline_id=request.baseline_id,
        comparison_ids=request.comparison_ids,
        metrics=request.metrics,
    )

    return [
        ComparisonResponse(
            metric=r.metric.value,
            baseline_case=r.baseline_case,
            baseline_value=r.baseline_value,
            comparisons=[
                {
                    "case_id": comp_id,
                    "case_name": repo.get_result(comp_id).case_name if repo.get_result(comp_id) else comp_id,
                    "value": r.absolute_values.get(comp_id),
                    "difference": r.differences.get(comp_id),
                    "percent_change": r.percent_changes.get(comp_id),
                }
                for comp_id in r.comparison_cases
                if comp_id != r.baseline_case
            ],
        )
        for r in results
    ]
                    "case_name": _case_results[comp_id].case_name if comp_id in _case_results else comp_id,
                    "value": r.absolute_values.get(comp_id),
                    "difference": r.differences.get(comp_id),
                    "percent_change": r.percent_changes.get(comp_id),
                }
                for comp_id in r.comparison_cases
                if comp_id != r.baseline_case
            ],
        )
        for r in results
    ]


@router.get("/statistics")
async def calculate_statistics(
    case_ids: str,  # 逗号分隔的案例 ID
    metric: str,
    current_user: User = Depends(lambda: None),
):
    """
    计算统计信息

    计算指定指标在多个案例中的统计信息。
    """
    ids = [id.strip() for id in case_ids.split(",")]
    metric_enum = ComparisonMetric(metric)

    stats = _comparator.calculate_statistics(ids, metric_enum)

    return stats


@router.get("/best")
async def find_best_result(
    case_ids: str,
    metric: str,
    target: str = "minimize",
    current_user: User = Depends(lambda: None),
):
    """
    找出最佳案例

    根据指定指标和优化目标找出最佳案例。
    """
    ids = [id.strip() for id in case_ids.split(",")]
    metric_enum = ComparisonMetric(metric)

    best_id = _comparator.find_best(ids, metric_enum, target)

    if not best_id:
        raise HTTPException(status_code=404, detail="No valid results found")

    return {
        "best_case_id": best_id,
        "metric": metric,
        "target": target,
        "result": _case_results[best_id].to_dict() if best_id in _case_results else None,
    }


# =============================================================================
# Benchmark Endpoints
# =============================================================================

@router.get("/benchmarks")
async def list_benchmarks(
    current_user: User = Depends(lambda: None),
):
    """列出可用的基准测试"""
    return {
        "benchmarks": [
            {
                "name": name,
                "description": benchmark.description,
                "reference_url": benchmark.reference_url,
                "metrics": list(benchmark.expected_values.keys()),
            }
            for name, benchmark in _suite.benchmarks.items()
        ]
    }


@router.post("/benchmarks/validate")
async def validate_against_benchmark(
    request: BenchmarkValidationRequest,
    current_user: User = Depends(lambda: None),
):
    """
    对照基准验证结果

    验证案例结果是否符合基准测试的要求。
    """
    results = {}

    for benchmark_name in request.benchmark_names:
        benchmark = _suite.get_benchmark(benchmark_name)
        if benchmark:
            comparison = _comparator.compare_to_benchmark(request.case_ids, benchmark)
            results[benchmark_name] = comparison

    return {
        "benchmarks": results,
        "overall_pass_rate": sum(
            r.get("overall_pass_rate", 0) for r in results.values()
        ) / len(results) if results else 0,
    }


@router.post("/benchmarks/report")
async def generate_benchmark_report(
    case_ids: List[str],
    current_user: User = Depends(lambda: None),
):
    """
    生成基准测试报告

    为指定案例生成包含所有基准测试对比的报告。
    """
    report = _suite.create_benchmark_report(_comparator, case_ids)

    return report


@router.get("/benchmarks/report/{report_id}")
async def get_benchmark_report(
    report_id: str,
    current_user: User = Depends(lambda: None),
):
    """获取已保存的基准测试报告"""
    # 这里应该从存储中加载报告
    # 简化实现，返回示例数据
    return {
        "report_id": report_id,
        "message": "Report loading not implemented",
    }


# =============================================================================
# Visualization Endpoints
# =============================================================================

@router.post("/visualization/plot")
async def generate_comparison_plot(
    baseline_id: str,
    comparison_ids: List[str],
    metrics: List[str],
    current_user: User = Depends(lambda: None),
):
    """
    生成对比图表数据

    生成用于前端可视化的对比图表数据。
    """
    generator = ReportGenerator(_comparator)

    plot_data = generator.generate_comparison_plot(
        baseline_id,
        comparison_ids,
        [ComparisonMetric(m) for m in metrics],
    )

    return plot_data


@router.post("/visualization/table")
async def generate_comparison_table(
    case_ids: List[str],
    metrics: List[str],
    current_user: User = Depends(lambda: None),
):
    """
    生成对比表格数据

    生成用于前端表格显示的对比数据。
    """
    generator = ReportGenerator(_comparator)

    table_data = generator.generate_table(
        case_ids,
        [ComparisonMetric(m) for m in metrics],
    )

    return table_data


@router.post("/visualization/trend")
async def generate_trend_plot(
    case_ids: List[str],
    parameter: str,
    metric: str,
    current_user: User = Depends(lambda: None),
):
    """
    生成参数趋势图数据

    生成展示参数与指标关系的趋势图数据。
    """
    generator = ReportGenerator(_comparator)

    trend_data = generator.generate_trend_plot(
        case_ids,
        parameter,
        ComparisonMetric(metric),
    )

    return trend_data


# =============================================================================
# Export Endpoints
# =============================================================================

@router.post("/export/report")
async def export_report(
    baseline_id: str,
    comparison_ids: List[str],
    metrics: List[str],
    format: str = "json",
    current_user: User = Depends(lambda: None),
):
    """
    导出对比报告

    导出完整的结果对比报告。
    """
    generator = ReportGenerator(_comparator)

    # 收集结果
    all_ids = [baseline_id] + comparison_ids
    results = [_case_results[cid] for cid in all_ids if cid in _case_results]

    if not results:
        raise HTTPException(status_code=400, detail="No results found for given IDs")

    # 生成报告
    report = create_report_from_results(
        results,
        baseline_id,
        [ComparisonMetric(m) for m in metrics],
    )

    return report


@router.post("/export/csv")
async def export_results_csv(
    case_ids: List[str],
    current_user: User = Depends(lambda: None),
):
    """
    导出结果为 CSV 格式

    生成 CSV 格式的对比数据表格。
    """
    import io
    import csv

    output = io.StringIO()
    writer = csv.writer(output)

    # 表头
    case_ids_list = case_ids if case_ids else list(_case_results.keys())
    metrics = set()
    for cid in case_ids_list:
        if cid in _case_results:
            metrics.update(_case_results[cid].outputs.keys())

    header = ["Case ID", "Case Name", "Status"] + sorted(metrics)
    writer.writerow(header)

    # 数据行
    for cid in case_ids_list:
        if cid in _case_results:
            result = _case_results[cid]
            row = [
                result.case_id,
                result.case_name,
                result.status,
            ] + [result.outputs.get(m) for m in sorted(metrics)]
            writer.writerow(row)

    return {
        "content_type": "text/csv",
        "filename": f"comparison_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv",
        "data": output.getvalue(),
    }
