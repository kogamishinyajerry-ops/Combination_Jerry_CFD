"""
Gmsh Export Operations Adapter

Provides mesh export functionality using Gmsh.
"""

from typing import List, Tuple
from pathlib import Path


class GmshExportAdapter:
    """
    Adapter for Gmsh export operations.

    Exports meshes in various formats using Gmsh.
    """

    def __init__(self, gmsh_api: Any):
        """
        Initialize export adapter.

        Args:
            gmsh_api: Gmsh module object
        """
        self.gmsh = gmsh_api

    def export_msh(
        self,
        output_path: Path,
        version: int = 2,
    ) -> Tuple[bool, List[str]]:
        """
        Export mesh to Gmsh .msh format.

        Args:
            output_path: Output file path
            version: MSH file version (1, 2, or 4.1)

        Returns:
            Tuple of (success, messages)
        """
        messages = []

        try:
            # Set file version
            if version == 1:
                self.gmsh.option.setNumber("Mesh.MshFileVersion", 1)
            elif version == 2:
                self.gmsh.option.setNumber("Mesh.MshFileVersion", 2)
            elif version == 4:
                self.gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)
            else:
                messages.append(f"Unsupported MSH version {version}, using 2")
                self.gmsh.option.setNumber("Mesh.MshFileVersion", 2)

            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write mesh
            self.gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists():
                return False, ["Output file was not created"]

            if output_path.stat().st_size == 0:
                return False, ["Output file is empty"]

            messages.append(f"Mesh exported to {output_path} (MSH version {version})")
            return True, messages

        except Exception as e:
            return False, [f"Export failed: {str(e)}"]

    def export_stl(
        self,
        output_path: Path,
    ) -> Tuple[bool, List[str]]:
        """
        Export mesh surface to STL format.

        Args:
            output_path: Output file path

        Returns:
            Tuple of (success, messages)
        """
        messages = []

        try:
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write STL
            self.gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists():
                return False, ["Output file was not created"]

            if output_path.stat().st_size == 0:
                return False, ["Output file is empty"]

            messages.append(f"Surface mesh exported to {output_path} (STL format)")
            return True, messages

        except Exception as e:
            return False, [f"STL export failed: {str(e)}"]

    def export_vtk(
        self,
        output_path: Path,
    ) -> Tuple[bool, List[str]]:
        """
        Export mesh to VTK format.

        Args:
            output_path: Output file path

        Returns:
            Tuple of (success, messages)
        """
        messages = []

        try:
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write VTK
            self.gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists():
                return False, ["Output file was not created"]

            if output_path.stat().st_size == 0:
                return False, ["Output file is empty"]

            messages.append(f"Mesh exported to {output_path} (VTK format)")
            return True, messages

        except Exception as e:
            return False, [f"VTK export failed: {str(e)}"]

    def export_mesh_statistics(
        self,
        output_path: Path,
    ) -> Tuple[bool, List[str]]:
        """
        Export mesh statistics to JSON file.

        Args:
            output_path: Output file path

        Returns:
            Tuple of (success, messages)
        """
        import json

        messages = []

        try:
            # Gather statistics
            stats = {}

            # Node information
            node_tags, node_coords, _ = self.gmsh.model.mesh.getNodes()
            stats['node_count'] = len(node_tags)

            # Element information
            element_types = self.gmsh.model.mesh.getElementTypes()
            element_tags_list = self.gmsh.model.mesh.getElements()[0]

            stats['element_count'] = sum(len(tags) for tags in element_tags_list) if element_tags_list else 0
            stats['element_types'] = element_types

            # Boundary information
            boundary_groups = self.gmsh.model.getPhysicalGroups(2)
            stats['boundary_count'] = len(boundary_groups)

            # Volume information
            volume_groups = self.gmsh.model.getPhysicalGroups(3)
            stats['volume_count'] = len(volume_groups)

            # Write to file
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'w') as f:
                json.dump(stats, f, indent=2)

            messages.append(f"Mesh statistics exported to {output_path}")
            return True, messages

        except Exception as e:
            return False, [f"Statistics export failed: {str(e)}"]


# =============================================================================
# Convenience Functions
# =============================================================================

def export_mesh_msh(gmsh_api: Any, output_path: Path, version: int = 2) -> Tuple[bool, List[str]]:
    """
    Convenience function to export mesh to .msh format.

    Args:
        gmsh_api: Gmsh module object
        output_path: Output file path
        version: MSH file version

    Returns:
        Tuple of (success, messages)
    """
    adapter = GmshExportAdapter(gmsh_api)
    return adapter.export_msh(output_path, version)
