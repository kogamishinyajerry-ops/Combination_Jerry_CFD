"""
Mesh Exporter

Exports meshes in various formats (Gmsh .msh, OpenFOAM, etc.).
"""

from typing import Optional, List
from pathlib import Path
from datetime import datetime

from ..schemas import MeshQualityMetrics


class MeshExporter:
    """
    Mesh exporter.

    Handles exporting meshes to different formats. Currently supports
    Gmsh .msh format. OpenFOAM export is planned for v2.
    """

    def __init__(self):
        """Initialize mesh exporter"""
        self.supported_formats = ['msh', 'gmsh']

    def export_msh(
        self,
        gmsh_model: Any,
        output_path: Path,
        version: int = 2,
    ) -> tuple[bool, List[str]]:
        """
        Export mesh to Gmsh .msh format.

        Args:
            gmsh_model: Gmsh model object
            output_path: Output file path
            version: Gmsh file version (1, 2, or 4.1)

        Returns:
            Tuple of (success, messages)
        """
        messages = []

        try:
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Set format version
            import gmsh
            if version == 1:
                gmsh.option.setNumber("Mesh.MshFileVersion", 1)
            elif version == 2:
                gmsh.option.setNumber("Mesh.MshFileVersion", 2)  # Most compatible
            elif version == 4:
                gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)
            else:
                messages.append(f"Unsupported MSH version: {version}, using v2")
                gmsh.option.setNumber("Mesh.MshFileVersion", 2)

            # Write mesh
            gmsh.write(str(output_path))

            # Verify file was created
            if not output_path.exists():
                return False, ["Output file was not created"]

            if output_path.stat().st_size == 0:
                return False, ["Output file is empty"]

            messages.append(f"Mesh exported to {output_path}")
            return True, messages

        except Exception as e:
            return False, [f"Export failed: {str(e)}"]

    def export_openfoam(
        self,
        gmsh_model: Any,
        output_path: Path,
    ) -> tuple[bool, List[str]]:
        """
        Export mesh to OpenFOAM format (NOT IMPLEMENTED IN v1).

        This is a placeholder for future OpenFOAM export capability.

        Args:
            gmsh_model: Gmsh model object
            output_path: Output directory path (for polyMesh/)

        Returns:
            Tuple of (success, messages)
        """
        messages = [
            "OpenFOAM export is not implemented in v1",
            "Planned for v2",
        ]

        return False, messages

    def get_supported_formats(self) -> List[str]:
        """
        Get list of supported export formats.

        Returns:
            List of format identifiers
        """
        return self.supported_formats.copy()

    def supports_format(self, format: str) -> bool:
        """
        Check if a format is supported.

        Args:
            format: Format identifier

        Returns:
            True if supported
        """
        return format.lower() in self.supported_formats


class MeshBuildLogExporter:
    """
    Mesh build log exporter.

    Exports detailed build logs in JSON format.
    """

    def export(
        self,
        case_id: int,
        build_record: Any,
        quality_metrics: MeshQualityMetrics,
        output_path: Path,
    ) -> None:
        """
        Export mesh build log to JSON.

        Args:
            case_id: Case identifier
            build_record: Mesh build record
            quality_metrics: Quality metrics
            output_path: Output file path
        """
        import json

        log_data = {
            'case_id': case_id,
            'build_record': build_record.dict(),
            'quality_metrics': quality_metrics.dict(),
            'exported_at': datetime.utcnow().isoformat(),
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(log_data, f, indent=2, default=str)


class MeshConfigSnapshotExporter:
    """
    Mesh configuration snapshot exporter.

    Exports configuration snapshots for reproducibility.
    """

    def export(
        self,
        case_id: int,
        config: Any,
        output_path: Path,
    ) -> None:
        """
        Export configuration snapshot to JSON.

        Args:
            case_id: Case identifier
            config: Configuration object
            output_path: Output file path
        """
        import json

        snapshot = {
            'case_id': case_id,
            'config': config.dict(),
            'exported_at': datetime.utcnow().isoformat(),
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(snapshot, f, indent=2, default=str)


# =============================================================================
# Convenience Functions
# =============================================================================

def export_mesh_msh(gmsh_model: Any, output_path: Path) -> tuple[bool, List[str]]:
    """
    Convenience function to export mesh to .msh format.

    Args:
        gmsh_model: Gmsh model object
        output_path: Output file path

    Returns:
        Tuple of (success, messages)
    """
    exporter = MeshExporter()
    return exporter.export_msh(gmsh_model, output_path)


def export_build_log(
    case_id: int,
    build_record: Any,
    quality_metrics: MeshQualityMetrics,
    output_path: Path,
) -> None:
    """
    Convenience function to export build log.

    Args:
        case_id: Case identifier
        build_record: Mesh build record
        quality_metrics: Quality metrics
        output_path: Output file path
    """
    exporter = MeshBuildLogExporter()
    exporter.export(case_id, build_record, quality_metrics, output_path)


def export_config_snapshot(case_id: int, config: Any, output_path: Path) -> None:
    """
    Convenience function to export config snapshot.

    Args:
        case_id: Case identifier
        config: Configuration object
        output_path: Output file path
    """
    exporter = MeshConfigSnapshotExporter()
    exporter.export(case_id, config, output_path)
