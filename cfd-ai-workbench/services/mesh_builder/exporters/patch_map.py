"""Patch Map Exporter"""
import json
from typing import Dict, Any
from pathlib import Path

from ..schemas import PatchMap


class PatchMapExporter:
    """Patch map exporter"""

    def export(self, patch_map: PatchMap, output_path: Path) -> None:
        """Export patch map to JSON file"""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(patch_map.dict(), f, indent=2, default=str)

    def export_to_dict(self, patch_map: PatchMap) -> Dict[str, Any]:
        """Export patch map to dictionary"""
        return patch_map.dict()

    def load(self, input_path: Path) -> PatchMap:
        """Load patch map from JSON file"""
        with open(input_path, 'r') as f:
            data = json.load(f)

        return PatchMap(**data)


def export_patch_map(patch_map: PatchMap, output_path: Path) -> None:
    """Convenience function to export patch map"""
    exporter = PatchMapExporter()
    exporter.export(patch_map, output_path)


def load_patch_map(input_path: Path) -> PatchMap:
    """Convenience function to load patch map"""
    exporter = PatchMapExporter()
    return exporter.load(input_path)
