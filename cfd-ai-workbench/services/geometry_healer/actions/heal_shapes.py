"""
Heal shapes healing action.

This is a comprehensive healing action that applies
multiple shape healing operations.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class HealShapesAction(BaseHealingAction):
    """
    Comprehensive shape healing action.

    Applies a sequence of healing operations:
    - Fix orientation
    - Fix closedness
    - Fix degenerated edges
    - Fix self-intersection

    Uses OpenCASCADE's ShapeHealing component.
    """

    action_type = HealingActionType.HEAL_SHAPES
    name = "Heal Shapes"
    description = "Comprehensive shape healing using ShapeHealing"
    supported_issue_types = [
        "orientation_issue",
        "non_closed",
        "degenerated",
        "self_intersection",
        "invalid_shape",
    ]

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the shape healing action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with execution details
        """
        try:
            from OCC.Core.ShapeFix import ShapeFix_Shape
            from OCC.Core.ShapeAnalysis import ShapeAnalysis_CheckSmallFace
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for shape healing",
            )

        self._start_timer()

        # Get configuration
        fix_orientation = self._get_config_value("fix_orientation", True)
        fix_closed = self._get_config_value("fix_closed", True)
        fix_degenerated = self._get_config_value("fix_degenerated", True)
        fix_self_intersection = self._get_config_value("fix_self_intersection", True)
        analyze_mode = self._get_config_value("analyze_mode", True)

        try:
            if analyze_mode:
                # v1: Analysis mode
                result = self._analyze_shape(context.shape)
            else:
                # v2: Perform actual healing
                result = self._heal_shape(
                    context.shape,
                    fix_orientation,
                    fix_closed,
                    fix_degenerated,
                    fix_self_intersection,
                )

            return self.create_success_result(
                result["message"],
                affected_count=result.get("issues_fixed", 0),
                before_metrics=result.get("before_metrics"),
                after_metrics=result.get("after_metrics"),
                output_shape=result.get("output_shape"),
            )

        except Exception as e:
            logger.error(f"Shape healing failed: {e}")
            return self.create_error_result(
                f"Shape healing failed: {str(e)}",
                error_details=str(e),
            )

    def _analyze_shape(self, shape):
        """Analyze shape for healing opportunities."""
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE
        from OCC.Core.BRepCheck import BRepCheck_Analyzer
        from OCC.Core.BRepCheck import BRepCheck_Status
        from ...adapters.occ.topology import GeometryAnalyzer

        issues = []

        # Check validity
        analyzer = BRepCheck_Analyzer(shape)
        is_valid = analyzer.IsValid()

        # Count topological entities
        solid_count = 0
        face_count = 0
        edge_count = 0

        expl = TopExp_Explorer(shape, TopAbs_SOLID)
        while expl.More():
            solid_count += 1
            expl.Next()

        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_FACE
        expl = TopExp_Explorer(shape, TopAbs_FACE)
        while expl.More():
            face_count += 1
            expl.Next()

        expl = TopExp_Explorer(shape, TopAbs_EDGE)
        while expl.More():
            edge_count += 1
            expl.Next()

        # Analyze geometry
        geo_analyzer = GeometryAnalyzer(shape)
        stats = analyzer.get_basic_stats() if hasattr(analyzer, 'get_basic_stats') else {}

        if not is_valid:
            issues.append("Shape is not valid")

        return {
            "message": f"Shape analysis: {len(issues)} issues found",
            "issues_fixed": len(issues),
            "before_metrics": {
                "is_valid": is_valid,
                "solid_count": solid_count,
                "face_count": face_count,
                "edge_count": edge_count,
                "issues": issues,
            },
            "after_metrics": {
                "note": "v1: Analysis only, no healing performed",
            },
        }

    def _heal_shape(self, shape, fix_orient, fix_close, fix_degen, fix_self_inter):
        """Perform actual shape healing."""
        from OCC.Core.ShapeFix import ShapeFix_Shape

        fixer = ShapeFix_Shape(shape)

        if fix_orient:
            fixer.FixOrientationTool()

        if fix_close:
            fixer.FixClosedTool()

        if fix_degen:
            fixer.FixDegeneratedTool()

        if fix_self_inter:
            fixer.FixSelfIntersectionTool()

        fixer.Perform()
        healed_shape = fixer.Shape()

        return {
            "message": "Shape healing applied",
            "output_shape": healed_shape,
        }
