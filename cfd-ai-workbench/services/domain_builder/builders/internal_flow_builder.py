"""
Internal Flow Domain Builder.

Extracts internal cavities for internal flow simulations.
Commonly used for pipes, ducts, valves, etc.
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
class InternalFlowBuilder(BaseDomainBuilder):
    """
    Domain builder for internal flow simulations.

    Detects and extracts internal cavities from the input geometry.
    The fluid domain is the void space inside solid walls.
    """

    build_mode = DomainBuildMode.INTERNAL_FLOW
    name = "Internal Flow Builder"
    description = "Extracts internal cavities for internal flow"
    supported_geometries = ["STEP", "BREP", "IGES"]

    def build(self, context: DomainBuilderContext) -> DomainBuilderResult:
        """
        Build internal flow domain.

        Strategy:
        1. Detect enclosed cavities in the geometry
        2. Filter cavities by volume and opening count
        3. Extract largest valid cavity as fluid domain
        4. Identify wall boundaries and openings (inlet/outlet candidates)

        Note: v1 implementation uses simplified cavity detection.
        v2 will use proper topological analysis.

        Args:
            context: Builder context

        Returns:
            DomainBuilderResult with fluid domain and boundaries
        """
        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE
            from OCC.Core.BRep import BRep_Tool
            from OCC.Core.TopoDS import TopoDS_Shape
        except ImportError:
            raise RuntimeError("OpenCASCADE not available for domain building")

        # Validate input
        is_valid, error = self._validate_input(context)
        if not is_valid:
            return DomainBuilderResult(
                domain_shape=context.shape,
                warnings=[f"Invalid input: {error}"],
            )

        config = context.config.internal_flow
        shape = context.shape

        # Extract cavities (v1: simplified approach)
        cavities = self._detect_cavities(shape, config)

        if not cavities:
            logger.warning("No valid cavities detected")
            return DomainBuilderResult(
                domain_shape=shape,
                warnings=["No valid internal cavities detected"],
                boundary_candidates=[],
                region_map=RegionMap(notes=["No cavities detected"]),
            )

        # Select primary cavity (largest by volume)
        primary_cavity = max(cavities, key=lambda c: c.get("volume", 0))
        logger.info(f"Selected primary cavity with volume {primary_cavity['volume']:.6f}")

        # Create boundary candidates for internal flow
        boundary_candidates = self._create_internal_boundaries(
            primary_cavity, shape
        )

        # Create region map
        region_map = self._create_internal_region_map(
            primary_cavity, shape
        )

        return DomainBuilderResult(
            domain_shape=shape,  # v1: use original shape, v2: extracted cavity
            boundary_candidates=boundary_candidates,
            region_map=region_map,
            metadata={
                "cavity_count": len(cavities),
                "selected_cavity": primary_cavity,
            },
            warnings=["v1: Using original shape instead of extracted cavity"] if cavities else [],
        )

    def _detect_cavities(
        self, shape, config
    ) -> List[dict]:
        """
        Detect internal cavities in the geometry.

        v1 Implementation:
        - Analyze solids to find enclosed voids
        - Use volume-based heuristics
        - Count openings (faces on boundary)

        v2 will use proper topological cavity detection.
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID
        from ...adapters.occ.topology import GeometryAnalyzer

        cavities = []
        expl = TopExp_Explorer(shape, config.get("max_openings", 5) or 5)

        # Analyze each solid
        solid_idx = 0
        while expl.More():
            solid = expl.Current()
            analyzer = GeometryAnalyzer(solid)
            stats = analyzer.get_basic_stats()

            volume = stats.get("volume", 0)
            bbox = stats.get("bounding_box", {})

            # Check volume constraints
            min_vol = config.min_cavity_volume
            max_vol = config.max_cavity_volume

            if min_vol <= volume <= max_vol:
                # Count potential openings (faces on outer boundary)
                # v1: simplified count based on face area ratio
                openings = self._count_openings(solid, analyzer)

                if openings <= config.max_openings:
                    cavities.append({
                        "solid_index": solid_idx,
                        "volume": volume,
                        "bounding_box": bbox,
                        "openings": openings,
                    })

            solid_idx += 1
            expl.Next()

        logger.info(f"Detected {len(cavities)} valid cavities")
        return cavities

    def _count_openings(self, solid, analyzer) -> int:
        """
        Count potential openings in a solid.

        v1: Simplified approach using face analysis.
        v2: Use topological hole detection.
        """
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_FACE

        face_count = 0
        expl = TopExp_Explorer(solid, TopAbs_FACE)

        while expl.More():
            expl.Next()
            face_count += 1

        # v1: Assume openings proportional to face count
        # v2: Proper hole detection
        return min(face_count // 4, 5)  # Conservative estimate

    def _create_internal_boundaries(
        self,
        cavity: dict,
        shape: Any,
    ) -> List[BoundaryCandidate]:
        """
        Create boundary candidates for internal flow.

        Internal flow boundaries:
        - Walls: internal surfaces of the cavity
        - Inlet: opening with smallest area (conservative)
        - Outlet: opening with largest area (conservative)
        """
        candidates = []
        bbox = cavity.get("bounding_box", {})
        openings = cavity.get("openings", 2)

        # Wall surfaces (internal cavity surfaces)
        candidates.append(BoundaryCandidate(
            candidate_id="cavity_walls",
            candidate_type=BoundaryCandidateType.WALL,
            source_entity_refs=[f"solid_{cavity.get('solid_index', 0)}"],
            confidence=0.8,
            description="Internal cavity walls",
            metrics={
                "surface_area": bbox.get("surface_area", 0),
                "cavity_volume": cavity.get("volume", 0),
            },
        ))

        # Inlet/outlet candidates (conservative: based on opening count)
        if openings >= 1:
            candidates.append(BoundaryCandidate(
                candidate_id="inlet_candidate",
                candidate_type=BoundaryCandidateType.INLET,
                source_entity_refs=["cavity_opening_1"],
                confidence=0.5,
                description="Potential inlet (smallest opening)",
                metrics={
                    "opening_index": 1,
                    "note": "User should verify inlet location",
                },
            ))

        if openings >= 2:
            candidates.append(BoundaryCandidate(
                candidate_id="outlet_candidate",
                candidate_type=BoundaryCandidateType.OUTLET,
                source_entity_refs=["cavity_opening_2"],
                confidence=0.5,
                description="Potential outlet (largest opening)",
                metrics={
                    "opening_index": 2,
                    "note": "User should verify outlet location",
                },
            ))

        return candidates

    def _create_internal_region_map(
        self,
        cavity: dict,
        shape: Any,
    ) -> RegionMap:
        """Create region map for internal flow."""
        bbox = cavity.get("bounding_box", {})

        fluid_region = RegionInfo(
            region_id="internal_fluid",
            region_type=RegionType.FLUID_REGION,
            volume=cavity.get("volume", 0),
            bounding_box=bbox,
        )

        wall_region = RegionInfo(
            region_id="cavity_walls",
            region_type=RegionType.OBSTACLE_REGION,
            volume=None,  # Walls are the solid material
            bounding_box=bbox,
        )

        return RegionMap(
            fluid_regions=[fluid_region],
            obstacle_regions=[wall_region],
            boundary_groups={
                "walls": ["cavity_walls"],
                "inlet": ["inlet_candidate"] if cavity.get("openings", 0) >= 1 else [],
                "outlet": ["outlet_candidate"] if cavity.get("openings", 0) >= 2 else [],
            },
            notes=[
                "Internal flow cavity detected",
                "Inlet/outlet locations are conservative estimates",
                "User should verify boundary assignments",
                "v1: Simplified cavity detection",
            ],
        )
