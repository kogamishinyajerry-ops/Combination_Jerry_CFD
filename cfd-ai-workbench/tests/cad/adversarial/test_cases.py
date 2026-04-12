"""
CAD 对抗测试用例生成器

生成各种具有挑战性的 CAD 几何测试用例。
"""

import math
import random
from typing import Any, Dict, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

from services.cad.exceptions import (
    CADSeverity,
    GeometryCorruptionError,
    TopologyError,
)


class ChallengeDifficulty(Enum):
    """挑战难度"""
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXPERT = "expert"


class ChallengeCategory(Enum):
    """挑战类别"""
    GEOMETRY_DEFECT = "geometry_defect"      # 几何缺陷
    TOPOLOGY_ERROR = "topology_error"        # 拓扑错误
    FILE_CORRUPTION = "file_corruption"      # 文件损坏
    PERFORMANCE = "performance"              # 性能挑战
    AMBIGUITY = "ambiguity"                 # 歧义情况


@dataclass
class CADChallenge:
    """CAD 测试挑战"""
    name: str
    description: str
    difficulty: ChallengeDifficulty
    category: ChallengeCategory
    expected_issues: List[str]
    
    # 生成和验证函数
    geometry_generator: Optional[Callable] = None
    file_modifier: Optional[Callable] = None
    validator: Optional[Callable] = None
    
    # 参数
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    def generate(self) -> Any:
        """生成挑战用例"""
        if self.geometry_generator:
            return self.geometry_generator(**self.parameters)
        return None
    
    def modify_file(self, file_path: str) -> bool:
        """修改文件"""
        if self.file_modifier:
            return self.file_modifier(file_path, **self.parameters)
        return False
    
    def validate_result(self, result: Any) -> bool:
        """验证处理结果"""
        if self.validator:
            return self.validator(result)
        return True


class AdversarialCADGenerator:
    """
    对抗式 CAD 生成器
    
    生成各种具有挑战性的 CAD 测试用例。
    """
    
    def __init__(self):
        self.challenges: List[CADChallenge] = []
        self._register_challenges()
    
    def _register_challenges(self):
        """注册所有挑战"""
        self.challenges = [
            # 几何缺陷类挑战
            CADChallenge(
                name="self_intersecting_surface",
                description="包含自相交的曲面",
                difficulty=ChallengeDifficulty.HARD,
                category=ChallengeCategory.GEOMETRY_DEFECT,
                expected_issues=["self_intersection", "non_manifold"],
                geometry_generator=self._generate_self_intersecting,
            ),
            CADChallenge(
                name="non_manifold_edges",
                description="非流形边（多条边共享顶点）",
                difficulty=ChallengeDifficulty.HARD,
                category=ChallengeCategory.TOPOLOGY_ERROR,
                expected_issues=["non_manifold", "topology_error"],
                geometry_generator=self._generate_non_manifold,
            ),
            CADChallenge(
                name="free_edges_wire",
                description="自由边和开口线",
                difficulty=ChallengeDifficulty.MEDIUM,
                category=ChallengeCategory.TOPOLOGY_ERROR,
                expected_issues=["free_edges", "open_wire"],
                geometry_generator=self._generate_free_edges,
            ),
            CADChallenge(
                name="degenerate_faces",
                description="退化面（面积接近零）",
                difficulty=ChallengeDifficulty.MEDIUM,
                category=ChallengeCategory.GEOMETRY_DEFECT,
                expected_issues=["degenerate_face", "zero_area"],
                geometry_generator=self._generate_degenerate_faces,
            ),
            CADChallenge(
                name="tiny_features",
                description="微小特征（小于1e-6m）",
                difficulty=ChallengeDifficulty.EXPERT,
                category=ChallengeCategory.PERFORMANCE,
                expected_issues=["tiny_feature", "mesh_failure"],
                geometry_generator=self._generate_tiny_features,
                parameters={"min_size": 1e-7},
            ),
            CADChallenge(
                name="slender_geometry",
                description="细长几何（高长宽比）",
                difficulty=ChallengeDifficulty.HARD,
                category=ChallengeCategory.PERFORMANCE,
                expected_issues=["high_aspect_ratio", "poor_mesh_quality"],
                geometry_generator=self._generate_slender,
                parameters={"aspect_ratio": 1000},
            ),
            CADChallenge(
                name="tolerance_mismatch",
                description="容差不一致",
                difficulty=ChallengeDifficulty.MEDIUM,
                category=ChallengeCategory.GEOMETRY_DEFECT,
                expected_issues=["tolerance_mismatch", "gap"],
                geometry_generator=self._generate_tolerance_mismatch,
            ),
            CADChallenge(
                name="multiple_solids",
                description="多个不连接的实体",
                difficulty=ChallengeDifficulty.EASY,
                category=ChallengeCategory.TOPOLOGY_ERROR,
                expected_issues=["multiple_solids", "disconnected"],
                geometry_generator=self._generate_multiple_solids,
            ),
            # 文件损坏类挑战
            CADChallenge(
                name="corrupted_header",
                description="损坏的文件头",
                difficulty=ChallengeDifficulty.MEDIUM,
                category=ChallengeCategory.FILE_CORRUPTION,
                expected_issues=["parse_error", "header_error"],
                file_modifier=self._corrupt_header,
            ),
            CADChallenge(
                name="incomplete_data",
                description="不完整的几何数据",
                difficulty=ChallengeDifficulty.HARD,
                category=ChallengeCategory.FILE_CORRUPTION,
                expected_issues=["incomplete_geometry", "truncated"],
                file_modifier=self._truncate_data,
            ),
        ]
    
    def get_challenge_by_name(self, name: str) -> Optional[CADChallenge]:
        """按名称获取挑战"""
        for challenge in self.challenges:
            if challenge.name == name:
                return challenge
        return None
    
    def get_challenges_by_difficulty(
        self,
        difficulty: ChallengeDifficulty,
    ) -> List[CADChallenge]:
        """按难度获取挑战"""
        return [c for c in self.challenges if c.difficulty == difficulty]
    
    def get_challenges_by_category(
        self,
        category: ChallengeCategory,
    ) -> List[CADChallenge]:
        """按类别获取挑战"""
        return [c for c in self.challenges if c.category == category]
    
    def get_random_challenge(self) -> CADChallenge:
        """获取随机挑战"""
        return random.choice(self.challenges)

    def generate_challenge(self, name: str) -> Optional[Dict[str, Any]]:
        """
        生成指定名称的挑战

        Args:
            name: 挑战名称

        Returns:
            挑战数据字典，如果挑战不存在则返回 None
        """
        challenge = self.get_challenge_by_name(name)
        if challenge is None:
            return None

        # 调用挑战的 generate 方法
        return challenge.generate()

    # ==================== 几何生成器 ====================
    
    def _generate_self_intersecting(
        self,
        intersection_count: int = 3,
    ) -> Dict[str, Any]:
        """生成自相交曲面"""
        # 使用 CadQuery 生成简单的自相交几何
        try:
            import cadquery as cq
            
            # 创建两个交叉的立方体
            result = (
                cq.Workplane("XY")
                .box(10, 10, 10)
                .union(cq.Workplane("XY").box(10, 10, 10).translate((5, 5, 5)))
            )
            
            return {
                "shape": result.val(),
                "description": f"Two intersecting boxes with {intersection_count} intersections",
                "intersection_count": intersection_count,
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    def _generate_non_manifold(self) -> Dict[str, Any]:
        """生成非流形几何"""
        try:
            import cadquery as cq
            
            # 创建共享边的几何（T形连接）
            base = cq.Workplane("XY").box(10, 10, 2)
            vertical = cq.Workplane("XY").box(2, 10, 10).translate((4, 0, 2))
            result = base.union(vertical)
            
            return {
                "shape": result.val(),
                "description": "T-junction creating non-manifold edges",
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    def _generate_free_edges(self) -> Dict[str, Any]:
        """生成自由边"""
        try:
            import cadquery as cq
            
            # 创建未缝合的面
            face1 = cq.Workplane("XY").rect(10, 10).extrude(1)
            face2 = cq.Workplane("XY").rect(10, 10).translate((12, 0, 0)).extrude(1)
            
            return {
                "shapes": [face1.val(), face2.val()],
                "description": "Two separated faces with free edges",
                "sewing_tolerance": 0.5,
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    def _generate_degenerate_faces(
        self,
        count: int = 5,
        min_area: float = 1e-8,
    ) -> Dict[str, Any]:
        """生成退化面"""
        try:
            import cadquery as cq
            
            # 创建包含极小面的几何
            base = cq.Workplane("XY").box(10, 10, 10)
            
            # 添加极薄的面
            for i in range(count):
                thin = (
                    cq.Workplane("XY")
                    .rect(min_area * 1000, min_area * 1000)  # 极小
                    .extrude(1)
                    .translate((i * 2, 0, 5))
                )
                base = base.union(thin)
            
            return {
                "shape": base.val(),
                "description": f"Geometry with {count} degenerate faces",
                "degenerate_count": count,
                "min_area": min_area,
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    def _generate_tiny_features(
        self,
        min_size: float = 1e-7,
    ) -> Dict[str, Any]:
        """生成微小特征"""
        return {
            "min_size": min_size,
            "description": f"Geometry with features smaller than {min_size}m",
            "challenge": "mesh_generation_failure",
        }
    
    def _generate_slender(
        self,
        aspect_ratio: float = 1000,
    ) -> Dict[str, Any]:
        """生成细长几何"""
        try:
            import cadquery as cq
            
            # 创建细长板
            length = 10.0
            width = length / aspect_ratio
            height = width
            
            result = cq.Workplane("XY").box(length, width, height)
            
            return {
                "shape": result.val(),
                "description": f"Slender plate with {aspect_ratio}:1 aspect ratio",
                "aspect_ratio": aspect_ratio,
                "mesh_challenge": "high_skewness",
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    def _generate_tolerance_mismatch(
        self,
        tolerance_1: float = 1e-6,
        tolerance_2: float = 1e-3,
    ) -> Dict[str, Any]:
        """生成容差不匹配的几何"""
        return {
            "tolerance_1": tolerance_1,
            "tolerance_2": tolerance_2,
            "description": f"Geometry with mismatched tolerances: {tolerance_1} vs {tolerance_2}",
            "challenge": "requires_tolerance_unification",
        }
    
    def _generate_multiple_solids(
        self,
        count: int = 3,
    ) -> Dict[str, Any]:
        """生成多个不连接的实体"""
        try:
            import cadquery as cq
            
            solids = []
            for i in range(count):
                solid = (
                    cq.Workplane("XY")
                    .box(5, 5, 5)
                    .translate((i * 10, 0, 0))
                )
                solids.append(solid.val())
            
            return {
                "shapes": solids,
                "description": f"{count} disconnected solids",
                "solid_count": count,
            }
        except Exception as e:
            return {"error": str(e), "fallback": True}
    
    # ==================== 文件修改器 ====================
    
    def _corrupt_header(
        self,
        file_path: str,
        corruption_level: float = 0.5,
    ) -> bool:
        """损坏文件头"""
        with open(file_path, "rb") as f:
            content = f.read()
        
        # 损坏部分头部
        header_size = int(len(content) * corruption_level)
        corrupted = b"\x00" * header_size + content[header_size:]
        
        with open(file_path + ".corrupted", "wb") as f:
            f.write(corrupted)
        
        return True
    
    def _truncate_data(
        self,
        file_path: str,
        truncate_ratio: float = 0.9,
    ) -> bool:
        """截断数据"""
        with open(file_path, "rb") as f:
            content = f.read()
        
        # 截断部分数据
        truncated_size = int(len(content) * truncate_ratio)
        truncated = content[:truncated_size]
        
        with open(file_path + ".truncated", "wb") as f:
            f.write(truncated)
        
        return True


class ChallengeSuite:
    """挑战套件"""
    
    def __init__(self, name: str = "default"):
        self.name = name
        self.generator = AdversarialCADGenerator()
        self.results: Dict[str, Any] = {}
    
    def run_challenge(
        self,
        challenge: CADChallenge,
        processor: Callable,
    ) -> Dict[str, Any]:
        """运行单个挑战"""
        result = {
            "challenge": challenge.name,
            "difficulty": challenge.difficulty.value,
            "category": challenge.category.value,
            "timestamp": None,
        }
        
        try:
            # 生成挑战
            test_case = challenge.generate()
            result["test_case"] = test_case
            
            if test_case.get("error"):
                result["generation_error"] = test_case["error"]
                return result
            
            # 处理器尝试处理
            import time
            start_time = time.time()
            processed = processor(test_case)
            result["processing_time"] = time.time() - start_time
            
            # 验证结果
            if challenge.validator:
                result["validation"] = challenge.validator(processed)
            else:
                result["validation"] = True
            
            result["success"] = result.get("validation", True)
            
        except Exception as e:
            result["error"] = str(e)
            result["success"] = False
        
        self.results[challenge.name] = result
        return result
    
    def run_all_challenges(
        self,
        processor: Callable,
        difficulty: Optional[ChallengeDifficulty] = None,
    ) -> List[Dict[str, Any]]:
        """运行所有挑战"""
        challenges = self.generator.challenges
        
        if difficulty:
            challenges = self.generator.get_challenges_by_difficulty(difficulty)
        
        results = []
        for challenge in challenges:
            result = self.run_challenge(challenge, processor)
            results.append(result)
        
        return results
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要"""
        total = len(self.results)
        passed = sum(1 for r in self.results.values() if r.get("success", False))
        
        by_difficulty = {}
        for r in self.results.values():
            diff = r.get("difficulty", "unknown")
            by_difficulty[diff] = by_difficulty.get(diff, 0) + 1
        
        return {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "success_rate": passed / max(total, 1),
            "by_difficulty": by_difficulty,
        }


# 便捷函数
def get_adversarial_generator() -> AdversarialCADGenerator:
    """获取对抗生成器"""
    return AdversarialCADGenerator()


def create_challenge_suite(
    name: str = "default",
) -> ChallengeSuite:
    """创建挑战套件"""
    return ChallengeSuite(name)


def get_all_challenges() -> List[CADChallenge]:
    """获取所有挑战"""
    generator = AdversarialCADGenerator()
    return generator.challenges
