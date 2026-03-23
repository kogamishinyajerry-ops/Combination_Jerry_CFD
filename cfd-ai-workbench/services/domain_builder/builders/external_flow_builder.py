"""
External Flow Domain Builder.

Constructs an external fluid domain around obstacles.
Commonly used for aerodynamics, vehicle external flow, etc.
"""

from typing import Optional, Any, List, Tuple
import math

from .base import BaseDomainBuilder, DomainBuilderContext, DomainBuilderResult
from .registry import register_domain_builder
from ..schemas import (
    DomainBuildMode,
    BoundaryCandidate,
    BoundaryCandidateType,
    RegionMap,
    RegionInfo,
    RegionType,
)
from core.utils.logging import get_logger

logger = get_logger(__name__)


@register_domain_builder
class ExternalFlowBuilder(BaseDomainBuilder):
    """
    Domain builder for external flow simulations.

    Creates a bounding box domain around the input geometry,
    with the geometry treated as obstacles within the flow.
    """

    build_mode = DomainBuildMode.EXTERNAL_FLOW
    name = "External Flow Builder"
    description = "Creates external flow domain around obstacles"
    supported_geometries = ["STEP", "BREP", "IGES"]

    def build(self, context: DomainBuilderContext) -> DomainBuilderResult:
        """
        Build external flow domain.

        Strategy:
        1. Analyze input geometry bounding box
        2. Create expanded bounding box based on expansion ratios
        3. Subtract input geometry from bounding box (boolean cut)
        4. Identify boundary candidates (inlet, outlet, walls, obstacle surfaces)

        Args:
            context: Builder context

        Returns:
            DomainBuilderResult with fluid domain and boundaries
        """
        try:
            from OCC.Core.BRepBuilderAPI import (
                BRepBuilderAPI_MakeSolid,
                BRepBuilderAPI_Sewing,
            )
            from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut
            from OCC.Core.BRepBndLib import brepbndlib_Add
            from OCC.Core.Bnd import Bnd_Box
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeBox
            from OCC.Core.TopoDS import TopoDS_Solid
            from OCC.Core.gp import gp_Pnt
        except ImportError:
            raise RuntimeError("OpenCASCADE not available for domain building")

        # Validate input
        is_valid, error = self._validate_input(context)
        if not is_valid:
            return DomainBuilderResult(
                domain_shape=context.shape,
                warnings=[f"Invalid input: {error}"],
            )

        config = context.config.external_flow
        shape = context.shape

        # Get bounding box of input geometry
        bbox = self._get_bounding_box(shape)
        x_min, y_min, z_min, x_max, y_max, z_max = bbox

        logger.info(
            f"Input geometry bbox: "
            f"x=[{x_min:.4f}, {x_max:.4f}], "
            f"y=[{y_min:.4f}, {y_max:.4f}], "
            f"z=[{z_min:.4f}, {z_max:.4f}]"
        )

        # Calculate dimensions
        dx = x_max - x_min
        dy = y_max - y_min
        dz = z_max - z_min

        # Apply expansion ratios
        # expansion_ratios = (x+, y-, z-, z+)
        ratios = config.expansion_ratios
        pad_x_pos = dx * ratios[0]
        pad_y_neg = dy * ratios[1]
        pad_z_neg = dz * ratios[2]
        pad_z_pos = dz * ratios[3]

        # Apply minimum padding
        min_pad = max(dx, dy, dz) * config.min_padding

        # Create expanded bounding box
        domain_x_min = x_min - min_pad
        domain_x_max = x_max + max(pad_x_pos, min_pad)
        domain_y_min = y_min - max(pad_y_neg, min_pad)
        domain_y_max = y_max + min_pad
        domain_z_min = z_min - max(pad_z_neg, min_pad)
        domain_z_max = z_max + max(pad_z_pos, min_pad)

        logger.info(
            f"Domain bbox: "
            f"x=[{domain_x_min:.4f}, {domain_x_max:.4f}], "
            f"y=[{domain_y_min:.4f}, {domain_y_max:.4f}], "
            f"z=[{domain_z_min:.4f}, {domain_z_max:.4f}]"
        )

        # Create bounding box solid
        p_min = gp_Pnt(domain_x_min, domain_y_min, domain_z_min)
        p_max = gp_Pnt(domain_x_max, domain_y_max, domain_z_max)
        box_maker = BRepBuilderAPI_MakeBox(p_min, p_max)
        bounding_box = box_maker.Solid()

        # Perform boolean cut to create fluid domain
        # Domain = BoundingBox - Obstacles
        cutter = BRepAlgoAPI_Cut()
        cutter.AddArgument(bounding_box)
        cutter.AddTool(shape)

        # Slight inflation to prevent exact touching issues
        # (v1: simple approach, v2 will use proper tolerance handling)
        cutter.SetRunParallel(True)
        cutter.Build()

        if not cutter.IsDone():
            logger.warning("Boolean cut failed, using bounding box only")
            domain_shape = bounding_box
        else:
            domain_shape = cutter.Shape()

        # Create boundary candidates
        boundary_candidates = self._create_external_boundaries(
            bbox, (domain_x_min, domain_y_min, domain_z_min,
                   domain_x_max, domain_y_max, domain_z_max)
        )

        # Create region map
        region_map = self._create_region_map(
            domain_shape, bbox, (domain_x_min, domain_y_min, domain_z_min,
                                domain_x_max, domain_y_max, domain_z_max)
        )

        logger.info(
            f"External flow domain created: "
            f"{len(boundary_candidates)} boundaries, "
            f"{len(region_map.fluid_regions)} fluid region(s)"
        )

        return DomainBuilderResult(
            domain_shape=domain_shape,
            boundary_candidates=boundary_candidates,
            region_map=region_map,
            metadata={
                "domain_bbox": (domain_x_min, domain_y_min, domain_z_min,
                               domain_x_max, domain_y_max, domain_z_max),
                "input_bbox": bbox,
            },
        )

    def _get_bounding_box(self, shape) -> Tuple[float, float, float, float, float, float]:
        """Get bounding box of a shape."""
        from OCC.Core.Bnd import Bnd_Box
        from OCC.Core.BRepBndLib import brepbndlib_Add

        bbox = Bnd_Box()
        brepbndlib_Add(shape, bbox)
        x_min, y_min, z_min, x_max, y_max, z_max = bbox.Get()
        return (x_min, y_min, z_min, x_max, y_max, z_max)

    def _create_external_boundaries(
        self,
        input_bbox: Tuple[float, float, float, float, float, float],
        domain_bbox: Tuple[float, float, float, float, float, float],
    ) -> List[BoundaryCandidate]:
        """
        Create boundary candidates for external flow.

        External flow boundaries:
        - Inlet: typically -X face (opposite to +X outlet)
        - Outlet: typically +X face
        - Walls: side faces (-Y, +Y, -Z, +Z)
        - Obstacle surfaces: surfaces of input geometry
        """
        x_min_in, y_min_in, z_min_in, x_max_in, y_max_in, z_max_in = input_bbox
        x_min, y_min, z_min, x_max, y_max, z_max = domain_bbox

        candidates = []

        # Inlet (negative X face) - conservative assumption
        candidates.append(BoundaryCandidate(
            candidate_id="inlet_x_neg",
            candidate_type=BoundaryCandidateType.INLET_CANDIDATE,
            source_entity_refs=["domain_face:x_neg"],
            confidence=0.7,
            description="Negative X face (default inlet candidate)",
            metrics={
                "face": "x_neg",
                "position": "x_min",
                "area": (y_max - y_min) * (z_max - z_min),
                "center": (x_min, (y_min + y_max) / 2, (z_min + z_max) / 2),
            },
        ))

        # Outlet (positive X face) - conservative assumption
        candidates.append(BoundaryCandidate(
            candidate_id="outlet_x_pos",
            candidate_type=BoundaryCandidateType.OUTLET_CANDIDATE,
            source_entity_refs=["domain_face:x_pos"],
            confidence=0.7,
            description="Positive X face (default outlet candidate)",
            metrics={
                "face": "x_pos",
                "position": "x_max",
                "area": (y_max - y_min) * (z_max - z_min),
                "center": (x_max, (y_min + y_max) / 2, (z_min + z_max) / 2),
            },
        ))

        # Wall faces (sides)
        wall_faces = [
            ("y_neg", (y_min, "y_min"), (x_max - x_min) * (z_max - z_min)),
            ("y_pos", (y_max, "y_max"), (x_max - x_min) * (z_max - z_min)),
            ("z_neg", (z_min, "z_min"), (x_max - x_min) * (y_max - y_min)),
            ("z_pos", (z_max, "z_max"), (x_max - x_min) * (y_max - y_min)),
        ]

        for face_id, (coord, pos_name), area in wall_faces:
            candidates.append(BoundaryCandidate(
                candidate_id=f"wall_{face_id}",
                candidate_type=BoundaryCandidateType.SYMMETRY_CANDIDATE,
                source_entity_refs=[f"domain_face:{face_id}"],
                confidence=0.5,
                description=f"{face_id} face (wall/symmetry candidate)",
                metrics={
                    "face": face_id,
                    "position": pos_name,
                    "area": area,
                },
            ))

        # Obstacle surfaces (from input geometry)
        candidates.append(BoundaryCandidate(
            candidate_id="obstacle_surfaces",
            candidate_type=BoundaryCandidateType.OBSTACLE_SURFACE,
            source_entity_refs=["input_geometry"],
            confidence=0.9,
            description="Obstacle surfaces (input geometry)",
            metrics={
                "input_bbox": input_bbox,
            },
        ))

        return candidates

    def _create_region_map(
        self,
        domain_shape,
        input_bbox: Tuple[float, float, float, float, float, float],
        domain_bbox: Tuple[float, float, float, float, float, float],
    ) -> RegionMap:
        """Create region map for external flow."""
        x_min, y_min, z_min, x_max, y_max, z_max = domain_bbox

        # Calculate fluid volume (approximate)
        fluid_volume = (
            (x_max - x_min) *
            (y_max - y_min) *
            (z_max - z_min)
        )

        fluid_region = RegionInfo(
            region_id="fluid_domain",
            region_type=RegionType.FLUID_REGION,
            volume=fluid_volume,
            bounding_box={
                "min": (x_min, y_min, z_min),
                "max": (x_max, y_max, z_max),
            },
        )

        # Obstacle region (input geometry)
        x_min_in, y_min_in, z_min_in, x_max_in, y_max_in, z_max_in = input_bbox
        obstacle_volume = (
            (x_max_in - x_min_in) *
            (y_max_in - y_min_in) *
            (z_max_in - z_min_in)
        )

        obstacle_region = RegionInfo(
            region_id="obstacle",
            region_type=RegionType.OBSTACLE_REGION,
            volume=obstacle_volume,
            bounding_box={
                "min": (x_min_in, y_min_in, z_min_in),
                "max": (x_max_in, y_max_in, z_max_in),
            },
        )

        return RegionMap(
            fluid_regions=[fluid_region],
            obstacle_regions=[obstacle_region],
            boundary_groups={
                "inlet": ["inlet_x_neg"],
                "outlet": ["outlet_x_pos"],
                "walls": ["wall_y_neg", "wall_y_pos", "wall_z_neg", "wall_z_pos"],
                "obstacle": ["obstacle_surfaces"],
            },
            notes=[
                "External flow domain created with bounding box approach",
                "Inlet/outlet positions are default assumptions",
                "User should verify boundary assignments",
            ],
        )
