"""Postprocessor service - Result extraction"""

from __future__ import annotations

from .config import PostprocessorConfig
from .schemas import (
    KeyMetric,
    KeyMetricsCollection,
    ResidualOverview,
    ResultsSummary,
    PostprocessRequest,
    PostprocessResult,
    MetricAvailability,
    ExtractedTable,
    ExtractedTables,
)

from .service import PostprocessorService

__all__ = [
    "PostprocessorService",
    "PostprocessRequest",
    "PostprocessResult",
    "MetricAvailability",
    "ResidualOverview",
    "ResultsSummary",
    "ExtractedTable",
    "ExtractedTables",
]
