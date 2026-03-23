"""
Residual recheck healing action.

This action re-runs quality analysis after healing
to determine residual issues and readiness for domain building.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class ResidualRecheckAction(BaseHealingAction):
    """
    Residual quality recheck after healing.

    This is a meta-action that:
    1. Runs quality analysis on the healed geometry
    2. Compares with pre-healing state
    3. Determines readiness for domain building
    4. Lists any residual blocking issues

    This should be run after all other healing actions.
    """

    action_type = HealingActionType.RESIDUAL_RECHECK
    name = "Residual Recheck"
    description = "Rechecks quality after healing to assess readiness"
    supported_issue_types = []  # Meta-action, runs on any geometry

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the residual recheck action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with readiness assessment
        """
        try:
            from OCC.Core.BRepCheck import BRepCheck_Analyzer
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for quality recheck",
            )

        self._start_timer()

        # Get configuration
        readiness_threshold = self._get_config_value("readiness_threshold", 0.8)

        try:
            result = self._perform_recheck(context.shape, readiness_threshold)

            return self.create_success_result(
                result["message"],
                affected_count=0,
                before_metrics=result.get("before_metrics"),
                after_metrics=result.get("after_metrics"),
                output_shape=context.shape,  # No modification
            )

        except Exception as e:
            logger.error(f"Residual recheck failed: {e}")
            return self.create_error_result(
                f"Residual recheck failed: {str(e)}",
                error_details=str(e),
            )

    def _perform_recheck(self, shape, threshold):
        """Perform residual quality check."""
        from OCC.Core.BRepCheck import BRepCheck_Analyzer
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_EDGE
        from ...adapters.occ.topology import GeometryAnalyzer

        # Validity check
        validator = BRepCheck_Analyzer(shape)
        is_valid = validator.IsValid()

        # Topological analysis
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

        # Detailed geometry analysis
        geo_analyzer = GeometryAnalyzer(shape)
        stats = geo_analyzer.get_basic_stats()

        # Determine readiness
        blocking_failures = []
        readiness_score = 1.0

        if not is_valid:
            blocking_failures.append("Geometry is not valid")
            readiness_score -= 0.3

        if solid_count == 0:
            blocking_failures.append("No solids found")
            readiness_score -= 0.3

        if face_count < 4:
            blocking_failures.append("Insufficient faces for valid solid")
            readiness_score -= 0.2

        # Check for serious issues
        issues = stats.get("issues", [])
        if issues:
            blocking_failures.extend([str(i) for i in issues[:3]])
            readiness_score -= min(len(issues) * 0.1, 0.2)

        readiness_score = max(0.0, readiness_score)
        is_ready = readiness_score >= threshold

        return {
            "message": (
                f"Residual recheck: Readiness = {readiness_score:.1%}. "
                f"{'Ready for domain building' if is_ready else 'Not ready'}"
            ),
            "before_metrics": {
                "is_valid": is_valid,
                "solid_count": solid_count,
                "face_count": face_count,
                "edge_count": edge_count,
                "readiness_score": readiness_score,
            },
            "after_metrics": {
                "is_ready": is_ready,
                "blocking_failures": blocking_failures,
            },
        }
