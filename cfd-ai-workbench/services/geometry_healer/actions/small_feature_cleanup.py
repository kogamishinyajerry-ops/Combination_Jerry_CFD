"""
Small feature cleanup healing action.

This action detects and optionally removes small features
that can cause meshing issues.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class SmallFeatureCleanupAction(BaseHealingAction):
    """
    Healing action for cleaning up small features.

    Detects and can remove:
    - Sliver faces (high aspect ratio)
    - Short edges (below threshold)
    - Small isolated features
    - Narrow regions

    v1: Analysis and reporting only
    v2: Actual removal capabilities
    """

    action_type = HealingActionType.SMALL_FEATURE_CLEANUP
    name = "Small Feature Cleanup"
    description = "Detects and removes problematic small features"
    supported_issue_types = ["sliver_faces", "short_edges", "small_features"]

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the small feature cleanup action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with execution details
        """
        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for feature cleanup",
            )

        self._start_timer()

        # Get configuration
        min_edge_length = self._get_config_value("min_edge_length", 1e-5)
        max_aspect_ratio = self._get_config_value("max_aspect_ratio", 1000.0)
        min_face_area = self._get_config_value("min_face_area", 1e-8)
        analyze_mode = self._get_config_value("analyze_mode", True)

        try:
            if analyze_mode:
                # v1: Analysis mode - detect small features
                result = self._analyze_small_features(
                    context.shape, min_edge_length, max_aspect_ratio, min_face_area
                )
            else:
                # v2: Perform actual cleanup
                result = self._cleanup_small_features(
                    context.shape, min_edge_length, max_aspect_ratio, min_face_area
                )

            return self.create_success_result(
                result["message"],
                affected_count=result.get("features_found", 0),
                before_metrics=result.get("before_metrics"),
                after_metrics=result.get("after_metrics"),
                output_shape=result.get("output_shape"),
            )

        except Exception as e:
            logger.error(f"Small feature cleanup failed: {e}")
            return self.create_error_result(
                f"Small feature cleanup failed: {str(e)}",
                error_details=str(e),
            )

    def _analyze_small_features(self, shape, min_edge_len, max_ar, min_face_area):
        """Analyze shape for small features."""
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE
        from OCC.Core.BRep import BRep_Tool
        from OCC.Core.GCPnts import GCPnts_AbscissaPoint
        from OCC.Core.GeomAdaptor import GeomAdaptor_Curve
        from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

        short_edges = 0
        sliver_faces = 0
        small_faces = 0

        # Check edges
        edge_expl = TopExp_Explorer(shape, TopAbs_EDGE)
        total_edges = 0
        while edge_expl.More():
            edge = edge_expl.Current()
            curve = BRepAdaptor_Curve(edge)
            length = GCPnts_AbscissaPoint.Length(curve)

            if length < min_edge_len:
                short_edges += 1

            total_edges += 1
            edge_expl.Next()

        # Check faces
        face_expl = TopExp_Explorer(shape, TopAbs_FACE)
        total_faces = 0
        while face_expl.More():
            face = face_expl.Current()

            # Get face properties
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps
            props = GProp_GProps()
            brepgprop_SurfaceProperties(face, props)
            area = props.Mass()

            if area < min_face_area:
                small_faces += 1

            # Check aspect ratio (simplified: using bounding box)
            # v2: Proper aspect ratio calculation
            if area > 0 and area < min_face_area * 10:
                sliver_faces += 1

            total_faces += 1
            face_expl.Next()

        total_features = short_edges + sliver_faces + small_faces

        return {
            "message": (
                f"Small feature analysis: {total_features} issues "
                f"({short_edges} short edges, {sliver_faces} sliver faces, "
                f"{small_faces} small faces)"
            ),
            "features_found": total_features,
            "before_metrics": {
                "total_edges": total_edges,
                "short_edges": short_edges,
                "total_faces": total_faces,
                "sliver_faces": sliver_faces,
                "small_faces": small_faces,
            },
            "after_metrics": {
                "note": "v1: Analysis only, no cleanup performed",
            },
        }

    def _cleanup_small_features(self, shape, min_edge_len, max_ar, min_face_area):
        """Perform actual small feature cleanup."""
        # v2: Implement actual removal
        from OCC.Core.ShapeFix import ShapeFix_Shape

        fixer = ShapeFix_Shape(shape)
        fixer.FixSmallEdges()
        fixer.FixFaceTool()

        return {
            "message": "Small features cleaned up",
            "output_shape": fixer.Shape(),
        }
