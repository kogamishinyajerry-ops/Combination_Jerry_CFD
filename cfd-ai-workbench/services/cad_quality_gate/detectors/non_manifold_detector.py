"""
Non-manifold topology detector.

Detects non-manifold geometry issues such as:
- Non-manifold edges (edges shared by >2 faces)
- Non-manifold vertices (vertices in disconnected topology)
- Invalid topology connections

This is a critical detector because non-manifold geometry
cannot be used for reliable CFD meshing.
"""

import math
from typing import Optional, Any

from .base import (
    BaseDetector,
    DetectorContext,
    DetectorMetadata,
    DetectionError,
)
from .registry import register_detector
from ..schemas import IssueType, IssueSeverity, ElementType


class NonManifoldDetector(BaseDetector):
    """
    Detector for non-manifold topology issues.

    Non-manifold geometry occurs when:
    - An edge is shared by more than 2 faces
    - A vertex has inconsistent topology
    - Faces have inconsistent orientation
    """

    metadata = DetectorMetadata(
        name="non_manifold_detector",
        version="1.0.0",
        description="Detects non-manifold topology in CAD geometry",
        supported_input_types=["STEP", "IGES", "BREP"],
        author="CFD-AI Team",
    )

    def detect(self, context: DetectorContext) -> list:
        """Detect non-manifold topology issues."""
        issues = []
        shape = context.shape

        # Import OCCT here to avoid import errors if not installed
        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX, TopAbs_FACE
            from OCC.Core.BRep import BRep_Tool
            from OCC.Core.TopoDS import TopoDS_Shape, topods
            from OCC.Core.Geom import Geom_Curve
            from OCC.Core.GeomAdaptor import GeomAdaptor_Curve
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
        except ImportError:
            # OCCT not available - return a fatal issue
            return [
                self.create_issue(
                    issue_type=IssueType.NON_MANIFOLD_TOPOLOGY.value,
                    severity=IssueSeverity.FATAL.value,
                    message="OpenCASCADE not available - cannot detect non-manifold topology",
                    recommendation="Install pythonocc-core to enable geometry checking",
                )
            ]

        try:
            # Detect non-manifold edges
            nm_edges = self._find_non_manifold_edges(shape)
            for idx, (edge, face_count, location) in enumerate(nm_edges):
                issues.append(self._create_non_manifold_edge_issue(
                    idx, edge, face_count, location
                ))

            # Detect non-manifold vertices
            nm_vertices = self._find_non_manifold_vertices(shape)
            for idx, (vertex, wire_count, location) in enumerate(nm_vertices):
                issues.append(self._create_non_manifold_vertex_issue(
                    idx, vertex, wire_count, location
                ))

            # Store raw output
            self._raw_output = {
                "non_manifold_edge_count": len(nm_edges),
                "non_manifold_vertex_count": len(nm_vertices),
            }

        except Exception as e:
            raise DetectionError(
                f"Failed to detect non-manifold topology: {str(e)}",
                self.metadata.name,
            ) from e

        return issues

    def _find_non_manifold_edges(self, shape) -> list:
        """
        Find edges shared by more than 2 faces.

        Args:
            shape: Input shape

        Returns:
            List of (edge, face_count, location) tuples
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE
        from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
        from OCC.Core.TopExp import TopExp_MapShapesAndAncestors
        from OCC.Core.TopoDS import topods
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeVertex

        # Map edges to their faces
        edge_face_map = TopTools_IndexedDataMapOfShapeListOfShape()
        TopExp_MapShapesAndAncestors(
            shape, TopAbs_EDGE, TopAbs_FACE, edge_face_map
        )

        nm_edges = []
        for i in range(1, edge_face_map.Extent() + 1):
            edge = edge_face_map.FindKey(i)
            faces = edge_face_map.FindFromIndex(i)

            # More than 2 faces sharing an edge is non-manifold
            if faces.Extent() > 2:
                # Get edge location for reference
                location = self._get_edge_location(edge)
                nm_edges.append((edge, faces.Extent(), location))

        return nm_edges

    def _find_non_manifold_vertices(self, shape) -> list:
        """
        Find vertices with inconsistent topology.

        Args:
            shape: Input shape

        Returns:
            List of (vertex, wire_count, location) tuples
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_VERTEX, TopAbs_WIRE
        from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
        from OCC.Core.TopExp import TopExp_MapShapesAndAncestors

        # Map vertices to their wires
        vertex_wire_map = TopTools_IndexedDataMapOfShapeListOfShape()
        TopExp_MapShapesAndAncestors(
            shape, TopAbs_VERTEX, TopAbs_WIRE, vertex_wire_map
        )

        nm_vertices = []
        threshold = self.get_threshold("max_wires_per_vertex", 10)

        for i in range(1, vertex_wire_map.Extent() + 1):
            vertex = vertex_wire_map.FindKey(i)
            wires = vertex_wire_map.FindFromIndex(i)

            # Too many wires at a vertex suggests non-manifold topology
            if wires.Extent() > threshold:
                location = self._get_vertex_location(vertex)
                nm_vertices.append((vertex, wires.Extent(), location))

        return nm_vertices

    def _get_edge_location(self, edge) -> Optional[tuple[float, float, float]]:
        """Get the midpoint location of an edge."""
        try:
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
            from OCC.Core.GCPnts import GCPnts_UniformAbscissa

            adaptor = BRepAdaptor_Curve(edge)
            first = adaptor.FirstParameter()
            last = adaptor.LastParameter()

            mid_param = (first + last) / 2
            point = adaptor.Value(mid_param)

            return (point.X(), point.Y(), point.Z())
        except Exception:
            return None

    def _get_vertex_location(self, vertex) -> Optional[tuple[float, float, float]]:
        """Get the location of a vertex."""
        try:
            from OCC.Core.BRep import BRep_Tool
            geom = BRep_Tool.Pnt(vertex)
            return (geom.X(), geom.Y(), geom.Z())
        except Exception:
            return None

    def _create_non_manifold_edge_issue(
        self, index: int, edge, face_count: int, location: Optional[tuple]
    ) -> Any:
        """Create an issue for a non-manifold edge."""
        from ..schemas import TopologicalRef

        severity = IssueSeverity.ERROR
        if face_count > 4:
            severity = IssueSeverity.FATAL

        return self.create_issue(
            issue_type=IssueType.NON_MANIFOLD_TOPOLOGY.value,
            severity=severity.value,
            message=f"Non-manifold edge shared by {face_count} faces (expected 1 or 2)",
            recommendation="Use geometry healing tools to fix non-manifold edges",
            topological_ref=TopologicalRef(
                element_type=ElementType.EDGE,
                index=index,
                description=f"Edge at {location}" if location else f"Non-manifold edge {index}",
                location=location,
                metrics={"face_count": face_count},
            ),
            metrics={"face_count": face_count},
        )

    def _create_non_manifold_vertex_issue(
        self, index: int, vertex, wire_count: int, location: Optional[tuple]
    ) -> Any:
        """Create an issue for a non-manifold vertex."""
        from ..schemas import TopologicalRef

        threshold = self.get_threshold("max_wires_per_vertex", 10)

        return self.create_issue(
            issue_type=IssueType.NON_MANIFOLD_TOPOLOGY.value,
            severity=IssueSeverity.WARNING.value,
            message=f"Vertex connected to {wire_count} wires (threshold: {threshold})",
            recommendation="Review vertex topology for inconsistencies",
            topological_ref=TopologicalRef(
                element_type=ElementType.VERTEX,
                index=index,
                description=f"Vertex at {location}" if location else f"Non-manifold vertex {index}",
                location=location,
                metrics={"wire_count": wire_count},
            ),
            metrics={"wire_count": wire_count, "threshold": threshold},
        )


# Register the detector
register_detector(NonManifoldDetector)
