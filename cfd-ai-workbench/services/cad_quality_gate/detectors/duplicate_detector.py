"""
Duplicate shapes / overlapping solids detector.

Detects:
- Duplicate solids (identical geometry)
- Overlapping solids (spatial overlap)
- Intersecting solids

Duplicate geometry wastes computational resources and can
cause confusion in meshing and boundary condition assignment.
"""

from typing import Optional, Any, List, Tuple
import math

from .base import (
    BaseDetector,
    DetectorContext,
    DetectorMetadata,
    DetectionError,
)
from .registry import register_detector
from ..schemas import IssueType, IssueSeverity, ElementType


class DuplicateDetector(BaseDetector):
    """
    Detector for duplicate and overlapping shapes.

    Uses spatial comparison to identify:
    - Exact duplicates (same volume, same position)
    - Overlapping solids (intersection exists)
    """

    metadata = DetectorMetadata(
        name="duplicate_detector",
        version="1.0.0",
        description="Detects duplicate and overlapping solids",
        supported_input_types=["STEP", "IGES", "BREP"],
        author="CFD-AI Team",
    )

    def detect(self, context: DetectorContext) -> List:
        """Detect duplicate and overlapping shapes."""
        issues = []
        shape = context.shape

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_SOLID
            from OCC.Core.BRep import BRep_Tool
            from OCC.Core.BRepBndLib import brepbndlib_Add
            from OCC.Core.Bnd import Bnd_Box
            from OCC.Core.BRepBndLib import brepbndlib_AddOptimal
        except ImportError:
            return [
                self.create_issue(
                    issue_type=IssueType.DUPLICATE_SHAPE.value,
                    severity=IssueSeverity.FATAL.value,
                    message="OpenCASCADE not available - cannot detect duplicates",
                    recommendation="Install pythonocc-core to enable geometry checking",
                )
            ]

        try:
            # Extract all solids
            solids = self._extract_solids(shape)

            if len(solids) < 2:
                # No duplicates possible with less than 2 solids
                return []

            # Check for duplicates
            duplicates = self._find_duplicates(solids)
            for idx, (solid1, solid2, similarity) in enumerate(duplicates):
                issues.append(self._create_duplicate_issue(
                    idx, solid1, solid2, similarity
                ))

            # Check for overlaps
            overlaps = self._find_overlaps(solids)
            for idx, (solid1, solid2, overlap_ratio) in enumerate(overlaps):
                issues.append(self._create_overlap_issue(
                    idx + len(duplicates), solid1, solid2, overlap_ratio
                ))

            self._raw_output = {
                "total_solids": len(solids),
                "duplicate_count": len(duplicates),
                "overlap_count": len(overlaps),
            }

        except Exception as e:
            raise DetectionError(
                f"Failed to detect duplicates: {str(e)}",
                self.metadata.name,
            ) from e

        return issues

    def _extract_solids(self, shape) -> List:
        """
        Extract all solid shapes from the input.

        Args:
            shape: Input shape

        Returns:
            List of (index, solid, properties) tuples
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID
        from OCC.Core.BRepGProp import brepgprop_VolumeProperties
        from OCC.Core.GProp import GProp_GProps

        solids = []
        expl = TopExp_Explorer(shape, TopAbs_SOLID)
        idx = 0

        while expl.More():
            solid = expl.Current()

            # Get properties
            props = GProp_GProps()
            brepgprop_VolumeProperties(solid, props)

            volume = props.Mass()
            centre = props.CentreOfMass()
            location = (centre.X(), centre.Y(), centre.Z())

            # Get bounding box
            bbox = self._get_bounding_box(solid)

            solids.append({
                "index": idx,
                "shape": solid,
                "volume": volume,
                "location": location,
                "bbox": bbox,
            })
            idx += 1
            expl.Next()

        return solids

    def _get_bounding_box(self, shape) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
        """Get bounding box of a shape."""
        from OCC.Core.Bnd import Bnd_Box
        from OCC.Core.BRepBndLib import brepbndlib_Add

        bbox = Bnd_Box()
        brepbndlib_Add(shape, bbox, True)

        xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
        return ((xmin, ymin, zmin), (xmax, ymax, zmax))

    def _find_duplicates(self, solids: List) -> List:
        """
        Find duplicate solids.

        Duplicates are defined as having:
        - Nearly equal volume
        - Nearly equal bounding box
        - Nearly equal center of mass

        Args:
            solids: List of solid properties

        Returns:
            List of (solid1, solid2, similarity) tuples
        """
        volume_tolerance = self.get_threshold("volume_tolerance", 0.01)
        position_tolerance = self.get_threshold("position_tolerance", 1e-6)

        duplicates = []

        for i, s1 in enumerate(solids):
            for s2 in solids[i+1:]:
                # Check volume similarity
                vol_diff = abs(s1["volume"] - s2["volume"])
                avg_vol = (abs(s1["volume"]) + abs(s2["volume"])) / 2

                if avg_vol > 0:
                    vol_ratio = vol_diff / avg_vol
                else:
                    vol_ratio = 0 if vol_diff == 0 else 1.0

                if vol_ratio > volume_tolerance:
                    continue

                # Check position similarity
                pos_diff = self._distance(s1["location"], s2["location"])

                if pos_diff > position_tolerance:
                    continue

                # Check bounding box similarity
                bbox1_size = self._bbox_size(s1["bbox"])
                bbox2_size = self._bbox_size(s2["bbox"])

                size_diff = abs(bbox1_size - bbox2_size)
                avg_size = (bbox1_size + bbox2_size) / 2

                if avg_size > 0 and size_diff / avg_size > volume_tolerance:
                    continue

                # Considered duplicate
                similarity = {
                    "volume_ratio": vol_ratio,
                    "position_diff": pos_diff,
                    "size_diff": size_diff / avg_size if avg_size > 0 else 0,
                }

                duplicates.append((s1, s2, similarity))

        return duplicates

    def _find_overlaps(self, solids: List) -> List:
        """
        Find overlapping solids.

        Overlap is determined by checking if bounding boxes intersect
        significantly.

        Args:
            solids: List of solid properties

        Returns:
            List of (solid1, solid2, overlap_ratio) tuples
        """
        overlaps = []
        bbox_tolerance = self.get_threshold("bbox_tolerance", 0.1)

        for i, s1 in enumerate(solids):
            for s2 in solids[i+1:]:
                overlap = self._check_bbox_overlap(s1["bbox"], s2["bbox"])

                if overlap is None:
                    continue

                # Calculate overlap ratio
                bbox1_vol = self._bbox_volume(s1["bbox"])
                bbox2_vol = self._bbox_volume(s2["bbox"])

                if bbox1_vol > 0 and bbox2_vol > 0:
                    overlap_ratio = overlap / min(bbox1_vol, bbox2_vol)

                    if overlap_ratio > bbox_tolerance:
                        overlaps.append((s1, s2, overlap_ratio))

        return overlaps

    def _check_bbox_overlap(
        self,
        bbox1: Tuple[Tuple, Tuple],
        bbox2: Tuple[Tuple, Tuple]
    ) -> Optional[float]:
        """
        Check if two bounding boxes overlap.

        Returns:
            Overlap volume or None if no overlap
        """
        (xmin1, ymin1, zmin1), (xmax1, ymax1, zmax1) = bbox1
        (xmin2, ymin2, zmin2), (xmax2, ymax2, zmax2) = bbox2

        # Check for overlap
        if (xmax1 < xmin2 or xmax2 < xmin1 or
            ymax1 < ymin2 or ymax2 < ymin1 or
            zmax1 < zmin2 or zmax2 < zmin1):
            return None

        # Calculate overlap volume
        overlap_xmin = max(xmin1, xmin2)
        overlap_ymin = max(ymin1, ymin2)
        overlap_zmin = max(zmin1, zmin2)
        overlap_xmax = min(xmax1, xmax2)
        overlap_ymax = min(ymax1, ymax2)
        overlap_zmax = min(zmax1, zmax2)

        overlap_vol = (
            (overlap_xmax - overlap_xmin) *
            (overlap_ymax - overlap_ymin) *
            (overlap_zmax - overlap_zmin)
        )

        return max(0, overlap_vol)

    def _bbox_size(self, bbox: Tuple[Tuple, Tuple]) -> float:
        """Get the size (diagonal) of a bounding box."""
        (xmin, ymin, zmin), (xmax, ymax, zmax) = bbox
        return math.sqrt(
            (xmax - xmin)**2 +
            (ymax - ymin)**2 +
            (zmax - zmin)**2
        )

    def _bbox_volume(self, bbox: Tuple[Tuple, Tuple]) -> float:
        """Get the volume of a bounding box."""
        (xmin, ymin, zmin), (xmax, ymax, zmax) = bbox
        return (xmax - xmin) * (ymax - ymin) * (zmax - zmin)

    def _distance(self, p1: Tuple, p2: Tuple) -> float:
        """Calculate distance between two points."""
        return math.sqrt(
            (p1[0] - p2[0])**2 +
            (p1[1] - p2[1])**2 +
            (p1[2] - p2[2])**2
        )

    def _create_duplicate_issue(
        self, index: int, solid1: dict, solid2: dict, similarity: dict
    ) -> Any:
        """Create an issue for duplicate solids."""
        from ..schemas import TopologicalRef, PairRef

        return self.create_issue(
            issue_type=IssueType.DUPLICATE_SHAPE.value,
            severity=IssueSeverity.WARNING.value,
            message=(
                f"Solid {solid1['index']} appears to duplicate solid {solid2['index']} "
                f"(volume ratio: {similarity['volume_ratio']:.2%})"
            ),
            recommendation="Remove duplicate solids to avoid confusion in meshing",
            pair_ref=PairRef(
                element1=TopologicalRef(
                    element_type=ElementType.SOLID,
                    index=solid1["index"],
                    location=solid1["location"],
                    metrics={"volume": solid1["volume"]},
                ),
                element2=TopologicalRef(
                    element_type=ElementType.SOLID,
                    index=solid2["index"],
                    location=solid2["location"],
                    metrics={"volume": solid2["volume"]},
                ),
                relationship="duplicate",
                distance=similarity["position_diff"],
                confidence=1.0 - similarity["volume_ratio"],
            ),
            metrics=similarity,
        )

    def _create_overlap_issue(
        self, index: int, solid1: dict, solid2: dict, overlap_ratio: float
    ) -> Any:
        """Create an issue for overlapping solids."""
        from ..schemas import TopologicalRef, PairRef

        severity = IssueSeverity.WARNING
        if overlap_ratio > 0.5:
            severity = IssueSeverity.ERROR

        return self.create_issue(
            issue_type=IssueType.OVERLAPPING_SOLID.value,
            severity=severity.value,
            message=(
                f"Solid {solid1['index']} overlaps solid {solid2['index']} "
                f"(overlap ratio: {overlap_ratio:.2%})"
            ),
            recommendation="Review overlapping solids and remove or separate as needed",
            pair_ref=PairRef(
                element1=TopologicalRef(
                    element_type=ElementType.SOLID,
                    index=solid1["index"],
                    location=solid1["location"],
                ),
                element2=TopologicalRef(
                    element_type=ElementType.SOLID,
                    index=solid2["index"],
                    location=solid2["location"],
                ),
                relationship="overlap",
                distance=self._distance(solid1["location"], solid2["location"]),
            ),
            metrics={"overlap_ratio": overlap_ratio},
        )


# Register the detector
register_detector(DuplicateDetector)
