"""
OpenCASCADE topology analysis utilities.

This module provides tools for analyzing CAD geometry topology.
"""

from typing import Any, Dict

from core.utils.logging import get_logger

logger = get_logger(__name__)


class GeometryAnalyzer:
    """
    Analyzer for CAD geometry topology.

    Provides methods to extract basic statistics and information
    about a shape's topology.
    """

    def __init__(self, shape):
        """
        Initialize the analyzer.

        Args:
            shape: TopoDS_Shape to analyze
        """
        self.shape = shape
        self._stats = None

    def get_basic_stats(self) -> dict[str, Any]:
        """
        Get basic topology statistics.

        Returns:
            Dictionary with counts of different element types
        """
        if self._stats is not None:
            return self._stats

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import (
                TopAbs_VERTEX, TopAbs_EDGE, TopAbs_WIRE,
                TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID,
                TopAbs_COMPSOLID, TopAbs_COMPOUND,
            )
        except ImportError:
            return {"error": "OpenCASCADE not available"}

        stats = {
            "vertex_count": 0,
            "edge_count": 0,
            "wire_count": 0,
            "face_count": 0,
            "shell_count": 0,
            "solid_count": 0,
            "compsolid_count": 0,
            "compound_count": 0,
        }

        # Count each type
        for top_type, attr in [
            (TopAbs_VERTEX, "vertex_count"),
            (TopAbs_EDGE, "edge_count"),
            (TopAbs_WIRE, "wire_count"),
            (TopAbs_FACE, "face_count"),
            (TopAbs_SHELL, "shell_count"),
            (TopAbs_SOLID, "solid_count"),
            (TopAbs_COMPSOLID, "compsolid_count"),
        ]:
            expl = TopExp_Explorer(self.shape, top_type)
            count = 0
            while expl.More():
                count += 1
                expl.Next()
            stats[attr] = count

        # Compounds are a bit different
        expl = TopExp_Explorer(self.shape, TopAbs_COMPOUND)
        count = 0
        while expl.More():
            count += 1
            expl.Next()
        stats["compound_count"] = count

        # Calculate bounding box
        stats["bounding_box"] = self._get_bounding_box()

        # Calculate volume (for solids)
        if stats["solid_count"] > 0:
            stats["volume"] = self._calculate_volume()
        else:
            stats["volume"] = 0.0

        self._stats = stats
        return stats

    def _get_bounding_box(self) -> dict[str, tuple]:
        """Get the bounding box of the shape."""
        try:
            from OCC.Core.Bnd import Bnd_Box
            from OCC.Core.BRepBndLib import brepbndlib_Add

            bbox = Bnd_Box()
            brepbndlib_Add(self.shape, bbox, True)

            xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()

            return {
                "min": (xmin, ymin, zmin),
                "max": (xmax, ymax, zmax),
                "size": (xmax - xmin, ymax - ymin, zmax - zmin),
            }
        except Exception as e:
            logger.warning(f"Failed to get bounding box: {e}")
            return {}

    def _calculate_volume(self) -> float:
        """Calculate the total volume of all solids."""
        try:
            from OCC.Core.BRepGProp import brepgprop_VolumeProperties
            from OCC.Core.GProp import GProp_GProps

            props = GProp_GProps()
            brepgprop_VolumeProperties(self.shape, props)
            return props.Mass()
        except Exception as e:
            logger.warning(f"Failed to calculate volume: {e}")
            return 0.0

    def get_shape_type(self) -> str:
        """Get the primary type of the shape."""
        try:
            from OCC.Core.TopAbs import TopAbs_COMPOUND, TopAbs_SOLID, TopAbs_SHELL
            from OCC.Core.TopoDS import topods

            shape_type = self.shape.ShapeType()

            type_map = {
                TopAbs_COMPOUND: "compound",
                TopAbs_COMPSOLID: "compsolid",
                TopAbs_SOLID: "solid",
                TopAbs_SHELL: "shell",
                TopAbs_FACE: "face",
            }

            return type_map.get(shape_type, "unknown")
        except Exception:
            return "unknown"

    def has_solids(self) -> bool:
        """Check if the shape contains any solids."""
        stats = self.get_basic_stats()
        return stats.get("solid_count", 0) > 0

    def is_sealed(self) -> bool:
        """
        Check if the shape is topologically sealed.

        A sealed shape has no free edges (edges with only one face).

        Returns:
            True if sealed, False otherwise
        """
        try:
            from OCC.Core.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
            from OCC.Core.TopExp import TopExp_MapShapesAndAncestors
            from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE

            edge_face_map = TopTools_IndexedDataMapOfShapeListOfShape()
            TopExp_MapShapesAndAncestors(
                self.shape, TopAbs_EDGE, TopAbs_FACE, edge_face_map
            )

            # Check for edges with only one face
            for i in range(1, edge_face_map.Extent() + 1):
                faces = edge_face_map.FindFromIndex(i)
                if faces.Extent() == 1:
                    return False  # Found a free edge

            return True

        except Exception as e:
            logger.warning(f"Failed to check if sealed: {e}")
            return False

    def get_face_areas(self) -> list[float]:
        """
        Get the area of each face.

        Returns:
            List of face areas
        """
        areas = []

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps

            expl = TopExp_Explorer(self.shape, TopAbs_FACE)
            while expl.More():
                face = expl.Current()
                props = GProp_GProps()
                brepgprop_SurfaceProperties(face, props)
                areas.append(props.Mass())
                expl.Next()

        except Exception as e:
            logger.warning(f"Failed to get face areas: {e}")

        return areas

    def get_edge_lengths(self) -> list[float]:
        """
        Get the length of each edge.

        Returns:
            List of edge lengths
        """
        lengths = []

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE
            from OCC.Core.GCPnts import GCPnts_AbscissaPoint
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

            expl = TopExp_Explorer(self.shape, TopAbs_EDGE)
            while expl.More():
                edge = expl.Current()
                try:
                    adaptor = BRepAdaptor_Curve(edge)
                    length = GCPnts_AbscissaPoint.Length(adaptor)
                    lengths.append(length)
                except Exception:
                    lengths.append(0.0)
                expl.Next()

        except Exception as e:
            logger.warning(f"Failed to get edge lengths: {e}")

        return lengths
