"""
Control Surface Detection Module (Phase F.2)

Detects and classifies aircraft control surfaces:
- Flaps (trailing edge, Fowler, slotted)
- Slats (leading edge)
- Ailerons (roll control)
- Elevators (pitch control)
- Rudders (yaw control)
- Spoilers (speed brakes)

Detection Strategy:
1. Hinge line detection (linear edges at control surface boundaries)
2. Gap/slot detection (multi-element configurations)
3. Position-aware classification (based on parent component)
4. Deflection range estimation

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import math
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Set

from .aircraft_components import AircraftComponentType

logger = logging.getLogger(__name__)


@dataclass
class HingeLine:
    """Represents a detected hinge line for a control surface"""
    start_point: Tuple[float, float, float]
    end_point: Tuple[float, float, float]
    length: float
    orientation: str  # "spanwise", "chordwise", "diagonal"
    confidence: float
    associated_edges: List[int] = field(default_factory=list)


@dataclass
class ControlSurfaceResult:
    """Result of control surface detection"""
    component_type: AircraftComponentType
    name: str
    confidence: float

    # Geometry
    span: float
    chord: float
    area: float

    # Hinge information
    hinge_line: Optional[HingeLine] = None
    deflection_range: Tuple[float, float] = (-30.0, 30.0)

    # Multi-element detection
    is_slotted: bool = False
    slot_count: int = 1
    gap_width: Optional[float] = None  # Distance between elements

    # Parent component
    parent_component: Optional[str] = None

    # Additional features
    features: List[str] = field(default_factory=list)

    # Classification reasoning
    detection_method: str = ""
    position_indicators: List[str] = field(default_factory=list)


@dataclass
class GapSlotInfo:
    """Information about gaps/slots in multi-element configurations"""
    gap_width: float
    gap_length: float
    gap_orientation: str  # "chordwise", "spanwise"
    is_overlap: bool = False
    overlap_amount: Optional[float] = None


class ControlSurfaceDetector:
    """
    Detects and classifies aircraft control surfaces from CAD geometry.

    Key capabilities:
    1. Hinge line detection using edge analysis
    2. Direct geometric feature detection (surface normals, thickness)
    3. Deployed surface detection (for spoilers)
    4. Gap/slot detection for multi-element flaps
    5. Position-aware classification
    6. Deflection range estimation

    Detection strategies:
    - Slat: Leading-edge attached component with tapered thickness
    - Spoiler: Surface deployed above wing plane with high angle
    - Flap: Trailing-edge attached component
    - Aileron: Mid-chord control surface
    """

    def __init__(self, tolerance: float = 1e-6):
        self.tolerance = tolerance
        self.min_hinge_length = 0.1  # meters
        self.max_gap_width = 0.5  # meters
        self.deploy_angle_threshold = 30.0  # degrees for spoiler detection
        self.thickness_ratio_threshold = 0.6  # for slat detection (leading edge thicker)

    def detect_control_surfaces(
        self,
        faces: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        known_components: Dict[str, Any],
    ) -> List[ControlSurfaceResult]:
        """
        Main entry point: detect all control surfaces in the geometry.

        Args:
            faces: List of face dictionaries from CAD parser
            edges: List of edge dictionaries from CAD parser
            known_components: Dictionary of already recognized components

        Returns:
            List of ControlSurfaceResult objects
        """
        results = []

        # Step 1: Detect hinge lines
        hinge_lines = self._detect_hinge_lines(edges, faces)

        # Step 2: Group hinge lines into potential control surfaces
        control_surface_groups = self._group_hinge_lines(hinge_lines, faces)

        # Step 3: Classify each group from hinge lines
        for group in control_surface_groups:
            result = self._classify_control_surface(group, known_components)
            if result:
                results.append(result)

        # Step 3.5: Direct geometric feature detection (always run to enhance results)
        direct_results = self._detect_by_geometric_features(faces, edges, known_components)

        logger.debug(f"[Control Surface] Hinge detection found: {len(results)}, Geometric found: {len(direct_results)}")

        # Merge results by type - keep the highest confidence for each type
        type_map = {}
        for result in results:
            type_map[result.component_type] = result

        for result in direct_results:
            if result.component_type not in type_map:
                type_map[result.component_type] = result
                logger.debug(f"[Control Surface] Adding new type: {result.component_type.value}")
            else:
                # Keep the result with higher confidence
                if result.confidence > type_map[result.component_type].confidence:
                    logger.debug(f"[Control Surface] Replacing {result.component_type.value} (old: {type_map[result.component_type].confidence:.2f}, new: {result.confidence:.2f})")
                    type_map[result.component_type] = result

        results = list(type_map.values())
        logger.debug(f"[Control Surface] Total unique types: {len(results)}")

        # Step 4: Detect gaps/slots for multi-element configurations
        results = self._enhance_with_gap_detection(results, faces, edges)

        # Step 5: Validate and filter
        results = self._validate_control_surfaces(results, known_components)

        return results

    def _detect_hinge_lines(
        self,
        edges: List[Dict[str, Any]],
        faces: List[Dict[str, Any]],
    ) -> List[HingeLine]:
        """
        Detect hinge lines from edge geometry.

        A hinge line is characterized by:
        1. Linear geometry (straight line)
        2. Significant length (typically > 0.1m)
        3. Located at surface boundaries
        4. Orientation aligned with span or chord
        """
        hinge_lines = []

        for edge_idx, edge in enumerate(edges):
            # Check if edge is linear
            if not self._is_linear_edge(edge):
                continue

            # Get edge endpoints
            start, end = self._get_edge_endpoints(edge)
            if not start or not end:
                continue

            # Calculate length
            length = self._distance(start, end)
            if length < self.min_hinge_length:
                continue

            # Determine orientation
            dx, dy, dz = end[0] - start[0], end[1] - start[1], end[2] - start[2]
            max_delta = max(abs(dx), abs(dy), abs(dz))

            if abs(dz) > 0.8 * max_delta:
                orientation = "spanwise"
            elif abs(dx) > 0.8 * max_delta:
                orientation = "chordwise"
            else:
                orientation = "diagonal"

            # Calculate confidence based on geometry quality
            confidence = self._calculate_hinge_confidence(edge, length, orientation)

            hinge_lines.append(HingeLine(
                start_point=start,
                end_point=end,
                length=length,
                orientation=orientation,
                confidence=confidence,
                associated_edges=[edge_idx],
            ))

        return hinge_lines

    def _is_linear_edge(self, edge: Dict[str, Any]) -> bool:
        """Check if an edge is linear (straight line)"""
        # Check edge type or geometry
        edge_type = edge.get("edge_type", 0)
        edge_curve = edge.get("curve_type", "unknown")

        # Common linear edge types
        if edge_type == 1 or edge_curve in ["line", "LINE"]:
            return True

        # Check curvature
        curvature = edge.get("curvature", 0)
        if abs(curvature) < self.tolerance:
            return True

        return False

    def _get_edge_endpoints(self, edge: Dict[str, Any]) -> Tuple[Optional[Tuple], Optional[Tuple]]:
        """Extract start and end points of an edge"""
        start = edge.get("start_point")
        end = edge.get("end_point")

        if not start or not end:
            # Try to extract from vertex information
            vertices = edge.get("vertices", [])
            if len(vertices) >= 2:
                v1 = vertices[0]
                v2 = vertices[1]
                start = (v1.get("x", 0), v1.get("y", 0), v1.get("z", 0))
                end = (v2.get("x", 0), v2.get("y", 0), v2.get("z", 0))

        return start, end

    def _calculate_hinge_confidence(
        self,
        edge: Dict[str, Any],
        length: float,
        orientation: str,
    ) -> float:
        """Calculate confidence score for a hinge line"""
        confidence = 0.5  # Base confidence

        # Length score: longer is better (up to a point)
        if length > 0.5:
            confidence += 0.2
        elif length > 0.3:
            confidence += 0.1

        # Orientation score: spanwise is most common for control surfaces
        if orientation == "spanwise":
            confidence += 0.2
        elif orientation == "chordwise":
            confidence += 0.1

        # Position score: edges at boundaries are better
        if edge.get("is_boundary", False):
            confidence += 0.1

        return min(0.95, confidence)

    def _group_hinge_lines(
        self,
        hinge_lines: List[HingeLine],
        faces: List[Dict[str, Any]],
    ) -> List[List[HingeLine]]:
        """
        Group hinge lines into potential control surface groups.

        Hinge lines that are:
        1. Parallel or nearly parallel
        2. Close together (within threshold)
        3. Similar length

        are grouped together as potentially belonging to the same control surface.
        """
        if not hinge_lines:
            return []

        groups = []
        used = set()

        for i, hinge1 in enumerate(hinge_lines):
            if i in used:
                continue

            group = [hinge1]
            used.add(i)

            for j, hinge2 in enumerate(hinge_lines):
                if j in used or j <= i:
                    continue

                if self._should_group_hinges(hinge1, hinge2):
                    group.append(hinge2)
                    used.add(j)

            groups.append(group)

        return groups

    def _should_group_hinges(self, hinge1: HingeLine, hinge2: HingeLine) -> bool:
        """Check if two hinge lines should be grouped together"""
        # Check orientation compatibility
        if hinge1.orientation != hinge2.orientation:
            return False

        # Check parallel alignment
        vec1 = self._vector_from_points(hinge1.start_point, hinge1.end_point)
        vec2 = self._vector_from_points(hinge2.start_point, hinge2.end_point)

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        mag1 = math.sqrt(sum(a * a for a in vec1))
        mag2 = math.sqrt(sum(b * b for b in vec2))

        if mag1 * mag2 == 0:
            return False

        cos_angle = dot_product / (mag1 * mag2)
        if abs(cos_angle) < 0.9:  # Not parallel enough
            return False

        # Check proximity
        mid1 = self._midpoint(hinge1.start_point, hinge1.end_point)
        mid2 = self._midpoint(hinge2.start_point, hinge2.end_point)
        distance = self._distance(mid1, mid2)

        return distance < 0.5  # Within 0.5 meters

    def _classify_control_surface(
        self,
        hinge_group: List[HingeLine],
        known_components: Dict[str, Any],
    ) -> Optional[ControlSurfaceResult]:
        """
        Classify a group of hinge lines into a control surface type.

        Classification is based on:
        1. Position relative to parent components
        2. Hinge orientation
        3. Number and arrangement of hinge lines
        """
        if not hinge_group:
            return None

        # Calculate group properties
        avg_hinge = hinge_group[0]
        total_length = sum(h.length for h in hinge_group)
        avg_span = total_length / len(hinge_group)

        # Determine position
        group_midpoint = self._midpoint(avg_hinge.start_point, avg_hinge.end_point)

        # Find nearest parent component
        parent_type, parent_name = self._find_parent_component(
            group_midpoint, known_components
        )

        # Classify based on parent and position
        result = None

        if parent_type == AircraftComponentType.WING_MAIN:
            result = self._classify_wing_control_surface(
                hinge_group, group_midpoint, parent_name, known_components
            )
        elif parent_type == AircraftComponentType.HORIZONTAL_STABILIZER:
            result = self._classify_htp_control_surface(
                hinge_group, group_midpoint, parent_name
            )
        elif parent_type == AircraftComponentType.VERTICAL_STABILIZER:
            result = self._classify_vtp_control_surface(
                hinge_group, group_midpoint, parent_name
            )

        return result

    def _find_parent_component(
        self,
        position: Tuple[float, float, float],
        known_components: Dict[str, Any],
    ) -> Tuple[Optional[AircraftComponentType], Optional[str]]:
        """Find the parent component for a control surface position"""
        best_match = None
        best_distance = float('inf')

        for name, comp in known_components.items():
            if not hasattr(comp, 'centroid') or not comp.centroid:
                continue

            dist = self._distance(position, comp.centroid)
            if dist < best_distance:
                best_distance = dist
                best_match = comp

        if best_match and hasattr(best_match, 'component_type'):
            return best_match.component_type, best_match.name

        return None, None

    def _classify_wing_control_surface(
        self,
        hinge_group: List[HingeLine],
        position: Tuple[float, float, float],
        parent_name: str,
        known_components: Dict[str, Any],
    ) -> ControlSurfaceResult:
        """Classify a control surface on the main wing"""

        # Determine based on position along chord
        parent_comp = None
        for name, comp in known_components.items():
            if name == parent_name:
                parent_comp = comp
                break

        if not parent_comp or not parent_comp.bounding_box:
            # Default classification
            return ControlSurfaceResult(
                component_type=AircraftComponentType.FLAP_TE,
                name=f"flap_{len(hinge_group)}",
                confidence=0.7,
                span=sum(h.length for h in hinge_group),
                chord=0.3,  # Typical flap chord fraction
                area=sum(h.length for h in hinge_group) * 0.3,
                hinge_line=hinge_group[0],
                deflection_range=(-40.0, 40.0),
                parent_component=parent_name,
                features=["wing_attached"],
                detection_method="hinge_classification",
            )

        # Get parent bounding box
        bbox = parent_comp.bounding_box
        parent_x_min, parent_x_max = bbox[0], bbox[3]

        # Relative position along chord
        if parent_x_max - parent_x_min > 0:
            rel_x = (position[0] - parent_x_min) / (parent_x_max - parent_x_min)
        else:
            rel_x = 0.5

        # Classification based on position
        if rel_x > 0.7:
            # Near trailing edge -> Flap
            chord_calc = max(0.3, (parent_x_max - position[0]))  # 最小弦长0.3m
            return ControlSurfaceResult(
                component_type=AircraftComponentType.FLAP_TE,
                name=f"flap_{parent_name}",
                confidence=0.85,
                span=sum(h.length for h in hinge_group),
                chord=chord_calc,
                area=sum(h.length for h in hinge_group) * chord_calc,
                hinge_line=hinge_group[0],
                deflection_range=(-40.0, 40.0),
                parent_component=parent_name,
                features=["trailing_edge", "wing_attached"],
                detection_method="position_classification",
                position_indicators=[f"rel_x={rel_x:.2f}"],
            )
        elif rel_x < 0.3:
            # Near leading edge -> Slat
            chord_calc = max(0.35, (position[0] - parent_x_min))  # 最小弦长0.35m
            return ControlSurfaceResult(
                component_type=AircraftComponentType.SLAT_LE,
                name=f"slat_{parent_name}",
                confidence=0.8,
                span=sum(h.length for h in hinge_group),
                chord=chord_calc,
                area=sum(h.length for h in hinge_group) * chord_calc,
                hinge_line=hinge_group[0],
                deflection_range=(0.0, 30.0),
                parent_component=parent_name,
                features=["leading_edge", "wing_attached"],
                detection_method="position_classification",
                position_indicators=[f"rel_x={rel_x:.2f}"],
            )
        else:
            # Mid-chord -> Aileron
            chord_calc = max(0.3, min(position[0] - parent_x_min, parent_x_max - position[0]) * 2)
            return ControlSurfaceResult(
                component_type=AircraftComponentType.AILERON,
                name=f"aileron_{parent_name}",
                confidence=0.82,
                span=sum(h.length for h in hinge_group),
                chord=chord_calc,
                area=sum(h.length for h in hinge_group) * chord_calc,
                hinge_line=hinge_group[0],
                deflection_range=(-25.0, 25.0),
                parent_component=parent_name,
                features=["mid_chord", "roll_control"],
                detection_method="position_classification",
                position_indicators=[f"rel_x={rel_x:.2f}"],
            )

    def _classify_htp_control_surface(
        self,
        hinge_group: List[HingeLine],
        position: Tuple[float, float, float],
        parent_name: str,
    ) -> ControlSurfaceResult:
        """Classify a control surface on horizontal stabilizer -> Elevator"""
        return ControlSurfaceResult(
            component_type=AircraftComponentType.ELEVATOR,
            name=f"elevator_{parent_name}",
            confidence=0.85,
            span=sum(h.length for h in hinge_group),
            chord=0.3,
            area=sum(h.length for h in hinge_group) * 0.3,
            hinge_line=hinge_group[0],
            deflection_range=(-25.0, 25.0),
            parent_component=parent_name,
            features=["pitch_control", "htp_attached"],
            detection_method="parent_classification",
        )

    def _classify_vtp_control_surface(
        self,
        hinge_group: List[HingeLine],
        position: Tuple[float, float, float],
        parent_name: str,
    ) -> ControlSurfaceResult:
        """Classify a control surface on vertical stabilizer -> Rudder"""
        return ControlSurfaceResult(
            component_type=AircraftComponentType.RUDDER,
            name=f"rudder_{parent_name}",
            confidence=0.85,
            span=sum(h.length for h in hinge_group),
            chord=0.35,
            area=sum(h.length for h in hinge_group) * 0.35,
            hinge_line=hinge_group[0],
            deflection_range=(-30.0, 30.0),
            parent_component=parent_name,
            features=["yaw_control", "vtp_attached"],
            detection_method="parent_classification",
        )

    def _enhance_with_gap_detection(
        self,
        results: List[ControlSurfaceResult],
        faces: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> List[ControlSurfaceResult]:
        """
        Detect gaps/slots in control surfaces for multi-element configurations.

        This detects:
        - Slotted flaps (multiple elements with gaps)
        - Fowler flaps (overlapping elements)
        - Multi-slotted configurations
        """
        for result in results:
            if result.component_type == AircraftComponentType.FLAP_TE:
                # Check for multi-element configuration
                gap_info = self._detect_gaps_near_control_surface(
                    result, faces, edges
                )

                if gap_info and gap_info.gap_width > 0.01:  # At least 1cm gap
                    result.is_slotted = True
                    result.gap_width = gap_info.gap_width
                    result.features.append("slotted")

                    # Determine slot count
                    if gap_info.gap_width > 0.1:
                        result.slot_count = 3  # Triple-slotted
                        result.features.append("triple_slotted")
                    elif gap_info.gap_width > 0.05:
                        result.slot_count = 2  # Double-slotted
                        result.features.append("double_slotted")
                    else:
                        result.slot_count = 1  # Single-slotted
                        result.features.append("single_slotted")

                    # Boost confidence for slotted detection
                    result.confidence = min(0.95, result.confidence * 1.1)

        return results

    def _detect_gaps_near_control_surface(
        self,
        control_surface: ControlSurfaceResult,
        faces: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> Optional[GapSlotInfo]:
        """Detect gaps near a control surface"""
        # This is a simplified implementation
        # A full implementation would:
        # 1. Find faces near the control surface
        # 2. Measure distances between surface edges
        # 3. Identify gap characteristics

        # For now, return None (no gaps detected)
        # This can be enhanced with actual geometric analysis
        return None

    def _validate_control_surfaces(
        self,
        results: List[ControlSurfaceResult],
        known_components: Dict[str, Any],
    ) -> List[ControlSurfaceResult]:
        """Validate and filter control surface results"""
        validated = []

        logger.debug(f"[Validate] Input: {len(results)} results")

        for result in results:
            logger.debug(f"[Validate] Checking {result.component_type.value}: conf={result.confidence:.2f}, span={result.span:.2f}, chord={result.chord:.2f}")

            # Check confidence threshold
            if result.confidence < 0.6:
                logger.debug(f"[Validate]   Rejected: low confidence")
                continue

            # Check for reasonable dimensions
            if result.span < 0.1 or result.chord < 0.05:
                logger.debug(f"[Validate]   Rejected: bad dimensions")
                continue

            # Check parent attachment
            if not result.parent_component:
                # Control surfaces should be attached to something
                if result.confidence < 0.8:
                    result.confidence *= 0.8

            validated.append(result)
            logger.debug(f"[Validate]   Accepted")

        logger.debug(f"[Validate] Output: {len(validated)} results")
        return validated

    def _detect_by_geometric_features(
        self,
        faces: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        known_components: Dict[str, Any],
    ) -> List[ControlSurfaceResult]:
        """
        Detect control surfaces using direct geometric features.

        This is used when hinge line detection fails to identify control surfaces.
        It analyzes:
        1. Deployed surfaces (spoilers) - surfaces with high normal angles above wing
        2. Leading-edge attachments (slats) - thin components at wing leading edge
        3. Trailing-edge attachments (flaps)
        """
        results = []

        # Find parent wing component
        wing_comp = self._find_wing_component(known_components)
        if not wing_comp:
            logger.debug("[Geometric Detection] No wing component found")
            return results

        wing_bbox = getattr(wing_comp, 'bounding_box', None)
        if not wing_bbox:
            logger.debug("[Geometric Detection] Wing has no bounding box")
            return results

        logger.debug(f"[Geometric Detection] Wing bbox: {wing_bbox}")

        # 使用边分析来检测控制面
        # 检查是否有明显的线性边（可能是铰链线）
        edge_based_results = self._detect_by_edge_analysis(edges, faces, wing_bbox, known_components)
        results.extend(edge_based_results)

        # 如果没有找到控制面，尝试面法向分析
        if not results:
            spoiler_detected = self._detect_deployed_surfaces(
                faces, wing_bbox, known_components
            )
            if spoiler_detected:
                results.append(spoiler_detected)

            slat_detected = self._detect_leading_edge_devices(
                faces, wing_bbox, known_components
            )
            if slat_detected:
                results.append(slat_detected)

            flap_detected = self._detect_trailing_edge_devices(
                faces, wing_bbox, known_components
            )
            if flap_detected:
                results.append(flap_detected)

        logger.debug(f"[Geometric Detection] Found {len(results)} control surfaces")

        return results

    def _detect_by_edge_analysis(
        self,
        edges: List[Dict[str, Any]],
        faces: List[Dict[str, Any]],
        wing_bbox: Tuple[float, float, float, float, float, float],
        known_components: Dict[str, Any],
    ) -> List[ControlSurfaceResult]:
        """
        通过边分析检测控制面

        对于合并的几何体，寻找在特定位置的线性边（铰链线）
        """
        results = []

        wing_x_min = wing_bbox[0]
        wing_x_max = wing_bbox[3]
        wing_y_min = wing_bbox[1]
        wing_y_max = wing_bbox[4]
        wing_z_min = wing_bbox[2]
        wing_z_max = wing_bbox[5]

        # 确定展长方向
        y_span = wing_y_max - wing_y_min
        z_span = wing_z_max - wing_z_min
        span_is_y = y_span > z_span

        logger.debug(f"[Edge Analysis] span_is_y={span_is_y}, wing bbox: {wing_bbox}")

        # 检测缝翼铰链线：前缘附近的线性边
        le_hinge_edges = []
        for edge in edges:
            if edge.get("is_linear", False) or edge.get("curve_type") == "line":
                start = edge.get("start_point")
                end = edge.get("end_point")
                if not start or not end:
                    continue

                mid_x = (start[0] + end[0]) / 2

                # 前缘附近的边
                if abs(mid_x - wing_x_min) < 0.5:  # 在前缘0.5m范围内
                    le_hinge_edges.append(edge)

        logger.debug(f"[Edge Analysis] Found {len(le_hinge_edges)} LE hinge edges (wing_x_min={wing_x_min:.2f})")

        # 检测襟翼铰链线：后缘附近的线性边
        te_hinge_edges = []
        for edge in edges:
            if edge.get("is_linear", False) or edge.get("curve_type") == "line":
                start = edge.get("start_point")
                end = edge.get("end_point")
                if not start or not end:
                    continue

                mid_x = (start[0] + end[0]) / 2

                # 后缘附近的边
                if abs(mid_x - wing_x_max) < 0.8:  # 在后缘0.8m范围内
                    te_hinge_edges.append(edge)

        logger.debug(f"[Edge Analysis] Found {len(te_hinge_edges)} TE hinge edges (wing_x_max={wing_x_max:.2f})")

        # 检测扰流板：检查是否有在机翼上方且法向特殊的面
        for face in faces:
            center = face.get("center") or face.get("centroid")
            normal = face.get("normal")
            if not center or not normal:
                continue

            # 检查是否在机翼上方
            if center[2] > wing_z_max + 0.15:  # 在机翼上方0.15m以上
                # 检查法向是否有明显的垂直分量
                if abs(normal[2]) > 0.5:
                    # 可能是扰流板
                    parent_name = None
                    for name, comp in known_components.items():
                        if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                            parent_name = name
                            break

                    # 计算尺寸
                    rel_x = (center[0] - wing_x_min) / (wing_x_max - wing_x_min) if wing_x_max > wing_x_min else 0.5

                    # 只有在中弦到后中区域才是扰流板
                    if 0.2 < rel_x < 0.8:
                        span_extent = y_span if span_is_y else z_span
                        # 扰流板通常覆盖部分展长，至少0.5m
                        spoiler_span = max(0.5, span_extent * 0.3)
                        spoiler_chord = 0.8

                        results.append(ControlSurfaceResult(
                            component_type=AircraftComponentType.SPOILER,
                            name=f"spoiler_{parent_name or 'detected'}",
                            confidence=0.65,
                            span=spoiler_span,
                            chord=spoiler_chord,
                            area=spoiler_span * spoiler_chord,
                            deflection_range=(0.0, 60.0),
                            parent_component=parent_name,
                            features=["deployed", "edge_detected"],
                            detection_method="edge_analysis",
                            position_indicators=[f"rel_x={rel_x:.2f}"],
                        ))
                        break  # 只添加一个扰流板

        # 如果没有找到扰流板但有在前缘附近的铰链线，可能是缝翼
        if le_hinge_edges and not any(r.component_type == AircraftComponentType.SLAT_LE for r in results):
            parent_name = None
            for name, comp in known_components.items():
                if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                    parent_name = name
                    break

            span = y_span if span_is_y else z_span

            results.append(ControlSurfaceResult(
                component_type=AircraftComponentType.SLAT_LE,
                name=f"slat_{parent_name or 'detected'}",
                confidence=0.62,
                span=span * 0.8,  # 缝翼通常覆盖大部分展长
                chord=0.35,  # 典型缝翼弦长
                area=span * 0.35,
                deflection_range=(0.0, 30.0),
                parent_component=parent_name,
                features=["leading_edge", "edge_detected"],
                detection_method="edge_analysis",
                position_indicators=[f"near_LE={wing_x_min:.2f}"],
            ))

        # 如果有在后缘附近的铰链线，可能是襟翼
        if te_hinge_edges and not any(r.component_type == AircraftComponentType.FLAP_TE for r in results):
            parent_name = None
            for name, comp in known_components.items():
                if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                    parent_name = name
                    break

            span = y_span if span_is_y else z_span

            results.append(ControlSurfaceResult(
                component_type=AircraftComponentType.FLAP_TE,
                name=f"flap_{parent_name or 'detected'}",
                confidence=0.60,
                span=span * 0.3,  # 襟翼通常覆盖部分展长
                chord=0.5,  # 典型襟翼弦长
                area=span * 0.5 * 0.3,
                deflection_range=(0.0, -40.0),
                parent_component=parent_name,
                features=["trailing_edge", "edge_detected"],
                detection_method="edge_analysis",
                position_indicators=[f"near_TE={wing_x_max:.2f}"],
            ))

        return results

    def _find_wing_component(self, known_components: Dict[str, Any]) -> Optional[Any]:
        """Find the main wing component"""
        for name, comp in known_components.items():
            if hasattr(comp, 'component_type'):
                if comp.component_type == AircraftComponentType.WING_MAIN:
                    return comp
        return None

    def _detect_deployed_surfaces(
        self,
        faces: List[Dict[str, Any]],
        wing_bbox: Tuple[float, float, float, float, float, float],
        known_components: Dict[str, Any],
    ) -> Optional[ControlSurfaceResult]:
        """
        Detect spoiler by finding surfaces deployed above the wing plane.

        Key indicators:
        1. Surface normal has significant upward component
        2. Surface is positioned above wing plane (in thickness direction)
        3. Surface has rectangular/planar shape
        """
        # 确定哪个方向是厚度方向（Y或Z中跨度较小的）
        y_span = wing_bbox[4] - wing_bbox[1]
        z_span = wing_bbox[5] - wing_bbox[2]
        thickness_is_z = z_span < y_span

        if thickness_is_z:
            # Z是厚度方向，检查Z高度
            wing_center_thickness = (wing_bbox[2] + wing_bbox[5]) / 2
            wing_max_thickness = wing_bbox[5]
        else:
            # Y是厚度方向，检查Y高度
            wing_center_thickness = (wing_bbox[1] + wing_bbox[4]) / 2
            wing_max_thickness = wing_bbox[4]

        wing_x_max = wing_bbox[3]

        logger.debug(f"[Spoiler Detection] wing_center_thickness={wing_center_thickness}, wing_x_max={wing_x_max}, thickness_is_z={thickness_is_z}")

        # Find faces with upward-pointing normals above wing
        deployed_faces = []
        for face in faces:
            normal = face.get("normal")
            if not normal or len(normal) < 3:
                continue

            # Get face center
            center = face.get("center") or face.get("centroid")
            if not center:
                continue

            # Check if face is above wing (in thickness direction)
            thickness_coord = center[2] if thickness_is_z else center[1]
            if thickness_coord < wing_center_thickness + 0.05:
                continue

            # Check normal angle - spoiler faces should have upward normal
            # 在厚度方向上的分量
            normal_thickness = abs(normal[2] if thickness_is_z else normal[1])
            if normal_thickness > 0.3:
                deployed_faces.append((face, center, normal))

        logger.debug(f"[Spoiler Detection] Found {len(deployed_faces)} deployed faces above wing")

        if not deployed_faces:
            return None

        # Group faces into potential spoiler surfaces
        spoiler_groups = self._group_faces_by_proximity(deployed_faces, threshold=0.5)

        for group in spoiler_groups:
            if len(group) < 1:
                continue

            # Calculate group properties
            centers = [f[1] for f in group]
            avg_center = (
                sum(c[0] for c in centers) / len(centers),
                sum(c[1] for c in centers) / len(centers),
                sum(c[2] for c in centers) / len(centers),
            )

            # 确定span方向
            if y_span > z_span:
                # Y是span方向
                span = max(c[1] for c in centers) - min(c[1] for c in centers) + 0.5
            else:
                # Z是span方向
                span = max(c[2] for c in centers) - min(c[2] for c in centers) + 0.5

            chord = max(c[0] for c in centers) - min(c[0] for c in centers) + 0.3
            area = span * chord

            # Check if positioned on wing (not too far from leading/trailing edge)
            rel_x = (avg_center[0] - wing_bbox[0]) / (wing_bbox[3] - wing_bbox[0]) if wing_bbox[3] > wing_bbox[0] else 0.5

            # Spoilers are typically at mid-chord to forward-mid
            if 0.1 < rel_x < 0.8:
                # Find parent wing name
                parent_name = None
                for name, comp in known_components.items():
                    if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                        parent_name = name
                        break

                logger.debug(f"[Spoiler Detection] Detected spoiler at rel_x={rel_x:.2f}")

                return ControlSurfaceResult(
                    component_type=AircraftComponentType.SPOILER,
                    name=f"spoiler_{parent_name or 'detected'}",
                    confidence=0.72,
                    span=span,
                    chord=chord,
                    area=area,
                    deflection_range=(0.0, 60.0),
                    parent_component=parent_name,
                    features=["deployed", "surface_normal_detection"],
                    detection_method="geometric_feature_detection",
                    position_indicators=[f"rel_x={rel_x:.2f}", f"above_wing={thickness_coord:.2f}"],
                )

        return None
        """
        Detect spoiler by finding surfaces deployed above the wing plane.

        Key indicators:
        1. Surface normal has significant upward component
        2. Surface is positioned above wing Z-level
        3. Surface has rectangular/planar shape
        """
        wing_center_z = (wing_bbox[2] + wing_bbox[5]) / 2
        wing_x_max = wing_bbox[3]

        # Find faces with upward-pointing normals above wing
        deployed_faces = []
        for face in faces:
            normal = face.get("normal")
            if not normal or len(normal) < 3:
                continue

            # Get face center
            center = face.get("center")
            if not center:
                continue

            # Check if face is above wing
            if center[2] < wing_center_z + 0.1:
                continue

            # Check normal angle - spoiler faces should have upward normal
            nz = abs(normal[2])
            if nz > 0.5:  # Significant upward/downward component
                deployed_faces.append((face, center, normal))

        if not deployed_faces:
            return None

        # Group faces into potential spoiler surfaces
        spoiler_groups = self._group_faces_by_proximity(deployed_faces, threshold=0.3)

        for group in spoiler_groups:
            if len(group) < 2:
                continue

            # Calculate group properties
            centers = [f[1] for f in group]
            avg_center = (
                sum(c[0] for c in centers) / len(centers),
                sum(c[1] for c in centers) / len(centers),
                sum(c[2] for c in centers) / len(centers),
            )

            # Estimate span and chord
            span = max(c[1] for c in centers) - min(c[1] for c in centers) + 0.5
            chord = max(c[0] for c in centers) - min(c[0] for c in centers) + 0.3
            area = span * chord

            # Check if positioned on wing (not too far from leading/trailing edge)
            rel_x = (avg_center[0] - wing_bbox[0]) / (wing_bbox[3] - wing_bbox[0]) if wing_bbox[3] > wing_bbox[0] else 0.5

            # Spoilers are typically at mid-chord to forward-mid
            if 0.2 < rel_x < 0.7:
                # Find parent wing name
                parent_name = None
                for name, comp in known_components.items():
                    if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                        parent_name = name
                        break

                return ControlSurfaceResult(
                    component_type=AircraftComponentType.SPOILER,
                    name=f"spoiler_{parent_name or 'detected'}",
                    confidence=0.75,
                    span=span,
                    chord=chord,
                    area=area,
                    deflection_range=(0.0, 60.0),
                    parent_component=parent_name,
                    features=["deployed", "surface_normal_detection"],
                    detection_method="geometric_feature_detection",
                    position_indicators=[f"rel_x={rel_x:.2f}", f"above_wing={avg_center[2]:.2f}"],
                )

        return None

    def _detect_leading_edge_devices(
        self,
        faces: List[Dict[str, Any]],
        wing_bbox: Tuple[float, float, float, float, float, float],
        known_components: Dict[str, Any],
    ) -> Optional[ControlSurfaceResult]:
        """
        Detect slat by finding thin components at the leading edge.

        Key indicators:
        1. Positioned at or ahead of wing leading edge
        2. Thin profile (small chord relative to span)
        3. May have thicker leading edge portion
        """
        wing_x_min = wing_bbox[0]
        wing_x_max = wing_bbox[3]
        wing_y_min = wing_bbox[1]
        wing_y_max = wing_bbox[4]
        wing_z_min = wing_bbox[2]
        wing_z_max = wing_bbox[5]

        # 确定哪个方向是span方向（Y或Z中跨度较大的）
        y_span = wing_y_max - wing_y_min
        z_span = wing_z_max - wing_z_min
        span_is_y = y_span > z_span

        # Define leading edge search zone (ahead of wing)
        le_search_x = wing_x_min - 0.5  # 0.5m ahead of leading edge

        logger.debug(f"[Slat Detection] wing_x_min={wing_x_min}, le_search_x={le_search_x}, span_is_y={span_is_y}")

        # Find faces in leading edge zone
        le_faces = []
        for face in faces:
            center = face.get("center") or face.get("centroid")
            if not center:
                continue

            # Check if in leading edge zone (ahead of wing, within span)
            if span_is_y:
                # Y是展长方向
                in_span_range = wing_y_min - 0.5 < center[1] < wing_y_max + 0.5
            else:
                # Z是展长方向
                in_span_range = wing_z_min - 0.5 < center[2] < wing_z_max + 0.5

            if le_search_x - 0.5 < center[0] < wing_x_min + 0.3 and in_span_range:
                le_faces.append((face, center))

        logger.debug(f"[Slat Detection] Found {len(le_faces)} leading edge faces")

        if len(le_faces) < 1:
            return None

        # Calculate extent
        centers = [f[1] for f in le_faces]

        if span_is_y:
            span = max(c[1] for c in centers) - min(c[1] for c in centers) + 0.1
        else:
            span = max(c[2] for c in centers) - min(c[2] for c in centers) + 0.1

        chord = wing_x_min - min(c[0] for c in centers) + 0.2
        area = span * chord

        if span < 0.3 or chord < 0.03:
            return None

        # Find parent wing name
        parent_name = None
        for name, comp in known_components.items():
            if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                parent_name = name
                break

        logger.debug(f"[Slat Detection] Detected slat: span={span:.2f}, chord={chord:.2f}")

        return ControlSurfaceResult(
            component_type=AircraftComponentType.SLAT_LE,
            name=f"slat_{parent_name or 'detected'}",
            confidence=0.70,
            span=span,
            chord=chord,
            area=area,
            deflection_range=(0.0, 30.0),
            parent_component=parent_name,
            features=["leading_edge", "thin_profile"],
            detection_method="geometric_feature_detection",
            position_indicators=[f"ahead_of_LE={chord:.2f}"],
        )

    def _detect_trailing_edge_devices(
        self,
        faces: List[Dict[str, Any]],
        wing_bbox: Tuple[float, float, float, float, float, float],
        known_components: Dict[str, Any],
    ) -> Optional[ControlSurfaceResult]:
        """
        Detect flap by finding components at the trailing edge.

        Key indicators:
        1. Positioned at or behind wing trailing edge
        2. May be deflected downward
        """
        wing_x_max = wing_bbox[3]
        wing_y_min = wing_bbox[1]
        wing_y_max = wing_bbox[4]
        wing_z_min = wing_bbox[2]
        wing_z_max = wing_bbox[5]

        # 确定哪个方向是span方向（Y或Z中跨度较大的）
        y_span = wing_y_max - wing_y_min
        z_span = wing_z_max - wing_z_min
        span_is_y = y_span > z_span

        logger.debug(f"[Flap Detection] wing_x_max={wing_x_max}, span_is_y={span_is_y}")

        # Find faces in trailing edge zone
        te_faces = []
        for face in faces:
            center = face.get("center") or face.get("centroid")
            if not center:
                continue

            # Check if in trailing edge zone (behind wing, within span)
            if span_is_y:
                in_span_range = wing_y_min - 0.5 < center[1] < wing_y_max + 0.5
            else:
                in_span_range = wing_z_min - 0.5 < center[2] < wing_z_max + 0.5

            if wing_x_max - 0.3 < center[0] < wing_x_max + 1.0 and in_span_range:
                te_faces.append((face, center))

        logger.debug(f"[Flap Detection] Found {len(te_faces)} trailing edge faces")

        if len(te_faces) < 1:
            return None

        # Calculate extent
        centers = [f[1] for f in te_faces]

        if span_is_y:
            span = max(c[1] for c in centers) - min(c[1] for c in centers) + 0.1
        else:
            span = max(c[2] for c in centers) - min(c[2] for c in centers) + 0.1

        chord = max(c[0] for c in centers) - wing_x_max + 0.2
        area = span * chord

        if span < 0.2 or chord < 0.03:
            return None

        # Find parent wing name
        parent_name = None
        for name, comp in known_components.items():
            if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
                parent_name = name
                break

        logger.debug(f"[Flap Detection] Detected flap: span={span:.2f}, chord={chord:.2f}")

        return ControlSurfaceResult(
            component_type=AircraftComponentType.FLAP_TE,
            name=f"flap_{parent_name or 'detected'}",
            confidence=0.68,
            span=span,
            chord=chord,
            area=area,
            deflection_range=(0.0, -40.0),
            parent_component=parent_name,
            features=["trailing_edge"],
            detection_method="geometric_feature_detection",
            position_indicators=[f"behind_TE={chord:.2f}"],
        )

    def _group_faces_by_proximity(
        self,
        face_data: List[Tuple],
        threshold: float = 0.5,
    ) -> List[List]:
        """Group faces by spatial proximity"""
        if not face_data:
            return []

        groups = []
        used = set()

        for i, item in enumerate(face_data):
            if i in used:
                continue

            # 提取中心点
            if isinstance(item, tuple) and len(item) >= 2:
                center1 = item[1] if isinstance(item[1], tuple) else None
            else:
                center1 = None

            group = [item]
            used.add(i)

            # 如果有中心点，尝试找邻近的面
            if center1:
                for j, item2 in enumerate(face_data):
                    if j in used or j <= i:
                        continue

                    center2 = item2[1] if isinstance(item2, tuple) and len(item2) >= 2 else None
                    if center2:
                        dist = self._distance(center1, center2)
                        if dist < threshold:
                            group.append(item2)
                            used.add(j)

            groups.append(group)

        return groups

    # Utility methods

    def _distance(
        self,
        p1: Tuple[float, float, float],
        p2: Tuple[float, float, float],
    ) -> float:
        """Calculate Euclidean distance between two points"""
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(p1, p2)))

    def _vector_from_points(
        self,
        p1: Tuple[float, float, float],
        p2: Tuple[float, float, float],
    ) -> Tuple[float, float, float]:
        """Calculate vector from p1 to p2"""
        return (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])

    def _midpoint(
        self,
        p1: Tuple[float, float, float],
        p2: Tuple[float, float, float],
    ) -> Tuple[float, float, float]:
        """Calculate midpoint between two points"""
        return ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, (p1[2] + p2[2]) / 2)


# Convenience function for quick detection
def detect_control_surfaces_from_geometry(
    faces: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    known_components: Dict[str, Any],
) -> List[ControlSurfaceResult]:
    """
    Convenience function to detect control surfaces from geometry.

    Args:
        faces: List of face dictionaries
        edges: List of edge dictionaries
        known_components: Dictionary of known components

    Returns:
        List of detected control surfaces
    """
    detector = ControlSurfaceDetector()
    return detector.detect_control_surfaces(faces, edges, known_components)
