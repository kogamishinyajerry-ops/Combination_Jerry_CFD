#!/usr/bin/env python3
"""
多 Agent 团队协作测试框架

模拟真实开发场景：
1. 几何生成团队 - 独立生成测试 CAD
2. CAD 识别团队 - 接收"未知"文件进行分析
3. 测试验证团队 - 对比结果与真相

关键原则：信息隔离！
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import logging
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(levelname)-8s [%(name)s] %(message)s')
logger = logging.getLogger(__name__)


# ============================================================================
# TEAM 1: 几何生成团队 (独立)
# ============================================================================

class GeometryGenerationTeam:
    """
    几何生成团队

    职责：
    - 生成测试用 CAD 几何
    - 故意引入缺陷
    - 输出 STEP 文件
    - 记录"真相" (仅测试团队可见)

    严格隔离：不得与识别团队通信！
    """

    def __init__(self, team_id: str = "GEO-GEN-001"):
        self.team_id = team_id
        from services.geometry_generator import GeometryGenerator, GeometrySpec, DefectType, AircraftType
        from services.geometry_generator.geometry_generator import DefectConfig

        self.Generator = GeometryGenerator
        self.GeometrySpec = GeometrySpec
        self.DefectConfig = DefectConfig
        self.DefectType = DefectType
        self.AircraftType = AircraftType

        # 真相记录 (秘密！)
        self._ground_truth = {}

    def generate_test_geometry(self, test_case: str):
        """生成测试几何"""
        logger.info(f"[{self.team_id}] 生成测试几何: {test_case}")

        if test_case == "narrow_body_clean":
            # 干净的窄体客机
            spec = self.GeometrySpec(aircraft_type=self.AircraftType.NARROW_BODY)
            config = self.DefectConfig(defect_types=[], severity=0)

        elif test_case == "narrow_body_with_defects":
            # 带缺陷的窄体客机
            spec = self.GeometrySpec(aircraft_type=self.AircraftType.NARROW_BODY)
            config = self.DefectConfig(
                defect_types=[
                    self.DefectType.SHARP_EDGES,
                    self.DefectType.MICRO_FACES,
                ],
                severity=0.6,
                random_seed=42,
            )

        elif test_case == "uav_simple":
            # 简单无人机
            spec = self.GeometrySpec(
                aircraft_type=self.AircraftType.UAV,
                fuselage_length=3.0,
                fuselage_diameter=0.3,
                wing_span=8.0,
            )
            config = self.DefectConfig(defect_types=[], severity=0)

        else:
            raise ValueError(f"Unknown test case: {test_case}")

        # 生成几何
        generator = self.Generator(seed=42)
        aircraft = generator.generate_aircraft(spec, config)

        # 记录真相
        self._ground_truth = {
            "test_case": test_case,
            "aircraft_type": spec.aircraft_type.value,
            "has_flaps": spec.has_flaps,
            "has_ailerons": spec.has_ailerons,
            "has_horizontal_stab": spec.has_horizontal_stab,
            "has_vertical_stab": spec.has_vertical_stab,
            "engine_count": spec.engine_count,
            "defects_injected": generator.get_quality_report().defects_injected,
            "quality_score": generator.get_quality_report().quality_score,
        }

        # 导出 STEP (给识别团队的"黑盒"输入)
        output_dir = project_root / "test geometries"
        output_dir.mkdir(exist_ok=True)
        output_path = output_dir / f"{test_case}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.step"

        generator.export_step(aircraft, output_path)

        logger.info(f"[{self.team_id}] 已导出: {output_path.name}")
        logger.warning(f"[{self.team_id}] ⚠️ 真相已记录，仅测试团队可见")

        return output_path, generator.get_quality_report(), self._ground_truth

    def get_ground_truth(self):
        """获取真相 (仅测试团队可调用)"""
        return self._ground_truth.copy()


# ============================================================================
# TEAM 2: CAD 识别团队 (被隔离)
# ============================================================================

class CADRecognitionTeam:
    """
    CAD 识别团队

    职责：
    - 接收"未知"的 STEP 文件
    - 分析几何结构
    - 识别组件
    - 输出识别结果

    完全不知道几何的真相！
    """

    def __init__(self, team_id: str = "CAD-REC-002"):
        self.team_id = team_id
        from services.cad_semantic_parser import ComponentRecognizer

        self.ComponentRecognizer = ComponentRecognizer

    def analyze_step_file(self, step_path: Path):
        """分析 STEP 文件（不知道真相）"""
        logger.info(f"[{self.team_id}] 接收未知文件: {step_path.name}")
        logger.warning(f"[{self.team_id}] ℹ️  对文件内容一无所知，开始分析...")

        # 读取文件
        import cadquery as cq
        shape = cq.importers.importStep(str(step_path))

        # 识别组件 (不依赖任何"真相"信息)
        recognizer = self.ComponentRecognizer(merge_components=True)
        assembly = recognizer.recognize_from_shape(shape, step_path.stem)

        # 输出识别结果
        results = {
            "components_found": len(assembly.components),
            "confidence": assembly.recognition_confidence,
            "coverage": assembly.recognition_coverage,
            "components": {},
        }

        for name, comp in assembly.components.items():
            results["components"][name] = {
                "type": comp.component_type.value,
                "confidence": comp.confidence,
            }

        logger.info(f"[{self.team_id}] 识别完成: {len(assembly.components)} 个组件")

        return results


# ============================================================================
# TEAM 3: 测试验证团队 (对比真相)
# ============================================================================

class TestValidationTeam:
    """
    测试验证团队

    职责：
    - 对比识别结果与真相
    - 计算准确率指标
    - 评估识别质量
    """

    def __init__(self, team_id: str = "TEST-VAL-003"):
        self.team_id = team_id

    def validate_results(self, ground_truth: dict, recognition_results: dict):
        """验证识别结果"""
        logger.info(f"[{self.team_id}] 开始验证...")

        # 提取真相
        gt_type = ground_truth.get("aircraft_type")
        gt_has_flaps = ground_truth.get("has_flaps")
        gt_has_ailerons = ground_truth.get("has_ailerons")
        gt_has_h_stab = ground_truth.get("has_horizontal_stab")
        gt_has_v_stab = ground_truth.get("has_vertical_stab")
        gt_engines = ground_truth.get("engine_count")
        gt_defects = ground_truth.get("defects_injected", [])
        gt_quality = ground_truth.get("quality_score", 1.0)

        # 提取识别结果
        found_components = recognition_results.get("components", {})
        found_types = [c["type"] for c in found_components.values()]

        # 对比验证
        results = {
            "aircraft_type_match": self._check_type_match(gt_type, found_types),
            "flaps_detected": gt_has_flaps and any("flap" in t for t in found_types),
            "ailerons_detected": gt_has_ailerons and any("aileron" in t for t in found_types),
            "h_stab_detected": gt_has_h_stab and any("horizontal_stabilizer" in t for t in found_types),
            "v_stab_detected": gt_has_v_stab and any("vertical_stabilizer" in t for t in found_types),
            "engines_detected": sum(1 for t in found_types if "nacelle" in t or "engine" in t),
            "confidence": recognition_results.get("confidence", 0),
        }

        # 计算得分
        score = 0
        total = 0

        if results["aircraft_type_match"]:
            score += 1
        total += 1

        if gt_has_flaps:
            total += 1
            if results["flaps_detected"]:
                score += 1

        if gt_has_ailerons:
            total += 1
            if results["ailerons_detected"]:
                score += 1

        if gt_has_h_stab:
            total += 1
            if results["h_stab_detected"]:
                score += 1

        if gt_has_v_stab:
            total += 1
            if results["v_stab_detected"]:
                score += 1

        results["accuracy"] = score / total if total > 0 else 0
        results["defects_handled"] = len(gt_defects) == 0 or results["confidence"] > 0.7

        # 输出报告
        self._print_report(ground_truth, recognition_results, results)

        return results

    def _check_type_match(self, gt_type: str, found_types: list) -> bool:
        """检查类型匹配"""
        if gt_type == "narrow_body":
            return any("wing" in t for t in found_types)
        elif gt_type == "uav":
            return any("wing" in t for t in found_types)
        return True

    def _print_report(self, gt: dict, rec: dict, val: dict):
        """打印验证报告"""
        print("\n" + "=" * 70)
        print("📊 测试验证报告")
        print("=" * 70)

        print(f"\n【几何生成团队 - 真相记录】")
        print(f"  飞机类型: {gt.get('aircraft_type')}")
        print(f"  缺陷注入: {gt.get('defects_injected', [])}")
        print(f"  质量分数: {gt.get('quality_score', 1):.2%}")

        print(f"\n【CAD 识别团队 - 分析结果】")
        print(f"  组件数量: {rec.get('components_found')}")
        print(f"  置信度: {rec.get('confidence', 0):.2%}")

        print(f"\n【测试验证团队 - 对比结果】")
        print(f"  类型匹配: {'✅' if val['aircraft_type_match'] else '❌'}")
        print(f"  襟翼检测: {'✅' if val['flaps_detected'] else '❌'}")
        print(f"  副翼检测: {'✅' if val['ailerons_detected'] else '❌'}")
        print(f"  平尾检测: {'✅' if val['h_stab_detected'] else '❌'}")
        print(f"  垂尾检测: {'✅' if val['v_stab_detected'] else '❌'}")
        print(f"  准确率: {val['accuracy']:.2%}")
        print(f"  缺陷处理: {'✅' if val['defects_handled'] else '❌'}")

        # 最终判定
        if val['accuracy'] >= 0.7:
            print(f"\n  🎉 测试通过！识别团队表现良好")
        else:
            print(f"\n  ⚠️  测试未通过，需要改进")

        print("=" * 70)


# ============================================================================
# 主测试流程
# ============================================================================

def run_isolated_test():
    """运行隔离测试"""
    print("\n" + "=" * 70)
    print("🔬 多 Agent 团队协作测试 (信息隔离)")
    print("=" * 70)

    # 初始化团队
    geo_team = GeometryGenerationTeam()
    cad_team = CADRecognitionTeam()
    test_team = TestValidationTeam()

    # 测试用例
    test_cases = [
        "narrow_body_clean",
        "narrow_body_with_defects",
        "uav_simple",
    ]

    all_results = []

    for test_case in test_cases:
        print(f"\n{'=' * 70}")
        print(f"测试场景: {test_case}")
        print('=' * 70)

        # 步骤 1: 几何生成团队工作
        step_path, quality, truth = geo_team.generate_test_geometry(test_case)

        # 步骤 2: CAD 识别团队工作 (完全隔离！)
        rec_results = cad_team.analyze_step_file(step_path)

        # 步骤 3: 测试验证团队对比
        val_results = test_team.validate_results(truth, rec_results)

        all_results.append({
            "test_case": test_case,
            "accuracy": val_results["accuracy"],
            "confidence": rec_results.get("confidence", 0),
            "passed": val_results["accuracy"] >= 0.7,
        })

    # 总体报告
    print("\n" + "=" * 70)
    print("📋 总体测试报告")
    print("=" * 70)

    for r in all_results:
        status = "✅ PASS" if r["passed"] else "❌ FAIL"
        print(f"  {r['test_case']:<25} 准确率: {r['accuracy']:>6.2%}  置信度: {r['confidence']:>6.2%}  {status}")

    passed = sum(1 for r in all_results if r["passed"])
    print(f"\n总计: {passed}/{len(all_results)} 测试通过")

    if passed == len(all_results):
        print("\n🎉 所有测试通过！多 Agent 协作正常工作")
        return 0
    else:
        print(f"\n⚠️  {len(all_results) - passed} 个测试失败")
        return 1


if __name__ == "__main__":
    sys.exit(run_isolated_test())
