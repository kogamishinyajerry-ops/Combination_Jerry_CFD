"""
Geometry Generator (独立 Agent Team)

生成逼真的测试 CAD 几何，故意引入缺陷。

重要：此团队与 CAD 识别团队完全隔离，不得共享信息！

Author: Geometry Generation Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cadquery as cq

logger = logging.getLogger(__name__)


class AircraftType(Enum):
    """支持的飞机类型"""
    NARROW_BODY = "narrow_body"      # B737, A320
    WIDE_BODY = "wide_body"          # B777, A330
    REGIONAL = "regional"            # E-Jet, CRJ
    BUSINESS = "business_jet"        # Gulfstream
    UAV = "uav"                     # 无人机


class DefectType(Enum):
    """故意引入的缺陷类型"""
    NONE = "none"
    MICRO_FACES = "micro_faces"           # 微小面片 (< 1mm)
    NON_MANIFOLD_EDGES = "non_manifold"   # 非流形边
    DUPLICATE_FACES = "duplicate"         # 重复面
    SHARP_EDGES = "sharp_edges"           # 未倒角锐边
    TOLERANCE_GAPS = "gaps"               # 公差间隙
    DEGENERATE_FACES = "degenerate"        # 退化面
    SPLIT_FACES = "split"                 # 分割面
    NOisy_Normals = "noisy_normals"       # 法向噪声


@dataclass
class DefectConfig:
    """缺陷配置"""
    defect_types: List[DefectType] = field(default_factory=list)
    severity: float = 0.5  # 0-1, 缺陷严重程度
    random_seed: Optional[int] = None

    def __post_init__(self):
        if self.random_seed:
            random.seed(self.random_seed)


@dataclass
class GeometrySpec:
    """几何规格"""
    aircraft_type: AircraftType

    # 总体尺寸
    fuselage_length: float = 35.0  # m
    fuselage_diameter: float = 1.9  # m
    wing_span: float = 17.0  # m
    wing_chord: float = 4.0  # m
    wing_sweep: float = 25.0  # degrees

    # 组件
    has_flaps: bool = True
    has_ailerons: bool = True
    has_slats: bool = False
    has_spoilers: bool = False
    has_horizontal_stab: bool = True
    has_vertical_stab: bool = True
    engine_count: int = 2

    # 质量指标 (目标)
    target_face_count: int = 500
    target_quality_score: float = 0.7


@dataclass
class GeometryQuality:
    """几何质量报告"""
    face_count: int = 0
    edge_count: int = 0
    vertex_count: int = 0

    # 质量指标
    manifold_faces: int = 0
    non_manifold_edges: int = 0
    degenerate_faces: int = 0
    micro_faces: int = 0  # < 1mm
    sharp_edges: int = 0  # < 1° angle

    # 整体评分 (0-1)
    quality_score: float = 1.0
    defects_injected: List[str] = field(default_factory=list)

    def get_summary(self) -> str:
        """获取质量摘要"""
        return (
            f"Faces: {self.face_count}, "
            f"Non-manifold: {self.non_manifold_edges}, "
            f"Degenerate: {self.degenerate_faces}, "
            f"Quality: {self.quality_score:.2%}"
        )


class GeometryGenerator:
    """
    几何生成器 - 独立 Agent Team

    职责：
    1. 根据规格生成逼真飞机几何
    2. 故意引入缺陷模拟真实 CAD 问题
    3. 输出标准 STEP 文件
    4. 生成质量报告（仅测试团队可见）

    严格隔离：不得与 CAD 识别团队通信！
    """

    def __init__(self, seed: Optional[int] = None):
        """初始化生成器"""
        if seed:
            random.seed(seed)
        self.quality_report = GeometryQuality()

    def generate_aircraft(
        self,
        spec: GeometrySpec,
        defect_config: Optional[DefectConfig] = None,
    ) -> cq.Workplane:
        """
        根据规格生成飞机几何

        Args:
            spec: 几何规格
            defect_config: 缺陷配置（可选）

        Returns:
            CadQuery Workplane 对象
        """
        logger.info(f"Generating {spec.aircraft_type.value} aircraft...")
        aircraft = cq.Workplane("XY")

        # 根据类型生成
        if spec.aircraft_type == AircraftType.NARROW_BODY:
            aircraft = self._generate_narrow_body(spec, aircraft)
        elif spec.aircraft_type == AircraftType.WIDE_BODY:
            aircraft = self._generate_wide_body(spec, aircraft)
        elif spec.aircraft_type == AircraftType.UAV:
            aircraft = self._generate_uav(spec, aircraft)
        else:
            aircraft = self._generate_narrow_body(spec, aircraft)

        # 注入缺陷
        if defect_config and defect_config.defect_types:
            aircraft = self._inject_defects(aircraft, defect_config)

        # 分析质量
        self._analyze_quality(aircraft)

        return aircraft

    def _generate_narrow_body(
        self,
        spec: GeometrySpec,
        aircraft: cq.Workplane,
    ) -> cq.Workplane:
        """生成窄体客机 (B737/A320 风格)"""
        # 机身
        fuse_main = cq.Workplane("XZ").box(
            spec.fuselage_length * 0.8,
            spec.fuselage_diameter,
            spec.fuselage_diameter,
        )
        nose = cq.Workplane("XZ").center(
            spec.fuselage_length * 0.4, 0
        ).sphere(spec.fuselage_diameter * 0.55)
        tail = cq.Workplane("XZ").center(
            -spec.fuselage_length * 0.4, 0
        ).sphere(spec.fuselage_diameter * 0.45)

        aircraft = aircraft.union(fuse_main).union(nose).union(tail)

        # 主翼 (后掠)
        wing_len = spec.wing_span / 2
        left_wing = cq.Workplane("XY").center(2, 0).box(
            wing_len, 0.15, spec.wing_chord * 0.25
        ).rotate((0,0,0), (0,1,0), spec.wing_sweep)
        right_wing = left_wing.mirror("XZ")
        aircraft = aircraft.union(left_wing).union(right_wing)

        # 尾翼
        if spec.has_horizontal_stab:
            h_span = spec.wing_span * 0.3
            h_stab = cq.Workplane("XY").center(
                -spec.fuselage_length * 0.4, 0
            ).box(h_span, 0.08, 0.7)
            aircraft = aircraft.union(h_stab)

        if spec.has_vertical_stab:
            v_stab = cq.Workplane("XZ").center(
                -spec.fuselage_length * 0.4, spec.fuselage_diameter * 0.4
            ).box(3.5, 0.1, 2.5)
            aircraft = aircraft.union(v_stab)

        # 发动机
        for i in range(spec.engine_count):
            y_pos = -2.8 if i == 0 else 2.8
            engine = cq.Workplane("XY").center(3, y_pos).cylinder(0.8, 0.4).rotate((0,0,0), (1,0,0), 90)
            aircraft = aircraft.union(engine)

        # 控制面
        if spec.has_flaps:
            flap_l = cq.Workplane("XY").center(5, 2).box(2, 0.12, 0.5).rotate((0,0,0), (0,1,0), 22)
            flap_r = flap_l.mirror("XZ")
            aircraft = aircraft.union(flap_l).union(flap_r)

        if spec.has_ailerons:
            aileron_l = cq.Workplane("XY").center(6.5, 3.8).box(1, 0.08, 0.3).rotate((0,0,0), (0,1,0), 25)
            aileron_r = aileron_l.mirror("XZ")
            aircraft = aircraft.union(aileron_l).union(aileron_r)

        return aircraft

    def _generate_wide_body(
        self,
        spec: GeometrySpec,
        aircraft: cq.Workplane,
    ) -> cq.Workplane:
        """生成宽体客机 (B777/A330 风格)"""
        # 宽体机身
        fuse = cq.Workplane("XZ").box(
            spec.fuselage_length * 0.85,
            spec.fuselage_diameter * 1.3,
            spec.fuselage_diameter * 1.3,
        )
        aircraft = aircraft.union(fuse)

        # 大翼展
        wing_len = spec.wing_span / 2
        left_wing = cq.Workplane("XY").center(2, 0).box(
            wing_len, 0.2, spec.wing_chord * 0.3
        ).rotate((0,0,0), (0,1,0), spec.wing_sweep - 5)
        right_wing = left_wing.mirror("XZ")
        aircraft = aircraft.union(left_wing).union(right_wing)

        return aircraft

    def _generate_uav(
        self,
        spec: GeometrySpec,
        aircraft: cq.Workplane,
    ) -> cq.Workplane:
        """生成无人机"""
        # 简单机身
        fuse = cq.Workplane("XZ").box(3, 0.3, 0.2)
        aircraft = aircraft.union(fuse)

        # 大翼展机翼
        wing = cq.Workplane("XY").box(8, 0.05, 0.5)
        aircraft = aircraft.union(wing)

        # 尾翼
        v_tail = cq.Workplane("XZ").center(-1.5, 0).box(1, 0.02, 0.5)
        aircraft = aircraft.union(v_tail)

        return aircraft

    def _inject_defects(
        self,
        aircraft: cq.Workplane,
        config: DefectConfig,
    ) -> cq.Workplane:
        """故意注入缺陷"""
        logger.info("Injecting defects for testing...")

        for defect_type in config.defect_types:
            if defect_type == DefectType.SHARP_EDGES:
                aircraft = self._inject_sharp_edges(aircraft, config.severity)
                self.quality_report.defects_injected.append("sharp_edges")

            elif defect_type == DefectType.MICRO_FACES:
                aircraft = self._inject_micro_faces(aircraft, config.severity)
                self.quality_report.defects_injected.append("micro_faces")

            elif defect_type == DefectType.TOLERANCE_GAPS:
                aircraft = self._inject_gaps(aircraft, config.severity)
                self.quality_report.defects_injected.append("gaps")

        return aircraft

    def _inject_sharp_edges(
        self,
        aircraft: cq.Workplane,
        severity: float,
    ) -> cq.Workplane:
        """注入锐边（未倒角的棱）"""
        # 在机翼后缘添加锐边
        sharp_edge = cq.Workplane("XY").center(7, 3.5).box(0.5, 0.01, 0.01)
        return aircraft.union(sharp_edge)

    def _inject_micro_faces(
        self,
        aircraft: cq.Workplane,
        severity: float,
    ) -> cq.Workplane:
        """注入微小面片"""
        # 添加极小的面 (<1mm)
        count = int(10 + severity * 50)
        for i in range(count):
            x = random.uniform(-10, 10)
            y = random.uniform(-5, 5)
            z = random.uniform(-1, 1)
            micro = cq.Workplane("XY").center(x, y).box(0.0005, 0.0005, 0.0005)
            aircraft = aircraft.union(micro)
        return aircraft

    def _inject_gaps(
        self,
        aircraft: cq.Workplane,
        severity: float,
    ) -> cq.Workplane:
        """注入间隙（公差问题）"""
        # 在襟翼附近添加不连续的小块
        gap = cq.Workplane("XY").center(5.2, 2.1).box(0.05, 0.05, 0.05)
        return aircraft.union(gap)

    def _analyze_quality(self, aircraft: cq.Workplane):
        """分析几何质量"""
        # 获取形状
        shape = aircraft.val()

        # 基本统计
        self.quality_report.face_count = len(shape.Faces())
        self.quality_report.edge_count = len(shape.Edges())
        # 顶点数量（使用 solids）
        try:
            self.quality_report.vertex_count = len(shape.Vertexes())
        except AttributeError:
            # Compound 对象没有 Vertexes，跳过
            self.quality_report.vertex_count = 0

        # 计算质量分数
        if self.quality_report.defects_injected:
            defect_penalty = len(self.quality_report.defects_injected) * 0.1
            self.quality_report.quality_score = max(0, 1.0 - defect_penalty)

        # 检测微小面
        for face in shape.Faces():
            bbox = face.BoundingBox()
            size = max(bbox.xmax - bbox.xmin, bbox.ymax - bbox.ymin, bbox.zmax - bbox.zmin)
            if size < 0.001:  # < 1mm
                self.quality_report.micro_faces += 1

        logger.info(f"Geometry quality: {self.quality_report.get_summary()}")

    def export_step(
        self,
        aircraft: cq.Workplane,
        output_path: Path,
    ) -> None:
        """导出 STEP 文件"""
        cq.exporters.export(aircraft.val(), str(output_path))
        logger.info(f"Exported to: {output_path}")

    def get_quality_report(self) -> GeometryQuality:
        """获取质量报告"""
        return self.quality_report
