"""
Region map construction for domain builder.

This module builds the RegionMap structure that defines
fluid regions, obstacle regions, and boundary groupings.
"""

from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass

from services.domain_builder.schemas import (
    RegionMap,
    RegionInfo,
    RegionType,
    BoundaryCandidate,
    BoundaryCandidateType,
)
from ...adapters.occ.domain_ops import BoundaryFace
from ...core.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class RegionData:
    """Data for a single region."""
    region_id: str
    region_type: RegionType
    solid_id: Optional[int]
    volume: float
    surface_area: float
    bounding_box: Dict[str, Tuple[float, float, float]]
    center: Tuple[float, float, float]


class RegionMapBuilder:
    """
    Builds the RegionMap for domain building results.

    The RegionMap is consumed by mesh_builder and foam_case_generator
    to assign patches and define mesh regions.
    """

    def __init__(self):
        """Initialize region map builder."""
        self.fluid_regions: List[RegionData] = []
        self.obstacle_regions: List[RegionData] = []
        self.boundary_groups: Dict[str, List[str]] = {}
        self.notes: List[str] = []

    def add_fluid_region(self, region: RegionData) -> None:
        """Add a fluid region."""
        self.fluid_regions.append(region)
        logger.debug(f"Added fluid region: {region.region_id}")

    def add_obstacle_region(self, region: RegionData) -> None:
        """Add an obstacle region."""
        self.obstacle_regions.append(region)
        logger.debug(f"Added obstacle region: {region.region_id}")

    def add_boundary_group(self, group_name: str, candidate_ids: List[str]) -> None:
        """Add a boundary group."""
        self.boundary_groups[group_name] = candidate_ids
        logger.debug(f"Added boundary group: {group_name} with {len(candidate_ids)} candidates")

    def add_note(self, note: str) -> None:
        """Add a note for downstream consumers."""
        self.notes.append(note)
        logger.debug(f"Added note: {note}")

    def build(self) -> RegionMap:
        """
        Build the RegionMap from collected data.

        Returns:
            RegionMap object
        """
        # Convert RegionData to RegionInfo
        fluid_region_infos = [
            RegionInfo(
                region_id=r.region_id,
                region_type=r.region_type,
                solid_id=r.solid_id,
                volume=r.volume,
                surface_area=r.surface_area,
                bounding_box=r.bounding_box,
            )
            for r in self.fluid_regions
        ]

        obstacle_region_infos = [
            RegionInfo(
                region_id=r.region_id,
                region_type=r.region_type,
                solid_id=r.solid_id,
                volume=r.volume,
                surface_area=r.surface_area,
                bounding_box=r.bounding_box,
            )
            for r in self.obstacle_regions
        ]

        return RegionMap(
            fluid_regions=fluid_region_infos,
            obstacle_regions=obstacle_region_infos,
            boundary_groups=self.boundary_groups,
            notes=self.notes,
        )

    def clear(self) -> None:
        """Clear all collected data."""
        self.fluid_regions.clear()
        self.obstacle_regions.clear()
        self.boundary_groups.clear()
        self.notes.clear()


def create_external_flow_region_map(
    domain_bbox: Dict[str, Tuple[float, float, float]],
    obstacle_bbox: Dict[str, Tuple[float, float, float]],
    boundary_candidates: List[BoundaryCandidate],
) -> RegionMap:
    """
    Create region map for external flow domain.

    Args:
        domain_bbox: Fluid domain bounding box
        obstacle_bbox: Obstacle bounding box
        boundary_candidates: Detected boundary candidates

    Returns:
        RegionMap for external flow
    """
    builder = RegionMapBuilder()

    # Calculate fluid volume
    bbox_min = domain_bbox.get("min", (0, 0, 0))
    bbox_max = domain_bbox.get("max", (0, 0, 0))
    xmin, ymin, zmin = bbox_min
    xmax, ymax, zmax = bbox_max

    fluid_volume = (xmax - xmin) * (ymax - ymin) * (zmax - zmin)

    # Add fluid region
    builder.add_fluid_region(RegionData(
        region_id="external_fluid_domain",
        region_type=RegionType.FLUID_REGION,
        solid_id=None,
        volume=fluid_volume,
        surface_area=0.0,  # Could calculate if needed
        bounding_box=domain_bbox,
        center=(
            (xmin + xmax) / 2,
            (ymin + ymax) / 2,
            (zmin + zmax) / 2,
        ),
    ))

    # Add obstacle region
    obs_min = obstacle_bbox.get("min", (0, 0, 0))
    obs_max = obstacle_bbox.get("max", (0, 0, 0))
    obstacle_volume = (
        (obs_max[0] - obs_min[0]) *
        (obs_max[1] - obs_min[1]) *
        (obs_max[2] - obs_min[2])
    )

    builder.add_obstacle_region(RegionData(
        region_id="obstacle",
        region_type=RegionType.OBSTACLE_REGION,
        solid_id=0,
        volume=obstacle_volume,
        surface_area=0.0,
        bounding_box=obstacle_bbox,
        center=(
            (obs_min[0] + obs_max[0]) / 2,
            (obs_min[1] + obs_max[1]) / 2,
            (obs_min[2] + obs_max[2]) / 2,
        ),
    ))

    # Group boundary candidates by type
    boundary_groups: Dict[str, List[str]] = {
        "inlet": [],
        "outlet": [],
        "walls": [],
        "obstacle": [],
    }

    for candidate in boundary_candidates:
        candidate_type = candidate.candidate_type.value

        if candidate_type in ["inlet_candidate", "inlet"]:
            boundary_groups["inlet"].append(candidate.candidate_id)
        elif candidate_type in ["outlet_candidate", "outlet"]:
            boundary_groups["outlet"].append(candidate.candidate_id)
        elif candidate_type == "obstacle_surface":
            boundary_groups["obstacle"].append(candidate.candidate_id)
        else:
            boundary_groups["walls"].append(candidate.candidate_id)

    for group_name, candidate_ids in boundary_groups.items():
        if candidate_ids:
            builder.add_boundary_group(group_name, candidate_ids)

    # Add notes
    builder.add_note("External flow domain created with bounding box approach")
    builder.add_note("Inlet/outlet positions are conservative assumptions")
    builder.add_note("User should verify and adjust boundary assignments")

    return builder.build()


def create_internal_flow_region_map(
    cavity_bbox: Dict[str, Tuple[float, float, float]],
    cavity_volume: float,
    boundary_candidates: List[BoundaryCandidate],
    opening_count: int = 2,
) -> RegionMap:
    """
    Create region map for internal flow domain.

    Args:
        cavity_bbox: Cavity bounding box
        cavity_volume: Cavity volume
        boundary_candidates: Detected boundary candidates
        opening_count: Number of detected openings

    Returns:
        RegionMap for internal flow
    """
    builder = RegionMapBuilder()

    bbox_min = cavity_bbox.get("min", (0, 0, 0))
    bbox_max = cavity_bbox.get("max", (0, 0, 0))

    # Add fluid region (the cavity)
    builder.add_fluid_region(RegionData(
        region_id="internal_fluid_cavity",
        region_type=RegionType.FLUID_REGION,
        solid_id=None,
        volume=cavity_volume,
        surface_area=0.0,
        bounding_box=cavity_bbox,
        center=(
            (bbox_min[0] + bbox_max[0]) / 2,
            (bbox_min[1] + bbox_max[1]) / 2,
            (bbox_min[2] + bbox_max[2]) / 2,
        ),
    ))

    # Add wall region (the solid material)
    builder.add_obstacle_region(RegionData(
        region_id="cavity_walls",
        region_type=RegionType.OBSTACLE_REGION,
        solid_id=None,
        volume=None,  # Walls are the solid material
        surface_area=0.0,
        bounding_box=cavity_bbox,
        center=(
            (bbox_min[0] + bbox_max[0]) / 2,
            (bbox_min[1] + bbox_max[1]) / 2,
            (bbox_min[2] + bbox_max[2]) / 2,
        ),
    ))

    # Group boundary candidates
    boundary_groups: Dict[str, List[str]] = {
        "walls": [],
        "inlet": [],
        "outlet": [],
    }

    for candidate in boundary_candidates:
        candidate_type = candidate.candidate_type.value

        if candidate_type == "inlet":
            boundary_groups["inlet"].append(candidate.candidate_id)
        elif candidate_type == "outlet":
            boundary_groups["outlet"].append(candidate.candidate_id)
        else:
            boundary_groups["walls"].append(candidate.candidate_id)

    for group_name, candidate_ids in boundary_groups.items():
        if candidate_ids:
            builder.add_boundary_group(group_name, candidate_ids)

    # Add notes
    builder.add_note(f"Internal flow cavity detected with {opening_count} opening(s)")
    builder.add_note("Inlet/outlet locations are conservative estimates")
    builder.add_note("User should verify and designate inlet/outlet faces")
    builder.add_note("v1: Simplified cavity detection - may not handle complex assemblies")

    return builder.build()


def estimate_region_volume(shape: Any) -> float:
    """
    Estimate the volume of a region.

    Args:
        shape: TopoDS_Shape

    Returns:
        Estimated volume
    """
    try:
        from ...adapters.occ.topology import GeometryAnalyzer
        analyzer = GeometryAnalyzer(shape)
        stats = analyzer.get_basic_stats()
        return stats.get("volume", 0.0)
    except Exception as e:
        logger.warning(f"Failed to estimate volume: {e}")
        return 0.0


def calculate_region_center(bbox: Dict[str, Tuple[float, float, float]]) -> Tuple[float, float, float]:
    """
    Calculate the center of a bounding box.

    Args:
        bbox: Bounding box dict with 'min' and 'max'

    Returns:
        Center coordinates (x, y, z)
    """
    bbox_min = bbox.get("min", (0, 0, 0))
    bbox_max = bbox.get("max", (0, 0, 0))

    return (
        (bbox_min[0] + bbox_max[0]) / 2,
        (bbox_min[1] + bbox_max[1]) / 2,
        (bbox_min[2] + bbox_max[2]) / 2,
    )
