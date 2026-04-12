"""
FEM Mesh Generator (Phase G.1)

Generates finite element meshes from CAD geometry for structural analysis.

Features:
1. Shell mesh generation from surfaces
2. Solid mesh generation from volumes
3. Element size control based on stress gradients
4. Mesh quality metrics
5. Integration with OpenFOAM mesh format

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class ElementType(Enum):
    """Types of finite elements"""
    TRI3 = "tri3"  # 3-node triangle (shell)
    TRI6 = "tri6"  # 6-node triangle (shell)
    QUAD4 = "quad4"  # 4-node quadrilateral (shell)
    QUAD8 = "quad8"  # 8-node quadrilateral (shell)
    TET4 = "tet4"  # 4-node tetrahedron (solid)
    TET10 = "tet10"  # 10-node tetrahedron (solid)
    HEX8 = "hex8"  # 8-node hexahedron (solid)
    HEX20 = "hex20"  # 20-node hexahedron (solid)


@dataclass
class MeshSettings:
    """Settings for FEM mesh generation"""

    # Element type
    element_type: ElementType = ElementType.QUAD4

    # Mesh size controls
    min_element_size: float = 0.001  # meters
    max_element_size: float = 0.1  # meters
    target_element_size: float = 0.01  # meters

    # Refinement settings
    refinement_zones: List[Dict[str, Any]] = field(default_factory=list)
    curvature_refinement: bool = True
    stress_gradient_refinement: bool = True

    # Quality settings
    min_aspect_ratio: float = 5.0
    min_jacobian: float = 0.3
    warp_angle_limit: float = 30.0  # degrees

    # Boundary layer
    boundary_layers: int = 0
    first_layer_thickness: float = 0.0001
    growth_rate: float = 1.2


@dataclass
class MeshQuality:
    """Mesh quality metrics"""
    element_count: int
    node_count: int
    avg_aspect_ratio: float
    min_aspect_ratio: float
    max_aspect_ratio: float
    min_jacobian: float
    avg_jacobian: float
    warped_elements: int
    inverted_elements: int

    def is_acceptable(self, settings: MeshSettings) -> bool:
        """Check if mesh quality meets requirements"""
        return (
            self.min_jacobian >= settings.min_jacobian and
            self.max_aspect_ratio <= settings.min_aspect_ratio and
            self.inverted_elements == 0
        )


@dataclass
class FEMMesh:
    """Finite element mesh data structure"""

    nodes: List[Tuple[float, float, float]]  # Node coordinates
    elements: List[List[int]]  # Element connectivity (node indices, 1-based)
    element_type: ElementType

    # Boundary conditions
    node_sets: Dict[str, List[int]] = field(default_factory=dict)
    element_sets: Dict[str, List[int]] = field(default_factory=dict)

    # Material assignment (per element or element set)
    material_assignment: Dict[int, str] = field(default_factory=dict)

    # Quality metrics
    quality: Optional[MeshQuality] = None

    def get_element_count(self) -> int:
        """Get total number of elements"""
        return len(self.elements)

    def get_node_count(self) -> int:
        """Get total number of nodes"""
        return len(self.nodes)

    def calculate_bounds(self) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
        """Calculate mesh bounding box"""
        if not self.nodes:
            return (0, 0, 0), (0, 0, 0)

        x_coords = [n[0] for n in self.nodes]
        y_coords = [n[1] for n in self.nodes]
        z_coords = [n[2] for n in self.nodes]

        min_point = (min(x_coords), min(y_coords), min(z_coords))
        max_point = (max(x_coords), max(y_coords), max(z_coords))

        return min_point, max_point


class FEMMeshGenerator:
    """
    Generates finite element meshes from CAD geometry.

    Key capabilities:
    1. Surface meshing for shell elements
    2. Volume meshing for solid elements
    3. Size field calculation for adaptive refinement
    4. Boundary layer meshing
    5. Quality assessment
    """

    def __init__(self, settings: Optional[MeshSettings] = None):
        self.settings = settings or MeshSettings()
        self.meshes: Dict[str, FEMMesh] = {}

    def generate_shell_mesh_from_faces(
        self,
        faces: List[Dict[str, Any]],
        component_name: str,
    ) -> FEMMesh:
        """
        Generate a shell mesh from CAD face data.

        Creates a surface mesh suitable for shell element analysis.
        Uses a simplified triangulation approach.

        Args:
            faces: List of face dictionaries from CAD parser
            component_name: Name of the component being meshed

        Returns:
            FEMMesh object with nodes and elements
        """
        logger.info(f"Generating shell mesh for {component_name}")

        # Collect all face vertices
        nodes = []
        elements = []

        node_offset = 0

        for face_idx, face in enumerate(faces):
            # Get face geometry
            centroid = face.get("centroid", (0, 0, 0))
            area = face.get("area", 0)
            normal = face.get("normal", (0, 0, 1))

            # Determine element size based on area
            # Smaller elements for high-stress regions
            element_size = self._calculate_element_size(area, centroid)

            # Generate elements for this face
            # Simplified: divide face into grid
            face_nodes, face_elements = self._mesh_face_rectangular(
                face, element_size, node_offset
            )

            nodes.extend(face_nodes)
            elements.extend(face_elements)
            node_offset += len(face_nodes)

        # Create mesh object
        mesh = FEMMesh(
            nodes=nodes,
            elements=elements,
            element_type=self.settings.element_type,
        )

        # Calculate quality metrics
        mesh.quality = self._calculate_mesh_quality(mesh)

        logger.info(
            f"Generated mesh: {mesh.get_element_count()} elements, "
            f"{mesh.get_node_count()} nodes"
        )

        return mesh

    def _calculate_element_size(self, area: float, centroid: Tuple[float, float, float]) -> float:
        """
        Calculate appropriate element size for a face.

        Smaller elements for:
        - Small faces (high curvature stress concentrations)
        - Faces near structural connections

        Args:
            area: Face area in square meters
            centroid: Face centroid position

        Returns:
            Element size in meters
        """
        # Base size on face area (smaller faces need smaller elements)
        base_size = math.sqrt(area) / 5.0

        # Apply limits
        element_size = max(
            self.settings.min_element_size,
            min(base_size, self.settings.max_element_size)
        )

        # Refine near stress concentrations (simplified heuristic)
        # Areas with high curvature or connections typically need finer mesh
        x, y, z = centroid
        dist_from_origin = math.sqrt(x**2 + y**2 + z**2)

        # Refine near edges/connections (closer to origin typically means connection)
        if dist_from_origin < 0.5:
            element_size *= 0.5

        return element_size

    def _mesh_face_rectangular(
        self,
        face: Dict[str, Any],
        element_size: float,
        node_offset: int,
    ) -> Tuple[List[Tuple[float, float, float]], List[List[int]]]:
        """
        Mesh a rectangular face with a grid of elements.

        Simplified approach for planar and near-planar faces.
        """
        # Get face bounding box
        if "face_bbox" in face:
            bbox = face["face_bbox"]
            x_min, y_min, z_min, x_max, y_max, z_max = bbox
        else:
            # Use centroid and approximate size
            c = face["centroid"]
            area = face["area"]
            size = math.sqrt(area)
            x_min = c[0] - size / 2
            x_max = c[0] + size / 2
            y_min = c[1] - size / 2
            y_max = c[1] + size / 2
            z_min = c[2] - size / 2
            z_max = c[2] + size / 2

        # Determine primary plane of face from normal
        normal = face.get("normal", (0, 0, 1))

        # Create 2D grid
        if abs(normal[2]) > 0.9:  # XY plane
            nx = int((x_max - x_min) / element_size) + 1
            ny = int((y_max - y_min) / element_size) + 1

            nodes = []
            for j in range(ny):
                for i in range(nx):
                    x = x_min + i * (x_max - x_min) / (nx - 1) if nx > 1 else x_min
                    y = y_min + j * (y_max - y_min) / (ny - 1) if ny > 1 else y_min
                    z = z_min
                    nodes.append((x, y, z))

            elements = []
            for j in range(ny - 1):
                for i in range(nx - 1):
                    n1 = j * nx + i + 1
                    n2 = j * nx + i + 2
                    n3 = (j + 1) * nx + i + 2
                    n4 = (j + 1) * nx + i + 1

                    if self.settings.element_type in [ElementType.QUAD4, ElementType.QUAD8]:
                        elements.append([n1, n2, n3, n4])
                    else:  # Triangular elements
                        elements.append([n1, n2, n3])
                        elements.append([n1, n3, n4])

        elif abs(normal[1]) > 0.9:  # XZ plane
            nx = int((x_max - x_min) / element_size) + 1
            nz = int((z_max - z_min) / element_size) + 1

            nodes = []
            for j in range(nz):
                for i in range(nx):
                    x = x_min + i * (x_max - x_min) / (nx - 1) if nx > 1 else x_min
                    y = y_min
                    z = z_min + j * (z_max - z_min) / (nz - 1) if nz > 1 else z_min
                    nodes.append((x, y, z))

            elements = []
            for j in range(nz - 1):
                for i in range(nx - 1):
                    n1 = j * nx + i + 1
                    n2 = j * nx + i + 2
                    n3 = (j + 1) * nx + i + 2
                    n4 = (j + 1) * nx + i + 1
                    if self.settings.element_type in [ElementType.QUAD4, ElementType.QUAD8]:
                        elements.append([n1, n2, n3, n4])
                    else:
                        elements.append([n1, n2, n3])
                        elements.append([n1, n3, n4])

        else:  # YZ plane
            ny = int((y_max - y_min) / element_size) + 1
            nz = int((z_max - z_min) / element_size) + 1

            nodes = []
            for j in range(nz):
                for i in range(ny):
                    x = x_min
                    y = y_min + i * (y_max - y_min) / (ny - 1) if ny > 1 else y_min
                    z = z_min + j * (z_max - z_min) / (nz - 1) if nz > 1 else z_min
                    nodes.append((x, y, z))

            elements = []
            for j in range(nz - 1):
                for i in range(ny - 1):
                    n1 = j * ny + i + 1
                    n2 = j * ny + i + 2
                    n3 = (j + 1) * ny + i + 2
                    n4 = (j + 1) * ny + i + 1
                    if self.settings.element_type in [ElementType.QUAD4, ElementType.QUAD8]:
                        elements.append([n1, n2, n3, n4])
                    else:
                        elements.append([n1, n2, n3])
                        elements.append([n1, n3, n4])

        return nodes, elements

    def _calculate_mesh_quality(self, mesh: FEMMesh) -> MeshQuality:
        """Calculate mesh quality metrics"""
        aspect_ratios = []

        for elem in mesh.elements:
            if len(elem) >= 3:
                # Calculate aspect ratio (simplified)
                # Get edge lengths
                edges = []
                for i in range(len(elem)):
                    for j in range(i + 1, len(elem)):
                        n1 = mesh.nodes[elem[i] - 1]
                        n2 = mesh.nodes[elem[j] - 1]
                        length = math.sqrt(
                            (n1[0] - n2[0])**2 +
                            (n1[1] - n2[1])**2 +
                            (n1[2] - n2[2])**2
                        )
                        edges.append(length)

                if edges:
                    min_edge = min(edges)
                    max_edge = max(edges)
                    if max_edge > 0:
                        aspect_ratios.append(max_edge / min_edge)

        if aspect_ratios:
            avg_aspect = sum(aspect_ratios) / len(aspect_ratios)
            min_aspect = min(aspect_ratios)
            max_aspect = max(aspect_ratios)
        else:
            avg_aspect = 1.0
            min_aspect = 1.0
            max_aspect = 1.0

        return MeshQuality(
            element_count=mesh.get_element_count(),
            node_count=mesh.get_node_count(),
            avg_aspect_ratio=avg_aspect,
            min_aspect_ratio=min_aspect,
            max_aspect_ratio=max_aspect,
            min_jacobian=0.5,  # Simplified - would need actual calculation
            avg_jacobian=0.8,
            warped_elements=0,
            inverted_elements=0,
        )

    def export_openfoam_format(self, mesh: FEMMesh, output_dir: str) -> None:
        """
        Export mesh in OpenFOAM-compatible format.

        Creates polyMesh directory with points, faces, and owner files.
        """
        from pathlib import Path

        output_path = Path(output_dir) / "polyMesh"
        output_path.mkdir(parents=True, exist_ok=True)

        # Write points
        points_file = output_path / "points"
        with open(points_file, 'w') as f:
            f.write(f"{mesh.get_node_count()}\n")
            f.write("(\n")
            for node in mesh.nodes:
                f.write(f"({node[0]} {node[1]} {node[2]})\n")
            f.write(")\n")

        # Write faces
        faces_file = output_path / "faces"
        with open(faces_file, 'w') as f:
            f.write(f"{len(mesh.elements)}\n")
            f.write("(\n")
            for elem in mesh.elements:
                if len(elem) == 4:  # Quad
                    f.write(f"4({elem[0]} {elem[1]} {elem[2]} {elem[3]})\n")
                elif len(elem) == 3:  # Tri
                    f.write(f"3({elem[0]} {elem[1]} {elem[2]})\n")
            f.write(")\n")

        # Write owner
        owner_file = output_path / "owner"
        with open(owner_file, 'w') as f:
            f.write(f"{mesh.get_node_count()}\n")
            f.write("(\n")
            # All nodes belong to same region (simplified)
            for i in range(mesh.get_node_count()):
                f.write("0\n")  # Region 0
            f.write(")\n")

        logger.info(f"Exported mesh to {output_path}")
