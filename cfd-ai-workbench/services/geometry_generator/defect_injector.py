"""
Defect Injector - 故意引入几何缺陷

支持的真实 CAD 常见缺陷：
1. 微小面片 - 导致网格划分困难
2. 锐边 - 未倒角的棱角
3. 间隙 - 零件配合公差问题
4. 非流形几何 - 拓扑错误
5. 重复面 - 建模错误
6. 退化面 - 面积为零的面

Author: Geometry Generation Team
Date: 2026-03-24
"""

from .geometry_generator import DefectType, DefectConfig

__all__ = ["DefectType", "DefectConfig"]
