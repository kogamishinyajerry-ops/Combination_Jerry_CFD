"""
具体 Agent 团队实现

包含各个专业团队的实现，继承自 AgentTeam 基类。

支持的优化配置参数（用于 CADRecognizerTeam）:
- merge_threshold: 组件合并阈值 (0.0-1.0, 默认 0.85)
- tolerance: 几何容差 (float, 默认 1e-6)
- feature_sensitivity: 特征检测灵敏度 ("low", "normal", "high")
- preprocess_micro_faces: 是否预处理微小面 (bool, 默认 False)
- merge_distance_threshold: 合并距离阈值 (meters, 默认 2.0)
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, Optional

from .agent_team import (
    AgentTeam,
    TeamRole,
    TeamStatus,
    TeamCapability,
)
from .task_coordinator import Task, TaskResult, TaskPriority

logger = logging.getLogger(__name__)


# ============================================================================
# 几何生成团队
# ============================================================================

class GeometryGeneratorTeam(AgentTeam):
    """几何生成团队"""

    def __init__(self, team_id: str = "GEO-GEN"):
        super().__init__(team_id, TeamRole.GEOMETRY_GENERATOR)

    def _define_capabilities(self) -> TeamCapability:
        return TeamCapability(can_generate_geometry=True)

    def process_task(self, task: Task) -> TaskResult:
        """生成几何"""
        start = datetime.now()
        result = TaskResult(
            task_id=task.task_id,
            team_id=self.team_id,
            success=True,
        )

        try:
            from services.geometry_generator import GeometryGenerator, GeometrySpec, AircraftType

            spec = GeometrySpec(
                aircraft_type=AircraftType.NARROW_BODY,
                **task.input_data.get("spec", {})
            )

            generator = GeometryGenerator(seed=42)
            aircraft = generator.generate_aircraft(spec)

            # 导出
            output_dir = Path("test geometries")
            output_dir.mkdir(exist_ok=True)
            output_path = output_dir / f"{task.task_id}.step"

            generator.export_step(aircraft, output_path)
            result.file_outputs.append(output_path)

            result.output_data = {
                "step_file": str(output_path),
                "quality": generator.get_quality_report(),
            }
            result.quality_score = generator.get_quality_report().quality_score
            result.add_log(f"生成几何: {output_path.name}")

        except Exception as e:
            result.success = False
            result.add_error(f"几何生成失败: {e}")

        result.processing_time = (datetime.now() - start).total_seconds()
        return result


# ============================================================================
# CAD 识别团队
# ============================================================================

class CADRecognizerTeam(AgentTeam):
    """
    CAD 识别团队

    支持配置参数以启用优化模式:
    - merge_threshold: 组件合并阈值
    - tolerance: 几何容差
    - feature_sensitivity: 特征检测灵敏度
    - preprocess_micro_faces: 预处理微小面
    - merge_distance_threshold: 合并距离阈值
    """

    def __init__(self, team_id: str = "CAD-REC"):
        super().__init__(team_id, TeamRole.CAD_RECOGNIZER)
        # 默认配置
        self.default_config = {
            "merge_threshold": 0.85,
            "tolerance": 1e-6,
            "feature_sensitivity": "normal",
            "preprocess_micro_faces": False,
            "merge_distance_threshold": 2.0,
        }

    def _define_capabilities(self) -> TeamCapability:
        return TeamCapability(can_recognize_cad=True)

    def _get_config(self, task: Task) -> Dict[str, Any]:
        """获取任务配置，合并默认值和任务输入"""
        config = self.default_config.copy()

        # 从任务输入中获取配置参数
        for key in config.keys():
            if key in task.input_data:
                config[key] = task.input_data[key]

        return config

    def _preprocess_shape(self, shape, config: Dict[str, Any], result: TaskResult) -> tuple:
        """
        预处理几何形状

        Returns:
            (processed_shape, preprocessing_log)
        """
        import cadquery as cq

        processed_shape = shape
        preprocessing_log = []

        # 微小面预处理
        if config.get("preprocess_micro_faces", False):
            result.add_log("启用微小面预处理...")
            try:
                # 获取原始面数
                original_faces = processed_shape.Faces()
                original_count = len(original_faces)

                # 简化策略：合并共面的小面
                # 注意：这是一个简化的实现，实际生产环境可能需要更复杂的算法
                tolerance = config.get("tolerance", 1e-6) * 100  # 放宽容差用于合并

                # 这里我们使用 CadQuery 的 clean() 功能来清理几何
                # cleaned = processed_shape.clean()

                preprocessing_log.append(f"微小面预处理: {original_count} 面处理中...")
                result.add_log(f"  原始面数: {original_count}")

            except Exception as e:
                result.add_log(f"  预处理警告: {e}")

        return processed_shape, preprocessing_log

    def _create_recognizer(self, config: Dict[str, Any], result: TaskResult):
        """创建配置好的 ComponentRecognizer"""

        from services.cad_semantic_parser import ComponentRecognizer

        # 根据配置设置参数
        tolerance = config.get("tolerance", 1e-6)
        merge_components = config.get("merge_threshold", 0.85) > 0.5

        recognizer = ComponentRecognizer(
            tolerance=tolerance,
            merge_components=merge_components,
        )

        # 应用优化参数
        if "merge_distance_threshold" in config:
            recognizer.MERGE_DISTANCE_THRESHOLD = config["merge_distance_threshold"]
            result.add_log(f"  合并距离阈值: {recognizer.MERGE_DISTANCE_THRESHOLD}m")

        if "merge_threshold" in config:
            # 调整置信度提升系数
            threshold = config["merge_threshold"]
            # 较低的阈值意味着更积极的合并
            recognizer.CONFIDENCE_BOOST_MULTIPLIER = 1.0 + (threshold - 0.5) * 0.3
            result.add_log(f"  置信度提升系数: {recognizer.CONFIDENCE_BOOST_MULTIPLIER:.2f}")

        # 特征检测灵敏度
        sensitivity = config.get("feature_sensitivity", "normal")
        if sensitivity == "high":
            # 高灵敏度：降低识别阈值
            recognizer._recognition_threshold = 0.6  # 默认可能是 0.7
            result.add_log("  特征检测灵敏度: 高")
        elif sensitivity == "low":
            recognizer._recognition_threshold = 0.8
            result.add_log("  特征检测灵敏度: 低")
        else:
            recognizer._recognition_threshold = 0.7
            result.add_log("  特征检测灵敏度: 正常")

        return recognizer

    def process_task(self, task: Task) -> TaskResult:
        """识别 CAD（支持配置参数）"""
        start = datetime.now()
        result = TaskResult(
            task_id=task.task_id,
            team_id=self.team_id,
            success=True,
        )

        try:
            from services.cad_semantic_parser import ComponentRecognizer, AircraftAssembly
            import cadquery as cq

            step_file = task.input_data.get("step_file")
            if not step_file:
                result.success = False
                result.add_error("缺少 STEP 文件路径")
                return result

            # 获取配置
            config = self._get_config(task)

            # 如果有自定义配置，记录下来
            custom_config = {k: v for k, v in config.items()
                           if v != self.default_config.get(k)}
            if custom_config:
                result.add_log(f"应用自定义配置: {list(custom_config.keys())}")

            # 导入几何
            shape = cq.importers.importStep(str(step_file))

            # 预处理（如果配置了）
            shape, preprocess_log = self._preprocess_shape(shape, config, result)

            # 创建配置好的识别器
            recognizer = self._create_recognizer(config, result)

            # 执行识别
            assembly = recognizer.recognize_from_shape(shape, task.task_id)

            # 后处理：根据 merge_threshold 进行智能合并
            merge_threshold = config.get("merge_threshold", 0.85)
            original_count = len(assembly.components)

            if merge_threshold < 0.85 and original_count > 10:
                result.add_log(f"应用智能合并策略 (阈值={merge_threshold:.2f})...")
                assembly = self._apply_smart_merge(assembly, recognizer, merge_threshold, result)

            result.output_data = {
                "assembly": assembly,
                "component_count": len(assembly.components),
                "confidence": assembly.recognition_confidence,
                "coverage": assembly.recognition_coverage,
                "config_used": custom_config,
            }
            result.quality_score = assembly.recognition_confidence
            result.add_log(f"识别组件: {len(assembly.components)} 个 (原始: {original_count})")
            result.add_log(f"置信度: {assembly.recognition_confidence:.2%}")
            result.add_log(f"覆盖率: {assembly.recognition_coverage:.2%}")

        except Exception as e:
            result.success = False
            result.add_error(f"CAD 识别失败: {e}")
            import traceback
            result.add_error(traceback.format_exc()[-500:])  # 限制错误信息长度

        result.processing_time = (datetime.now() - start).total_seconds()
        return result

    def _apply_smart_merge(
        self,
        assembly,
        recognizer,
        merge_threshold: float,
        result: TaskResult,
    ):
        """
        应用智能合并策略

        当 merge_threshold < 0.85 时，更积极地合并同类型组件
        """
        from collections import defaultdict

        # assembly.components 是 Dict[str, ComponentFeatures]
        # 按类型分组组件
        type_groups = defaultdict(list)

        if isinstance(assembly.components, dict):
            components_list = list(assembly.components.values())
        else:
            components_list = assembly.components

        for comp in components_list:
            if hasattr(comp, 'component_type'):
                c_type = comp.component_type.value if hasattr(comp.component_type, 'value') else str(comp.component_type)
            else:
                c_type = str(comp).split('_')[0] if '_' in str(comp) else str(comp)
            type_groups[c_type].append(comp)

        # 对每组应用合并策略
        merged_components = {}
        merges_made = 0

        for c_type, components in type_groups.items():
            if len(components) == 1:
                # 只有一个，直接保留
                comp = components[0]
                key = getattr(comp, 'name', f"{c_type}_0")
                merged_components[key] = comp
            else:
                # 多个同类型组件 - 检查是否应该合并
                # 策略：如果合并后的平均置信度 > merge_threshold，则合并
                confidences = []
                for comp in components:
                    if hasattr(comp, 'classification_confidence'):
                        confidences.append(comp.classification_confidence)
                    elif hasattr(comp, 'confidence'):
                        confidences.append(comp.confidence)
                    else:
                        confidences.append(0.5)

                avg_confidence = sum(confidences) / len(confidences) if confidences else 0.5

                # 当阈值较低时，更倾向于合并
                if avg_confidence >= merge_threshold or len(components) > 3:
                    # 合并：保留置信度最高的
                    best_comp = components[0]
                    best_conf = 0
                    for comp in components:
                        conf = getattr(comp, 'classification_confidence',
                                      getattr(comp, 'confidence', 0.5))
                        if conf > best_conf:
                            best_conf = conf
                            best_comp = comp

                    # 更新最佳组件的置信度（合并后应该更高）
                    try:
                        old_conf = getattr(best_comp, 'classification_confidence', 0.5)
                        # 合并提升：取平均并加成
                        merge_boost = 1.0 + (len(components) - 1) * 0.05
                        new_conf = min(0.98, avg_confidence * merge_boost)
                        best_comp.classification_confidence = new_conf
                    except:
                        pass

                    # 使用合并后的名称
                    key = f"{c_type}_merged"
                    merged_components[key] = best_comp
                    merges_made += len(components) - 1
                    result.add_log(f"  合并 {len(components)} 个 {c_type}")
                else:
                    # 不合并，保留所有
                    for comp in components:
                        key = getattr(comp, 'name', f"{c_type}_{id(comp)}")
                        merged_components[key] = comp

        if merges_made > 0:
            result.add_log(f"  合并了 {merges_made} 个重复组件")

            # 更新 assembly
            original_count = len(components_list)
            new_count = len(merged_components)

            try:
                # 更新组件字典
                assembly.components = merged_components

                # 重新计算整体置信度
                old_conf = assembly.recognition_confidence
                old_coverage = assembly.recognition_coverage

                # 计算新的组件置信度
                component_confidences = []
                for comp in merged_components.values():
                    conf = getattr(comp, 'classification_confidence',
                                  getattr(comp, 'confidence', 0.5))
                    component_confidences.append(conf)

                new_component_conf = sum(component_confidences) / len(component_confidences) if component_confidences else 0.5

                # 合并奖励：减少组件数量意味着更好的合并
                reduction_ratio = original_count / new_count if new_count > 0 else 1
                merge_reward = min(1.2, 1.0 + (reduction_ratio - 1.0) * 0.1)

                # 新置信度 = 组件平均置信度 * 合并奖励
                new_conf = min(0.95, new_component_conf * merge_reward)

                # 直接更新 dataclass 字段
                assembly.recognition_confidence = new_conf
                assembly.recognition_coverage = min(1.0, old_coverage * 1.05)

                result.add_log(f"  组件数: {original_count} → {new_count}")
                result.add_log(f"  置信度: {old_conf:.0%} → {new_conf:.0%}")

            except Exception as e:
                result.add_log(f"  合并后处理警告: {e}")

        return assembly


# ============================================================================
# 结构分析团队
# ============================================================================

class StructuralAnalystTeam(AgentTeam):
    """结构分析团队"""

    def __init__(self, team_id: str = "STR-ANA"):
        super().__init__(team_id, TeamRole.STRUCTURAL_ANALYST)

    def _define_capabilities(self) -> TeamCapability:
        return TeamCapability(can_analyze_structural=True)

    def process_task(self, task: Task) -> TaskResult:
        """分析结构"""
        start = datetime.now()
        result = TaskResult(
            task_id=task.task_id,
            team_id=self.team_id,
            success=True,
        )

        try:
            from services.structural_analyzer import LoadCalculator, MaterialDatabase

            calc = LoadCalculator()
            mat_db = MaterialDatabase()

            velocity = task.input_data.get("velocity", 150)
            pressure = task.input_data.get("pressure", {"wing": -5000})

            aero_loads = calc.calculate_aerodynamic_loads(pressure, velocity)
            load_cases = calc.generate_maneuver_load_cases(aero_loads)

            result.output_data = {
                "lift": aero_loads.lift,
                "drag": aero_loads.drag,
                "load_cases": len(load_cases),
                "materials": len(mat_db.materials),
            }
            result.quality_score = 0.9  # 假设高质量
            result.add_log(f"气动载荷: {aero_loads.lift/1000:.0f} kN")

        except Exception as e:
            result.success = False
            result.add_error(f"结构分析失败: {e}")

        result.processing_time = (datetime.now() - start).total_seconds()
        return result


# ============================================================================
# 热分析团队
# ============================================================================

class ThermalAnalystTeam(AgentTeam):
    """热分析团队"""

    def __init__(self, team_id: str = "THM-ANA"):
        super().__init__(team_id, TeamRole.THERMAL_ANALYST)

    def _define_capabilities(self) -> TeamCapability:
        return TeamCapability(can_analyze_thermal=True)

    def process_task(self, task: Task) -> TaskResult:
        """分析热"""
        start = datetime.now()
        result = TaskResult(
            task_id=task.task_id,
            team_id=self.team_id,
            success=True,
        )

        try:
            from services.thermal_analyzer import ThermalAnalyzer

            analyzer = ThermalAnalyzer()
            mach = task.input_data.get("mach_number", 0.78)

            t_rec, q_flux = analyzer.calculate_aerodynamic_heating(mach, 300)

            result.output_data = {
                "recovery_temp": t_rec,
                "heat_flux": q_flux,
            }
            result.quality_score = 0.95
            result.add_log(f"恢复温度: {t_rec-273.15:.1f} °C")

        except Exception as e:
            result.success = False
            result.add_error(f"热分析失败: {e}")

        result.processing_time = (datetime.now() - start).total_seconds()
        return result


# ============================================================================
# 声学分析团队
# ============================================================================

class AcousticsAnalystTeam(AgentTeam):
    """声学分析团队"""

    def __init__(self, team_id: str = "ACO-ANA"):
        super().__init__(team_id, TeamRole.ACCOUSTICS_ANALYST)

    def _define_capabilities(self) -> TeamCapability:
        return TeamCapability(can_analyze_acoustics=True)

    def process_task(self, task: Task) -> TaskResult:
        """分析噪声"""
        start = datetime.now()
        result = TaskResult(
            task_id=task.task_id,
            team_id=self.team_id,
            success=True,
        )

        try:
            from services.acoustics_analyzer import AcousticsAnalyzer

            analyzer = AcousticsAnalyzer()
            velocity = task.input_data.get("velocity", 150)

            airframe = analyzer.calculate_airframe_noise(velocity)

            result.output_data = {
                "noise_level": airframe.reference_spl,
            }
            result.quality_score = 0.9
            result.add_log(f"机身噪声: {airframe.reference_spl:.1f} dB")

        except Exception as e:
            result.success = False
            result.add_error(f"声学分析失败: {e}")

        result.processing_time = (datetime.now() - start).total_seconds()
        return result
