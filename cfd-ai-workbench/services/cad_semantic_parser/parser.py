"""
CAD Semantic Parser

Parses STEP/IGES files and extracts:
- Topological structure (faces, edges, vertices)
- Geometric properties (areas, volumes, bounding box)
- Curvature analysis (principal curvatures, gaussian)
- Airfoil feature recognition (leading edge, trailing edge, surfaces)
"""

from __future__ import annotations

import math
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class FaceInfo:
    """Information about a face"""
    face_id: int
    area: float
    centroid: Tuple[float, float, float]
    normal: Tuple[float, float, float]
    curvature_max: float
    curvature_min: float
    is_plane: bool
    is_curved: bool
    face_type: str  # "plane", "cylinder", "sphere", "bezier", "other"


@dataclass
class EdgeInfo:
    """Information about an edge"""
    edge_id: int
    length: float
    start_point: Tuple[float, float, float]
    end_point: Tuple[float, float, float]
    is_linear: bool
    curvature: float
    curve_type: str  # "line", "circle", "ellipse", "bezier", "other"


@dataclass
class VertexInfo:
    """Information about a vertex"""
    vertex_id: int
    x: float
    y: float
    z: float


@dataclass
class BoundingBox:
    """Bounding box of the geometry"""
    x_min: float
    y_min: float
    z_min: float
    x_max: float
    y_max: float
    z_max: float

    @property
    def x_len(self) -> float:
        return self.x_max - self.x_min

    @property
    def y_len(self) -> float:
        return self.y_max - self.y_min

    @property
    def z_len(self) -> float:
        return self.z_max - self.z_min

    @property
    def centroid(self) -> Tuple[float, float, float]:
        return (
            (self.x_min + self.x_max) / 2,
            (self.y_min + self.y_max) / 2,
            (self.z_min + self.z_max) / 2,
        )


@dataclass
class TopologyResult:
    """Result of topological analysis"""
    file_path: str
    solid_count: int
    face_count: int
    edge_count: int
    vertex_count: int
    total_volume: float
    total_surface_area: float
    bounding_box: BoundingBox
    faces: List[FaceInfo] = field(default_factory=list)
    edges: List[EdgeInfo] = field(default_factory=list)
    vertices: List[VertexInfo] = field(default_factory=list)
    parse_time: float = 0.0


@dataclass
class AirfoilFeatures:
    """Recognized airfoil features"""
    chord_length: float
    max_thickness: float
    max_thickness_ratio: float
    max_camber: float
    max_camber_ratio: float
    max_camber_location: float
    leading_edge_point: Tuple[float, float, float]
    leading_edge_radius: float
    trailing_edge_point: Tuple[float, float, float]
    trailing_edge_angle: float
    is_symmetric: bool
    confidence: float
    naca_designation: Optional[str] = None  # e.g., "NACA 4412"
    naca_type: Optional[str] = None  # "4-digit", "5-digit", "6-series", or None


@dataclass
class FlapFeatures:
    """Recognized flap/control surface features"""
    flap_type: str  # "trailing_edge_flap", "leading_edge_slat", "aileron", "elevator", "rudder"
    hinge_line: Tuple[Tuple[float, float, float], Tuple[float, float, float]]  # Start and end points
    hinge_axis: Tuple[float, float, float]  # Direction vector
    flap_chord: float  # Chord length of the flap
    flap_span: float  # Span extent of the flap
    deflection_angle: float = 0.0  # Current deflection in degrees
    is_deflectable: bool = True
    confidence: float = 0.0


@dataclass
class WingBoxFeatures:
    """Recognized wing box structure"""
    front_spar_location: float  # As fraction of chord
    rear_spar_location: float  # As fraction of chord
    spar_web_height: float  # Height of spar web
    rib_locations: List[float]  # List of rib positions as fraction of span
    rib_count: int = 0
    fuel_volume: Optional[float] = None  # Fuel tank volume if detected


@dataclass
class SemanticModel:
    """Complete semantic model of the CAD geometry"""
    geometry_type: str  # "airfoil", "wing", "complex", "unknown"
    identified_features: List[str]  # ["leading_edge", "trailing_edge", "upper_surface", ...]
    topology: TopologyResult
    airfoil: Optional[AirfoilFeatures] = None
    flap: Optional[FlapFeatures] = None  # Detected flap/control surface
    symmetry_plane: Optional[str] = None  # "xy", "xz", "yz", or None
    confidence: float = 0.0
    raw_data: Dict[str, Any] = field(default_factory=dict)


class CADSemanticParser:
    """
    CAD Semantic Parser using OpenCASCADE via cadquery.

    Provides deep analysis of STEP/IGES files to extract:
    - Topological structure
    - Geometric properties
    - Airfoil features (for airfoil-like geometries)
    """

    def __init__(self):
        self._shape = None
        self._topology: Optional[TopologyResult] = None
        self._semantic: Optional[SemanticModel] = None

    def load_file(self, file_path: str) -> SemanticModel:
        """
        Load and parse a STEP or IGES file.

        Args:
            file_path: Path to the STEP/IGES file

        Returns:
            SemanticModel with full analysis results
        """
        start_time = time.time()

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in [".step", ".stp", ".iges", ".igs"]:
            raise ValueError(f"Unsupported file format: {suffix}")

        logger.info(f"Loading CAD file: {file_path}")

        # Import cadquery - this may take a few seconds
        import cadquery as cq

        # Read the file
        if suffix in [".step", ".stp"]:
            self._shape = cq.importers.importStep(str(path))
        else:
            self._shape = cq.importers.importIges(str(path))

        logger.info(f"CAD file loaded successfully")

        # Perform analysis
        self._topology = self._analyze_topology(file_path, start_time)
        self._semantic = self._build_semantic_model()

        return self._semantic

    def _analyze_topology(self, file_path: str, start_time: float) -> TopologyResult:
        """Analyze the topological structure of the loaded shape"""
        import cadquery as cq
        from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX
        from OCP.TopExp import TopExp_Explorer
        from OCP.BRepBndLib import BRepBndLib
        from OCP.Bnd import Bnd_Box

        shape = self._shape
        solid = shape.val()

        # Get bounding box using cadquery's high-level API
        bbox = solid.BoundingBox()
        bbox_result = BoundingBox(
            x_min=bbox.xmin,
            y_min=bbox.ymin,
            z_min=bbox.zmin,
            x_max=bbox.xmax,
            y_max=bbox.ymax,
            z_max=bbox.zmax,
        )

        # Get volume and surface area using cadquery's high-level API
        volume = solid.Volume()
        surface_area = solid.Area()

        # Analyze faces using cadquery's Face objects
        face_count = 0
        faces = []
        for i, cq_face in enumerate(solid.Faces()):
            face_id = i

            # Get face geometry type
            geom_type = cq_face.geomType()

            # Get area and centroid
            area = cq_face.Area()
            cog = cq_face.CenterOfBoundBox()

            # Try to get normal and curvature info
            normal_vec = (0.0, 0.0, 1.0)
            curv_max = 0.0
            curv_min = 0.0
            is_plane = False
            is_curved = False

            if geom_type == "PLANE":
                is_plane = True
                face_type = "plane"
                # Try to get normal from the face
                try:
                    # Get the wrapped OCC face and extract normal
                    from OCP.BRepAdaptor import BRepAdaptor_Surface
                    from OCP.GeomAbs import GeomAbs_Plane
                    wrapped_face = cq_face.wrapped
                    adapter = BRepAdaptor_Surface(wrapped_face)
                    if adapter.GetType() == GeomAbs_Plane:
                        plane = adapter.Plane()
                        normal = plane.Axis().Direction()
                        normal_vec = (normal.X(), normal.Y(), normal.Z())
                except Exception:
                    pass
            elif geom_type == "CYLINDER":
                face_type = "cylinder"
                is_curved = True
                try:
                    from OCP.BRepAdaptor import BRepAdaptor_Surface
                    from OCP.GeomAbs import GeomAbs_Cylinder
                    wrapped_face = cq_face.wrapped
                    adapter = BRepAdaptor_Surface(wrapped_face)
                    if adapter.GetType() == GeomAbs_Cylinder:
                        curv_max = 1.0 / adapter.Cylinder().Radius()
                except Exception:
                    pass
            elif geom_type == "SPHERE":
                face_type = "sphere"
                is_curved = True
            else:
                face_type = "bezier"  # General curved surface
                is_curved = True

            face_info = FaceInfo(
                face_id=face_id,
                area=area,
                centroid=(cog.x, cog.y, cog.z),
                normal=normal_vec,
                curvature_max=curv_max,
                curvature_min=curv_min,
                is_plane=is_plane,
                is_curved=is_curved,
                face_type=face_type,
            )
            faces.append(face_info)
            face_count += 1

        # Analyze edges using cadquery's Edge objects
        edge_count = 0
        edges = []
        for i, cq_edge in enumerate(solid.Edges()):
            edge_id = i

            # Get edge geometry type
            geom_type = cq_edge.geomType()

            # Get length
            length = cq_edge.Length()

            # Get start and end points
            verts = cq_edge.Vertices()
            if len(verts) >= 2:
                start_point = (verts[0].X, verts[0].Y, verts[0].Z)
                end_point = (verts[1].X, verts[1].Y, verts[1].Z)
            else:
                start_point = (0.0, 0.0, 0.0)
                end_point = (0.0, 0.0, 0.0)

            # Determine if edge is linear
            is_linear = geom_type == "LINE"

            edge_info = EdgeInfo(
                edge_id=edge_id,
                length=length,
                start_point=start_point,
                end_point=end_point,
                is_linear=is_linear,
                curvature=0.0 if is_linear else 1.0,
                curve_type="line" if is_linear else geom_type.lower(),
            )
            edges.append(edge_info)
            edge_count += 1

        # Count vertices
        vertex_count = len(solid.Vertices())

        parse_time = time.time() - start_time

        return TopologyResult(
            file_path=file_path,
            solid_count=1,  # cadquery typically loads as single solid
            face_count=face_count,
            edge_count=edge_count,
            vertex_count=vertex_count,
            total_volume=volume,
            total_surface_area=surface_area,
            bounding_box=bbox_result,
            faces=faces,
            edges=edges,
            parse_time=parse_time,
        )

    def _build_semantic_model(self) -> SemanticModel:
        """Build semantic model from topology"""
        if self._topology is None:
            raise RuntimeError("No topology loaded. Call load_file() first.")

        topology = self._topology
        bbox = topology.bounding_box

        # Try to recognize airfoil features
        airfoil_features = self._recognize_airfoil(topology)

        # Try to detect flap/control surface
        flap_features = self._detect_flap(topology, bbox)

        # Determine geometry type
        if airfoil_features and airfoil_features.confidence > 0.7:
            geometry_type = "airfoil"
            identified_features = [
                "leading_edge",
                "trailing_edge",
                "upper_surface",
                "lower_surface",
            ]
            if bbox.z_len / bbox.x_len > 0.1:
                identified_features.append("wing_span")
            confidence = airfoil_features.confidence
        else:
            geometry_type = "complex"
            identified_features = ["general_geometry"]
            confidence = 0.5

        # Add flap to identified features if detected
        if flap_features:
            identified_features.append(f"control_surface:{flap_features.flap_type}")
            identified_features.append("hinge_line")
            confidence = max(confidence, flap_features.confidence)

        # Check for symmetry
        symmetry_plane = self._detect_symmetry(topology)

        return SemanticModel(
            geometry_type=geometry_type,
            identified_features=identified_features,
            topology=topology,
            airfoil=airfoil_features,
            flap=flap_features,
            symmetry_plane=symmetry_plane,
            confidence=confidence,
            raw_data={
                "face_types": self._count_face_types(topology),
                "edge_types": self._count_edge_types(topology),
            },
        )

    def _recognize_airfoil(self, topology: TopologyResult) -> Optional[AirfoilFeatures]:
        """Attempt to recognize airfoil features from geometry"""
        bbox = topology.bounding_box

        # Basic airfoil dimensions from bounding box
        chord_length = bbox.x_len  # Typically along X axis
        span = bbox.z_len  # Typically along Z axis
        thickness = bbox.y_len  # Maximum thickness

        if chord_length <= 0 or span <= 0 or thickness <= 0:
            return None

        thickness_ratio = thickness / chord_length

        # Classify faces into upper/lower surfaces based on normal and centroid
        upper_faces = []
        lower_faces = []
        leading_edge_candidates = []
        trailing_edge_candidates = []

        for face in topology.faces:
            cx, cy, cz = face.centroid
            nx, ny, nz = face.normal

            # Upper surface: normal pointing upward (positive Y) or centroid above midplane
            if ny > 0.5 or (cy > 0 and abs(ny) > abs(nx) and abs(ny) > abs(nz)):
                upper_faces.append(face)
            # Lower surface: normal pointing downward (negative Y) or centroid below midplane
            elif ny < -0.5 or (cy < 0 and abs(ny) > abs(nx) and abs(ny) > abs(nz)):
                lower_faces.append(face)

            # Leading edge candidates: faces with high curvature at minimum X
            if face.face_type == "cylinder" and cx < bbox.x_min + chord_length * 0.15:
                leading_edge_candidates.append(face)

            # Trailing edge candidates: faces at maximum X
            if cx > bbox.x_max - chord_length * 0.1:
                trailing_edge_candidates.append(face)

        # Find leading edge point (minimum X with significant curvature)
        if leading_edge_candidates:
            # Find the face with maximum curvature at minimum X
            best_le = min(leading_edge_candidates, key=lambda f: f.centroid[0])
            leading_edge_point = best_le.centroid
            # Estimate leading edge radius from cylinder curvature
            leading_edge_radius = 1.0 / best_le.curvature_max if best_le.curvature_max > 0 else 0.02 * chord_length
        else:
            # Fallback: use bounding box minimum X
            leading_edge_point = (bbox.x_min, 0.0, bbox.z_min)
            leading_edge_radius = 0.02 * chord_length

        # Find trailing edge point (maximum X)
        if trailing_edge_candidates:
            best_te = max(trailing_edge_candidates, key=lambda f: f.centroid[0])
            trailing_edge_point = best_te.centroid
        else:
            trailing_edge_point = (bbox.x_max, 0.0, bbox.z_max)

        # Calculate camber from upper/lower surface centroids
        upper_y = sum(f.centroid[1] for f in upper_faces) / len(upper_faces) if upper_faces else thickness / 2
        lower_y = sum(f.centroid[1] for f in lower_faces) / len(lower_faces) if lower_faces else -thickness / 2
        camber = (upper_y - lower_y) / 2  # Max camber is half the difference
        camber_ratio = camber / chord_length if chord_length > 0 else 0.0
        max_camber_location = 0.4 if camber_ratio > 0.01 else 0.0  # Typical for NACA 4-digit

        # Estimate trailing edge angle from geometry
        # Look for sharp edges at trailing edge (high curvature in one direction only)
        te_angle = 10.0  # Default
        for edge in topology.edges:
            if not edge.is_linear and edge.curve_type == "circle":
                # Check if this edge is near the trailing edge
                edge_x = (edge.start_point[0] + edge.end_point[0]) / 2
                if edge_x > bbox.x_max - chord_length * 0.15:
                    # This could be the trailing edge curvature
                    te_angle = 12.0  # Typical value
                    break

        # Check if symmetric (camber close to 0)
        is_symmetric = abs(camber_ratio) < 0.01

        # Confidence based on how "airfoil-like" the geometry is
        confidence = 0.0
        if 0.03 < thickness_ratio < 0.25:  # Reasonable thickness ratio
            confidence += 0.25
        if span / chord_length > 0.5:  # Has meaningful span
            confidence += 0.15
        if len(topology.faces) > 5:  # Has multiple faces
            confidence += 0.15
        if len(upper_faces) > 0 and len(lower_faces) > 0:  # Has upper/lower separation
            confidence += 0.20
        if len(leading_edge_candidates) > 0:  # Has leading edge feature
            confidence += 0.15
        if abs(camber_ratio) < 0.05 or camber_ratio > 0.02:  # Reasonable camber
            confidence += 0.10

        if confidence < 0.5:
            return None

        # Fit NACA profile
        naca_designation, naca_type = self._fit_naca_profile(
            thickness_ratio, camber_ratio, max_camber_location
        )

        return AirfoilFeatures(
            chord_length=chord_length,
            max_thickness=thickness,
            max_thickness_ratio=thickness_ratio,
            max_camber=camber,
            max_camber_ratio=camber_ratio,
            max_camber_location=max_camber_location,
            leading_edge_point=leading_edge_point,
            leading_edge_radius=leading_edge_radius,
            trailing_edge_point=trailing_edge_point,
            trailing_edge_angle=te_angle,
            is_symmetric=is_symmetric,
            confidence=min(confidence, 0.95),
            naca_designation=naca_designation,
            naca_type=naca_type,
        )

    def _fit_naca_profile(
        self, thickness_ratio: float, camber_ratio: float, camber_location: float
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Fit NACA 4-digit or 5-digit profile to the measured parameters.

        NACA 4-digit: M P TT
          M = maximum camber (in % of chord)
          P = location of maximum camber (in tenths of chord)
          TT = maximum thickness (in % of chord)

        NACA 5-digit: M M P TT
          First digit is 1/2 of the design lift coefficient (in tenths)
          Second digit is twice the location of max camber (in tenths of chord)
          P = zero for 5-digit series
          TT = maximum thickness (in % of chord)

        Returns:
            Tuple of (naca_designation, naca_type) or (None, None) if not a close match
        """
        # Round to nearest 1% for thickness
        t_percent = round(thickness_ratio * 100)

        if camber_ratio < 0.005:
            # Symmetric airfoil - NACA 00XX
            if 6 <= t_percent <= 24:
                return f"NACA 00{t_percent:02d}", "4-digit"
            return None, None

        # For cambered airfoils, calculate M and P
        m_percent = round(camber_ratio * 100)  # max camber
        p_tenths = round(camber_location * 10)  # location in tenths

        # Clamp values to valid NACA ranges
        m_percent = max(0, min(9, m_percent))
        p_tenths = max(0, min(9, p_tenths))

        # Check if it matches a 4-digit profile
        if m_percent > 0:
            naca_4digit = f"NACA {m_percent}{p_tenths}{t_percent:02d}"
            return naca_4digit, "4-digit"

        # Could be a 5-digit series for higher camber
        if m_percent >= 2:
            # 5-digit series: first digit is 1/2 of design Cl * 10, second is 2*location
            cl_design = round(m_percent * 2)  # design lift coefficient in tenths
            p_5digit = p_tenths * 2
            naca_5digit = f"NACA {cl_design}{p_5digit:02d}{t_percent:02d}"
            return naca_5digit, "5-digit"

        return None, None

    def _detect_flap(self, topology: TopologyResult, bbox: BoundingBox) -> Optional[FlapFeatures]:
        """
        Attempt to detect flap/control surface features from geometry.

        A flap is typically characterized by:
        - A separate geometric region near the trailing edge
        - A hinge line (straight edge) separating it from the main wing
        - The hinge line is usually parallel to the span direction (Z axis)
        """
        chord = bbox.x_len
        span = bbox.z_len

        # Find potential hinge lines - straight edges near the trailing edge
        hinge_candidates = []
        for edge in topology.edges:
            # Hinge line should be:
            # 1. Linear
            # 2. Near trailing edge (high X)
            # 3. Parallel to Z axis (span direction)
            if edge.is_linear:
                edge_x = (edge.start_point[0] + edge.end_point[0]) / 2
                edge_z_len = abs(edge.end_point[2] - edge.start_point[2])

                # Near trailing edge (last 30% of chord)
                if edge_x > bbox.x_max - chord * 0.3:
                    # Parallel to Z axis (significant Z extent)
                    if edge_z_len > span * 0.2:
                        hinge_candidates.append(edge)

        if not hinge_candidates:
            return None

        # Select the best hinge candidate (longest linear edge near TE)
        best_hinge = max(hinge_candidates, key=lambda e: e.length)

        # Calculate hinge axis (direction from start to end)
        hinge_axis = (
            best_hinge.end_point[0] - best_hinge.start_point[0],
            best_hinge.end_point[1] - best_hinge.start_point[1],
            best_hinge.end_point[2] - best_hinge.start_point[2],
        )
        # Normalize if needed (should be primarily in Z direction)
        axis_len = math.sqrt(sum(a**2 for a in hinge_axis))
        if axis_len > 0:
            hinge_axis = tuple(a / axis_len for a in hinge_axis)

        # Find faces that might be part of the flap
        flap_faces = []
        for face in topology.faces:
            cx, cy, cz = face.centroid
            if cx > bbox.x_max - chord * 0.35:
                flap_faces.append(face)

        if not flap_faces:
            return None

        # Calculate flap chord (extent in X direction)
        flap_x_coords = []
        for face in flap_faces:
            cx, cy, cz = face.centroid
            flap_x_coords.append(cx)
        flap_chord = max(flap_x_coords) - min(flap_x_coords) if flap_x_coords else 0

        # Calculate flap span
        flap_span = best_hinge.length

        # Determine flap type
        flap_type = "trailing_edge_flap"
        if best_hinge.start_point[0] < 0:
            flap_type = "leading_edge_slat"

        # Confidence calculation
        confidence = 0.0
        if len(flap_faces) >= 2:
            confidence += 0.3
        if flap_chord > 0 and flap_chord < chord * 0.4:
            confidence += 0.3
        if flap_span > span * 0.2:
            confidence += 0.2
        if best_hinge.length > chord * 0.5:
            confidence += 0.2

        if confidence < 0.5:
            return None

        return FlapFeatures(
            flap_type=flap_type,
            hinge_line=(best_hinge.start_point, best_hinge.end_point),
            hinge_axis=hinge_axis,
            flap_chord=flap_chord,
            flap_span=flap_span,
            deflection_angle=0.0,
            is_deflectable=True,
            confidence=min(confidence, 0.95),
        )

    def _detect_wing_box(self, topology: TopologyResult, bbox: BoundingBox) -> Optional[WingBoxFeatures]:
        """
        Attempt to detect wing box structure (spars and ribs) from geometry.

        Wing box structure is typically characterized by:
        - Two vertical spar webs (front and rear) perpendicular to chord
        - Ribs spanning between spars at intervals along the span
        - These create internal cavities (fuel tanks)
        """
        chord = bbox.x_len
        span = bbox.z_len
        thickness = bbox.y_len

        if chord <= 0 or span <= 0 or thickness <= 0:
            return None

        # Look for vertical faces that might be spar webs
        # Spars are typically vertical surfaces at specific chord positions
        front_spar_candidates = []
        rear_spar_candidates = []

        for face in topology.faces:
            cx, cy, cz = face.centroid
            nx, ny, nz = face.normal

            # Front spar: vertical face (normal in X direction) near front of wing
            # Typically at 15-25% of chord
            if abs(nx) > 0.7 and abs(ny) > 0.5:  # Vertical face
                rel_x = (cx - bbox.x_min) / chord
                if 0.10 <= rel_x <= 0.30:
                    front_spar_candidates.append((face, rel_x))

            # Rear spar: vertical face near rear of wing
            # Typically at 65-75% of chord
                rel_x = (cx - bbox.x_min) / chord
                if 0.65 <= rel_x <= 0.80:
                    rear_spar_candidates.append((face, rel_x))

        # Calculate spar locations as fraction of chord
        front_spar_location = 0.0
        if front_spar_candidates:
            front_spar_location = sum(r for _, r in front_spar_candidates) / len(front_spar_candidates)

        rear_spar_location = 1.0
        if rear_spar_candidates:
            rear_spar_location = sum(r for _, r in rear_spar_candidates) / len(rear_spar_candidates)

        # Look for horizontal internal faces that might be ribs
        # Ribs are typically internal horizontal surfaces
        rib_candidates = []
        for face in topology.faces:
            cx, cy, cz = face.centroid
            nx, ny, nz = face.normal

            # Internal rib: horizontal face (normal in Y direction)
            # Between front and rear spars
            rel_x = (cx - bbox.x_min) / chord
            if abs(ny) > 0.7 and front_spar_location < rel_x < rear_spar_location:
                # Internal face between spars
                rel_z = (cz - bbox.z_min) / span
                rib_candidates.append(rel_z)

        # Estimate rib locations as fraction of span
        rib_locations = sorted(set(rib_candidates)) if rib_candidates else []
        rib_count = len(rib_locations)

        # Calculate approximate fuel volume between spars
        fuel_volume = None
        if front_spar_location > 0 and rear_spar_location < 1.0:
            spar_chord = (rear_spar_location - front_spar_location) * chord
            fuel_length = span * 0.9  # Account for taper
            fuel_volume = spar_chord * thickness * 0.8 * fuel_length  # Approximate

        # Confidence based on detection quality
        confidence = 0.0
        if front_spar_candidates:
            confidence += 0.25
        if rear_spar_candidates:
            confidence += 0.25
        if rib_count >= 2:
            confidence += 0.30
        if fuel_volume and fuel_volume > 0:
            confidence += 0.20

        if confidence < 0.4:
            return None

        return WingBoxFeatures(
            front_spar_location=front_spar_location,
            rear_spar_location=rear_spar_location,
            spar_web_height=thickness * 0.8,
            rib_locations=rib_locations[:10],  # Limit to 10 ribs
            rib_count=rib_count,
            fuel_volume=fuel_volume,
        )

    def apply_flap_deflection(
        self, flap: FlapFeatures, deflection_angle: float
    ) -> Tuple[List[Tuple[float, float, float]], List[Tuple[float, float, float]]]:
        """
        Calculate new positions for flap faces after deflection.

        Returns transformation for each vertex of the flap region.

        Args:
            flap: FlapFeatures with hinge line information
            deflection_angle: Deflection angle in degrees (positive = down for TE flap)

        Returns:
            Tuple of (original_points, transformed_points)
        """
        import math

        hinge_start, hinge_end = flap.hinge_line

        # Calculate rotation axis (hinge direction)
        axis_vec = (
            hinge_end[0] - hinge_start[0],
            hinge_end[1] - hinge_start[1],
            hinge_end[2] - hinge_start[2],
        )
        axis_len = math.sqrt(sum(a**2 for a in axis_vec))
        if axis_len > 0:
            axis_vec = tuple(a / axis_len for a in axis_vec)

        # Convert angle to radians
        angle_rad = math.radians(deflection_angle)

        # For a TE flap rotating around the hinge axis:
        # Rotation matrix around an arbitrary axis
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        ux, uy, uz = axis_vec

        # Rodrigues' rotation formula
        # R = I*cos(a) + (1-cos(a))*outer(u,u) + sin(a)*K
        # where K is the cross-product matrix

        def rotate_point(x, y, z):
            # Translate point relative to hinge start
            px = x - hinge_start[0]
            py = y - hinge_start[1]
            pz = z - hinge_start[2]

            # Rotate around axis
            rx = px * cos_a + py * (-uz * sin_a) + pz * (uy * sin_a)
            ry = px * (uz * sin_a) + py * cos_a + pz * (-ux * sin_a)
            rz = px * (-uy * sin_a) + py * (ux * sin_a) + pz * cos_a

            # Translate back
            return (
                rx + hinge_start[0],
                ry + hinge_start[1],
                rz + hinge_start[2],
            )

        return [], []  # Placeholder - would need actual face vertices

    def calculate_aoa_transformation(
        self, aoa: float, chord: float
    ) -> Dict[str, Any]:
        """
        Calculate transformation for angle of attack.

        For wind tunnel or rotating geometry simulation:
        - AoA > 0 means nose up, flow comes from below
        - This is equivalent to rotating the geometry by -Aoa or changing flow angle

        Args:
            aoa: Angle of attack in degrees (positive = nose up)
            chord: Chord length in meters

        Returns:
            Dictionary with transformation parameters for OpenFOAM
        """
        import math

        aoa_rad = math.radians(aoa)

        # For external aerodynamics at AoA, the velocity components become:
        # U_inf_x = U_inf * cos(AoA)
        # U_inf_y = U_inf * sin(AoA)

        transformation = {
            "aoa_degrees": aoa,
            "aoa_radians": aoa_rad,
            "velocity_components": {
                "u": f"U_inf * cos({aoa})",
                "v": f"U_inf * sin({aoa})",
                "w": "0",
            },
            # For rotating geometry (CFD methodology)
            "rotation_centre": (0, 0, 0),  # Could be at quarter-chord
            "rotation_axis": (0, 0, 1),  # Z-axis for 2D case
            "rotation_angle": aoa_rad,
            # Mesh rotation settings for snappyHexMesh or AMI
            "coordinate_system": "wind_axis" if aoa != 0 else "bodyaxis",
            "notes": [
                "For AoA simulation, either rotate mesh or change velocity inlet direction",
                "Wind axis: velocity components are U*cos(AoA), U*sin(AoA)",
                "Body axis: rotate geometry by AoA, velocity in X direction only",
            ],
        }

        return transformation

    def _detect_symmetry(self, topology: TopologyResult) -> Optional[str]:
        """Detect if geometry has symmetry"""
        bbox = topology.bounding_box

        # Check XZ plane symmetry (common for wings)
        # If y_min ≈ -y_max, likely symmetric about XZ plane
        if abs(bbox.y_min + bbox.y_max) < 0.01 * bbox.y_len:
            return "xz"  # Symmetric about XZ plane

        # Check XY plane symmetry
        if abs(bbox.z_min + bbox.z_max) < 0.01 * bbox.z_len:
            return "xy"

        # Check YZ plane symmetry
        if abs(bbox.x_min + bbox.x_max) < 0.01 * bbox.x_len:
            return "yz"

        return None

    def _count_face_types(self, topology: TopologyResult) -> Dict[str, int]:
        """Count faces by type"""
        counts = {}
        for face in topology.faces:
            t = face.face_type
            counts[t] = counts.get(t, 0) + 1
        return counts

    def _count_edge_types(self, topology: TopologyResult) -> Dict[str, int]:
        """Count edges by type"""
        counts = {}
        for edge in topology.edges:
            t = edge.curve_type
            counts[t] = counts.get(t, 0) + 1
        return counts

    def get_topology(self) -> Optional[TopologyResult]:
        """Get the topology analysis result"""
        return self._topology

    def get_semantic_model(self) -> Optional[SemanticModel]:
        """Get the semantic model"""
        return self._semantic


def parse_step_file(file_path: str) -> SemanticModel:
    """
    Convenience function to parse a STEP file.

    Args:
        file_path: Path to the STEP file

    Returns:
        SemanticModel with analysis results
    """
    parser = CADSemanticParser()
    return parser.load_file(file_path)


def analyze_geometry(file_path: str) -> Dict[str, Any]:
    """
    Analyze geometry and return a dictionary summary.

    Args:
        file_path: Path to the STEP file

    Returns:
        Dictionary with analysis summary
    """
    model = parse_step_file(file_path)
    topology = model.topology

    result = {
        "file": file_path,
        "geometry_type": model.geometry_type,
        "confidence": model.confidence,
        "features": model.identified_features,
        "symmetry": model.symmetry_plane,
        "topology": {
            "solids": topology.solid_count,
            "faces": topology.face_count,
            "edges": topology.edge_count,
            "vertices": topology.vertex_count,
            "volume": topology.total_volume,
            "surface_area": topology.total_surface_area,
        },
        "bounding_box": {
            "x": [topology.bounding_box.x_min, topology.bounding_box.x_max],
            "y": [topology.bounding_box.y_min, topology.bounding_box.y_max],
            "z": [topology.bounding_box.z_min, topology.bounding_box.z_max],
            "size": [
                topology.bounding_box.x_len,
                topology.bounding_box.y_len,
                topology.bounding_box.z_len,
            ],
        },
        "face_types": model.raw_data.get("face_types", {}),
        "parse_time_seconds": topology.parse_time,
    }

    if model.airfoil:
        af = model.airfoil
        result["airfoil"] = {
            "chord_length": af.chord_length,
            "thickness_ratio": af.max_thickness_ratio,
            "camber_ratio": af.max_camber_ratio,
            "leading_edge_radius": af.leading_edge_radius,
            "is_symmetric": af.is_symmetric,
            "confidence": af.confidence,
        }

    return result
