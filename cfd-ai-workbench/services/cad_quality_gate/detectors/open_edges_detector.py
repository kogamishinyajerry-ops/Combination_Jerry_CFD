"""
Open edges / free boundaries detector.

Detects unclosed boundaries and free edges that prevent
the formation of a sealed fluid domain.

For CFD, we typically need a sealed volume. Open edges
indicate gaps or missing surfaces in the geometry.
"""

from typing import Optional, Any, List

from .base import (
    BaseDetector,
    DetectorContext,
    DetectorMetadata,
    DetectionError,
)
from .registry import register_detector
from ..schemas import IssueType, IssueSeverity, ElementType


class OpenEdgesDetector(BaseDetector):
    """
    Detector for open edges and free boundaries.

    Open edges are edges that belong to only one face in a
    solid that should be closed. These indicate:
    - Missing faces
    - Failed stitching operations
    - Intentional openings (inlets/outlets)
    """

    metadata = DetectorMetadata(
        name="open_edges_detector",
        version="1.0.0",
        description="Detects open edges and free boundaries in CAD geometry",
        supported_input_types=["STEP", "IGES", "BREP"],
        author="CFD-AI Team",
    )

    def detect(self, context: DetectorContext) -> List:
        """Detect open edge issues."""
        issues = []
        shape = context.shape

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE
            from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
            from OCC.Core.TopExp import TopExp_MapShapesAndAncestors
            from OCC.Core.BRep import BRep_Tool
        except ImportError:
            return [
                self.create_issue(
                    issue_type=IssueType.OPEN_EDGE.value,
                    severity=IssueSeverity.FATAL.value,
                    message="OpenCASCADE not available - cannot detect open edges",
                    recommendation="Install pythonocc-core to enable geometry checking",
                )
            ]

        try:
            # Find edges with only one face (free edges)
            open_edges = self._find_open_edges(shape)

            # Group open edges by continuity (connected boundaries)
            boundary_groups = self._group_boundaries(open_edges, shape)

            # Create issues for each boundary group
            for idx, (edges, total_length) in enumerate(boundary_groups):
                issues.append(self._create_boundary_issue(
                    idx, edges, total_length
                ))

            # Also check for free boundaries (wires with no face)
            free_boundaries = self._find_free_boundaries(shape)
            for idx, (boundary, length) in enumerate(free_boundaries):
                issues.append(self._create_free_boundary_issue(
                    idx + len(boundary_groups), boundary, length
                ))

            self._raw_output = {
                "open_edge_count": len(open_edges),
                "boundary_group_count": len(boundary_groups),
                "free_boundary_count": len(free_boundaries),
            }

        except Exception as e:
            raise DetectionError(
                f"Failed to detect open edges: {str(e)}",
                self.metadata.name,
            ) from e

        return issues

    def _find_open_edges(self, shape) -> List:
        """
        Find edges that belong to only one face.

        In a sealed solid, each internal edge should belong to
        exactly 2 faces. Edges with 1 face are "open".

        Args:
            shape: Input shape

        Returns:
            List of (edge, location) tuples
        """
        from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
        from OCC.Core.TopExp import TopExp_MapShapesAndAncestors
        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE

        edge_face_map = TopTools_IndexedDataMapOfShapeListOfShape()
        TopExp_MapShapesAndAncestors(
            shape, TopAbs_EDGE, TopAbs_FACE, edge_face_map
        )

        open_edges = []
        for i in range(1, edge_face_map.Extent() + 1):
            edge = edge_face_map.FindKey(i)
            faces = edge_face_map.FindFromIndex(i)

            # Edge belongs to only one face = open edge
            if faces.Extent() == 1:
                location = self._get_edge_location(edge)
                open_edges.append((edge, location))

        return open_edges

    def _group_boundaries(self, open_edges: List, shape) -> List:
        """
        Group connected open edges into boundary loops.

        Args:
            open_edges: List of (edge, location) tuples
            shape: Input shape

        Returns:
            List of (edges, total_length) tuples for each group
        """
        # Simple grouping by proximity
        # A more sophisticated implementation would use topological connectivity

        if not open_edges:
            return []

        proximity_threshold = self.get_threshold("boundary_proximity_threshold", 1e-3)

        groups = []
        used = set()

        for i, (edge1, loc1) in enumerate(open_edges):
            if i in used:
                continue

            current_group = [(edge1, loc1)]
            used.add(i)

            # Find nearby edges
            for j, (edge2, loc2) in enumerate(open_edges):
                if j in used or j == i:
                    continue

                if loc1 and loc2:
                    dist = self._distance(loc1, loc2)
                    if dist < proximity_threshold:
                        current_group.append((edge2, loc2))
                        used.add(j)

            # Calculate total length
            total_length = sum(
                self._get_edge_length(edge) for edge, _ in current_group
            )

            groups.append((current_group, total_length))

        return groups

    def _find_free_boundaries(self, shape) -> List:
        """
        Find wires that are not connected to any face.

        Args:
            shape: Input shape

        Returns:
            List of (wire, length) tuples
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_WIRE, TopAbs_FACE
        from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
        from OCC.Core.TopExp import TopExp_MapShapesAndAncestors

        wire_face_map = TopTools_IndexedDataMapOfShapeListOfShape()
        TopExp_MapShapesAndAncestors(
            shape, TopAbs_WIRE, TopAbs_FACE, wire_face_map
        )

        free_boundaries = []
        for i in range(1, wire_face_map.Extent() + 1):
            wire = wire_face_map.FindKey(i)
            faces = wire_face_map.FindFromIndex(i)

            if faces.Extent() == 0:
                length = self._get_wire_length(wire)
                free_boundaries.append((wire, length))

        return free_boundaries

    def _get_edge_location(self, edge) -> Optional[tuple]:
        """Get the midpoint of an edge."""
        try:
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

            adaptor = BRepAdaptor_Curve(edge)
            first = adaptor.FirstParameter()
            last = adaptor.LastParameter()
            mid_param = (first + last) / 2
            point = adaptor.Value(mid_param)
            return (point.X(), point.Y(), point.Z())
        except Exception:
            return None

    def _get_edge_length(self, edge) -> float:
        """Get the length of an edge."""
        try:
            from OCC.Core.GCPnts import GCPnts_AbscissaPoint
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

            adaptor = BRepAdaptor_Curve(edge)
            return GCPnts_AbscissaPoint.Length(adaptor)
        except Exception:
            return 0.0

    def _get_wire_length(self, wire) -> float:
        """Get the total length of a wire."""
        try:
            from OCC.Core.BRep import BRep_Builder
            from OCC.Core.TopoDS import TopoDS_Wire
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE

            total = 0.0
            expl = TopExp_Explorer(wire, TopAbs_EDGE)
            while expl.More():
                edge = expl.Current()
                total += self._get_edge_length(edge)
                expl.Next()
            return total
        except Exception:
            return 0.0

    def _distance(self, p1: tuple, p2: tuple) -> float:
        """Calculate Euclidean distance between two points."""
        import math
        return math.sqrt(
            (p1[0] - p2[0])**2 +
            (p1[1] - p2[1])**2 +
            (p1[2] - p2[2])**2
        )

    def _create_boundary_issue(
        self, index: int, edges: List, total_length: float
    ) -> Any:
        """Create an issue for a boundary group."""
        from ..schemas import TopologicalRef

        # Determine severity based on boundary length
        min_boundary_length = self.get_threshold("min_boundary_length", 0.01)
        if total_length < min_boundary_length:
            severity = IssueSeverity.INFO
            message = f"Small boundary gap detected (length: {total_length:.6f})"
        elif total_length < min_boundary_length * 10:
            severity = IssueSeverity.WARNING
            message = f"Medium boundary gap detected (length: {total_length:.6f})"
        else:
            severity = IssueSeverity.ERROR
            message = f"Large boundary opening detected (length: {total_length:.6f})"

        # Get representative location
        location = edges[0][1] if edges and edges[0][1] else None

        return self.create_issue(
            issue_type=IssueType.OPEN_EDGE.value,
            severity=severity.value,
            message=message,
            recommendation="Seal boundary openings or mark as intentional inlets/outlets",
            topological_ref=TopologicalRef(
                element_type=ElementType.EDGE,
                index=index,
                description=f"Boundary group with {len(edges)} edges",
                location=location,
                metrics={
                    "edge_count": len(edges),
                    "total_length": total_length,
                },
            ),
            metrics={
                "edge_count": len(edges),
                "total_length": total_length,
            },
        )

    def _create_free_boundary_issue(
        self, index: int, boundary, length: float
    ) -> Any:
        """Create an issue for a free boundary wire."""
        from ..schemas import TopologicalRef

        return self.create_issue(
            issue_type=IssueType.FREE_BOUNDARY.value,
            severity=IssueSeverity.WARNING.value,
            message=f"Free boundary wire detected (length: {length:.6f})",
            recommendation="Connect free boundary to a face or remove if intentional",
            topological_ref=TopologicalRef(
                element_type=ElementType.WIRE,
                index=index,
                description="Free boundary wire",
                metrics={"length": length},
            ),
            metrics={"length": length},
        )


# Register the detector
register_detector(OpenEdgesDetector)
