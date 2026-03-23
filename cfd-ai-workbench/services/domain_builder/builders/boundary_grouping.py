"""
Boundary grouping logic for domain builder.

This module groups detected boundary faces into logical
groups for CFD boundary condition assignment.
"""

from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from services.domain_builder.schemas import (
    BoundaryCandidate,
    BoundaryCandidateType,
)
from ...adapters.occ.domain_ops import BoundaryFace, classify_boundary_candidate
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class GroupingStrategy(str, Enum):
    """Strategies for grouping boundary faces."""
    POSITION_BASED = "position_based"  # Group by spatial position
    NORMAL_BASED = "normal_based"      # Group by face normal
    AREA_BASED = "area_based"          # Group by face area
    PLANAR_BASED = "planar_based"      # Group planar faces together


@dataclass
class BoundaryGroup:
    """A group of boundary faces for a single patch."""
    group_id: str
    group_type: BoundaryCandidateType
    faces: List[BoundaryFace]
    total_area: float
    avg_center: Tuple[float, float, float]
    avg_normal: Tuple[float, float, float]
    confidence: float


class BoundaryGrouper:
    """
    Groups boundary faces into logical patches.

    Strategy:
    1. Classify each face by position/normal
    2. Group faces of similar type
    3. Calculate group statistics
    4. Assign confidence scores
    """

    def __init__(
        self,
        strategy: GroupingStrategy = GroupingStrategy.POSITION_BASED,
        normal_tolerance: float = 0.1,  # Radians
        area_tolerance: float = 0.5,    # Relative difference
    ):
        """
        Initialize boundary grouper.

        Args:
            strategy: Grouping strategy to use
            normal_tolerance: Tolerance for normal comparison
            area_tolerance: Tolerance for area comparison
        """
        self.strategy = strategy
        self.normal_tolerance = normal_tolerance
        self.area_tolerance = area_tolerance

    def group_boundaries(
        self,
        boundary_faces: List[BoundaryFace],
        domain_bbox: Dict[str, Tuple[float, float, float]],
        build_mode: str,
    ) -> List[BoundaryCandidate]:
        """
        Group boundary faces into candidates.

        Args:
            boundary_faces: List of detected boundary faces
            domain_bbox: Domain bounding box for context
            build_mode: "external_flow" or "internal_flow"

        Returns:
            List of BoundaryCandidate objects
        """
        if not boundary_faces:
            return []

        # First, classify each face
        classified = {}
        for face in boundary_faces:
            face_type = classify_boundary_candidate(face, domain_bbox, build_mode)
            if face_type not in classified:
                classified[face_type] = []
            classified[face_type].append(face)

        # Create candidates for each group
        candidates = []

        for face_type, faces in classified.items():
            if not faces:
                continue

            # Calculate group statistics
            total_area = sum(f.area for f in faces)
            avg_center = tuple(
                sum(f.center[i] for f in faces) / len(faces)
                for i in range(3)
            )
            avg_normal = tuple(
                sum(f.normal[i] for f in faces) / len(faces)
                for i in range(3)
            )

            # Calculate confidence based on consistency
            confidence = self._calculate_confidence(faces)

            # Create candidate
            candidate_type = self._map_string_to_type(face_type)
            candidate = BoundaryCandidate(
                candidate_id=f"{face_type}_group",
                candidate_type=candidate_type,
                source_entity_refs=[f.face_id for f in faces],
                confidence=confidence,
                description=f"{len(faces)} face(s) classified as {face_type}",
                metrics={
                    "face_count": len(faces),
                    "total_area": total_area,
                    "avg_center": avg_center,
                    "avg_normal": avg_normal,
                    "is_planar": all(f.is_planar for f in faces),
                },
            )
            candidates.append(candidate)

        logger.info(f"Grouped {len(boundary_faces)} faces into {len(candidates)} candidates")
        return candidates

    def _calculate_confidence(self, faces: List[BoundaryFace]) -> float:
        """
        Calculate confidence score for a group.

        Higher confidence for:
        - Similar normals
        - Planar faces
        - Consistent areas

        Args:
            faces: Faces in the group

        Returns:
            Confidence score between 0 and 1
        """
        if not faces:
            return 0.0

        if len(faces) == 1:
            # Single face: high confidence if planar
            return 0.9 if faces[0].is_planar else 0.7

        # Multiple faces: check consistency
        base_normal = faces[0].normal
        normal_consistency = sum(
            1 for f in faces
            if self._normals_similar(f.normal, base_normal)
        ) / len(faces)

        planar_ratio = sum(1 for f in faces if f.is_planar) / len(faces)

        # Combined score
        confidence = 0.6 * normal_consistency + 0.4 * planar_ratio
        return min(1.0, max(0.0, confidence))

    def _normals_similar(
        self,
        normal1: Tuple[float, float, float],
        normal2: Tuple[float, float, float]
    ) -> bool:
        """Check if two normals are similar."""
        # Dot product
        dot = sum(n1 * n2 for n1, n2 in zip(normal1, normal2))
        # Angle between normals
        import math
        angle = abs(math.acos(min(1.0, max(-1.0, dot))))
        return angle < self.normal_tolerance

    def _map_string_to_type(self, type_str: str) -> BoundaryCandidateType:
        """Map string type to BoundaryCandidateType enum."""
        type_map = {
            "inlet_candidate": BoundaryCandidateType.INLET_CANDIDATE,
            "outlet_candidate": BoundaryCandidateType.OUTLET_CANDIDATE,
            "symmetry_candidate": BoundaryCandidateType.SYMMETRY_CANDIDATE,
            "obstacle_surface": BoundaryCandidateType.OBSTACLE_SURFACE,
            "wall": BoundaryCandidateType.WALL,
            "inlet": BoundaryCandidateType.INLET,
            "outlet": BoundaryCandidateType.OUTLET,
        }
        return type_map.get(type_str, BoundaryCandidateType.WALL)


def group_external_boundaries(
    boundary_faces: List[BoundaryFace],
    domain_bbox: Dict[str, Tuple[float, float, float]],
) -> List[BoundaryCandidate]:
    """
    Group boundaries for external flow.

    Args:
        boundary_faces: Detected boundary faces
        domain_bbox: Domain bounding box

    Returns:
        List of boundary candidates
    """
    grouper = BoundaryGrouper(strategy=GroupingStrategy.POSITION_BASED)
    return grouper.group_boundaries(boundary_faces, domain_bbox, "external_flow")


def group_internal_boundaries(
    boundary_faces: List[BoundaryFace],
    domain_bbox: Dict[str, Tuple[float, float, float]],
) -> List[BoundaryCandidate]:
    """
    Group boundaries for internal flow.

    Args:
        boundary_faces: Detected boundary faces
        domain_bbox: Domain bounding box

    Returns:
        List of boundary candidates
    """
    grouper = BoundaryGrouper(strategy=GroupingStrategy.NORMAL_BASED)
    return grouper.group_boundaries(boundary_faces, domain_bbox, "internal_flow")


def create_inlet_outlet_suggestions(
    boundary_faces: List[BoundaryFace],
    domain_bbox: Dict[str, Tuple[float, float, float]],
) -> Dict[str, List[str]]:
    """
    Suggest which faces might be inlets/outlets.

    Args:
        boundary_faces: Detected boundary faces
        domain_bbox: Domain bounding box

    Returns:
        Dictionary with 'inlet_suggestions' and 'outlet_suggestions'
    """
    suggestions = {
        "inlet_suggestions": [],
        "outlet_suggestions": [],
    }

    bbox_min = domain_bbox.get("min", (0, 0, 0))
    bbox_max = domain_bbox.get("max", (0, 0, 0))
    xmin, ymin, zmin = bbox_min
    xmax, ymax, zmax = bbox_max

    tolerance = 1e-6

    for face in boundary_faces:
        x, y, z = face.center

        # Suggest inlet at -X, outlet at +X (conservative)
        if abs(x - xmin) < tolerance:
            suggestions["inlet_suggestions"].append(face.face_id)
        elif abs(x - xmax) < tolerance:
            suggestions["outlet_suggestions"].append(face.face_id)

    return suggestions
