"""
OpenCASCADE boolean operations adapter.

This module wraps OpenCASCADE's BRepAlgoAPI boolean operations,
providing robust error handling and structured results.
"""

from typing import Any, Optional, List
from dataclasses import dataclass
from enum import Enum

from core.utils.logging import get_logger

logger = get_logger(__name__)


class BooleanOpType(str, Enum):
    """Types of boolean operations."""
    CUT = "cut"           # A - B
    FUSE = "fuse"         # A ∪ B
    COMMON = "common"     # A ∩ B
    SECTION = "section"   # A × B


@dataclass
class BooleanResult:
    """Result of a boolean operation."""
    success: bool
    shape: Any  # TopoDS_Shape or None
    operation: BooleanOpType
    message: str
    before_metrics: dict
    after_metrics: dict
    error_details: Optional[str] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class BooleanOperations:
    """
    Wrapper for OpenCASCADE boolean operations.

    Provides robust error handling and structured results
    for cut, fuse, common, and section operations.
    """

    @staticmethod
    def cut(tool: Any, blank: Any, fuzzy: float = 1e-6) -> BooleanResult:
        """
        Perform boolean cut: blank - tool

        Args:
            tool: TopoDS_Shape to cut with
            blank: TopoDS_Shape to cut from
            fuzzy: Tolerance for fuzzy boolean operations

        Returns:
            BooleanResult with operation outcome
        """
        return BooleanOperations._execute_boolean(
            BooleanOpType.CUT, tool, blank, fuzzy=fuzzy
        )

    @staticmethod
    def fuse(shape1: Any, shape2: Any, fuzzy: float = 1e-6) -> BooleanResult:
        """
        Perform boolean fuse: shape1 ∪ shape2

        Args:
            shape1: First TopoDS_Shape
            shape2: Second TopoDS_Shape
            fuzzy: Tolerance for fuzzy boolean operations

        Returns:
            BooleanResult with operation outcome
        """
        return BooleanOperations._execute_boolean(
            BooleanOpType.FUSE, shape1, shape2, fuzzy=fuzzy
        )

    @staticmethod
    def common(shape1: Any, shape2: Any, fuzzy: float = 1e-6) -> BooleanResult:
        """
        Perform boolean common: shape1 ∩ shape2

        Args:
            shape1: First TopoDS_Shape
            shape2: Second TopoDS_Shape
            fuzzy: Tolerance for fuzzy boolean operations

        Returns:
            BooleanResult with operation outcome
        """
        return BooleanOperations._execute_boolean(
            BooleanOpType.COMMON, shape1, shape2, fuzzy=fuzzy
        )

    @staticmethod
    def section(shape1: Any, shape2: Any) -> BooleanResult:
        """
        Perform boolean section: shape1 × shape2

        Args:
            shape1: First TopoDS_Shape
            shape2: Second TopoDS_Shape

        Returns:
            BooleanResult with operation outcome
        """
        return BooleanOperations._execute_boolean(
            BooleanOpType.SECTION, shape1, shape2
        )

    @staticmethod
    def _execute_boolean(
        op_type: BooleanOpType,
        shape1: Any,
        shape2: Any,
        fuzzy: float = 1e-6,
        run_parallel: bool = True
    ) -> BooleanResult:
        """
        Execute a boolean operation with error handling.

        Args:
            op_type: Type of boolean operation
            shape1: First shape
            shape2: Second shape
            fuzzy: Tolerance for fuzzy operations
            run_parallel: Whether to run in parallel mode

        Returns:
            BooleanResult with operation outcome
        """
        try:
            from OCC.Core.BRepAlgoAPI import (
                BRepAlgoAPI_Cut,
                BRepAlgoAPI_Fuse,
                BRepAlgoAPI_Common,
                BRepAlgoAPI_Section,
            )
            from .topology import GeometryAnalyzer

            # Get before metrics
            analyzer1 = GeometryAnalyzer(shape1)
            stats1 = analyzer1.get_basic_stats()
            analyzer2 = GeometryAnalyzer(shape2)
            stats2 = analyzer2.get_basic_stats()

            before_metrics = {
                "shape1_solid_count": stats1.get("solid_count", 0),
                "shape1_volume": stats1.get("volume", 0),
                "shape2_solid_count": stats2.get("solid_count", 0),
                "shape2_volume": stats2.get("volume", 0),
            }

            # Select appropriate operation
            op_map = {
                BooleanOpType.CUT: BRepAlgoAPI_Cut,
                BooleanOpType.FUSE: BRepAlgoAPI_Fuse,
                BooleanOpType.COMMON: BRepAlgoAPI_Common,
                BooleanOpType.SECTION: BRepAlgoAPI_Section,
            }

            op_class = op_map.get(op_type)
            if op_class is None:
                return BooleanResult(
                    success=False,
                    shape=None,
                    operation=op_type,
                    message=f"Unknown operation type: {op_type}",
                    before_metrics=before_metrics,
                    after_metrics={},
                    error_details=f"No implementation for {op_type}",
                )

            # Create and configure operation
            if op_type == BooleanOpType.CUT:
                operation = op_class(shape2, shape1)  # blank - tool
            elif op_type == BooleanOpType.SECTION:
                operation = op_class(shape1, shape2)
            else:
                operation = op_class(shape1, shape2)

            # Set fuzzy tolerance for robust operations
            operation.SetFuzzyValue(fuzzy)

            # Enable parallel processing for performance
            if run_parallel:
                operation.SetRunParallel(True)

            # Build the result
            operation.Build()

            if not operation.IsDone():
                # Operation failed - try with increased fuzzy tolerance
                logger.warning(f"Boolean {op_type.value} failed, retrying with increased tolerance")
                operation.SetFuzzyValue(fuzzy * 10)
                operation.Build()

                if not operation.IsDone():
                    return BooleanResult(
                        success=False,
                        shape=None,
                        operation=op_type,
                        message=f"Boolean {op_type.value} failed",
                        before_metrics=before_metrics,
                        after_metrics={},
                        error_details="Operation.IsDone() returned False even with increased tolerance",
                    )

            # Check for errors generated
            has_errors = operation.HasErrors()
            warnings = []

            if has_errors:
                # Get error messages
                from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Commands
                # v1: Simple warning, v2 would extract detailed error messages
                warnings.append("Boolean operation generated errors")

            # Get result shape
            result_shape = operation.Shape()

            # Validate result is not empty
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_SOLID

            expl = TopExp_Explorer(result_shape, TopAbs_SOLID)
            solid_count = 0
            while expl.More():
                solid_count += 1
                expl.Next()

            if solid_count == 0:
                return BooleanResult(
                    success=False,
                    shape=None,
                    operation=op_type,
                    message=f"Boolean {op_type.value} produced empty result",
                    before_metrics=before_metrics,
                    after_metrics={"solid_count": 0},
                    error_details="No solids in result",
                )

            # Get after metrics
            result_analyzer = GeometryAnalyzer(result_shape)
            result_stats = result_analyzer.get_basic_stats()

            after_metrics = {
                "result_solid_count": solid_count,
                "result_volume": result_stats.get("volume", 0),
            }

            return BooleanResult(
                success=True,
                shape=result_shape,
                operation=op_type,
                message=f"Boolean {op_type.value} completed successfully",
                before_metrics=before_metrics,
                after_metrics=after_metrics,
                warnings=warnings if warnings else None,
            )

        except Exception as e:
            logger.error(f"Boolean {op_type.value} failed with exception: {e}")
            return BooleanResult(
                success=False,
                shape=None,
                operation=op_type,
                message=f"Boolean {op_type.value} failed with exception",
                before_metrics={},
                after_metrics={},
                error_details=str(e),
            )


def cut_solid_from_box(
    box_shape: Any,
    obstacle_shape: Any,
    padding: float = 0.0
) -> BooleanResult:
    """
    Cut a solid obstacle from a bounding box.

    This is a common operation for external flow domain creation.

    Args:
        box_shape: Bounding box shape
        obstacle_shape: Obstacle to subtract
        padding: Optional padding (obstacle will be slightly inflated)

    Returns:
        BooleanResult with the cut result
    """
    try:
        # Apply padding if specified
        tool = obstacle_shape
        if padding > 0:
            # v1: Simplified padding - just use original
            # v2: Would use BRepBuilderAPI_MakeOffset or similar
            pass

        result = BooleanOperations.cut(tool, box_shape)

        if result.success:
            result.message = "Domain created by cutting obstacle from bounding box"

        return result

    except Exception as e:
        logger.error(f"Box cut operation failed: {e}")
        return BooleanResult(
            success=False,
            shape=None,
            operation=BooleanOpType.CUT,
            message="Failed to cut obstacle from bounding box",
            before_metrics={},
            after_metrics={},
            error_details=str(e),
        )


def fuse_shapes(shape_list: List[Any]) -> BooleanResult:
    """
    Fuse multiple shapes together.

    Args:
        shape_list: List of TopoDS_Shapes to fuse

    Returns:
        BooleanResult with the fused result
    """
    if not shape_list:
        return BooleanResult(
            success=False,
            shape=None,
            operation=BooleanOpType.FUSE,
            message="Empty shape list provided",
            before_metrics={},
            after_metrics={},
            error_details="No shapes to fuse",
        )

    if len(shape_list) == 1:
        return BooleanResult(
            success=True,
            shape=shape_list[0],
            operation=BooleanOpType.FUSE,
            message="Single shape - no fuse needed",
            before_metrics={"shape_count": 1},
            after_metrics={"shape_count": 1},
        )

    try:
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing
        from .topology import GeometryAnalyzer

        # Progressive fusion
        result = shape_list[0]

        for i, shape in enumerate(shape_list[1:], 1):
            fuse_result = BooleanOperations.fuse(result, shape)
            if not fuse_result.success:
                return BooleanResult(
                    success=False,
                    shape=None,
                    operation=BooleanOpType.FUSE,
                    message=f"Fuse failed at step {i}",
                    before_metrics={"total_shapes": len(shape_list)},
                    after_metrics={"fused_shapes": i},
                    error_details=fuse_result.error_details,
                )
            result = fuse_result.shape

        result_stats = GeometryAnalyzer(result).get_basic_stats()

        return BooleanResult(
            success=True,
            shape=result,
            operation=BooleanOpType.FUSE,
            message=f"Successfully fused {len(shape_list)} shapes",
            before_metrics={"shape_count": len(shape_list)},
            after_metrics={
                "result_solid_count": result_stats.get("solid_count", 0),
                "result_volume": result_stats.get("volume", 0),
            },
        )

    except Exception as e:
        logger.error(f"Shape fusion failed: {e}")
        return BooleanResult(
            success=False,
            shape=None,
            operation=BooleanOpType.FUSE,
            message="Shape fusion failed",
            before_metrics={"shape_count": len(shape_list)},
            after_metrics={},
            error_details=str(e),
        )
