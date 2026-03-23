"""
Gmsh Mesh Operations Adapter

Provides low-level Gmsh mesh operations with error handling.
"""

from typing import Optional, List, Tuple, Any
from pathlib import Path


class GmshMeshAdapter:
    """
    Adapter for Gmsh mesh operations.

    Wraps Gmsh Python API with error handling and logging.
    """

    def __init__(self, verbose: bool = False):
        """
        Initialize Gmsh adapter.

        Args:
            verbose: Enable verbose output
        """
        self.gmsh = None
        self.initialized = False
        self.verbose = verbose

    def initialize(self) -> bool:
        """
        Initialize Gmsh.

        Returns:
            True if successful
        """
        try:
            import gmsh

            self.gmsh = gmsh
            gmsh.initialize()

            # Set verbosity
            if not self.verbose:
                gmsh.option.setNumber("General.Terminal", 1)
            else:
                gmsh.option.setNumber("General.Terminal", 1)

            self.initialized = True
            return True

        except ImportError:
            return False
        except Exception as e:
            return False

    def finalize(self) -> None:
        """Finalize Gmsh and clean up"""
        if self.gmsh is not None and self.initialized:
            try:
                self.gmsh.finalize()
            except:
                pass
            finally:
                self.initialized = False

    def create_model(self, name: str = "mesh_model") -> bool:
        """
        Create a new Gmsh model.

        Args:
            name: Model name

        Returns:
            True if successful
        """
        if not self.initialized:
            return False

        try:
            self.gmsh.model.add(name)
            return True
        except Exception:
            return False

    def load_geometry(self, geometry_path: Path) -> Tuple[bool, List[str]]:
        """
        Load geometry from file.

        Args:
            geometry_path: Path to geometry file

        Returns:
            Tuple of (success, messages)
        """
        if not self.initialized:
            return False, ["Gmsh not initialized"]

        messages = []

        try:
            # Merge geometry file
            self.gmsh.merge(str(geometry_path))

            # Synchronize for OCC geometries
            self.gmsh.model.occ.synchronize()

            messages.append(f"Loaded geometry from {geometry_path}")
            return True, messages

        except Exception as e:
            return False, [f"Failed to load geometry: {str(e)}"]

    def set_mesh_size(
        self,
        min_size: float,
        max_size: float,
        global_size: Optional[float] = None,
    ) -> bool:
        """
        Set mesh size parameters.

        Args:
            min_size: Minimum element size
            max_size: Maximum element size
            global_size: Global mesh size (optional)

        Returns:
            True if successful
        """
        if not self.initialized:
            return False

        try:
            self.gmsh.option.setNumber("Mesh.CharacteristicLengthMin", min_size)
            self.gmsh.option.setNumber("Mesh.CharacteristicLengthMax", max_size)

            if global_size is not None:
                # Set characteristic length
                # This would typically be done via size fields in advanced usage
                pass

            return True
        except Exception:
            return False

    def set_algorithm(self, algorithm: int, dimension: int = 3) -> bool:
        """
        Set mesh algorithm.

        Args:
            algorithm: Algorithm number (1=Delaunay, 6=Frontal-Delaunay, etc.)
            dimension: Mesh dimension (2 or 3)

        Returns:
            True if successful
        """
        if not self.initialized:
            return False

        try:
            if dimension == 3:
                self.gmsh.option.setNumber("Mesh.Algorithm3D", algorithm)
            else:
                self.gmsh.option.setNumber("Mesh.Algorithm", algorithm)

            return True
        except Exception:
            return False

    def generate_mesh(self, dimension: int = 3) -> Tuple[bool, List[str]]:
        """
        Generate mesh.

        Args:
            dimension: Mesh dimension (2 or 3)

        Returns:
            Tuple of (success, messages)
        """
        if not self.initialized:
            return False, ["Gmsh not initialized"]

        messages = []

        try:
            # Generate mesh
            self.gmsh.model.mesh.generate(dimension)

            # Check if mesh was created
            node_tags = self.gmsh.model.mesh.getNodes()[0]
            if len(node_tags) == 0:
                return False, ["No nodes generated"]

            messages.append(f"Generated {dimension}D mesh with {len(node_tags)} nodes")
            return True, messages

        except Exception as e:
            return False, [f"Failed to generate mesh: {str(e)}"]

    def optimize_mesh(
        self,
        algorithm: int = 3,
        threshold: float = 0.7,
        max_iterations: int = 100,
    ) -> Tuple[bool, List[str]]:
        """
        Optimize mesh quality.

        Args:
            algorithm: Optimization algorithm (0=none, 1=no swap, 2=mesh, 3=full)
            threshold: Quality threshold
            max_iterations: Maximum iterations

        Returns:
            Tuple of (success, messages)
        """
        if not self.initialized:
            return False, ["Gmsh not initialized"]

        messages = []

        try:
            self.gmsh.option.setNumber("Mesh.OptimizeAlgorithm", algorithm)

            for i in range(max_iterations):
                self.gmsh.model.mesh.optimize(algorithm, threshold)

            messages.append(f"Optimized mesh (algorithm {algorithm}, {max_iterations} iterations)")
            return True, messages

        except Exception as e:
            return False, [f"Optimization failed: {str(e)}"]

    def get_mesh_stats(self) -> Optional[dict]:
        """
        Get mesh statistics.

        Returns:
            Dictionary with mesh statistics or None
        """
        if not self.initialized:
            return None

        try:
            # Get nodes
            node_tags, node_coords, _ = self.gmsh.model.mesh.getNodes()
            node_count = len(node_tags)

            # Get elements
            element_types = self.gmsh.model.mesh.getElementTypes()
            element_tags = self.gmsh.model.mesh.getElements()[0]

            element_count = sum(len(tags) for tags in element_tags) if element_tags else 0

            # Get physical groups (boundaries)
            boundary_groups = self.gmsh.model.getPhysicalGroups(2)
            boundary_count = len(boundary_groups)

            return {
                'node_count': node_count,
                'element_count': element_count,
                'boundary_count': boundary_count,
                'element_types': element_types,
            }

        except Exception:
            return None

    def write_mesh(self, output_path: Path) -> Tuple[bool, List[str]]:
        """
        Write mesh to file.

        Args:
            output_path: Output file path

        Returns:
            Tuple of (success, messages)
        """
        if not self.initialized:
            return False, ["Gmsh not initialized"]

        try:
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write mesh
            self.gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists() or output_path.stat().st_size == 0:
                return False, ["Output file is empty or not created"]

            return True, [f"Mesh written to {output_path}"]

        except Exception as e:
            return False, [f"Failed to write mesh: {str(e)}"]


# =============================================================================
# Convenience Functions
# =============================================================================

def initialize_gmsh(verbose: bool = False) -> Optional[GmshMeshAdapter]:
    """
    Convenience function to initialize Gmsh adapter.

    Args:
        verbose: Enable verbose output

    Returns:
        GmshMeshAdapter instance or None if failed
    """
    adapter = GmshMeshAdapter(verbose=verbose)
    if adapter.initialize():
        return adapter
    return None
