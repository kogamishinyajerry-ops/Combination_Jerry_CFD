"""Mesh Exporter"""
from typing import Optional, List
from pathlib import Path
from datetime import datetime


class MeshExporter:
    """Mesh exporter"""

    def __init__(self):
        self.supported_formats = ['msh', 'gmsh']

    def export_msh(
        self,
        gmsh_model: Any,
        output_path: Path,
        version: int = 2,
    ) -> tuple[bool, List[str]]:
        """Export mesh to Gmsh .msh format"""
        messages = []

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            import gmsh
            if version == 1:
                gmsh.option.setNumber("Mesh.MshFileVersion", 1)
            elif version == 2:
                gmsh.option.setNumber("Mesh.MshFileVersion", 2)
            elif version == 4:
                gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)
            else:
                messages.append(f"Unsupported MSH version: {version}, using v2")
                gmsh.option.setNumber("Mesh.MshFileVersion", 2)

            gmsh.write(str(output_path))

            if not output_path.exists() or output_path.stat().st_size == 0:
                return False, ["Output file is empty or not created"]

            messages.append(f"Mesh exported to {output_path}")
            return True, messages

        except Exception as e:
            return False, [f"Export failed: {str(e)}"]

    def export_openfoam(
        self,
        gmsh_model: Any,
        output_path: Path,
    ) -> tuple[bool, List[str]]:
        """Export mesh to OpenFOAM format (NOT IMPLEMENTED IN v1)"""
        messages = [
            "OpenFOAM export is not implemented in v1",
            "Planned for v2",
        ]

        return False, messages

    def get_supported_formats(self) -> List[str]:
        return self.supported_formats.copy()

    def supports_format(self, format: str) -> bool:
        return format.lower() in self.supported_formats


class MeshBuildLogExporter:
    """Mesh build log exporter"""

    def export(
        self,
        case_id: int,
        build_record: Any,
        quality_metrics: Any,
        output_path: Path,
    ) -> None:
        """Export mesh build log to JSON"""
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
    """Mesh configuration snapshot exporter"""

    def export(
        self,
        case_id: int,
        config: Any,
        output_path: Path,
    ) -> None:
        """Export configuration snapshot to JSON"""
        import json

        snapshot = {
            'case_id': case_id,
            'config': config.dict(),
            'exported_at': datetime.utcnow().isoformat(),
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(snapshot, f, indent=2, default=str)


def export_mesh_msh(gmsh_model: Any, output_path: Path) -> tuple[bool, List[str]]:
    """Convenience function to export mesh to .msh format"""
    exporter = MeshExporter()
    return exporter.export_msh(gmsh_model, output_path)


def export_build_log(
    case_id: int,
    build_record: Any,
    quality_metrics: Any,
    output_path: Path,
) -> None:
    """Convenience function to export build log"""
    exporter = MeshBuildLogExporter()
    exporter.export(case_id, build_record, quality_metrics, output_path)


def export_config_snapshot(case_id: int, config: Any, output_path: Path) -> None:
    """Convenience function to export config snapshot"""
    exporter = MeshConfigSnapshotExporter()
    exporter.export(case_id, config, output_path)
