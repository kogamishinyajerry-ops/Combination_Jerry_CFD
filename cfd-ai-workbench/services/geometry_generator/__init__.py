"""
Geometry Generator Agent Team (独立团队)

职责：
1. 生成测试用 CAD 几何
2. 故意引入真实缺陷
3. 输出标准 STEP 文件
4. 不与识别团队通信（信息隔离）

测试缺陷类型：
- 几何缺陷：非流形边、重复面、微小面片
- 拓扑缺陷：开放边、自相交、退化面
- 工程缺陷：尖锐棱角、倒角缺失、公差问题

Author: Geometry Generation Team
Date: 2026-03-24
"""

from .geometry_generator import (
    GeometryGenerator,
    GeometrySpec,
    DefectType,
    GeometryQuality,
    AircraftType,
    DefectConfig,
)

__all__ = [
    "GeometryGenerator",
    "GeometrySpec",
    "DefectType",
    "GeometryQuality",
    "AircraftType",
    "DefectConfig",
]
