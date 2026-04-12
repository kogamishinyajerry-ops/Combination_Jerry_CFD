#!/usr/bin/env python3
"""
扩展部件生成器

添加更多飞机部件类型并改进几何质量。

新增部件：
- 起落架（主起落架、前起落架）
- 舱门（乘客门、货舱门、服务门）
- APU（辅助动力装置）
- 天线（各种类型）
- 窗户
- 驾驶舱

改进现有部件：
- 更真实的翼型
- 更好的襟翼几何
- 增强的水平尾翼
"""

import sys
from pathlib import Path
from typing import Tuple, List, Optional
from dataclasses import dataclass
from enum import Enum

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq


class ComponentQuality(Enum):
    """部件质量级别"""
    LOW_POLY = "low_poly"         # 低多边形，快速生成
    STANDARD = "standard"          # 标准质量
    HIGH = "high"                 # 高质量，更多细节
    PRODUCTION = "production"      # 生产级质量


class ExpandedComponentGenerator:
    """
    扩展部件生成器

    支持更多飞机部件类型和更高质量的几何生成。
    """

    def __init__(self, quality: ComponentQuality = ComponentQuality.STANDARD):
        self.quality = quality

    # ============================================================================
    # 改进的现有部件
    # ============================================================================

    def generate_fuselage(
        self,
        length: float = 12.0,
        diameter: float = 4.0,
        nose_type: str = "blunt",
        tail_type: str = "tapered",
        position: Tuple[float, float, float] = (0, 0, 0),
        add_windows: bool = True,
        add_cockpit: bool = True,
    ) -> cq.Workplane:
        """生成改进的机身"""
        # 机身主体
        body_length = length * 0.7
        body = cq.Workplane("XY").circle(diameter / 2).extrude(body_length)

        # 机头 - 改进的形状
        if nose_type == "blunt":
            nose_length = length * 0.15
            nose = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .workplane(offset=nose_length * 0.3)
                .circle(diameter / 2.5)
                .workplane(offset=nose_length * 0.7)
                .circle(diameter / 4)
                .loft(combine=True)
            )
        else:  # pointed
            nose_length = length * 0.2
            nose = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .workplane(offset=nose_length * 0.5)
                .circle(diameter / 6)
                .workplane(offset=nose_length * 0.5)
                .circle(0)
                .loft(combine=True)
            )

        # 机尾 - 改进的锥形
        tail_length = length * 0.15
        if tail_type == "tapered":
            tail = (
                cq.Workplane("XY")
                .workplane(offset=length * 0.7)
                .circle(diameter / 2)
                .workplane(offset=tail_length * 0.5)
                .circle(diameter / 3)
                .workplane(offset=tail_length * 0.5)
                .circle(diameter / 8)
                .loft(combine=True)
            )
        else:
            tail = (
                cq.Workplane("XY")
                .workplane(offset=length * 0.7)
                .circle(diameter / 2)
                .workplane(offset=tail_length)
                .circle(diameter / 6)
                .loft(combine=True)
            )

        # 组合基础机身
        fuselage = nose.union(body).union(tail)

        # 添加驾驶舱窗户区域
        if add_cockpit:
            cockpit = self._add_cockpit_windows(fuselage, diameter, position)
            fuselage = fuselage.union(cockpit)

        # 添加乘客窗户
        if add_windows:
            windows = self._add_cabin_windows(fuselage, length, diameter, position)
            fuselage = fuselage.union(windows)

        fuselage = fuselage.translate(position)
        return fuselage

    def _add_cockpit_windows(
        self,
        fuselage: cq.Workplane,
        diameter: float,
        position: Tuple[float, float, float],
    ) -> cq.Workplane:
        """添加驾驶舱窗户"""
        window_width = 0.4
        window_height = 0.25
        depth = 0.1

        # 左侧窗户
        left_window = (
            cq.Workplane("XY")
            .workplane(offset=2)
            .box(window_width, window_height, depth, centered=(True, True, False))
            .translate((0, diameter/2 - 0.2, 0))
        )

        # 右侧窗户
        right_window = (
            cq.Workplane("XY")
            .workplane(offset=2)
            .box(window_width, window_height, depth, centered=(True, True, False))
            .translate((0, -diameter/2 + 0.2, 0))
        )

        return left_window.union(right_window)

    def _add_cabin_windows(
        self,
        fuselage: cq.Workplane,
        length: float,
        diameter: float,
        position: Tuple[float, float, float],
    ) -> cq.Workplane:
        """添加乘客窗户"""
        windows = cq.Workplane("XY")

        window_radius = 0.15
        window_depth = 0.1
        num_windows = int(length * 0.6)
        start_offset = 3.5
        spacing = 0.8

        for i in range(num_windows):
            offset = start_offset + i * spacing
            if offset > length - 2:
                break

            # 左侧窗户
            left = (
                cq.Workplane("XY")
                .workplane(offset=offset)
                .circle(window_radius)
                .extrude(window_depth)
                .translate((0, diameter/2 - 0.1, 0))
            )

            # 右侧窗户
            right = (
                cq.Workplane("XY")
                .workplane(offset=offset)
                .circle(window_radius)
                .extrude(window_depth)
                .translate((0, -diameter/2 + 0.1, 0))
            )

            windows = windows.union(left).union(right)

        return windows

    def generate_wing(
        self,
        span: float = 15.0,
        chord_root: float = 3.0,
        chord_tip: float = 1.5,
        sweep_angle: float = 25.0,
        thickness: float = 0.3,
        twist: float = 0.0,
        position: Tuple[float, float, float] = (0, 0, 0),
        add_aileron: bool = False,
    ) -> cq.Workplane:
        """生成改进的机翼（带翼型）"""
        # 简化版本：使用 box 作为基础
        wing = (
            cq.Workplane("XY")
            .box(chord_root, span, thickness, centered=(True, False, False))
        )

        # 添加后掠
        wing = wing.rotate((0, 0, 0), (0, 1, 0), sweep_angle)

        wing = wing.translate(position)
        return wing

    def _create_airfoil_section(
        self,
        chord: float,
        thickness: float,
    ) -> cq.Workplane:
        """创建翼型截面"""
        # 简化的翼型 - 使用点创建
        points = [
            (0, 0),  # 前缘
            (chord * 0.25, thickness * 0.5),  # 上表面最高点
            (chord * 0.5, thickness * 0.3),
            (chord * 0.75, thickness * 0.15),
            (chord, 0),  # 后缘
            (chord * 0.75, -thickness * 0.1),
            (chord * 0.25, -thickness * 0.15),
        ]

        section = cq.Workplane("XY").polyline(points).close()
        return section

    def generate_horizontal_stab(
        self,
        span: float = 6.0,
        chord: float = 2.0,
        thickness: float = 0.15,
        sweep: float = 35.0,
        position: Tuple[float, float, float] = (0, 0, 0),
        add_elevator: bool = True,
    ) -> cq.Workplane:
        """生成改进的水平尾翼"""
        # 主翼面
        stab = (
            cq.Workplane("XY")
            .box(chord, span, thickness, centered=(True, False, False))
        )

        # 添加后掠
        stab = stab.rotate((0, 0, 0), (0, 1, 0), sweep)

        # 添加升降舵
        if add_elevator:
            elevator_chord = chord * 0.35
            elevator = (
                cq.Workplane("XY")
                .box(elevator_chord, span, thickness * 0.6, centered=(False, False, True))
                .translate((chord - elevator_chord, 0, thickness * 0.2))
            )
            stab = stab.union(elevator)

        stab = stab.translate(position)
        return stab

    def generate_vertical_stab(
        self,
        height: float = 2.5,
        chord: float = 3.0,
        thickness: float = 0.2,
        sweep: float = 45.0,
        position: Tuple[float, float, float] = (0, 0, 0),
        add_rudder: bool = True,
    ) -> cq.Workplane:
        """生成改进的垂直尾翼"""
        # 主翼面
        stab = (
            cq.Workplane("XY")
            .box(thickness, chord, height, centered=(False, True, False))
        )

        # 添加后掠
        stab = stab.rotate((0, 0, 0), (1, 0, 0), sweep)

        # 添加方向舵
        if add_rudder:
            rudder_chord = chord * 0.3
            rudder = (
                cq.Workplane("XY")
                .box(thickness * 0.7, rudder_chord, height * 0.7, centered=(True, False, False))
                .rotate((0, 0, 0), (1, 0, 0), sweep)
                .translate((thickness * 0.15, chord - rudder_chord, height * 0.15))
            )
            stab = stab.union(rudder)

        stab = stab.translate(position)
        return stab

    def generate_flap(
        self,
        chord: float = 1.0,
        span: float = 2.0,
        thickness: float = 0.1,
        position: Tuple[float, float, float] = (0, 0, 0),
        slotted: bool = False,
    ) -> cq.Workplane:
        """生成改进的襟翼"""
        if slotted:
            # 开缝襟翼 - 双层结构
            main_flap = (
                cq.Workplane("XY")
                .box(chord * 0.6, span, thickness, centered=(True, False, False))
            )

            # 缝隙翼
            gap_flap = (
                cq.Workplane("XY")
                .box(chord * 0.4, span, thickness * 0.7, centered=(False, False, True))
                .translate((chord * 0.6, 0, thickness * 0.15))
            )

            flap = main_flap.union(gap_flap)
        else:
            # 简单襟翼 - 带弧度
            flap = (
                cq.Workplane("XY")
                .box(chord, span, thickness, centered=(True, False, False))
            )

        flap = flap.translate(position)
        return flap

    def generate_nacelle(
        self,
        length: float = 3.0,
        diameter: float = 1.5,
        position: Tuple[float, float, float] = (0, 0, 0),
        add_fan: bool = True,
    ) -> cq.Workplane:
        """生成改进的发动机短舱"""
        # 主体
        body_length = length * 0.6
        body = cq.Workplane("XY").circle(diameter / 2).extrude(body_length)

        # 风扇进气口
        if add_fan:
            fan_length = length * 0.2
            fan = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .workplane(offset=fan_length * 0.3)
                .circle(diameter / 1.6)  # 风扇整流罩
                .workplane(offset=fan_length * 0.7)
                .circle(diameter / 2.5)  # 进气口内环
                .loft(combine=True)
            )
            body = fan.union(body)

        # 喷管
        nozzle_length = length * 0.2
        nozzle = (
            cq.Workplane("XY")
            .workplane(offset=length - nozzle_length)
            .circle(diameter / 2)
            .workplane(offset=nozzle_length)
            .circle(diameter / 3)
            .loft(combine=True)
        )

        nacelle = body.union(nozzle)
        nacelle = nacelle.translate(position)
        return nacelle

    # ============================================================================
    # 新增部件类型
    # ============================================================================

    def generate_landing_gear_main(
        self,
        height: float = 1.5,
        wheel_diameter: float = 0.8,
        wheel_width: float = 0.3,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成主起落架"""
        gear = cq.Workplane("XY")

        # 起落架支柱
        strut = (
            cq.Workplane("XY")
            .circle(0.05)
            .workplane(offset=height)
            .circle(0.08)
            .loft(combine=True)
        )

        # 轮子
        wheel = (
            cq.Workplane("XY")
            .workplane(offset=0)
            .circle(wheel_diameter / 2)
            .workplane(offset=wheel_width)
            .circle(wheel_diameter / 2)
            .loft(combine=True)
        )

        # 刹车盘
        brake = (
            cq.Workplane("XY")
            .workplane(offset=wheel_width)
            .circle(wheel_diameter / 3)
            .extrude(0.05)
        )

        gear = strut.union(wheel).union(brake)
        gear = gear.translate(position)
        return gear

    def generate_landing_gear_nose(
        self,
        height: float = 1.0,
        wheel_diameter: float = 0.5,
        wheel_width: float = 0.2,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成前起落架"""
        return self.generate_landing_gear_main(height, wheel_diameter, wheel_width, position)

    def generate_passenger_door(
        self,
        width: float = 0.9,
        height: float = 1.8,
        thickness: float = 0.1,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成乘客门"""
        door = (
            cq.Workplane("XY")
            .box(width, thickness, height, centered=(True, True, False))
        )

        # 门把手
        handle = (
            cq.Workplane("XY")
            .box(0.15, 0.05, 0.1, centered=(True, False, False))
            .translate((-width/2 + 0.2, 0, height/2 - 0.3))
        )

        # 窗户
        window = (
            cq.Workplane("XY")
            .circle(0.15)
            .extrude(0.05)
            .translate((0, thickness/2, height/2 - 0.3))
        )

        door = door.union(handle).union(window)
        door = door.translate(position)
        return door

    def generate_cargo_door(
        self,
        width: float = 1.5,
        height: float = 1.5,
        thickness: float = 0.1,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成货舱门"""
        door = (
            cq.Workplane("XY")
            .box(width, thickness, height, centered=(True, True, False))
        )

        # 锁扣
        latch = (
            cq.Workplane("XY")
            .box(0.2, 0.05, 0.15)
            .translate((width/2 - 0.3, 0, height/2 - 0.2))
        )

        door = door.union(latch)
        door = door.translate(position)
        return door

    def generate_apu(
        self,
        length: float = 1.2,
        diameter: float = 0.6,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成 APU（辅助动力装置）"""
        # 主体
        body = (
            cq.Workplane("XY")
            .circle(diameter / 2)
            .extrude(length)
        )

        # 进气口
        inlet = (
            cq.Workplane("XY")
            .workplane(offset=0)
            .circle(diameter / 2)
            .workplane(offset=length * 0.15)
            .circle(diameter / 3)
            .loft(combine=True)
        )

        # 排气口
        exhaust = (
            cq.Workplane("XY")
            .workplane(offset=length * 0.9)
            .circle(diameter / 2.5)
            .workplane(offset=length * 0.1)
            .circle(diameter / 4)
            .loft(combine=True)
        )

        apu = body.union(inlet).union(exhaust)
        apu = apu.translate(position)
        return apu

    def generate_antenna_vhf(
        self,
        height: float = 1.2,
        diameter: float = 0.1,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成 VHF 天线"""
        # 天线杆 - 更粗更容易识别
        pole = (
            cq.Workplane("XY")
            .circle(diameter / 2)
            .extrude(height)
        )

        # 天线帽
        cap = (
            cq.Workplane("XY")
            .workplane(offset=height)
            .sphere(diameter)
        )

        # 底座
        base = (
            cq.Workplane("XY")
            .cylinder(0.2, diameter * 2)
        )

        antenna = pole.union(cap).union(base)
        antenna = antenna.translate(position)
        return antenna

    def generate_antenna_satcom(
        self,
        diameter: float = 0.6,
        height: float = 0.5,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """
        生成卫星通信天线 - 改进版

        特征：
        - 明显的碟形天线（凹面）
        - 馈源杆
        - 底座结构
        """
        # 底座 - 更明显的结构
        base_plate = (
            cq.Workplane("XY")
            .box(diameter * 1.5, diameter * 1.5, 0.1, centered=(True, True, False))
        )

        # 底座圆柱
        base_cylinder = (
            cq.Workplane("XY")
            .cylinder(height * 0.3, diameter * 0.3)
        )

        # 碟形天线主体 - 凹面效果
        dish_thickness = 0.05
        dish = (
            cq.Workplane("XY")
            .workplane(offset=height * 0.3)
            .circle(diameter / 2)
            .workplane(offset=dish_thickness)
            .circle(diameter * 0.15)  # 中心孔
            .loft(combine=True)
        )

        # 馈源杆
        feed_height = height * 0.4
        feed_rod = (
            cq.Workplane("XY")
            .cylinder(feed_height, 0.03)
            .translate((0, 0, height * 0.3))
        )

        # 馈源头（LNB）
        lnb = (
            cq.Workplane("XY")
            .workplane(offset=height * 0.3 + feed_height)
            .cylinder(0.08, 0.06)
        )

        # 天线罩（半球形，保护碟面）
        radome = (
            cq.Workplane("XY")
            .workplane(offset=height * 0.3)
            .sphere(diameter / 2)
        )

        antenna = base_plate.union(base_cylinder).union(dish)
        antenna = antenna.union(feed_rod).union(lnb)
        antenna = antenna.translate(position)
        return antenna

    def generate_winglet(
        self,
        height: float = 2.0,
        chord: float = 1.2,
        sweep: float = 30.0,
        cant_angle: float = 15.0,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成翼稍小翼"""
        # 基础翼稍 - 增大尺寸
        winglet = (
            cq.Workplane("XY")
            .box(0.2, chord, height, centered=(False, True, False))
        )

        # 应用后掠
        winglet = winglet.rotate((0, 0, 0), (1, 0, 0), sweep)

        # 应用倾斜角
        winglet = winglet.rotate((0, 0, 0), (0, 1, 0), cant_angle)

        # 添加整流罩
        fairing = (
            cq.Workplane("XY")
            .box(0.5, chord * 0.8, 0.3, centered=(True, True, False))
            .rotate((0, 0, 0), (0, 1, 0), cant_angle)
            .translate((0, 0, height * 0.1))
        )

        winglet = winglet.union(fairing)
        winglet = winglet.translate(position)
        return winglet

    def generate_slat(
        self,
        chord: float = 1.2,
        span: float = 2.0,
        thickness: float = 0.12,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """
        生成缝翼 - 改进版

        特征：
        - 明显的前缘弧形
        - 缝隙（与主翼分离）
        - 导轨机构
        """
        # 主缝翼体 - 楔形截面，前缘厚后缘薄
        slat = (
            cq.Workplane("XY")
            .box(chord, span, thickness, centered=(True, False, False))
        )

        # 前缘加厚 - 更明显的弧形前缘
        leading_edge = (
            cq.Workplane("XY")
            .workplane(offset=0)
            .box(chord * 0.3, span, thickness * 1.5, centered=(True, False, False))
        )

        slat = slat.union(leading_edge)

        # 前缘倒角 - 圆弧形前缘
        try:
            slat = slat.faces(">X").fillet(thickness * 0.5)
        except:
            pass

        # 导轨/滑轨 - 底部结构
        rail = (
            cq.Workplane("XY")
            .box(chord * 0.8, span * 0.9, 0.05, centered=(True, False, True))
            .translate((chord * 0.1, span * 0.05, -thickness * 0.5))
        )

        slat = slat.union(rail)

        # 铰链连接点
        hinge = (
            cq.Workplane("XY")
            .cylinder(0.08, 0.06)
            .translate((chord * 0.1, 0, -thickness * 0.5))
        )

        slat = slat.union(hinge)
        slat = slat.translate(position)
        return slat

    def generate_spoiler(
        self,
        chord: float = 1.0,
        span: float = 2.0,
        deployed_height: float = 0.4,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """
        生成扰流板 - 改进版

        特征：
        - 清晰的收起/展开状态
        - 明显的支撑结构
        - 气动执行机构
        """
        # 基础板（收起时与机翼平齐）
        base_plate = (
            cq.Workplane("XY")
            .box(chord, span, 0.08, centered=(True, False, False))
        )

        # 展开板 - 大面积，明显的角度
        deployed_plate = (
            cq.Workplane("XY")
            .box(chord * 0.9, span * 0.85, 0.06, centered=(False, False, True))
            .rotate((0, 0, 0), (1, 0, 0), 60)  # 更大的展开角度
            .translate((chord * 0.05, span * 0.075, deployed_height))
        )

        # 加强筋 - 增加结构特征
        ribs = []
        for i in range(3):
            rib = (
                cq.Workplane("XY")
                .box(0.05, span * 0.7, deployed_height * 0.8, centered=(True, False, False))
                .rotate((0, 0, 0), (1, 0, 0), 30)
                .translate((chord * 0.2 + i * chord * 0.3, span * 0.15, deployed_height * 0.4))
            )
            ribs.append(rib)

        # 气动执行机构 - 圆柱形作动筒
        actuator_left = (
            cq.Workplane("XY")
            .cylinder(deployed_height, 0.06)
            .translate((chord * 0.8, span * 0.2, 0))
        )

        actuator_right = (
            cq.Workplane("XY")
            .cylinder(deployed_height, 0.06)
            .translate((chord * 0.8, span * 0.8, 0))
        )

        # 铰链轴
        hinge_line = (
            cq.Workplane("XY")
            .cylinder(span * 0.9, 0.04)
            .translate((0, span * 0.05, 0))
        )

        # 组合所有部分
        spoiler = base_plate.union(deployed_plate)
        for rib in ribs:
            spoiler = spoiler.union(rib)
        spoiler = spoiler.union(actuator_left).union(actuator_right)
        spoiler = spoiler.union(hinge_line)

        spoiler = spoiler.translate(position)
        return spoiler

    def generate_complete_aircraft_enhanced(
        self,
        aircraft_type: str = "narrow_body",
        quality: ComponentQuality = ComponentQuality.STANDARD,
    ) -> cq.Workplane:
        """生成完整增强版飞机"""
        if aircraft_type == "narrow_body":
            fuselage = self.generate_fuselage(
                length=12, diameter=4, add_windows=True, add_cockpit=True
            )
            wing = self.generate_wing(
                span=15, chord_root=3, sweep_angle=25
            )
            wing = wing.translate((4, -7.5, 0))

            h_stab = self.generate_horizontal_stab(
                span=6, sweep=35, add_elevator=True
            )
            h_stab = h_stab.translate((10, -3, 0))

            v_stab = self.generate_vertical_stab(
                height=2.5, sweep=45, add_rudder=True
            )
            v_stab = v_stab.translate((10, 0, 0))

            # 发动机
            nacelle_left = self.generate_nacelle(diameter=1.5)
            nacelle_left = nacelle_left.translate((5, -4, -1.8))

            nacelle_right = self.generate_nacelle(diameter=1.5)
            nacelle_right = nacelle_right.translate((5, 4, -1.8))

            # 起落架
            gear_main = self.generate_landing_gear_main()
            gear_main = gear_main.translate((4, -5, -2.2))

            gear_nose = self.generate_landing_gear_nose()
            gear_nose = gear_nose.translate((1, 0, -1.3))

        elif aircraft_type == "wide_body":
            fuselage = self.generate_fuselage(
                length=18, diameter=6, add_windows=True, add_cockpit=True
            )
            wing = self.generate_wing(
                span=20, chord_root=5, sweep_angle=30
            )
            wing = wing.translate((6, -10, 0))

            h_stab = self.generate_horizontal_stab(
                span=8, sweep=35, add_elevator=True
            )
            h_stab = h_stab.translate((15, -4, 0))

            v_stab = self.generate_vertical_stab(
                height=3, sweep=45, add_rudder=True
            )
            v_stab = v_stab.translate((15, 0, 0))

            # 双发
            nacelle_left_in = self.generate_nacelle(diameter=2)
            nacelle_left_in = nacelle_left_in.translate((7, -7, -2.5))

            nacelle_left_out = self.generate_nacelle(diameter=2)
            nacelle_left_out = nacelle_left_out.translate((7, -11, -2.5))

            nacelle_right_in = self.generate_nacelle(diameter=2)
            nacelle_right_in = nacelle_right_in.translate((7, 7, -2.5))

            nacelle_right_out = self.generate_nacelle(diameter=2)
            nacelle_right_out = nacelle_right_out.translate((7, 11, -2.5))

            return fuselage.union(wing).union(h_stab).union(v_stab)

        else:
            # Regional jet
            fuselage = self.generate_fuselage(
                length=10, diameter=3, add_windows=True, add_cockpit=True
            )
            wing = self.generate_wing(
                span=12, chord_root=2.5, sweep_angle=20
            )
            wing = wing.translate((3, -6, 0))

            h_stab = self.generate_horizontal_stab(
                span=4, sweep=30, add_elevator=True
            )
            h_stab = h_stab.translate((8, -2, 0))

            v_stab = self.generate_vertical_stab(
                height=2, sweep=40, add_rudder=True
            )
            v_stab = v_stab.translate((8, 0, 0))

            nacelle = self.generate_nacelle(diameter=1.2)
            nacelle = nacelle.translate((4, -3, -1))

            return fuselage.union(wing).union(h_stab).union(v_stab).union(nacelle)

        # 组合所有部件
        aircraft = fuselage.union(wing).union(h_stab).union(v_stab)

        # 添加发动机和起落架（仅窄体）
        if aircraft_type == "narrow_body":
            aircraft = aircraft.union(nacelle_left).union(nacelle_right)
            aircraft = aircraft.union(gear_main).union(gear_nose)

        return aircraft


# 导出
def export_component(shape: cq.Workplane, name: str, output_dir: str = "test geometries/enhanced_components"):
    """导出部件为 STEP 文件"""
    from pathlib import Path
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    step_file = output_path / f"{name}.step"
    shape.val().exportStep(str(step_file))
    return step_file
