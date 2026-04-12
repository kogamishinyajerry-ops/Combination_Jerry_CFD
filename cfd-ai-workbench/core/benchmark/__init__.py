"""
基准测试与结果对比模块

提供多案例结果对比、基准测试和可视化报告。
"""

from .comparison import (
    ComparisonMetric,
    CaseResult,
    ComparisonResult,
    BenchmarkData,
    ResultComparator,
    BenchmarkSuite,
    ReportGenerator,
    create_report_from_results,
)

__all__ = [
    "ComparisonMetric",
    "CaseResult",
    "ComparisonResult",
    "BenchmarkData",
    "ResultComparator",
    "BenchmarkSuite",
    "ReportGenerator",
    "create_report_from_results",
]
