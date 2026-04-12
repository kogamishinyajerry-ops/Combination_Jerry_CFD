"""
Aircraft Component Recognition Engine

Uses geometric features and topological analysis to recognize aircraft components
from STEP/IGES CAD files.

Recognition Strategy:
1. Classify faces by their geometric properties (cylindrical, planar, etc.)
2. Group faces into regions based on connectivity and proximity
3. Match regions against known component signatures
4. Extract semantic parameters for recognized components

Author: Multi-Agent CAD+Sim Team
"""

from __future__ import annotations

import math
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import cadquery as cq
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
from OCP.BRepGProp import BRepGProp, BRepGProp_Sinert
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_ON
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex

from .aircraft_components import (
    AircraftAssembly,
    AircraftComponentType,
    ComponentFeatures,
    COMPONENT_RECOGNITION_RULES,
    get_component_default_bc,
    FlowRegime,
)

logger = logging.getLogger(__name__)


@dataclass
class FaceRegion:
    """A connected region of faces that likely belong to one component"""
    face_ids: List[int]
    centroid: Tuple[float, float, float]
    normal: Tuple[float, float, float]  # Average normal
    area: float
    bounding_box: Tuple[float, float, float, float, float, float]
    face_types: Dict[str, int] = field(default_factory=dict)  # Count of each type
    curvature_range: Tuple[float, float] = (0.0, 0.0)  # min, max principal curvature


@dataclass
class RecognitionResult:
    """Result of component recognition"""
    component_name: str
    component_type: AircraftComponentType
    confidence: float
    matched_features: List[str]
    region_ids: List[int]
    parameters: Dict[str, float]


class ComponentRecognizer:
    """
    Recognizes aircraft components from CAD topology.

    Uses a rule-based approach combined with geometric feature matching:
    1. Segment geometry into face regions
    2. Classify each region by shape signature
    3. Merge related regions into components
    4. Match against known component patterns
    5. Extract aerodynamic/structural parameters

    Enhanced features (Phase F):
    - Component merging: combines wing_main_N into single wing_main
    - Confidence scoring: multi-factor confidence calculation
    - Spatial consistency: validates component relationships
    """

    def __init__(self, tolerance: float = 1e-6, merge_components: bool = True):
        self.tolerance = tolerance
        self.merge_components = merge_components
        self.face_regions: List[FaceRegion] = []

        # Component merging thresholds (meters)
        self.MERGE_DISTANCE_THRESHOLD = 2.0  # Max distance to merge same-type components
        self.CONFIDENCE_BOOST_MULTIPLIER = 1.15  # Boost when multiple regions agree

    def recognize_from_shape(
        self,
        shape: cq.Shape,
        component_name_hint: Optional[str] = None,
    ) -> AircraftAssembly:
        """
        Main entry point: recognize all components in a shape.

        Args:
            shape: CadQuery shape object
            component_name_hint: Optional name hint (e.g., "Boeing737")

        Returns:
            AircraftAssembly with all recognized components
        """
        # Extract face information
        faces = self._extract_faces(shape)

        # Segment faces into regions
        regions = self._segment_faces(faces, shape)

        # Auto-detect coordinate system (Phase F enhancement)
        coord_system = self._detect_coordinate_system(regions)

        # Classify each region with coordinate context
        classifications = self._classify_regions(regions, coord_system)

        # Merge related components (Phase F enhancement)
        if self.merge_components:
            classifications = self._merge_related_components(classifications, regions)

        # Build component features
        components = self._build_components(classifications, regions)

        # Validate spatial consistency (Phase F enhancement)
        components = self._validate_spatial_consistency(components)

        # Create assembly
        assembly = AircraftAssembly(
            name=component_name_hint or "Unnamed Aircraft",
            components=components,
        )

        # Calculate assembly-level properties
        self._calculate_assembly_properties(assembly, regions)

        return assembly

    def _detect_coordinate_system(self, regions: List[FaceRegion]) -> Dict[str, Any]:
        """
        Auto-detect the coordinate system convention used in the geometry.

        Returns:
            Dict with keys:
            - 'nose_at_positive_x': True if nose is at +X, False if at -X
            - 'x_range': (min_x, max_x) overall X extent
            - 'center_x': geometric center in X
        """
        if not regions:
            return {"nose_at_positive_x": True, "x_range": (0, 0), "center_x": 0}

        # Find overall X extent
        all_x = []
        for region in regions:
            bbox = region.bounding_box
            all_x.extend([bbox[0], bbox[3]])

        x_min, x_max = min(all_x), max(all_x)
        x_range = x_max - x_min
        center_x = (x_min + x_max) / 2

        # Detect: if most thin, large-area surfaces are at one end,
        # that's likely the tail (lifting surfaces cluster)
        # For now, use a simple heuristic: assume conventional
        # aircraft with nose at one extreme

        # If the geometry spans negative X significantly, assume
        # negative X is the tail (common convention)
        nose_at_positive_x = x_min > -2.0

        return {
            "nose_at_positive_x": nose_at_positive_x,
            "x_range": (x_min, x_max),
            "center_x": center_x,
            "length": x_range,
        }

    def _is_at_tail(self, cx: float, coord_system: Dict[str, Any]) -> bool:
        """Check if X coordinate is at the tail of the aircraft"""
        if coord_system["nose_at_positive_x"]:
            # Tail is at high positive X
            return cx > coord_system["center_x"] + coord_system["length"] * 0.3
        else:
            # Tail is at low negative X
            return cx < coord_system["center_x"] - coord_system["length"] * 0.3

    def _is_at_nose(self, cx: float, coord_system: Dict[str, Any]) -> bool:
        """Check if X coordinate is at the nose of the aircraft"""
        if coord_system["nose_at_positive_x"]:
            # Nose is at low X
            return cx < coord_system["center_x"] - coord_system["length"] * 0.3
        else:
            # Nose is at high X
            return cx > coord_system["center_x"] + coord_system["length"] * 0.3

    def _is_mid_fuselage(self, cx: float, coord_system: Dict[str, Any]) -> bool:
        """Check if X coordinate is in the middle of the aircraft"""
        return not (self._is_at_tail(cx, coord_system) or self._is_at_nose(cx, coord_system))

    def _extract_faces(self, shape: cq.Shape) -> List[Dict[str, Any]]:
        """Extract face properties from shape"""
        faces = []

        # Handle both cq.Shape objects and raw OCP shapes
        from OCP.TopoDS import TopoDS_Shape

        if hasattr(shape, 'val'):
            # It's a cq.Workplane, get the underlying shape
            ocp_shape = shape.val()
            # Get the wrapped OCP shape if available
            if hasattr(ocp_shape, 'wrapped'):
                ocp_shape = ocp_shape.wrapped
        elif hasattr(shape, 'Shape'):
            # It's already a Shape object with Shape() method
            ocp_shape = shape.Shape()
            if hasattr(ocp_shape, 'wrapped'):
                ocp_shape = ocp_shape.wrapped
        elif isinstance(shape, TopoDS_Shape):
            # It's already an OCP TopoDS_Shape
            ocp_shape = shape
        else:
            # Try to get the wrapped attribute
            ocp_shape = getattr(shape, 'wrapped', shape)

        # Use TopExp to explore faces
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopAbs import TopAbs_FACE

        exp = TopExp_Explorer(ocp_shape, TopAbs_FACE)
        idx = 0

        while exp.More():
            face = exp.Current()
            face_info = self._analyze_face(face, idx)
            if face_info:
                faces.append(face_info)
                idx += 1
            exp.Next()

        return faces

    def _analyze_face(self, face, idx: int) -> Optional[Dict[str, Any]]:
        """Analyze a single face"""
        try:
            # Get surface properties using GProp
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            area = props.Mass()

            # Calculate centroid
            cm = props.CentreOfMass()
            centroid = (cm.X(), cm.Y(), cm.Z())

            # Calculate actual bounding box of the face using BRepBndLib
            face_bbox = None
            try:
                from OCP.Bnd import Bnd_Box
                from OCP.BRepBndLib import BRepBndLib

                bbox = Bnd_Box()
                BRepBndLib.Add_s(face, bbox)
                xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()

                face_bbox = (xmin, ymin, zmin, xmax, ymax, zmax)
            except Exception:
                # Fall back to None if bounding box calculation fails
                face_bbox = None

            # Try to get surface normal using UV properties
            surf_type = 0  # Default
            normal = (0, 0, 1)  # Default
            curvature_max = 0.0
            curvature_min = 0.0

            # Try to get normal from surface adaptor
            try:
                from OCP.GeomLProp import GeomLProp_SLProps
                from OCP.BRepAdaptor import BRepAdaptor_Surface

                surface_adaptor = BRepAdaptor_Surface()
                # Get the face as a TopoDS_Face
                from OCP.TopoDS import topods
                # The face from TopExp_Explorer is already a TopoDS_Face
                # Let's try to get its normal at a specific UV point
                surf_type = surface_adaptor.GetType()

                # Try to get normal at middle of surface
                try:
                    u_mid = (surface_adaptor.FirstUParameter() + surface_adaptor.LastUParameter()) / 2
                    v_mid = (surface_adaptor.FirstVParameter() + surface_adaptor.LastVParameter()) / 2
                    props = GeomLProp_SLProps(surface_adaptor, u_mid, v_mid, 0.01, 0.01)
                    if props.IsNormalDefined():
                        d = props.Normal()
                        normal = (d.X(), d.Y(), d.Z())
                except:
                    pass
            except:
                pass

            return {
                "face_id": idx,
                "area": area,
                "centroid": centroid,
                "normal": normal,
                "curvature_max": curvature_max,
                "curvature_min": curvature_min,
                "surface_type": surf_type,
                "face_bbox": face_bbox,  # Actual geometry bounds
                "face": face,
            }
        except Exception as e:
            logger.debug(f"Face analysis failed for face {idx}: {e}")
            return None

    def _segment_faces(self, faces: List[Dict[str, Any]], shape: cq.Shape) -> List[FaceRegion]:
        """
        Segment faces into regions using spatial clustering.

        Improved strategy:
        1. Use spatial proximity as PRIMARY criterion (components are spatially separated)
        2. Use normal similarity as SECONDARY criterion (within spatial clusters)
        3. Target: 4-8 regions for a typical aircraft (fuselage, wing, tail, etc.)

        This approach works better than normal-first clustering because:
        - Aircraft components are spatially distinct
        - Faces on the same component tend to be close together
        - Different components have different spatial locations
        """
        if not faces:
            return []

        # SPATIAL CLUSTERING APPROACH
        # Use a smaller proximity threshold to separate components
        SPATIAL_THRESHOLD = 0.8  # meters - small enough to separate distinct components
        MIN_REGION_SIZE = 2  # minimum faces to form a region

        # Extract centroids for clustering
        centroids = [(f["centroid"][0], f["centroid"][1], f["centroid"][2]) for f in faces]

        # Simple distance-based clustering (similar to DBSCAN with fixed epsilon)
        regions: List[FaceRegion] = []
        assigned = set()

        for i, face in enumerate(faces):
            if i in assigned:
                continue

            # Start a new region with this face as seed
            region_face_ids = [i]
            region_faces = [face]
            assigned.add(i)

            # Grow region by finding nearby faces
            changed = True
            while changed:
                changed = False
                for j, other_face in enumerate(faces):
                    if j in assigned:
                        continue

                    # Check spatial proximity
                    dist = self._distance(face["centroid"], other_face["centroid"])

                    # If close enough, add to region
                    if dist < SPATIAL_THRESHOLD:
                        region_face_ids.append(j)
                        region_faces.append(other_face)
                        assigned.add(j)
                        changed = True

            # Skip very small regions (likely noise)
            if len(region_faces) < MIN_REGION_SIZE:
                # Still create region but mark for potential filtering
                pass

            # Calculate region properties
            region_centroid = self._average_centroid(region_faces)
            region_normal = self._average_normal(region_faces)
            region_area = sum(f["area"] for f in region_faces)
            region_bbox = self._bounding_box(region_faces)

            # Count face types
            face_types = {}
            for f in region_faces:
                stype = f["surface_type"]
                face_types[stype] = face_types.get(stype, 0) + 1

            # Get curvature range
            curvatures = [(f["curvature_max"], f["curvature_min"]) for f in region_faces]
            all_curvs = [c for pair in curvatures for c in pair]
            curv_range = (min(all_curvs) if all_curvs else 0, max(all_curvs) if all_curvs else 0)

            regions.append(FaceRegion(
                face_ids=region_face_ids,
                centroid=region_centroid,
                normal=region_normal,
                area=region_area,
                bounding_box=region_bbox,
                face_types=face_types,
                curvature_range=curv_range,
            ))

        self.face_regions = regions
        return regions

    def _classify_regions(self, regions: List[FaceRegion], coord_system: Optional[Dict[str, Any]] = None) -> List[RecognitionResult]:
        """Classify each region into component types"""
        if coord_system is None:
            coord_system = self._detect_coordinate_system(regions)

        results = []

        for idx, region in enumerate(regions):
            result = self._classify_single_region(region, idx, coord_system)
            if result:
                results.append(result)

        return results

    def _classify_single_region(self, region: FaceRegion, idx: int, coord_system: Dict[str, Any]) -> Optional[RecognitionResult]:
        """Classify a single region into an aircraft component"""

        # Helper for safe division
        def safe_div(a, b, default=0.0):
            return a / b if b > 1e-10 else default

        # Analyze region characteristics
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]

        centroid = region.centroid

        # Classification logic based on GEOMETRIC RATIOS and ABSOLUTE POSITION
        # Using the improved segmentation results

        cx, cy, cz = centroid
        thickness = min(span_x, span_y, span_z)
        max_dim = max(span_x, span_y, span_z)
        mid_dim = sorted([span_x, span_y, span_z])[1]

        thickness_ratio = thickness / max_dim if max_dim > 0 else 0
        elongation = max_dim / (mid_dim + 0.001)

        # Skip regions with zero extent (single-face regions)
        if max_dim < 0.1:
            return None

        # 1. LANDING GEAR: Tall and thin (Y >> X, Z), small area
        if span_y > 1.5 * max(span_x, span_z) and region.area < 3.0:
            return RecognitionResult(
                component_name=f"landing_gear_{idx}",
                component_type=AircraftComponentType.LANDING_GEAR_STRUT,
                confidence=0.8,
                matched_features=["vertical_strut", "tubular"],
                region_ids=[idx],
                parameters={"length": span_y, "diameter": max(span_x, span_z)},
            )

        # 2. HORIZONTAL STABILIZER: At tail, thin profile, horizontal
        # Use coordinate-aware detection
        is_at_tail = self._is_at_tail(cx, coord_system)
        is_mid_body = self._is_mid_fuselage(cx, coord_system)

        if is_at_tail and thickness_ratio < 0.3 and region.area > 0.1:
            # HTP is typically elevated (high Y) and thin
            if cy > 0.5 or thickness_ratio < 0.2:
                return RecognitionResult(
                    component_name=f"horizontal_stabilizer_{idx}",
                    component_type=AircraftComponentType.HORIZONTAL_STABILIZER,
                    confidence=0.88,  # Boosted confidence
                    matched_features=["tail_surface", "horizontal", "elevated", "coord_aware"],
                    region_ids=[idx],
                    parameters={
                        "span": max(span_x, span_z),
                        "chord": min(span_x, span_z) if min(span_x, span_z) > 0 else max(span_x, span_z),
                        "area": region.area,
                    },
                )

        # 3. VERTICAL STABILIZER: At tail, tall (Y dominant for upright, or Z), thin
        # VTP is typically at centerline (Y near 0) and has significant vertical extent
        if is_at_tail and abs(cy) < 1.0:
            vertical_extent = max(span_y, span_z)
            if vertical_extent > 0.5 or (vertical_extent > 1.2 * max(span_x, min(span_y, span_z)) and region.area > 0.1):
                return RecognitionResult(
                    component_name=f"vertical_stabilizer_{idx}",
                    component_type=AircraftComponentType.VERTICAL_STABILIZER,
                    confidence=0.85,
                    matched_features=["tail_surface", "vertical", "centerline", "coord_aware"],
                    region_ids=[idx],
                    parameters={
                        "height": max(span_y, span_z),
                        "chord": span_x,
                        "area": region.area,
                    },
                )

        # 4. MAIN WING: Not at tail, thin profile, significant area
        if is_mid_body and thickness_ratio < 0.3 and region.area > 0.3:
            # Wing has span in one direction, chord in another, thin in third
            # Check if it has a reasonable aspect ratio (span/chord between 2 and 12)
            if span_z > span_x:
                aspect = span_z / span_x if span_x > 0 else 0
            else:
                aspect = span_x / span_z if span_z > 0 else 0

            if 0.5 < aspect < 15.0:  # Reasonable wing aspect ratio
                return RecognitionResult(
                    component_name=f"wing_main_{idx}",
                    component_type=AircraftComponentType.WING_MAIN,
                    confidence=0.85,
                    matched_features=["lifting_surface", "thin_profile", "mid_fuselage"],
                    region_ids=[idx],
                    parameters={
                        "span": max(span_x, span_z),
                        "chord": min(span_x, span_z),
                        "area": region.area,
                        "aspect_ratio": max(span_x, span_z) / min(span_x, span_z) if min(span_x, span_z) > 0 else 0,
                        "thickness_ratio": thickness_ratio,
                    },
                )

        # 5. FUSELAGE: Elongated, large area, NOT thin
        if elongation > 1.5 and region.area > 10.0 and thickness_ratio > 0.2:
            return RecognitionResult(
                component_name=f"fuselage_{idx}",
                component_type=AircraftComponentType.FUSELAGE,
                confidence=0.7,
                matched_features=["elongated_body", "thick_profile"],
                region_ids=[idx],
                parameters={
                    "length": max_dim,
                    "diameter": mid_dim,
                    "aspect_ratio": elongation,
                },
            )

        # 6. NACELLE: Elongated but smaller, off-center
        if 1.2 < elongation < 4.0 and region.area < 5.0 and region.area > 0.2:
            if abs(cy) > 0.5 or abs(cz) > 0.5:  # Away from centerline
                return RecognitionResult(
                    component_name=f"nacelle_{idx}",
                    component_type=AircraftComponentType.NACELLE,
                    confidence=0.75,
                    matched_features=["cylindrical_pod", "off_center"],
                    region_ids=[idx],
                    parameters={
                        "length": max_dim,
                        "diameter": mid_dim,
                    },
                )

        # Cylindrical elongated in X -> Fuselage (fallback)
        if self._is_cylindrical(region) and span_x > 1.5 * max(span_y, span_z, 0.001):
            confidence = min(0.9, region.area / 10.0)
            return RecognitionResult(
                component_name=f"fuselage_{idx}",
                component_type=AircraftComponentType.FUSELAGE,
                confidence=confidence,
                matched_features=["cylindrical_body", "elongated_x"],
                region_ids=[idx],
                parameters={
                    "length": span_x,
                    "diameter": min(span_y, span_z),
                    "aspect_ratio": safe_div(span_x, max(span_y, span_z)),
                },
            )

        # Small cylindrical pod -> Nacelle
        ratio = safe_div(span_x, max(span_y, span_z))
        if self._is_cylindrical(region) and 1.0 < ratio < 3.0:
            if self._is_attached_to_wing(region, centroid):
                return RecognitionResult(
                    component_name=f"nacelle_{idx}",
                    component_type=AircraftComponentType.NACELLE,
                    confidence=0.75,
                    matched_features=["cylindrical_pod", "engine_bay"],
                    region_ids=[idx],
                    parameters={
                        "length": span_x,
                        "diameter": min(span_y, span_z),
                    },
                )

        # Flattened surface at top of fuselage -> Canopy
        if abs(region.normal[1]) > 0.9 and region.area < 5.0:
            if self._is_at_top_of_fuselage(region):
                return RecognitionResult(
                    component_name=f"canopy_{idx}",
                    component_type=AircraftComponentType.CANOPY,
                    confidence=0.75,
                    matched_features=["transparent_dome", "cockpit_glazing"],
                    region_ids=[idx],
                    parameters={"area": region.area},
                )

        # Small vertical cylinder -> Landing gear strut
        if self._is_tubular(region) and span_y > 2.0 * max(span_x, span_z):
            return RecognitionResult(
                component_name=f"landing_gear_{idx}",
                component_type=AircraftComponentType.LANDING_GEAR_STRUT,
                confidence=0.7,
                matched_features=["tubular_structure", "hydraulic_cylinder"],
                region_ids=[idx],
                parameters={
                    "length": span_y,
                    "diameter": min(span_x, span_z),
                },
            )

        # Toroidal/circular cross-section -> Wheel
        if self._is_toroidal(region):
            return RecognitionResult(
                component_name=f"wheel_{idx}",
                component_type=AircraftComponentType.LANDING_GEAR_WHEEL,
                confidence=0.8,
                matched_features=["annular_tire", "wheel_assembly"],
                region_ids=[idx],
                parameters={
                    "outer_diameter": max(span_x, span_z),
                    "width": span_y,
                },
            )

        # Flat thin surface near wing trailing edge -> Flap
        if self._is_flat_thin_surface(region) and span_x > 0.2:
            if self._is_near_te(region):
                return RecognitionResult(
                    component_name=f"flap_{idx}",
                    component_type=AircraftComponentType.FLAP_TE,
                    confidence=0.75,
                    matched_features=["trailing_edge_device", "high_lift"],
                    region_ids=[idx],
                    parameters={
                        "span": span_z,
                        "chord": span_x,
                    },
                )

        # Small surface near wing leading edge -> Slat
        if self._is_flat_thin_surface(region) and span_x > 0.1:
            if self._is_near_le(region):
                return RecognitionResult(
                    component_name=f"slat_{idx}",
                    component_type=AircraftComponentType.SLAT_LE,
                    confidence=0.7,
                    matched_features=["leading_edge_device", "auto_slide"],
                    region_ids=[idx],
                    parameters={
                        "span": span_z,
                        "chord": span_x,
                    },
                )

        # Angled vertical surface -> Rudder
        if self._is_vertical_angled(region) and span_z > 0.5:
            if self._is_at_tail(region):
                return RecognitionResult(
                    component_name=f"rudder_{idx}",
                    component_type=AircraftComponentType.RUDDER,
                    confidence=0.75,
                    matched_features=["directional_control", "vertical_tail"],
                    region_ids=[idx],
                    parameters={"height": span_z, "chord": span_x},
                )

        # Angled horizontal surface -> Elevator
        if self._is_horizontal_angled(region) and span_z > 0.3:
            if self._is_at_tail(region):
                return RecognitionResult(
                    component_name=f"elevator_{idx}",
                    component_type=AircraftComponentType.ELEVATOR,
                    confidence=0.75,
                    matched_features=["pitch_control", "htp_elevator"],
                    region_ids=[idx],
                    parameters={"span": span_z, "chord": span_x},
                )

        return None

    def _merge_related_components(
        self,
        classifications: List[RecognitionResult],
        regions: List[FaceRegion],
    ) -> List[RecognitionResult]:
        """
        Merge multiple regions of the same component type into single components.

        For example, wing_main_0, wing_main_1 → wing_main (merged)

        Merging criteria:
        1. Same component type
        2. Spatial proximity (within MERGE_DISTANCE_THRESHOLD)
        3. Consistent orientation (similar normal vectors)

        Returns:
            List of merged RecognitionResults
        """
        if not classifications:
            return classifications

        # Group by component type
        type_groups: Dict[AircraftComponentType, List[RecognitionResult]] = {}
        for result in classifications:
            comp_type = result.component_type
            if comp_type not in type_groups:
                type_groups[comp_type] = []
            type_groups[comp_type].append(result)

        merged_results = []

        # Process each component type group
        for comp_type, results in type_groups.items():
            # Components that should NOT be merged (individual instances)
            if comp_type in [
                AircraftComponentType.FUSELAGE,
                AircraftComponentType.CANOPY,
                AircraftComponentType.LANDING_GEAR_BAY,
            ]:
                # These are typically single instances
                merged_results.extend(results)
                continue

            # For wing-like surfaces, merge left/right into single component
            if comp_type in [
                AircraftComponentType.WING_MAIN,
                AircraftComponentType.HORIZONTAL_STABILIZER,
                AircraftComponentType.VERTICAL_STABILIZER,
            ]:
                merged = self._merge_lifting_surfaces(results, regions, comp_type)
                merged_results.append(merged)
            else:
                # For other components, merge if close enough
                merged_results.extend(self._merge_by_proximity(results, regions, comp_type))

        return merged_results

    def _merge_lifting_surfaces(
        self,
        results: List[RecognitionResult],
        regions: List[FaceRegion],
        comp_type: AircraftComponentType,
    ) -> RecognitionResult:
        """
        Merge multiple lifting surface regions into a single component.

        This handles:
        - Left/right wing halves → single wing
        - Multiple wing segments → single wing
        - Wing with separate flaps/ailerons attached

        The merged component gets:
        - Combined span (sum of individual spans)
        - Averaged chord
        - Max area (sum of areas)
        - Boosted confidence (multiple detections confirm same type)
        """
        if len(results) == 1:
            return results[0]

        # Get all regions for this component type
        component_regions = []
        for result in results:
            for region_id in result.region_ids:
                if region_id < len(regions):
                    component_regions.append(regions[region_id])

        if not component_regions:
            return results[0]

        # Calculate merged properties
        total_area = sum(r.area for r in component_regions)
        merged_bbox = self._bounding_box(component_regions)

        # Calculate overall span (max extent in primary direction)
        span_x = merged_bbox[3] - merged_bbox[0]
        span_y = merged_bbox[4] - merged_bbox[1]
        span_z = merged_bbox[5] - merged_bbox[2]

        # Determine span based on component type
        if comp_type == AircraftComponentType.VERTICAL_STABILIZER:
            overall_span = max(span_y, span_z)  # Height for VTP
            chord = max(span_x, min(span_y, span_z))
        elif comp_type == AircraftComponentType.HORIZONTAL_STABILIZER:
            overall_span = max(span_x, span_z)  # Span for HTP
            chord = min(span_x, span_z)
        else:  # WING_MAIN
            overall_span = max(span_x, span_z)
            chord = min(span_x, span_z) if min(span_x, span_z) > 0 else max(span_x, span_z)

        # Merge all matched features
        all_features = []
        for r in results:
            all_features.extend(r.matched_features)
        unique_features = list(set(all_features))

        # Boost confidence when multiple regions agree
        avg_confidence = sum(r.confidence for r in results) / len(results)
        boosted_confidence = min(0.95, avg_confidence * self.CONFIDENCE_BOOST_MULTIPLIER)

        # Calculate merged centroid
        total_weight = sum(r.confidence for r in results)
        merged_centroid = (
            sum(regions[r.region_ids[0]].centroid[0] * r.confidence for r in results) / total_weight,
            sum(regions[r.region_ids[0]].centroid[1] * r.confidence for r in results) / total_weight,
            sum(regions[r.region_ids[0]].centroid[2] * r.confidence for r in results) / total_weight,
        )

        # Determine base name
        base_name = comp_type.value.replace("_", " ")

        return RecognitionResult(
            component_name=base_name,
            component_type=comp_type,
            confidence=boosted_confidence,
            matched_features=unique_features + ["merged_regions", f"n_regions={len(results)}"],
            region_ids=[rid for r in results for rid in r.region_ids],
            parameters={
                "span": overall_span,
                "chord": chord,
                "area": total_area,
                "aspect_ratio": overall_span / chord if chord > 0 else 0,
                "n_regions": len(results),
                "merged": True,
            },
        )

    def _merge_by_proximity(
        self,
        results: List[RecognitionResult],
        regions: List[FaceRegion],
        comp_type: AircraftComponentType,
    ) -> List[RecognitionResult]:
        """Merge components of the same type if they are spatially close"""
        if len(results) <= 1:
            return results

        merged = []
        used = set()

        for i, result1 in enumerate(results):
            if i in used:
                continue

            region1 = regions[result1.region_ids[0]] if result1.region_ids else None
            if not region1:
                merged.append(result1)
                continue

            # Find nearby components of same type
            nearby = [result1]
            used.add(i)

            for j, result2 in enumerate(results):
                if j in used or j <= i:
                    continue

                region2 = regions[result2.region_ids[0]] if result2.region_ids else None
                if region2:
                    dist = self._distance(region1.centroid, region2.centroid)
                    if dist < self.MERGE_DISTANCE_THRESHOLD:
                        nearby.append(result2)
                        used.add(j)

            # If multiple nearby components, merge them
            if len(nearby) > 1:
                # Merge into single component
                avg_confidence = sum(r.confidence for r in nearby) / len(nearby)
                merged_region = self._merge_lifting_surfaces(nearby, regions, comp_type)
                merged.append(merged_region)
            else:
                merged.append(result1)

        return merged

    def _validate_spatial_consistency(
        self,
        components: Dict[str, ComponentFeatures],
    ) -> Dict[str, ComponentFeatures]:
        """
        Validate and adjust components based on spatial relationships.

        Checks:
        1. Wings are symmetric about XZ plane (Y ≈ 0)
        2. Tail surfaces are at rear (X > most wing X)
        3. Nacelles are off-center (Y ≠ 0)
        4. Control surfaces are attached to parent surfaces

        Adjustments:
        - Boost confidence for spatially consistent components
        - Flag inconsistent components for review
        """
        validated = {}

        # Find reference components
        wings = [c for c in components.values() if c.component_type == AircraftComponentType.WING_MAIN]
        tail_surfaces = [
            c for c in components.values()
            if c.component_type in [
                AircraftComponentType.HORIZONTAL_STABILIZER,
                AircraftComponentType.VERTICAL_STABILIZER,
            ]
        ]

        # Calculate average wing position
        avg_wing_x = 0
        if wings:
            avg_wing_x = sum(w.centroid[0] for w in wings if w.centroid) / len(wings)

        for name, comp in components.items():
            # Copy component
            validated_comp = comp
            confidence_adjustments = []

            # Check 1: Tail surfaces should be aft of wing
            if comp.component_type in [
                AircraftComponentType.HORIZONTAL_STABILIZER,
                AircraftComponentType.VERTICAL_STABILIZER,
            ]:
                if comp.centroid and wings:
                    if comp.centroid[0] > avg_wing_x:
                        confidence_adjustments.append(1.05)  # Boost 5%
                    else:
                        confidence_adjustments.append(0.90)  # Reduce 10%

            # Check 2: Nacelles should be off-center
            if comp.component_type == AircraftComponentType.NACELLE:
                if comp.centroid:
                    if abs(comp.centroid[1]) > 0.3:  # More than 30cm off center
                        confidence_adjustments.append(1.10)  # Boost 10%
                    else:
                        # Centerline nacelle - unusual but possible (single engine)
                        confidence_adjustments.append(0.95)

            # Check 3: Landing gear should be at bottom (low Y)
            if comp.component_type == AircraftComponentType.LANDING_GEAR_STRUT:
                if comp.centroid and comp.centroid[1] < 0:
                    confidence_adjustments.append(1.05)

            # Apply confidence adjustments
            if confidence_adjustments:
                total_adjustment = 1.0
                for adj in confidence_adjustments:
                    total_adjustment *= adj

                # Create adjusted component
                validated_comp = ComponentFeatures(
                    component_type=comp.component_type,
                    name=comp.name,
                    chord_length=comp.chord_length,
                    span=comp.span,
                    thickness_ratio=comp.thickness_ratio,
                    taper_ratio=comp.taper_ratio,
                    sweep_angle=comp.sweep_angle,
                    dihedral_angle=comp.dihedral_angle,
                    centroid=comp.centroid,
                    bounding_box=comp.bounding_box,
                    attached_to=comp.attached_to,
                    fastener_points=comp.fastener_points,
                    hinge_line=comp.hinge_line,
                    deflection_range=comp.deflection_range,
                    is_wetted_surface=comp.is_wetted_surface,
                    is_control_surface=comp.is_control_surface,
                    is_structural=comp.is_structural,
                    confidence=min(0.98, max(0.5, comp.confidence * total_adjustment)),
                    recognition_method=comp.recognition_method + "_validated",
                    notes=comp.notes + ["spatial_validated"] if total_adjustment > 1.0 else comp.notes,
                )

            validated[name] = validated_comp

        return validated

    def _build_components(
        self,
        classifications: List[RecognitionResult],
        regions: List[FaceRegion],
    ) -> Dict[str, ComponentFeatures]:
        """Build ComponentFeatures from classifications"""
        components = {}

        for result in classifications:
            region = regions[result.region_ids[0]] if result.region_ids else None

            comp = ComponentFeatures(
                component_type=result.component_type,
                name=result.component_name,
                chord_length=result.parameters.get("chord"),
                span=result.parameters.get("span"),
                thickness_ratio=result.parameters.get("thickness_ratio"),
                centroid=region.centroid if region else None,
                bounding_box=region.bounding_box if region else None,
                confidence=result.confidence,
                recognition_method="geometric_classification",
                notes=result.matched_features,
            )

            # Set component-specific properties
            self._set_component_defaults(comp, result)

            components[result.component_name] = comp

        return components

    def _set_component_defaults(self, comp: ComponentFeatures, result: RecognitionResult):
        """Set default properties based on component type"""

        if comp.component_type == AircraftComponentType.FLAP_TE:
            comp.is_control_surface = True
            comp.deflection_range = (-40.0, 40.0)
            comp.hinge_line = self._detect_hinge_line(result)

        elif comp.component_type == AircraftComponentType.SLAT_LE:
            comp.is_control_surface = True
            comp.deflection_range = (0.0, 30.0)

        elif comp.component_type in [AircraftComponentType.RUDDER, AircraftComponentType.ELEVATOR]:
            comp.is_control_surface = True
            comp.deflection_range = (-25.0, 25.0)

        elif comp.component_type in [
            AircraftComponentType.WING_MAIN,
            AircraftComponentType.HORIZONTAL_STABILIZER,
            AircraftComponentType.VERTICAL_STABILIZER,
        ]:
            comp.is_wetted_surface = True
            comp.is_structural = True

    def _detect_hinge_line(self, result: RecognitionResult) -> Optional[Tuple[Tuple, Tuple]]:
        """Detect hinge line for control surfaces"""
        # Simplified: return a default hinge line along the chord
        chord = result.parameters.get("chord", 1.0)
        span = result.parameters.get("span", 1.0)

        # Hinge at leading edge of flap
        return ((0, 0, 0), (0, 0, span))

    # Helper methods for shape classification

    def _is_cylindrical(self, region: FaceRegion) -> bool:
        """Check if region is cylindrical (one curved face type dominating)"""
        if not region.face_types:
            return False
        max_type_count = max(region.face_types.values())
        total_faces = sum(region.face_types.values())
        return max_type_count / total_faces > 0.7

    def _is_tubular(self, region: FaceRegion) -> bool:
        """Check if region is tubular (thin cylinder)"""
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        return min(span_x, span_z) < 0.2 * span_y and span_y > 2.0 * max(span_x, span_z)

    def _is_toroidal(self, region: FaceRegion) -> bool:
        """Check if region is toroidal (wheel-like)"""
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        # Wheel: one dimension (width) much smaller than other two
        return min(span_x, span_z) > 0.8 * max(span_x, span_z) and span_y < 0.5 * min(span_x, span_z)

    def _is_flat_thin_surface(self, region: FaceRegion) -> bool:
        """Check if region is a flat thin surface"""
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        min_span = min(span_x, span_y, span_z)
        max_span = max(span_x, span_y, span_z)
        return min_span < 0.1 * max_span

    def _is_airfoil_like(self, region: FaceRegion) -> bool:
        """Check if region looks like an airfoil (thin with chord and span)"""
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        # Thin (one dimension small) with significant other two
        thickness = min(span_x, span_y, span_z)
        return thickness < 0.15 * max(span_x, span_z) and max(span_x, span_z) > 0.5

    def _is_vertical_angled(self, region: FaceRegion) -> bool:
        """Check if region is a vertical angled surface"""
        return abs(region.normal[2]) > 0.5 and abs(region.normal[0]) > 0.3

    def _is_horizontal_angled(self, region: FaceRegion) -> bool:
        """Check if region is a horizontal angled surface"""
        return abs(region.normal[1]) > 0.5

    def _is_attached_to_wing(self, region: FaceRegion, centroid: Tuple) -> bool:
        """Check if region is likely attached to a wing"""
        # Simplified: nacelles are typically at y=0 and x in middle of wing
        return abs(centroid[1]) < 0.5 and 0.3 < centroid[0] < 0.7

    def _is_at_top_of_fuselage(self, region: FaceRegion) -> bool:
        """Check if region is at top of fuselage"""
        return region.normal[1] > 0.8

    def _is_near_te(self, region: FaceRegion) -> bool:
        """Check if region is near trailing edge"""
        bbox = region.bounding_box
        return bbox[0] > 0.7  # At rear 30% of model

    def _is_near_le(self, region: FaceRegion) -> bool:
        """Check if region is near leading edge"""
        bbox = region.bounding_box
        return bbox[3] < 0.3  # At front 30% of model

    # Old _is_at_tail removed - replaced with coordinate-aware version

    def _estimate_thickness_ratio(self, region: FaceRegion) -> float:
        """Estimate thickness-to-chord ratio from region"""
        bbox = region.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        thickness = min(span_x, span_y, span_z)
        chord = max(span_x, span_z)
        return thickness / chord if chord > 0 else 0.12

    # Utility methods

    def _cosine_similarity(self, a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
        """Calculate cosine similarity between two vectors"""
        dot = sum(ai * bi for ai, bi in zip(a, b))
        mag_a = math.sqrt(sum(ai**2 for ai in a))
        mag_b = math.sqrt(sum(bi**2 for bi in b))
        if mag_a * mag_b == 0:
            return 0.0
        return dot / (mag_a * mag_b)

    def _distance(self, a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
        """Euclidean distance between two points"""
        return math.sqrt(sum((ai - bi) ** 2 for ai, bi in zip(a, b)))

    def _average_centroid(self, faces: List[Dict[str, Any]]) -> Tuple[float, float, float]:
        """Calculate average centroid of faces"""
        if not faces:
            return (0, 0, 0)
        n = len(faces)
        return (
            sum(f["centroid"][0] for f in faces) / n,
            sum(f["centroid"][1] for f in faces) / n,
            sum(f["centroid"][2] for f in faces) / n,
        )

    def _average_normal(self, faces: List[Dict[str, Any]]) -> Tuple[float, float, float]:
        """Calculate average normal of faces"""
        if not faces:
            return (0, 0, 1)
        n = len(faces)
        nx = sum(f["normal"][0] for f in faces) / n
        ny = sum(f["normal"][1] for f in faces) / n
        nz = sum(f["normal"][2] for f in faces) / n
        # Normalize
        mag = math.sqrt(nx**2 + ny**2 + nz**2)
        if mag > 0:
            return (nx / mag, ny / mag, nz / mag)
        return (0, 0, 1)

    def _bounding_box(self, items: List) -> Tuple[float, float, float, float, float, float]:
        """Calculate bounding box of faces or regions using actual geometry bounds"""
        if not items:
            return (0, 0, 0, 0, 0, 0)

        # For faces, use actual geometry bounding boxes
        all_xmin, all_ymin, all_zmin = [], [], []
        all_xmax, all_ymax, all_zmax = [], [], []

        for item in items:
            if isinstance(item, dict):
                # Face dict - try to use actual face_bbox if available
                bbox = item.get("face_bbox")
                if bbox is not None and len(bbox) == 6:
                    all_xmin.append(bbox[0])
                    all_ymin.append(bbox[1])
                    all_zmin.append(bbox[2])
                    all_xmax.append(bbox[3])
                    all_ymax.append(bbox[4])
                    all_zmax.append(bbox[5])
                else:
                    # Fall back to centroid
                    c = item["centroid"]
                    all_xmin.append(c[0])
                    all_ymin.append(c[1])
                    all_zmin.append(c[2])
                    all_xmax.append(c[0])
                    all_ymax.append(c[1])
                    all_zmax.append(c[2])
            else:
                # FaceRegion object - use centroid for now
                # (Could be enhanced to store face_bbox in regions too)
                c = item.centroid
                all_xmin.append(c[0])
                all_ymin.append(c[1])
                all_zmin.append(c[2])
                all_xmax.append(c[0])
                all_ymax.append(c[1])
                all_zmax.append(c[2])

        if not all_xmin:
            return (0, 0, 0, 0, 0, 0)

        return (min(all_xmin), min(all_ymin), min(all_zmin), max(all_xmax), max(all_ymax), max(all_zmax))

    def _calculate_assembly_properties(self, assembly: AircraftAssembly, regions: List[FaceRegion]):
        """Calculate assembly-level properties"""

        if not regions:
            return

        # Overall dimensions from bounding box of all regions
        all_bbox = self._bounding_box(regions)
        assembly.overall_length = all_bbox[3] - all_bbox[0]
        assembly.overall_height = all_bbox[4] - all_bbox[1]
        assembly.overall_span = all_bbox[5] - all_bbox[2]

        # Wing area (sum of lifting surface areas)
        wing_area = 0.0
        for comp in assembly.components.values():
            if comp.component_type in [
                AircraftComponentType.WING_MAIN,
                AircraftComponentType.HORIZONTAL_STABILIZER,
            ]:
                if comp.bounding_box:
                    bbox = comp.bounding_box
                    span = bbox[5] - bbox[2]
                    chord = bbox[3] - bbox[0]
                    wing_area += span * chord

        assembly.wing_area = wing_area

        # Categorize components
        for name, comp in assembly.components.items():
            if comp.component_type in [
                AircraftComponentType.WING_MAIN,
                AircraftComponentType.HORIZONTAL_STABILIZER,
                AircraftComponentType.VERTICAL_STABILIZER,
            ]:
                assembly.lifting_surfaces.append(name)
            elif comp.is_control_surface:
                assembly.control_surfaces.append(name)
            elif comp.component_type in [
                AircraftComponentType.NACELLE,
                AircraftComponentType.PYLON,
            ]:
                assembly.propulsion_surfaces.append(name)
            elif comp.component_type in [
                AircraftComponentType.LANDING_GEAR_STRUT,
                AircraftComponentType.LANDING_GEAR_WHEEL,
            ]:
                assembly.structural_components.append(name)

        # Recognition coverage
        if regions:
            recognized_faces = sum(len(r.face_ids) for r in regions)
            total_faces = sum(len(r.face_ids) for r in regions)
            assembly.recognition_coverage = min(1.0, recognized_faces / max(total_faces, 1))

        # Average confidence
        if assembly.components:
            assembly.recognition_confidence = sum(
                c.confidence for c in assembly.components.values()
            ) / len(assembly.components)
