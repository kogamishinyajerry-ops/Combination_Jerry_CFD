"""
Small faces detector.

Detects faces with area below configurable thresholds.

Small faces can cause:
- Meshing failures
- Poor mesh quality
- Long solver runtimes
- Numerical instability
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


class SmallFacesDetector(BaseDetector):
    """
    Detector for small faces in CAD geometry.

    Identifies faces that are too small for reliable meshing.
    Thresholds are configurable.
    """

    metadata = DetectorMetadata(
        name="small_faces_detector",
        version="1.0.0",
        description="Detects small faces that may cause meshing issues",
        supported_input_types=["STEP", "IGES", "BREP"],
        author="CFD-AI Team",
    )

    def detect(self, context: DetectorContext) -> List:
        """Detect small face issues."""
        issues = []
        shape = context.shape

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps
            from OCC.Core.BRep import BRep_Tool
            from OCC.Core.GeomAbs import GeomAbs_Plane
        except ImportError:
            return [
                self.create_issue(
                    issue_type=IssueType.SMALL_FACE.value,
                    severity=IssueSeverity.FATAL.value,
                    message="OpenCASCADE not available - cannot detect small faces",
                    recommendation="Install pythonocc-core to enable geometry checking",
                )
            ]

        try:
            # Get thresholds
            tiny_threshold = self.get_threshold("tiny_face_threshold", 1e-9)
            small_threshold = self.get_threshold("min_face_area", 1e-6)

            tiny_faces = []
            small_faces = []

            # Explore all faces
            expl = TopExp_Explorer(shape, TopAbs_FACE)
            face_idx = 0

            while expl.More():
                face = expl.Current()
                area = self._get_face_area(face)

                if area <= 0:
                    # Invalid face - always report
                    tiny_faces.append((face_idx, face, area))
                elif area < tiny_threshold:
                    tiny_faces.append((face_idx, face, area))
                elif area < small_threshold:
                    small_faces.append((face_idx, face, area))

                face_idx += 1
                expl.Next()

            # Create issues for tiny faces (fatal/error)
            for idx, face, area in tiny_faces:
                issues.append(self._create_tiny_face_issue(idx, face, area))

            # Create issues for small faces (warning/info)
            for idx, face, area in small_faces:
                issues.append(self._create_small_face_issue(idx, face, area))

            self._raw_output = {
                "total_faces_checked": face_idx,
                "tiny_face_count": len(tiny_faces),
                "small_face_count": len(small_faces),
                "tiny_threshold": tiny_threshold,
                "small_threshold": small_threshold,
            }

        except Exception as e:
            raise DetectionError(
                f"Failed to detect small faces: {str(e)}",
                self.metadata.name,
            ) from e

        return issues

    def _get_face_area(self, face) -> float:
        """
        Calculate the area of a face.

        Args:
            face: TopoDS_Face

        Returns:
            Face area
        """
        try:
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps

            props = GProp_GProps()
            brepgprop_SurfaceProperties(face, props)
            return props.Mass()
        except Exception:
            return 0.0

    def _get_face_centroid(self, face) -> Optional[tuple]:
        """Get the centroid location of a face."""
        try:
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps

            props = GProp_GProps()
            brepgprop_SurfaceProperties(face, props)
            centre = props.CentreOfMass()
            return (centre.X(), centre.Y(), centre.Z())
        except Exception:
            return None

    def _get_face_normal(self, face) -> Optional[tuple]:
        """Get the normal vector of a face."""
        try:
            from OCC.Core.BRepGProp import brepgprop_Normal
            from OCC.Core.GeomAbs import GeomAbs_Plane
            from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
            from OCC.Core.Precision import precision

            # Try to get normal at face center
            adaptor = BRepAdaptor_Surface(face)
            u_first, u_last = adaptor.FirstUParameter(), adaptor.LastUParameter()
            v_first, v_last = adaptor.FirstVParameter(), adaptor.LastVParameter()

            u_mid = (u_first + u_last) / 2
            v_mid = (v_first + v_last) / 2

            try:
                point = adaptor.Value(u_mid, v_mid)
                # For simple planar faces, we could compute proper normal
                # For now, just return the point location
                return (point.X(), point.Y(), point.Z())
            except Exception:
                return None
        except Exception:
            return None

    def _create_tiny_face_issue(
        self, index: int, face, area: float
    ) -> Any:
        """Create an issue for a tiny face."""
        from ..schemas import TopologicalRef

        threshold = self.get_threshold("tiny_face_threshold", 1e-9)

        severity = IssueSeverity.ERROR
        if area <= 0:
            severity = IssueSeverity.FATAL
            message = f"Face {index} has invalid area (area: {area:.2e})"
        else:
            message = f"Face {index} is extremely small (area: {area:.2e}, threshold: {threshold:.2e})"

        location = self._get_face_centroid(face)

        return self.create_issue(
            issue_type=IssueType.TINY_FACE.value,
            severity=severity.value,
            message=message,
            recommendation="Remove or merge tiny faces before meshing",
            topological_ref=TopologicalRef(
                element_type=ElementType.FACE,
                index=index,
                description=f"Tiny face at {location}" if location else f"Tiny face {index}",
                location=location,
                metrics={"area": area, "threshold": threshold},
            ),
            metrics={"area": area, "threshold": threshold},
        )

    def _create_small_face_issue(
        self, index: int, face, area: float
    ) -> Any:
        """Create an issue for a small face."""
        from ..schemas import TopologicalRef

        threshold = self.get_threshold("min_face_area", 1e-6)

        # Check if it's a sliver face (high aspect ratio)
        is_sliver = self._is_sliver_face(face)

        severity = IssueSeverity.INFO
        if is_sliver:
            severity = IssueSeverity.WARNING
            message = (f"Face {index} is a sliver face (area: {area:.2e}, "
                      f"threshold: {threshold:.2e})")
        else:
            message = (f"Face {index} is small (area: {area:.2e}, "
                      f"threshold: {threshold:.2e})")

        location = self._get_face_centroid(face)

        return self.create_issue(
            issue_type=IssueType.SMALL_FACE.value,
            severity=severity.value,
            message=message,
            recommendation="Consider merging small faces with neighbors",
            topological_ref=TopologicalRef(
                element_type=ElementType.FACE,
                index=index,
                description=f"Small face at {location}" if location else f"Small face {index}",
                location=location,
                metrics={"area": area, "threshold": threshold, "is_sliver": is_sliver},
            ),
            metrics={"area": area, "threshold": threshold, "is_sliver": is_sliver},
        )

    def _is_sliver_face(self, face) -> bool:
        """
        Check if a face is a sliver (high aspect ratio).

        A sliver face has much larger perimeter than expected
        for its area.
        """
        try:
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE

            # Get area
            props = GProp_GProps()
            brepgprop_SurfaceProperties(face, props)
            area = props.Mass()

            if area <= 0:
                return False

            # Get perimeter
            perimeter = 0.0
            expl = TopExp_Explorer(face, TopAbs_EDGE)
            while expl.More():
                edge = expl.Current()
                perimeter += self._get_edge_length(edge)
                expl.Next()

            # Sliver detection: high perimeter-to-sqrt(area) ratio
            # For a square: perimeter / sqrt(area) = 4
            # For a sliver: this ratio is much higher
            sliver_threshold = self.get_threshold("sliver_ratio", 20.0)

            if area > 0:
                ratio = perimeter / (area ** 0.5) if area > 0 else float('inf')
                return ratio > sliver_threshold

            return False

        except Exception:
            return False

    def _get_edge_length(self, edge) -> float:
        """Get the length of an edge."""
        try:
            from OCC.Core.GCPnts import GCPnts_AbscissaPoint
            from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

            adaptor = BRepAdaptor_Curve(edge)
            return GCPnts_AbscissaPoint.Length(adaptor)
        except Exception:
            return 0.0


# Register the detector
register_detector(SmallFacesDetector)
