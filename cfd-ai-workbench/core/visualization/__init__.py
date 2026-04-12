"""
可视化模块

提供 OpenFOAM 结果的可视化处理和数据提取。
"""

from .processors import (
    PlotType,
    FieldType,
    ResidualData,
    FieldData,
    PlotData,
    ResidualParser,
    FieldDataExtractor,
    VisualizationDataGenerator,
    get_visualization_generator,
)

__all__ = [
    "PlotType",
    "FieldType",
    "ResidualData",
    "FieldData",
    "PlotData",
    "ResidualParser",
    "FieldDataExtractor",
    "VisualizationDataGenerator",
    "get_visualization_generator",
]
