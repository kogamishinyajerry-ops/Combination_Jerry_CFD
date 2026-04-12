"""
上下文推理系统

提供基于空间关系和装配层级的组件推理功能。
"""

import logging
import math
from typing import Any, Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

from ..exceptions import (
    CADProcessingError,
    RecognitionError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class SpatialRelation(Enum):
    """空间关系类型"""
    ABOVE = "above"           # 在...上方
    BELOW = "below"           # 在...下方
    IN_FRONT = "in_front"     # 在...前方
    BEHIND = "behind"         # 在...后方
    INSIDE = "inside"         # 在...内部
    OUTSIDE = "outside"       # 在...外部
    ADJACENT = "adjacent"     # 相邻
    OVERLAPPING = "overlapping"  # 重叠
    CONNECTED = "connected"   # 连接
    PARALLEL = "parallel"     # 平行
    PERPENDICULAR = "perpendicular"  # 垂直


@dataclass
class ComponentNode:
    """组件节点"""
    id: str
    name: str
    component_type: str
    confidence: float
    shape: Any
    bounds: Tuple[float, float, float, float, float, float]  # xmin, ymin, zmin, xmax, ymax, zmax
    centroid: Tuple[float, float, float]
    
    # 关系
    parent_id: Optional[str] = None
    children_ids: List[str] = field(default_factory=list)
    neighbor_ids: List[str] = field(default_factory=list)
    
    # 推理状态
    inferred: bool = False
    verified: bool = False
    
    def distance_to(self, other: 'ComponentNode') -> float:
        """计算到另一个组件的距离"""
        return math.sqrt(
            (self.centroid[0] - other.centroid[0]) ** 2 +
            (self.centroid[1] - other.centroid[1]) ** 2 +
            (self.centroid[2] - other.centroid[2]) ** 2
        )


class SpatialRelationAnalyzer:
    """
    空间关系分析器
    
    分析组件之间的空间关系。
    """
    
    def __init__(self, tolerance: float = 0.001):
        self.tolerance = tolerance
    
    def analyze(
        self,
        components: List[ComponentNode],
    ) -> Dict[Tuple[str, str], List[SpatialRelation]]:
        """
        分析组件间的空间关系
        
        Args:
            components: 组件列表
            
        Returns:
            关系字典 {(comp1_id, comp2_id): [relations]}
        """
        relations = {}
        
        for i, comp1 in enumerate(components):
            for comp2 in components[i + 1:]:
                rels = self._analyze_pair(comp1, comp2)
                if rels:
                    relations[(comp1.id, comp2.id)] = rels
                    relations[(comp2.id, comp1.id)] = self._inverse_relations(rels)
        
        return relations
    
    def get_neighbors(
        self,
        component: ComponentNode,
        all_components: List[ComponentNode],
        relation_types: Optional[List[SpatialRelation]] = None,
        max_distance: Optional[float] = None,
    ) -> List[ComponentNode]:
        """
        获取邻居组件
        
        Args:
            component: 目标组件
            all_components: 所有组件
            relation_types: 关系类型过滤
            max_distance: 最大距离
            
        Returns:
            邻居组件列表
        """
        neighbors = []
        
        for other in all_components:
            if other.id == component.id:
                continue
            
            rels = self._analyze_pair(component, other)
            
            if relation_types:
                if any(r in relation_types for r in rels):
                    neighbors.append(other)
            else:
                if rels:
                    neighbors.append(other)
            
            if max_distance:
                distance = component.distance_to(other)
                if distance > max_distance:
                    continue
        
        return neighbors
    
    def _analyze_pair(
        self,
        comp1: ComponentNode,
        comp2: ComponentNode,
    ) -> List[SpatialRelation]:
        """分析两个组件之间的关系"""
        relations = []
        
        # 包含关系
        if self._is_inside(comp1, comp2):
            relations.append(SpatialRelation.INSIDE)
        elif self._is_inside(comp2, comp1):
            relations.append(SpatialRelation.OUTSIDE)
        
        # 相对位置关系
        if self._is_above(comp1, comp2):
            relations.append(SpatialRelation.ABOVE)
        elif self._is_below(comp1, comp2):
            relations.append(SpatialRelation.BELOW)
        
        if self._is_in_front(comp1, comp2):
            relations.append(SpatialRelation.IN_FRONT)
        elif self._is_behind(comp1, comp2):
            relations.append(SpatialRelation.BEHIND)
        
        # 接触关系
        if self._is_adjacent(comp1, comp2):
            relations.append(SpatialRelation.ADJACENT)
            relations.append(SpatialRelation.CONNECTED)
        
        # 重叠关系
        if self._is_overlapping(comp1, comp2):
            relations.append(SpatialRelation.OVERLAPPING)
        
        return relations
    
    def _is_inside(self, inner: ComponentNode, outer: ComponentNode) -> bool:
        """判断是否在内部"""
        return (
            inner.bounds[0] >= outer.bounds[0] - self.tolerance and
            inner.bounds[1] >= outer.bounds[1] - self.tolerance and
            inner.bounds[2] >= outer.bounds[2] - self.tolerance and
            inner.bounds[3] <= outer.bounds[3] + self.tolerance and
            inner.bounds[4] <= outer.bounds[4] + self.tolerance and
            inner.bounds[5] <= outer.bounds[5] + self.tolerance
        )
    
    def _is_above(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否在上方"""
        return comp1.centroid[2] > comp2.centroid[2] + self.tolerance
    
    def _is_below(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否在下方"""
        return comp1.centroid[2] < comp2.centroid[2] - self.tolerance
    
    def _is_in_front(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否在前方"""
        return comp1.centroid[1] > comp2.centroid[1] + self.tolerance
    
    def _is_behind(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否在后方"""
        return comp1.centroid[1] < comp2.centroid[1] - self.tolerance
    
    def _is_adjacent(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否相邻"""
        distance = comp1.distance_to(comp2)
        return distance < self.tolerance * 10
    
    def _is_overlapping(self, comp1: ComponentNode, comp2: ComponentNode) -> bool:
        """判断是否重叠"""
        return not (
            comp1.bounds[3] < comp2.bounds[0] - self.tolerance or
            comp1.bounds[0] > comp2.bounds[3] + self.tolerance or
            comp1.bounds[4] < comp2.bounds[1] - self.tolerance or
            comp1.bounds[1] > comp2.bounds[4] + self.tolerance or
            comp1.bounds[5] < comp2.bounds[2] - self.tolerance or
            comp1.bounds[2] > comp2.bounds[5] + self.tolerance
        )
    
    def _inverse_relations(self, relations: List[SpatialRelation]) -> List[SpatialRelation]:
        """获取反向关系"""
        inverse_map = {
            SpatialRelation.ABOVE: [SpatialRelation.BELOW],
            SpatialRelation.BELOW: [SpatialRelation.ABOVE],
            SpatialRelation.IN_FRONT: [SpatialRelation.BEHIND],
            SpatialRelation.BEHIND: [SpatialRelation.IN_FRONT],
            SpatialRelation.INSIDE: [SpatialRelation.OUTSIDE],
            SpatialRelation.OUTSIDE: [SpatialRelation.INSIDE],
        }
        
        result = []
        for rel in relations:
            result.extend(inverse_map.get(rel, [rel]))
        return result


class HierarchyBuilder:
    """
    装配层级构建器
    
    基于空间关系和包含关系构建装配层级树。
    """
    
    def __init__(self, analyzer: Optional[SpatialRelationAnalyzer] = None):
        self.analyzer = analyzer or SpatialRelationAnalyzer()
    
    def build(
        self,
        components: List[ComponentNode],
    ) -> List[ComponentNode]:
        """
        构建层级结构
        
        Args:
            components: 组件列表
            
        Returns:
            根节点列表
        """
        # 按体积排序（大的可能包含小的）
        sorted_components = sorted(
            components,
            key=lambda c: self._get_volume(c),
            reverse=True,
        )
        
        roots = []
        assigned = set()
        
        for comp in sorted_components:
            if comp.id in assigned:
                continue
            
            # 查找包含它的父组件
            parent = None
            for potential_parent in sorted_components:
                if potential_parent.id == comp.id or potential_parent.id in assigned:
                    continue
                
                if self.analyzer._is_inside(comp, potential_parent):
                    parent = potential_parent
                    break
            
            if parent:
                parent.children_ids.append(comp.id)
                comp.parent_id = parent.id
                assigned.add(comp.id)
            else:
                roots.append(comp)
                assigned.add(comp.id)
        
        return roots
    
    def get_tree_string(
        self,
        roots: List[ComponentNode],
        components_map: Dict[str, ComponentNode],
    ) -> str:
        """获取层级树字符串"""
        lines = []
        
        def print_node(node: ComponentNode, indent: int = 0):
            lines.append("  " * indent + f"{node.name} ({node.component_type})")
            for child_id in node.children_ids:
                if child_id in components_map:
                    print_node(components_map[child_id], indent + 1)
        
        for root in roots:
            print_node(root)
        
        return "\n".join(lines)
    
    def _get_volume(self, comp: ComponentNode) -> float:
        """计算组件体积"""
        dx = comp.bounds[3] - comp.bounds[0]
        dy = comp.bounds[4] - comp.bounds[1]
        dz = comp.bounds[5] - comp.bounds[2]
        return dx * dy * dz


class ContextInferenceEngine:
    """
    上下文推理引擎
    
    基于已识别组件和空间关系推断未知组件。
    """
    
    # 预定义的组件关系模式
    RELATION_PATTERNS = {
        "wing": {
            "expected_neighbors": ["fuselage", "aileron", "flap", "slat"],
            "expected_parent": "fuselage",
        },
        "fuselage": {
            "expected_children": ["wing", "tail", "nose", "engine"],
        },
        "tail": {
            "expected_neighbors": ["fuselage", "elevator", "rudder"],
        },
        "engine": {
            "expected_parent": "wing",
            "expected_neighbors": ["fuselage"],
        },
    }
    
    def __init__(
        self,
        relation_analyzer: Optional[SpatialRelationAnalyzer] = None,
    ):
        self.relation_analyzer = relation_analyzer or SpatialRelationAnalyzer()
        self.hierarchy_builder = HierarchyBuilder(self.relation_analyzer)
        self.confidence_propagator = ConfidencePropagator()
    
    def infer(
        self,
        components: List[ComponentNode],
        relations: Optional[Dict[Tuple[str, str], List[SpatialRelation]]] = None,
    ) -> List[ComponentNode]:
        """
        推理未知组件
        
        Args:
            components: 组件列表（包含已识别和未识别）
            relations: 空间关系
            
        Returns:
            更新后的组件列表
        """
        if not relations:
            relations = self.relation_analyzer.analyze(components)
        
        # 构建组件映射
        comp_map = {c.id: c for c in components}
        
        # 推理每个未识别或低置信度的组件
        for comp in components:
            if comp.inferred or comp.confidence > 0.8:
                continue
            
            # 基于邻居推理
            inferred_type = self._infer_from_neighbors(comp, components, relations, comp_map)
            if inferred_type:
                comp.component_type = inferred_type
                comp.inferred = True
                comp.confidence = min(0.75, comp.confidence + 0.2)
            
            # 基于层级推理
            if not comp.inferred:
                inferred_type = self._infer_from_hierarchy(comp, components, comp_map)
                if inferred_type:
                    comp.component_type = inferred_type
                    comp.inferred = True
                    comp.confidence = min(0.7, comp.confidence + 0.15)
        
        # 传播置信度
        components = self.confidence_propagator.propagate(components, relations, comp_map)
        
        return components
    
    def _infer_from_neighbors(
        self,
        comp: ComponentNode,
        all_components: List[ComponentNode],
        relations: Dict[Tuple[str, str], List[SpatialRelation]],
        comp_map: Dict[str, ComponentNode],
    ) -> Optional[str]:
        """基于邻居推理"""
        votes = defaultdict(float)
        
        # 检查所有邻居
        for other in all_components:
            if other.id == comp.id or other.confidence < 0.6:
                continue
            
            # 获取关系
            rels = relations.get((comp.id, other.id), [])
            if not rels:
                rels = self.relation_analyzer._analyze_pair(comp, other)
            
            # 检查是否符合预定义模式
            if other.component_type in self.RELATION_PATTERNS:
                pattern = self.RELATION_PATTERNS[other.component_type]
                
                # 检查是否是期望的邻居
                if comp.component_type in pattern.get("expected_neighbors", []):
                    votes[comp.component_type] += other.confidence * 0.5
                
                # 根据关系推断
                for rel in rels:
                    if rel == SpatialRelation.CONNECTED:
                        # 连接的组件可能是相关的
                        if other.component_type == "wing":
                            if "aileron" not in votes:
                                votes["aileron"] += 0.3
                            if "flap" not in votes:
                                votes["flap"] += 0.3
                    elif rel == SpatialRelation.INSIDE:
                        # 内部组件
                        if other.component_type == "fuselage":
                            if "seat" not in votes:
                                votes["seat"] += 0.4
        
        if votes:
            return max(votes.items(), key=lambda x: x[1])[0]
        
        return None
    
    def _infer_from_hierarchy(
        self,
        comp: ComponentNode,
        all_components: List[ComponentNode],
        comp_map: Dict[str, ComponentNode],
    ) -> Optional[str]:
        """基于层级推理"""
        # 查找父组件
        for other in all_components:
            if other.id == comp.id or other.confidence < 0.7:
                continue
            
            if self.relation_analyzer._is_inside(comp, other):
                # comp 在 other 内部
                if other.component_type in self.RELATION_PATTERNS:
                    pattern = self.RELATION_PATTERNS[other.component_type]
                    expected_children = pattern.get("expected_children", [])
                    
                    # 根据位置和大小猜测
                    if expected_children:
                        return expected_children[0]
        
        return None
    
    def detect_missing_components(
        self,
        components: List[ComponentNode],
    ) -> List[str]:
        """
        检测缺失的组件
        
        Args:
            components: 当前组件列表
            
        Returns:
            缺失组件类型列表
        """
        component_types = {c.component_type for c in components if c.confidence > 0.6}
        missing = []
        
        # 检查是否有关键组件
        key_components = ["fuselage", "wing", "tail"]
        for kc in key_components:
            if kc not in component_types:
                missing.append(kc)
        
        # 检查成对组件
        for comp in components:
            if comp.component_type == "wing" and comp.confidence > 0.7:
                # 检查是否有另一个机翼
                wing_count = sum(1 for c in components if c.component_type == "wing" and c.confidence > 0.6)
                if wing_count < 2:
                    missing.append("second_wing")
        
        return missing


class ConfidencePropagator:
    """
    置信度传播器
    
    基于邻居和约束传播置信度。
    """
    
    def propagate(
        self,
        components: List[ComponentNode],
        relations: Dict[Tuple[str, str], List[SpatialRelation]],
        comp_map: Dict[str, ComponentNode],
    ) -> List[ComponentNode]:
        """传播置信度"""
        max_iterations = 3
        
        for _ in range(max_iterations):
            updated = False
            
            for comp in components:
                if comp.inferred:
                    # 基于邻居调整置信度
                    neighbor_boost = self._calculate_neighbor_boost(comp, components, relations, comp_map)
                    
                    if neighbor_boost > 0:
                        old_confidence = comp.confidence
                        comp.confidence = min(0.95, comp.confidence + neighbor_boost * 0.1)
                        updated = updated or comp.confidence != old_confidence
            
            if not updated:
                break
        
        return components
    
    def _calculate_neighbor_boost(
        self,
        comp: ComponentNode,
        all_components: List[ComponentNode],
        relations: Dict[Tuple[str, str], List[SpatialRelation]],
        comp_map: Dict[str, ComponentNode],
    ) -> float:
        """计算邻居置信度提升"""
        boost = 0.0
        
        for other in all_components:
            if other.id == comp.id:
                continue
            
            rels = relations.get((comp.id, other.id), [])
            
            if not rels:
                continue
            
            # 连接的高置信度组件提升置信度
            if SpatialRelation.CONNECTED in rels and other.confidence > 0.8:
                boost += (other.confidence - 0.5) * 0.5
            
            # 相邻的同类型组件提升置信度
            if SpatialRelation.ADJACENT in rels:
                if comp.component_type == other.component_type:
                    boost += other.confidence * 0.3
        
        return boost
