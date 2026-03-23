"""
OpenCASCADE domain extraction operations adapter.

This module provides domain extraction capabilities for CFD:
- External flow domain creation (bounding box - obstacles)
- Internal flow cavity detection
- Boundary face identification
"""

from typing import Any, Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum

from core.utils.logging import get_logger

logger = get_logger(__name__)


class DomainBuildError(str, Enum):
    """Types of domain building errors."""
    NO_SOLIDS = "no_solids"
    NO_CAVITIES = "no_cavities"
    CAVITY_TOO_LARGE = "cavity_too_large"
    CAVITY_TOO_SMALL = "cavity_too_small"
    TOO_MANY_OPENINGS = "too_many_openings"
    BOOLEAN_FAILED = "boolean_failed"
    INVALID_GEOMETRY = "invalid_geometry"


@dataclass
class DomainResult:
    """Result of domain building operation."""
    success: bool
    domain_shape: Any  # TopoDS_Shape or None
    build_mode: str
    message: str
    before_metrics: dict
    after_metrics: dict
    error_type: Optional[DomainBuildError] = None
    error_details: Optional[str] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


@dataclass
class BoundaryFace:
    """A boundary face identified for CFD BC assignment."""
    face_id: str
    face: Any  # TopoDS_Face
    area: float
    center: Tuple[float, float, float]
    normal: Tuple[float, float, float]
    is_planar: bool
    is_external: bool


class ExternalFlowBuilder:
    """
    Build external flow domains around obstacles.

    Strategy:
    1. Create bounding box around input geometry
    2. Apply user-specified expansion ratios
    3. Cut obstacle(s) from bounding box
    4. Identify boundary faces (inlet, outlet, walls)
    """

    def __init__(
        self,
        expansion_ratios: Tuple[float, float, float, float] = (2.0, 1.5, 1.5, 2.0),
        min_padding: float = 0.1,
        obstacle_inflation: float = 0.001,
    ):
        """
        Initialize external flow builder.

        Args:
            expansion_ratios: (x+, y-, z-, z+) expansion ratios
            min_padding: Minimum padding as ratio of bounding box
            obstacle_inflation: Slight inflation to prevent exact touching
        """
        self.expansion_ratios = expansion_ratios
        self.min_padding = min_padding
        self.obstacle_inflation = obstacle_inflation

    def build(self, obstacle_shape: Any) -> DomainResult:
        """
        Build external flow domain.

        Args:
            obstacle_shape: TopoDS_Shape representing obstacles

        Returns:
            DomainResult with domain shape and metadata
        """
        try:
            from .topology import GeometryAnalyzer
            from .booleans import cut_solid_from_box

            analyzer = GeometryAnalyzer(obstacle_shape)
            stats = analyzer.get_basic_stats()

            before_metrics = {
                "obstacle_solid_count": stats.get("solid_count", 0),
                "obstacle_volume": stats.get("volume", 0),
                "obstacle_bbox": stats.get("bounding_box", {}),
            }

            # Get bounding box
            bbox = stats.get("bounding_box", {})
            if not bbox:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="external_flow",
                    message="Could not determine bounding box",
                    before_metrics=before_metrics,
                    after_metrics={},
                    error_type=DomainBuildError.INVALID_GEOMETRY,
                    error_details="No bounding box data available",
                )

            bbox_min = bbox.get("min", (0, 0, 0))
            bbox_max = bbox.get("max", (0, 0, 0))
            bbox_size = bbox.get("size", (0, 0, 0))

            x_min, y_min, z_min = bbox_min
            x_max, y_max, z_max = bbox_max
            dx, dy, dz = bbox_size

            # Calculate domain extents
            ratios = self.expansion_ratios
            max_dim = max(dx, dy, dz)
            min_pad = max_dim * self.min_padding

            domain_x_min = x_min - min_pad
            domain_x_max = x_max + max(dx * ratios[0], min_pad)
            domain_y_min = y_min - max(dy * ratios[1], min_pad)
            domain_y_max = y_max + min_pad
            domain_z_min = z_min - max(dz * ratios[2], min_pad)
            domain_z_max = z_max + max(dz * ratios[3], min_pad)

            # Create bounding box solid
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeBox
            from OCC.Core.gp import gp_Pnt

            p_min = gp_Pnt(domain_x_min, domain_y_min, domain_z_min)
            p_max = gp_Pnt(domain_x_max, domain_y_max, domain_z_max)
            box_maker = BRepBuilderAPI_MakeBox(p_min, p_max)

            if not box_maker.IsDone():
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="external_flow",
                    message="Failed to create bounding box",
                    before_metrics=before_metrics,
                    after_metrics={},
                    error_type=DomainBuildError.INVALID_GEOMETRY,
                    error_details="BRepBuilderAPI_MakeBox failed",
                )

            bounding_box = box_maker.Solid()

            # Cut obstacle from bounding box
            cut_result = cut_solid_from_box(bounding_box, obstacle_shape, self.obstacle_inflation)

            if not cut_result.success:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="external_flow",
                    message="Failed to cut obstacle from bounding box",
                    before_metrics=before_metrics,
                    after_metrics={},
                    error_type=DomainBuildError.BOOLEAN_FAILED,
                    error_details=cut_result.error_details,
                )

            domain_shape = cut_result.shape

            # Calculate domain volume
            domain_analyzer = GeometryAnalyzer(domain_shape)
            domain_stats = domain_analyzer.get_basic_stats()

            after_metrics = {
                "domain_bbox": {
                    "min": (domain_x_min, domain_y_min, domain_z_min),
                    "max": (domain_x_max, domain_y_max, domain_z_max),
                },
                "domain_volume": domain_stats.get("volume", 0),
                "domain_solid_count": domain_stats.get("solid_count", 0),
            }

            return DomainResult(
                success=True,
                domain_shape=domain_shape,
                build_mode="external_flow",
                message="External flow domain created successfully",
                before_metrics=before_metrics,
                after_metrics=after_metrics,
            )

        except Exception as e:
            logger.error(f"External flow domain build failed: {e}")
            return DomainResult(
                success=False,
                domain_shape=None,
                build_mode="external_flow",
                message="External flow domain build failed",
                before_metrics={},
                after_metrics={},
                error_details=str(e),
            )

    def identify_boundaries(self, domain_shape: Any, original_obstacle: Any) -> List[BoundaryFace]:
        """
        Identify boundary faces for external flow.

        Args:
            domain_shape: The fluid domain shape
            original_obstacle: Original obstacle shape

        Returns:
            List of BoundaryFace objects
        """
        boundaries = []

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
            from OCC.Core.GeomAbs import GeomAbs_Plane
            from OCC.Core.GProp import GProp_GProps
            from OCC.Core.gp import gp_Pnt

            # Get domain bounding box for classification
            from .topology import GeometryAnalyzer
            bbox = GeometryAnalyzer(domain_shape).get_basic_stats().get("bounding_box", {})
            bbox_min = bbox.get("min", (0, 0, 0))
            bbox_max = bbox.get("max", (0, 0, 0))

            face_idx = 0
            expl = TopExp_Explorer(domain_shape, TopAbs_FACE)

            while expl.More():
                face = expl.Current()

                # Get face properties
                props = GProp_GProps()
                brepgprop_SurfaceProperties(face, props)
                area = props.Mass()

                if area < 1e-10:  # Skip tiny faces
                    face_idx += 1
                    expl.Next()
                    continue

                # Get centroid
                center = props.CentreOfMass()
                center_pt = (center.X(), center.Y(), center.Z())

                # Get normal at centroid
                try:
                    surface = BRepAdaptor_Surface(face)
                    normal = (0, 0, 1)  # Default
                    if hasattr(surface, 'Normal'):
                        try:
                            n = surface.Normal(center.X(), center.Y())
                            normal = (n.X(), n.Y(), n.Z())
                        except Exception:
                            pass
                except Exception:
                    normal = (0, 0, 1)

                # Check if planar
                is_planar = surface.GetType() == GeomAbs_Plane

                # Classify as external or internal boundary
                is_external = self._is_external_face(center_pt, bbox_min, bbox_max)

                boundary = BoundaryFace(
                    face_id=f"face_{face_idx}",
                    face=face,
                    area=area,
                    center=center_pt,
                    normal=normal,
                    is_planar=is_planar,
                    is_external=is_external,
                )
                boundaries.append(boundary)
                face_idx += 1
                expl.Next()

        except Exception as e:
            logger.warning(f"Boundary identification incomplete: {e}")

        return boundaries

    def _is_external_face(
        self,
        center: Tuple[float, float, float],
        bbox_min: Tuple[float, float, float],
        bbox_max: Tuple[float, float, float],
        tolerance: float = 1e-6
    ) -> bool:
        """Check if a face is on the external boundary."""
        x, y, z = center
        xmin, ymin, zmin = bbox_min
        xmax, ymax, zmax = bbox_max

        # Check if face is on any of the 6 box faces
        on_x_min = abs(x - xmin) < tolerance
        on_x_max = abs(x - xmax) < tolerance
        on_y_min = abs(y - ymin) < tolerance
        on_y_max = abs(y - ymax) < tolerance
        on_z_min = abs(z - zmin) < tolerance
        on_z_max = abs(z - zmax) < tolerance

        return on_x_min or on_x_max or on_y_min or on_y_max or on_z_min or on_z_max


class InternalFlowBuilder:
    """
    Build internal flow domains from cavities.

    v1 Limitations:
    - Only supports simple, single-cavity geometries
    - Complex industrial assemblies may fail
    - Opening detection is heuristic-based
    """

    def __init__(
        self,
        max_cavity_volume: float = 1.0,
        min_cavity_volume: float = 1e-6,
        max_openings: int = 5,
    ):
        """
        Initialize internal flow builder.

        Args:
            max_cavity_volume: Maximum cavity volume to process (m^3)
            min_cavity_volume: Minimum cavity volume to consider
            max_openings: Maximum number of openings to allow
        """
        self.max_cavity_volume = max_cavity_volume
        self.min_cavity_volume = min_cavity_volume
        self.max_openings = max_openings

    def build(self, input_shape: Any) -> DomainResult:
        """
        Build internal flow domain from cavities.

        Args:
            input_shape: TopoDS_Shape containing cavities

        Returns:
            DomainResult with domain shape and metadata
        """
        try:
            from .topology import GeometryAnalyzer

            analyzer = GeometryAnalyzer(input_shape)
            stats = analyzer.get_basic_stats()

            before_metrics = {
                "solid_count": stats.get("solid_count", 0),
                "volume": stats.get("volume", 0),
            }

            # v1: Simplified cavity detection
            cavities = self._detect_cavities(input_shape)

            if not cavities:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="internal_flow",
                    message="No valid cavities detected",
                    before_metrics=before_metrics,
                    after_metrics={},
                    error_type=DomainBuildError.NO_CAVITIES,
                    error_details="v1: Simple cavity detection found no enclosed volumes",
                )

            # Select primary cavity (largest)
            primary_cavity = max(cavities, key=lambda c: c["volume"])

            # Validate cavity
            if primary_cavity["volume"] > self.max_cavity_volume:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="internal_flow",
                    message="Cavity too large",
                    before_metrics=before_metrics,
                    after_metrics={"cavity_volume": primary_cavity["volume"]},
                    error_type=DomainBuildError.CAVITY_TOO_LARGE,
                    error_details=f"Cavity volume {primary_cavity['volume']} exceeds max {self.max_cavity_volume}",
                )

            if primary_cavity["volume"] < self.min_cavity_volume:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="internal_flow",
                    message="Cavity too small",
                    before_metrics=before_metrics,
                    after_metrics={"cavity_volume": primary_cavity["volume"]},
                    error_type=DomainBuildError.CAVITY_TOO_SMALL,
                    error_details=f"Cavity volume {primary_cavity['volume']} below min {self.min_cavity_volume}",
                )

            if primary_cavity["openings"] > self.max_openings:
                return DomainResult(
                    success=False,
                    domain_shape=None,
                    build_mode="internal_flow",
                    message="Too many openings detected",
                    before_metrics=before_metrics,
                    after_metrics={"opening_count": primary_cavity["openings"]},
                    error_type=DomainBuildError.TOO_MANY_OPENINGS,
                    error_details=f"Detected {primary_cavity['openings']} openings, max is {self.max_openings}",
                )

            # v1: Return input shape as domain (simplified)
            # v2: Would extract actual cavity volume
            domain_shape = input_shape

            after_metrics = {
                "cavity_volume": primary_cavity["volume"],
                "opening_count": primary_cavity["openings"],
                "cavity_bbox": primary_cavity.get("bounding_box", {}),
            }

            return DomainResult(
                success=True,
                domain_shape=domain_shape,
                build_mode="internal_flow",
                message="Internal flow domain identified",
                before_metrics=before_metrics,
                after_metrics=after_metrics,
                warnings=["v1: Using original shape instead of extracted cavity"],
            )

        except Exception as e:
            logger.error(f"Internal flow domain build failed: {e}")
            return DomainResult(
                success=False,
                domain_shape=None,
                build_mode="internal_flow",
                message="Internal flow domain build failed",
                before_metrics={},
                after_metrics={},
                error_details=str(e),
            )

    def _detect_cavities(self, shape: Any) -> List[dict]:
        """
        Detect internal cavities in the geometry.

        v1: Simplified detection based on volume analysis.
        v2: Would use proper topological cavity detection.

        Args:
            shape: Input TopoDS_Shape

        Returns:
            List of cavity dictionaries with metadata
        """
        from .topology import GeometryAnalyzer

        cavities = []

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_SOLID

            analyzer = GeometryAnalyzer(shape)
            stats = analyzer.get_basic_stats()

            # v1: Treat entire shape as potential cavity if it has volume
            volume = stats.get("volume", 0)

            if volume > 0:
                # Estimate openings based on face count (heuristic)
                face_count = stats.get("face_count", 0)
                estimated_openings = min(face_count // 4, self.max_openings)

                cavities.append({
                    "volume": volume,
                    "openings": estimated_openings,
                    "bounding_box": stats.get("bounding_box", {}),
                    "solid_index": 0,
                })

        except Exception as e:
            logger.warning(f"Cavity detection failed: {e}")

        return cavities

    def identify_boundaries(self, domain_shape: Any) -> List[BoundaryFace]:
        """
        Identify boundary faces for internal flow.

        Args:
            domain_shape: The fluid domain shape

        Returns:
            List of BoundaryFace objects
        """
        boundaries = []

        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
            from OCC.Core.GProp import GProp_GProps
            from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
            from OCC.Core.GeomAbs import GeomAbs_Plane

            face_idx = 0
            expl = TopExp_Explorer(domain_shape, TopAbs_FACE)

            while expl.More():
                face = expl.Current()

                # Get face properties
                props = GProp_GProps()
                brepgprop_SurfaceProperties(face, props)
                area = props.Mass()

                if area < 1e-10:
                    face_idx += 1
                    expl.Next()
                    continue

                center = props.CentreOfMass()
                center_pt = (center.X(), center.Y(), center.Z())

                # Get normal
                try:
                    surface = BRepAdaptor_Surface(face)
                    normal = (0, 0, 1)
                    if hasattr(surface, 'Normal'):
                        try:
                            n = surface.Normal(center.X(), center.Y())
                            normal = (n.X(), n.Y(), n.Z())
                        except Exception:
                            pass
                except Exception:
                    normal = (0, 0, 1)

                is_planar = surface.GetType() == GeomAbs_Plane

                # For internal flow, all faces are walls (potential inlets/outlets)
                boundary = BoundaryFace(
                    face_id=f"internal_face_{face_idx}",
                    face=face,
                    area=area,
                    center=center_pt,
                    normal=normal,
                    is_planar=is_planar,
                    is_external=False,  # Internal flow
                )
                boundaries.append(boundary)
                face_idx += 1
                expl.Next()

        except Exception as e:
            logger.warning(f"Internal boundary identification incomplete: {e}")

        return boundaries


def classify_boundary_candidate(
    boundary: BoundaryFace,
    domain_bbox: dict,
    build_mode: str
) -> str:
    """
    Classify a boundary face into a CFD boundary type.

    Args:
        boundary: BoundaryFace to classify
        domain_bbox: Domain bounding box for context
        build_mode: "external_flow" or "internal_flow"

    Returns:
        String indicating boundary type
    """
    if build_mode == "external_flow":
        if not boundary.is_external:
            return "obstacle_surface"

        x, y, z = boundary.center
        bbox_min = domain_bbox.get("min", (0, 0, 0))
        bbox_max = domain_bbox.get("max", (0, 0, 0))

        xmin, ymin, zmin = bbox_min
        xmax, ymax, zmax = bbox_max

        tolerance = 1e-6

        # Classify based on position
        if abs(x - xmin) < tolerance:
            return "inlet_candidate"  # Conservative: assume inlet at -X
        elif abs(x - xmax) < tolerance:
            return "outlet_candidate"  # Conservative: assume outlet at +X
        elif abs(y - ymin) < tolerance or abs(y - ymax) < tolerance:
            return "symmetry_candidate"  # Side walls
        elif abs(z - zmin) < tolerance or abs(z - zmax) < tolerance:
            return "symmetry_candidate"  # Top/bottom
        else:
            return "wall"

    else:  # internal_flow
        # Internal flow boundaries are all walls initially
        # User will designate inlets/outlets
        return "wall"
