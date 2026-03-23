"""
Tolerance repair healing action.

This action fixes tolerance issues in geometry by
recomputing problematic tolerances.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class ToleranceRepairAction(BaseHealingAction):
    """
    Healing action for tolerance issues.

    Detects and fixes tolerance problems such as:
    - Inconsistent tolerances across connected edges
    - Tolerances that are too large/small
    - Tolerance-related validation failures
    """

    action_type = HealingActionType.TOLERANCE_REPAIR
    name = "Tolerance Repair"
    description = "Fixes tolerance issues in geometry"
    supported_issue_types = ["tolerance_mismatch", "invalid_tolerance", "gap_edges"]

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the tolerance repair action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with execution details
        """
        try:
            from OCC.Core.ShapeFix import ShapeFix_Shape
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for tolerance repair",
            )

        self._start_timer()

        # Get configuration
        max_tolerance = self._get_config_value("max_tolerance", 1e-4)
        min_tolerance = self._get_config_value("min_tolerance", 1e-7)
        analyze_mode = self._get_config_value("analyze_mode", True)

        try:
            if analyze_mode:
                # v1: Analysis mode - detect tolerance issues
                result = self._analyze_tolerances(
                    context.shape, max_tolerance, min_tolerance
                )
            else:
                # v2: Perform actual tolerance repair
                result = self._repair_tolerances(
                    context.shape, max_tolerance, min_tolerance
                )

            return self.create_success_result(
                result["message"],
                affected_count=result.get("issues_found", 0),
                before_metrics=result.get("before_metrics"),
                after_metrics=result.get("after_metrics"),
                output_shape=result.get("output_shape"),
            )

        except Exception as e:
            logger.error(f"Tolerance repair failed: {e}")
            return self.create_error_result(
                f"Tolerance repair failed: {str(e)}",
                error_details=str(e),
            )

    def _analyze_tolerances(self, shape, max_tol, min_tol):
        """Analyze shape for tolerance issues."""
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
        from OCC.Core.BRep import BRep_Tool
        from ...adapters.occ.topology import GeometryAnalyzer

        issues_found = 0
        max_tolerance_found = 0.0
        min_tolerance_found = float('inf')

        # Check edge tolerances
        edge_expl = TopExp_Explorer(shape, TopAbs_EDGE)
        edge_count = 0
        while edge_expl.More():
            edge = edge_expl.Current()
            tolerance = BRep_Tool.Tolerance(edge)
            max_tolerance_found = max(max_tolerance_found, tolerance)
            min_tolerance_found = min(min_tolerance_found, tolerance)

            if tolerance > max_tol or tolerance < min_tol:
                issues_found += 1

            edge_count += 1
            edge_expl.Next()

        # Check vertex tolerances
        vert_expl = TopExp_Explorer(shape, TopAbs_VERTEX)
        vert_count = 0
        while vert_expl.More():
            vertex = vert_expl.Current()
            tolerance = BRep_Tool.Tolerance(vertex)
            max_tolerance_found = max(max_tolerance_found, tolerance)
            if min_tolerance_found != float('inf'):
                min_tolerance_found = min(min_tolerance_found, tolerance)

            if tolerance > max_tol or tolerance < min_tol:
                issues_found += 1

            vert_count += 1
            vert_expl.Next()

        return {
            "message": (
                f"Tolerance analysis: {issues_found} issues found "
                f"(range: {min_tolerance_found:.2e} - {max_tolerance_found:.2e})"
            ),
            "issues_found": issues_found,
            "before_metrics": {
                "edge_count": edge_count,
                "vertex_count": vert_count,
                "max_tolerance": max_tolerance_found,
                "min_tolerance": min_tolerance_found if min_tolerance_found != float('inf') else 0,
            },
            "after_metrics": {
                "note": "v1: Analysis only, no repairs performed",
            },
        }

    def _repair_tolerances(self, shape, max_tol, min_tol):
        """Perform actual tolerance repair."""
        from OCC.Core.ShapeFix import ShapeFix_Shape

        fixer = ShapeFix_Shape(shape)
        fixer.SetPrecision(max_tol)
        fixer.SetMinTolerance(min_tol)
        fixer.Perform()

        repaired_shape = fixer.Shape()

        return {
            "message": "Tolerances repaired",
            "output_shape": repaired_shape,
        }
