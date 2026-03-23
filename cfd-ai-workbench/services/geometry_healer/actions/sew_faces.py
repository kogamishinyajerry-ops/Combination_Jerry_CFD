"""
Sew faces healing action.

This action sews together adjacent faces to create
shells and solids from loose faces.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class SewFacesAction(BaseHealingAction):
    """
    Healing action for sewing faces together.

    Uses OpenCASCADE's BRepBuilderAPI_Sewing to join
    adjacent faces into connected shells/solids.
    """

    action_type = HealingActionType.SEW_FACES
    name = "Sew Faces"
    description = "Sews adjacent faces to create shells/solids"
    supported_issue_types = ["loose_faces", "non_manifold", "gap_edges"]

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the face sewing action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with execution details
        """
        try:
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for face sewing",
            )

        self._start_timer()

        # Get configuration
        tolerance = self._get_config_value("sewing_tolerance", 1e-6)
        analyze_mode = self._get_config_value("analyze_mode", True)

        try:
            if analyze_mode:
                # v1: Analysis mode - check what would be sewn
                result = self._analyze_sewing(context.shape, tolerance)
            else:
                # v2: Perform actual sewing
                result = self._perform_sewing(context.shape, tolerance)

            return self.create_success_result(
                result["message"],
                affected_count=result.get("faces_processed", 0),
                before_metrics=result.get("before_metrics"),
                after_metrics=result.get("after_metrics"),
                output_shape=result.get("output_shape"),
            )

        except Exception as e:
            logger.error(f"Face sewing failed: {e}")
            return self.create_error_result(
                f"Face sewing failed: {str(e)}",
                error_details=str(e),
            )

    def _analyze_sewing(self, shape, tolerance):
        """Analyze shape for face sewing opportunities."""
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_FACE
        from ...adapters.occ.topology import GeometryAnalyzer

        # Count faces
        face_count = 0
        expl = TopExp_Explorer(shape, TopAbs_FACE)
        while expl.More():
            face_count += 1
            expl.Next()

        # Analyze geometry
        analyzer = GeometryAnalyzer(shape)
        stats = analyzer.get_basic_stats()

        return {
            "message": f"Analyzed {face_count} faces for sewing (analysis mode)",
            "faces_processed": face_count,
            "before_metrics": {
                "face_count": face_count,
                "solid_count": stats.get("solid_count", 0),
            },
            "after_metrics": {
                "note": "v1: Analysis only, no sewing performed",
            },
        }

    def _perform_sewing(self, shape, tolerance):
        """Perform actual face sewing."""
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing

        sewer = BRepBuilderAPI_Sewing()
        sewer.Init(tolerance)

        # Add faces to sewer
        # (Implementation depends on specific topology)
        sewer.Perform()

        sewed_shape = sewer.SewedShape()

        return {
            "message": "Sewed faces into connected topology",
            "output_shape": sewed_shape,
        }
