"""
Remove duplicate shapes healing action.

This action detects and removes duplicate geometric entities.
"""

from typing import Optional
from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType
from ...adapters.occ.loader import load_shape
from ...adapters.occ.topology import GeometryAnalyzer
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


class RemoveDuplicatesAction(BaseHealingAction):
    """
    Healing action for removing duplicate shapes.

    Detects solids with nearly identical volume and position,
    and removes duplicates while keeping one representative.
    """

    action_type = HealingActionType.REMOVE_DUPLICATES
    name = "Remove Duplicates"
    description = "Removes duplicate geometric entities"
    supported_issue_types = ["duplicate_shape", "overlapping_solid"]

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the duplicate removal action.

        Args:
            context: Healing context

        Returns:
            HealingActionResult with execution details
        """
        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_SOLID
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Copy
            from OCC.Core.TopoDS import TopoDS_Shape
        except ImportError:
            return self.create_error_result(
                "OpenCASCADE not available",
                error_details="pythonocc-core is required for duplicate removal",
            )

        self._start_timer()

        # Get configuration
        volume_tolerance = self._get_config_value("volume_tolerance", 0.01)
        position_tolerance = self._get_config_value("position_tolerance", 1e-6)

        try:
            # Extract all solids from the shape
            solids = self._extract_solids(context.shape)
            if len(solids) < 2:
                return self.create_success_result(
                    "No duplicates to remove (less than 2 solids)",
                    affected_count=0,
                )

            # Get before metrics
            before_metrics = {"solid_count": len(solids)}

            # Find and remove duplicates
            duplicates_to_remove, kept_solids = self._find_duplicates(
                solids, volume_tolerance, position_tolerance
            )

            if not duplicates_to_remove:
                return self.create_success_result(
                    "No duplicates found",
                    affected_count=0,
                    before_metrics=before_metrics,
                )

            # Build new shape without duplicates
            new_shape = self._build_shape_without_duplicates(
                context.shape, kept_solids
            )

            # Get after metrics
            after_metrics = {"solid_count": len(kept_solids)}

            return self.create_success_result(
                f"Removed {len(duplicates_to_remove)} duplicate(s)",
                affected_count=len(duplicates_to_remove),
                before_metrics=before_metrics,
                after_metrics=after_metrics,
                output_shape=new_shape,
            )

        except Exception as e:
            logger.error(f"Duplicate removal failed: {e}")
            return self.create_error_result(
                f"Duplicate removal failed: {str(e)}",
                error_details=str(e),
            )

    def _extract_solids(self, shape) -> list:
        """Extract all solids from the shape."""
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID

        solids = []
        expl = TopExp_Explorer(shape, TopAbs_SOLID)

        while expl.More():
            solid = expl.Current()
            solids.append(solid)
            expl.Next()

        return solids

    def _find_duplicates(self, solids, volume_tol, pos_tol):
        """
        Find duplicates based on volume and position.

        Returns:
            Tuple of (list of indices to remove, list of indices to keep)
        """
        to_remove = []
        to_keep = []

        processed = set()

        for i, solid1 in enumerate(solids):
            if i in processed:
                continue

            # Mark this solid as kept
            to_keep.append(i)
            processed.add(i)

            # Check for duplicates
            analyzer1 = GeometryAnalyzer(solid1)
            stats1 = analyzer1.get_basic_stats()

            vol1 = stats1.get("volume", 0)
            loc1 = stats1.get("bounding_box", {}).get("min", (0, 0, 0))

            for j in range(i + 1, len(solids)):
                if j in processed:
                    continue

                analyzer2 = GeometryAnalyzer(solids[j])
                stats2 = analyzer2.get_basic_stats()

                vol2 = stats2.get("volume", 0)
                loc2 = stats2.get("bounding_box", {}).get("min", (0, 0, 0))

                # Check volume similarity
                if abs(vol1) > 0 and abs(vol2) > 0:
                    vol_diff = abs(vol1 - vol2) / max(abs(vol1), abs(vol2))
                else:
                    vol_diff = 0 if vol1 == vol2 else 1.0

                # Check position similarity
                pos_diff = (
                    ((loc1[0] - loc2[0])**2 +
                     (loc1[1] - loc2[1])**2 +
                     (loc1[2] - loc2[2])**2)**0.5
                )

                if vol_diff < volume_tol and pos_diff < pos_tol:
                    to_remove.append(j)
                    processed.add(j)

        return to_remove, to_keep

    def _build_shape_without_duplicates(self, original_shape, kept_indices):
        """Build a new shape excluding duplicates."""
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Copy
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID

        # Extract all solids
        all_solids = []
        expl = TopExp_Explorer(original_shape, TopAbs_SOLID)

        while expl.More():
            all_solids.append(expl.Current())
            expl.Next()

        # Create builder
        builder = BRepBuilderAPI_Copy()

        # Add only kept solids
        for idx in kept_indices:
            if 0 <= idx < len(all_solids):
                builder.Add(all_solids[idx])

        return builder.Shape()

    def _get_distance(p1, p2):
        """Calculate Euclidean distance between two points."""
        import math
        return math.sqrt(
            (p1[0] - p2[0])**2 +
            (p1[1] - p2[1])**2 +
            (p1[2] - p2[2])**2
        )


# Register the action
from ..schemas import HealingActionType
HealingActionType.REMOVE_DUPLICATES = HealingActionType.REMOVE_DUPLICATES  # Ensure enum exists
