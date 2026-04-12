"""
结果对比与基准测试模块

提供多案例结果对比、基准测试和可视化报告。
"""

from __future__ import annotations

import json
import logging
import numpy as np
from pathlib import Path
from typing import (
    Any, Dict, List, Optional, Tuple, Union
)
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import statistics

logger = logging.getLogger(__name__)


class ComparisonMetric(Enum):
    """对比指标"""
    PRESSURE_DROP = "pressure_drop"
    LIFT_COEFFICIENT = "lift_coefficient"
    DRAG_COEFFICIENT = "drag_coefficient"
    MOMENT_COEFFICIENT = "moment_coefficient"
    VELOCITY_MAGNITUDE = "velocity_magnitude"
    RESIDUAL = "residual"
    EXECUTION_TIME = "execution_time"
    MESH_QUALITY = "mesh_quality"
    CONVERGENCE_RATE = "convergence_rate"


@dataclass
class CaseResult:
    """案例结果"""
    case_id: str
    case_name: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, float] = field(default_factory=dict)
    execution_time: float = 0.0
    mesh_info: Dict[str, Any] = field(default_factory=dict)
    solver_info: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    status: str = "completed"

    def get_output(self, metric: ComparisonMetric) -> Optional[float]:
        """获取指标输出"""
        return self.outputs.get(metric.value)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_name": self.case_name,
            "parameters": self.parameters,
            "outputs": self.outputs,
            "execution_time": self.execution_time,
            "mesh_info": self.mesh_info,
            "solver_info": self.solver_info,
            "timestamp": self.timestamp.isoformat(),
            "status": self.status,
        }


@dataclass
class ComparisonResult:
    """对比结果"""
    metric: ComparisonMetric
    baseline_case: str
    comparison_cases: List[str]
    differences: Dict[str, float]  # case_id -> difference
    percent_changes: Dict[str, float]  # case_id -> percent change
    absolute_values: Dict[str, float]  # case_id -> absolute value
    baseline_value: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric": self.metric.value,
            "baseline_case": self.baseline_case,
            "comparison_cases": self.comparison_cases,
            "differences": self.differences,
            "percent_changes": self.percent_changes,
            "absolute_values": self.absolute_values,
            "baseline_value": self.baseline_value,
        }


@dataclass
class BenchmarkData:
    """基准数据"""
    name: str
    description: str = ""
    reference_url: str = ""
    expected_values: Dict[str, float] = field(default_factory=dict)
    tolerances: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ResultComparator:
    """
    结果对比器

    比较多案例的结果，计算差异和统计信息。
    """

    def __init__(self):
        self.results: Dict[str, CaseResult] = {}

    def add_result(self, result: CaseResult) -> None:
        """添加案例结果"""
        self.results[result.case_id] = result

    def compare(
        self,
        baseline_id: str,
        comparison_ids: List[str],
        metrics: List[ComparisonMetric],
    ) -> List[ComparisonResult]:
        """
        对比案例结果

        Args:
            baseline_id: 基准案例 ID
            comparison_ids: 对比案例 ID 列表
            metrics: 对比指标列表

        Returns:
            对比结果列表
        """
        if baseline_id not in self.results:
            raise ValueError(f"Baseline case {baseline_id} not found")

        baseline = self.results[baseline_id]
        comparison_results = []

        for metric in metrics:
            baseline_value = baseline.get_output(metric)

            if baseline_value is None:
                logger.warning(f"Metric {metric.value} not found in baseline case")
                continue

            differences = {}
            percent_changes = {}
            absolute_values = {baseline_id: baseline_value}

            for comp_id in comparison_ids:
                if comp_id not in self.results:
                    continue

                comp_result = self.results[comp_id]
                comp_value = comp_result.get_output(metric)

                if comp_value is None:
                    continue

                absolute_values[comp_id] = comp_value

                # 计算差异
                diff = comp_value - baseline_value
                differences[comp_id] = diff

                # 计算百分比变化
                if baseline_value != 0:
                    percent = (diff / baseline_value) * 100
                else:
                    percent = 0.0 if comp_value == 0 else float("inf")
                percent_changes[comp_id] = percent

            comparison_results.append(ComparisonResult(
                metric=metric,
                baseline_case=baseline_id,
                comparison_cases=list(absolute_values.keys()),
                differences=differences,
                percent_changes=percent_changes,
                absolute_values=absolute_values,
                baseline_value=baseline_value,
            ))

        return comparison_results

    def calculate_statistics(
        self,
        case_ids: List[str],
        metric: ComparisonMetric,
    ) -> Dict[str, float]:
        """
        计算统计信息

        Args:
            case_ids: 案例 ID 列表
            metric: 指标

        Returns:
            统计信息字典
        """
        values = []
        for case_id in case_ids:
            if case_id in self.results:
                value = self.results[case_id].get_output(metric)
                if value is not None:
                    values.append(value)

        if not values:
            return {}

        return {
            "count": len(values),
            "mean": statistics.mean(values),
            "median": statistics.median(values),
            "stddev": statistics.stdev(values) if len(values) > 1 else 0,
            "min": min(values),
            "max": max(values),
            "range": max(values) - min(values),
        }

    def find_best(
        self,
        case_ids: List[str],
        metric: ComparisonMetric,
        target: str = "minimize",  # minimize or maximize
    ) -> Optional[str]:
        """
        找出最佳案例

        Args:
            case_ids: 案例 ID 列表
            metric: 指标
            target: 优化目标

        Returns:
            最佳案例 ID
        """
        best_id = None
        best_value = None

        for case_id in case_ids:
            if case_id not in self.results:
                continue

            value = self.results[case_id].get_output(metric)
            if value is None:
                continue

            if best_value is None:
                best_value = value
                best_id = case_id
            elif target == "minimize" and value < best_value:
                best_value = value
                best_id = case_id
            elif target == "maximize" and value > best_value:
                best_value = value
                best_id = case_id

        return best_id

    def compare_to_benchmark(
        self,
        case_ids: List[str],
        benchmark: BenchmarkData,
    ) -> Dict[str, Any]:
        """
        与基准对比

        Args:
            case_ids: 案例 ID 列表
            benchmark: 基准数据

        Returns:
            对比结果
        """
        results_by_metric = {}

        for metric_name, expected_value in benchmark.expected_values.items():
            metric_enum = ComparisonMetric(metric_name)
            tolerance = benchmark.tolerances.get(metric_name, 0.05)

            case_values = {}
            within_tolerance = []

            for case_id in case_ids:
                if case_id in self.results:
                    value = self.results[case_id].get_output(metric_enum)
                    if value is not None:
                        case_values[case_id] = value

                        # 检查是否在容差范围内
                        error = abs(value - expected_value) / abs(expected_value) if expected_value != 0 else 0
                        if error <= tolerance:
                            within_tolerance.append(case_id)

            results_by_metric[metric_name] = {
                "expected_value": expected_value,
                "tolerance": tolerance,
                "case_values": case_values,
                "within_tolerance": within_tolerance,
                "pass_rate": len(within_tolerance) / len(case_values) if case_values else 0,
            }

        return {
            "benchmark_name": benchmark.name,
            "metrics": results_by_metric,
            "overall_pass_rate": statistics.mean(
                m["pass_rate"] for m in results_by_metric.values()
            ) if results_by_metric else 0,
        }


class BenchmarkSuite:
    """
    基准测试套件

    管理标准 CFD 基准测试案例。
    """

    def __init__(self):
        self.benchmarks: Dict[str, BenchmarkData] = {}
        self._init_standard_benchmarks()

    def _init_standard_benchmarks(self) -> None:
        """初始化标准基准测试"""
        # 2D 后台阶流 - 经典验证案例
        self.benchmarks["backward_facing_step"] = BenchmarkData(
            name="Backward Facing Step",
            description="2D backward facing step flow for turbulence model validation",
            reference_url="https://www.ericfehr.com/backward-facing-step",
            expected_values={
                "reattachment_length": 7.0,  # x/H at Re=41000
            },
            tolerances={"reattachment_length": 0.10},  # 10%
        )

        self.benchmarks["backward_facing_step_armaly_1983_re100"] = BenchmarkData(
            name="Backward Facing Step (Armaly 1983, Re=100)",
            description="Low-Re laminar backward-facing-step benchmark anchor aligned to Armaly et al. 1983 geometry.",
            reference_url="https://courses.washington.edu/me431/handouts/armaly-jfm-83.pdf",
            expected_values={},
            tolerances={},
            metadata={
                "regime": "laminar",
                "reynolds_number": 100.0,
                "reynolds_definition": "Re_h = U_in * h / nu",
                "upstream_channel_height_m": 0.0052,
                "downstream_channel_height_m": 0.0101,
                "step_height_m": 0.0049,
                "expansion_ratio": 0.0101 / 0.0052,
                "upstream_length_m": 0.20,
                "benchmark_numeric_status": "pending_curation",
                "note": "Metadata-only benchmark anchor. Numeric x_r/h and velocity-profile references must be curated separately before quantitative sign-off.",
            },
        )

        # NACA 0012 翼型
        self.benchmarks["naca0012_alpha0"] = BenchmarkData(
            name="NACA 0012 at 0° Angle of Attack",
            description="NACA 0012 airfoil at zero angle of attack",
            reference_url="https://turbmodels.larc.nasa.gov/naca0012_val.html",
            expected_values={
                "lift_coefficient": 0.0,
                "drag_coefficient": 0.008,  # Re=3e6
            },
            tolerances={
                "lift_coefficient": 0.05,
                "drag_coefficient": 0.10,
            },
        )

        # 顶盖驱动方腔
        self.benchmarks["lid_driven_cavity"] = BenchmarkData(
            name="Lid Driven Cavity",
            description="2D lid-driven cavity flow",
            reference_url="https://www.ia90r90e81f24c9118ec54b070fb66c1a875e258b14fbfd6d54fd2fd.gbif.org",
            expected_values={
                "velocity_centerline_peak": 0.15,  # Re=1000
            },
            tolerances={"velocity_centerline_peak": 0.05},
        )

        # 管道流动 (Poiseuille flow)
        self.benchmarks["pipe_flow"] = BenchmarkData(
            name="Circular Pipe Flow",
            description="Fully developed laminar flow in circular pipe",
            expected_values={
                "friction_factor": 64.0,  # f*Re = 64
            },
            tolerances={"friction_factor": 0.05},
        )

    def get_benchmark(self, name: str) -> Optional[BenchmarkData]:
        """获取基准测试"""
        return self.benchmarks.get(name)

    def list_benchmarks(self) -> List[str]:
        """列出所有基准测试"""
        return list(self.benchmarks.keys())

    def add_benchmark(self, benchmark: BenchmarkData) -> None:
        """添加基准测试"""
        self.benchmarks[benchmark.name] = benchmark

    def create_benchmark_report(
        self,
        comparator: ResultComparator,
        case_ids: List[str],
    ) -> Dict[str, Any]:
        """
        创建基准测试报告

        Args:
            comparator: 结果对比器
            case_ids: 要测试的案例

        Returns:
            测试报告
        """
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "benchmarks": {},
        }

        for name, benchmark in self.benchmarks.items():
            comparison = comparator.compare_to_benchmark(case_ids, benchmark)
            report["benchmarks"][name] = comparison

        # 计算总体通过率
        all_pass_rates = []
        for b_result in report["benchmarks"].values():
            all_pass_rates.append(b_result.get("overall_pass_rate", 0))

        report["overall_pass_rate"] = statistics.mean(all_pass_rates) if all_pass_rates else 0

        return report

    def export_report(self, report: Dict[str, Any], path: Path) -> None:
        """导出报告"""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2))


class ReportGenerator:
    """
    报告生成器

    生成可视化对比报告。
    """

    def __init__(self, comparator: ResultComparator):
        self.comparator = comparator

    def generate_comparison_plot(
        self,
        baseline_id: str,
        comparison_ids: List[str],
        metrics: List[ComparisonMetric],
    ) -> Dict[str, Any]:
        """
        生成对比图表数据

        Args:
            baseline_id: 基准案例 ID
            comparison_ids: 对比案例 ID 列表
            metrics: 指标列表

        Returns:
            图表数据字典
        """
        comparison_results = self.comparator.compare(
            baseline_id, comparison_ids, metrics
        )

        plot_data = {
            "type": "comparison_bar",
            "metrics": [],
            "datasets": [],
        }

        # 案例名称映射
        case_names = {
            baseline_id: self.comparator.results[baseline_id].case_name
        }
        for cid in comparison_ids:
            if cid in self.comparator.results:
                case_names[cid] = self.comparator.results[cid].case_name

        for result in comparison_results:
            metric_data = {
                "name": result.metric.value,
                "baseline": {
                    "case_id": baseline_id,
                    "case_name": case_names.get(baseline_id, baseline_id),
                    "value": result.baseline_value,
                },
                "comparisons": [],
            }

            for comp_id in result.comparison_cases:
                if comp_id == baseline_id:
                    continue

                metric_data["comparisons"].append({
                    "case_id": comp_id,
                    "case_name": case_names.get(comp_id, comp_id),
                    "value": result.absolute_values.get(comp_id),
                    "difference": result.differences.get(comp_id),
                    "percent_change": result.percent_changes.get(comp_id),
                })

            plot_data["metrics"].append(metric_data)

        return plot_data

    def generate_table(
        self,
        case_ids: List[str],
        metrics: List[ComparisonMetric],
    ) -> Dict[str, Any]:
        """
        生成对比表格

        Args:
            case_ids: 案例 ID 列表
            metrics: 指标列表

        Returns:
            表格数据
        """
        headers = ["Case", "Status"] + [m.value for m in metrics]

        rows = []
        for case_id in case_ids:
            if case_id not in self.comparator.results:
                continue

            result = self.comparator.results[case_id]
            row = {
                "case_id": case_id,
                "case_name": result.case_name,
                "status": result.status,
                "values": {},
            }

            for metric in metrics:
                value = result.get_output(metric)
                row["values"][metric.value] = value

            rows.append(row)

        return {
            "headers": headers,
            "rows": rows,
        }

    def generate_trend_plot(
        self,
        case_ids: List[str],
        parameter: str,
        metric: ComparisonMetric,
    ) -> Dict[str, Any]:
        """
        生成参数趋势图

        Args:
            case_ids: 案例 ID 列表
            parameter: 参数名称
            metric: 输出指标

        Returns:
            趋势图数据
        """
        data_points = []

        for case_id in case_ids:
            if case_id not in self.comparator.results:
                continue

            result = self.comparator.results[case_id]
            param_value = result.parameters.get(parameter)
            metric_value = result.get_output(metric)

            if param_value is not None and metric_value is not None:
                data_points.append({
                    "case_id": case_id,
                    "case_name": result.case_name,
                    "parameter": param_value,
                    "value": metric_value,
                })

        # 按参数值排序
        data_points.sort(key=lambda x: x["parameter"])

        return {
            "type": "trend_line",
            "parameter": parameter,
            "metric": metric.value,
            "data": data_points,
        }


def create_report_from_results(
    results: List[CaseResult],
    baseline_id: str,
    metrics: List[ComparisonMetric],
) -> Dict[str, Any]:
    """
    从结果列表创建对比报告

    Args:
        results: 案例结果列表
        baseline_id: 基准案例 ID
        metrics: 对比指标

    Returns:
        报告字典
    """
    comparator = ResultComparator()
    for result in results:
        comparator.add_result(result)

    generator = ReportGenerator(comparator)

    comparison_ids = [r.case_id for r in results if r.case_id != baseline_id]

    return {
        "comparison_plot": generator.generate_comparison_plot(
            baseline_id, comparison_ids, metrics
        ),
        "table": generator.generate_table([r.case_id for r in results], metrics),
        "timestamp": datetime.utcnow().isoformat(),
    }
