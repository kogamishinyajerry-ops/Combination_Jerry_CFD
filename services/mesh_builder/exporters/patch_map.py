"""
Patch Map Exporter

Exports patch map to JSON for consumption by Step 5.
"""

import json
from typing import Dict, Any
from pathlib import Path

from ..schemas import PatchMap


class PatchMapExporter:
    """
    Patch map exporter.

    Exports patch maps to JSON format for Step 5 consumption.
    """

    def export(self, patch_map: PatchMap, output_path: Path) -> None:
        """
        Export patch map to JSON file.

        Args:
            patch_map: Patch map to export
            output_path: Output file path
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(patch_map.dict(), f, indent=2, default=str)

    def export_to_dict(self, patch_map: PatchMap) -> Dict[str, Any]:
        """
        Export patch map to dictionary.

        Args:
            patch_map: Patch map to export

        Returns:
            Dictionary representation
        """
        return patch_map.dict()

    def load(self, input_path: Path) -> PatchMap:
        """
        Load patch map from JSON file.

        Args:
            input_path: Input file path

        Returns:
            PatchMap object
        """
        with open(input_path, 'r') as f:
            data = json.load(f)

        return PatchMap(**data)


# =============================================================================
# Convenience Functions
# =============================================================================

def export_patch_map(patch_map: PatchMap, output_path: Path) -> None:
    """
    Convenience function to export patch map.

    Args:
        patch_map: Patch map to export
        output_path: Output file path
    """
    exporter = PatchMapExporter()
    exporter.export(patch_map, output_path)


def load_patch_map(input_path: Path) -> PatchMap:
    """
    Convenience function to load patch map.

    Args:
        input_path: Input file path

    Returns:
        PatchMap object
    """
    exporter = PatchMapExporter()
    return exporter.load(input_path)
