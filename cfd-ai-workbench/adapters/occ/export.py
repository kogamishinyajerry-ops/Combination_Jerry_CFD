"""
OpenCASCADE shape export adapter.

This module provides utilities for saving shapes to various file formats.
"""

from pathlib import Path
from typing import Optional

from core.utils.logging import get_logger

logger = get_logger(__name__)


def save_shape(shape, file_path: str, format: Optional[str] = None) -> bool:
    """
    Save a TopoDS_Shape to a file.

    Args:
        shape: TopoDS_Shape to save
        file_path: Output file path
        format: Optional format override ("STEP", "IGES", "BREP")

    Returns:
        True if successful, False otherwise

    Raises:
        ValueError: If file format is not supported
        RuntimeError: If export fails
    """
    try:
        from OCC.Core.STEPControl import STEPControl_Writer
        from OCC.Core.IGESControl import IGESControl_Writer
        from OCC.Core.BRep import BRep_Builder
        from OCC.Core.TopoDS import TopoDS_Shape
    except ImportError as e:
        raise ImportError(
            "pythonocc-core is required for CAD file export. "
            "Install it with: pip install pythonocc-core"
        ) from e

    file_path = Path(file_path)

    # Determine format from extension if not specified
    if format is None:
        suffix = file_path.suffix.lower()
        if suffix in [".step", ".stp"]:
            format = "STEP"
        elif suffix in [".iges", ".igs"]:
            format = "IGES"
        elif suffix == ".brep":
            format = "BREP"
        else:
            raise ValueError(
                f"Cannot determine format from extension: {suffix}. "
                f"Supported: .step, .stp, .iges, .igs, .brep"
            )

    format = format.upper()

    # Ensure parent directory exists
    file_path.parent.mkdir(parents=True, exist_ok=True)

    if format == "STEP":
        return _save_step(shape, file_path)
    elif format == "IGES":
        return _save_iges(shape, file_path)
    elif format == "BREP":
        return _save_brep(shape, file_path)
    else:
        raise ValueError(f"Unsupported format: {format}")


def _save_step(shape, file_path: Path) -> bool:
    """Save shape to STEP file."""
    from OCC.Core.STEPControl import STEPControl_Writer
    from OCC.Core.IFSelect import IFSelect_RetDone

    logger.info(f"Saving STEP file: {file_path}")

    writer = STEPControl_Writer()

    # Set geometry and surface precision
    from OCC.Core.Interface import Interface_Static
    Interface_Static.SetIVal("write.surfacecurve.mode", 0)

    # Transfer shape
    status = writer.Transfer(shape, 0)  # 0 = AsIs
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to transfer shape to STEP format: {file_path}")

    # Write file
    status = writer.Write(str(file_path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to write STEP file: {file_path}")

    logger.info(f"STEP file saved successfully: {file_path}")
    return True


def _save_iges(shape, file_path: Path) -> bool:
    """Save shape to IGES file."""
    from OCC.Core.IGESControl import IGESControl_Writer
    from OCC.Core.Interface import Interface_Static

    logger.info(f"Saving IGES file: {file_path}")

    writer = IGESControl_Writer()
    writer.SetMode("SurfaceCurve");  # Write surfaces and curves

    # Add shape
    writer.AddShape(shape)

    # Write file
    status = writer.Write(str(file_path))
    if not status:
        raise RuntimeError(f"Failed to write IGES file: {file_path}")

    logger.info(f"IGES file saved successfully: {file_path}")
    return True


def _save_brep(shape, file_path: Path) -> bool:
    """Save shape to BREP file."""
    from OCC.Core.BRepTools import BRepTools_Write

    logger.info(f"Saving BREP file: {file_path}")

    success = BRepTools_Write(shape, str(file_path))
    if not success:
        raise RuntimeError(f"Failed to write BREP file: {file_path}")

    logger.info(f"BREP file saved successfully: {file_path}")
    return True


def save_shapes_separate(
    shapes: list,
    output_dir: Path,
    base_name: str = "shape",
    format: str = "STEP"
) -> list[str]:
    """
    Save multiple shapes to separate files.

    Args:
        shapes: List of TopoDS_Shapes
        output_dir: Output directory
        base_name: Base name for files
        format: Output format

    Returns:
        List of saved file paths
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []

    for i, shape in enumerate(shapes):
        suffix = ".step" if format == "STEP" else (".iges" if format == "IGES" else ".brep")
        file_path = output_dir / f"{base_name}_{i}{suffix}"

        try:
            save_shape(shape, str(file_path), format)
            saved_paths.append(str(file_path))
        except Exception as e:
            logger.warning(f"Failed to save shape {i}: {e}")

    return saved_paths


def get_shape_info(shape) -> dict:
    """
    Get detailed information about a shape.

    Args:
        shape: TopoDS_Shape

    Returns:
        Dictionary with shape information
    """
    from .topology import GeometryAnalyzer

    analyzer = GeometryAnalyzer(shape)
    stats = analyzer.get_basic_stats()

    return {
        "shape_type": analyzer.get_shape_type(),
        "has_solids": analyzer.has_solids(),
        "is_sealed": analyzer.is_sealed(),
        "solid_count": stats.get("solid_count", 0),
        "face_count": stats.get("face_count", 0),
        "edge_count": stats.get("edge_count", 0),
        "vertex_count": stats.get("vertex_count", 0),
        "volume": stats.get("volume", 0),
        "bounding_box": stats.get("bounding_box", {}),
    }
