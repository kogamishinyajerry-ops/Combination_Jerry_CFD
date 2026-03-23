"""
OpenCASCADE (OCCT) adapter for loading CAD files.

This module provides utilities for loading STEP, IGES, and BREP files
using pythonocc-core (the Python bindings for OpenCASCADE).
"""

from pathlib import Path
from typing import Optional, Tuple

from core.utils.logging import get_logger

logger = get_logger(__name__)


def load_shape(file_path: str | Path) -> "TopoDS_Shape":
    """
    Load a CAD file into an OpenCASCADE shape.

    Args:
        file_path: Path to the CAD file (STEP, IGES, or BREP)

    Returns:
        TopoDS_Shape object

    Raises:
        ImportError: If pythonocc-core is not installed
        ValueError: If file type is not supported
        RuntimeError: If file loading fails
    """
    try:
        from OCC.Core.STEPControl import STEPControl_Reader
        from OCC.Core.IGESControl import IGESControl_Reader
        from OCC.Core.BRep import BRep_Builder
        from OCC.Core.TopoDS import TopoDS_Shape
    except ImportError as e:
        raise ImportError(
            "pythonocc-core is required for CAD file loading. "
            "Install it with: pip install pythonocc-core"
        ) from e

    file_path = Path(file_path)
    suffix = file_path.suffix.lower()

    if suffix in [".step", ".stp"]:
        return _load_step(file_path)
    elif suffix in [".iges", ".igs"]:
        return _load_iges(file_path)
    elif suffix == ".brep":
        return _load_brep(file_path)
    else:
        raise ValueError(
            f"Unsupported file type: {suffix}. "
            f"Supported types: .step, .stp, .iges, .igs, .brep"
        )


def _load_step(file_path: Path) -> "TopoDS_Shape":
    """Load a STEP file."""
    from OCC.Core.STEPControl import STEPControl_Reader
    from OCC.Core.IFSelect import IFSelect_RetDone, IFSelect_ItemsByEntity

    logger.info(f"Loading STEP file: {file_path}")

    reader = STEPControl_Reader()

    # Read file
    status = reader.ReadFile(str(file_path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to read STEP file: {file_path}")

    # Transfer roots (get all shapes)
    reader.TransferRoots()

    # Get number of shapes
    nb_shapes = reader.NbShapes()
    if nb_shapes == 0:
        raise RuntimeError(f"No shapes found in STEP file: {file_path}")

    # For single shape, get it directly
    if nb_shapes == 1:
        shape = reader.OneShape()
    else:
        # For multiple shapes, combine them
        from OCC.Core.TopoDS import TopoDS_Compound, TopoDS_Builder
        from OCC.Core.TopAbs import TopAbs_SOLID

        builder = TopoDS_Builder()
        compound = TopoDS_Compound()
        builder.MakeCompound(compound)

        for i in range(1, nb_shapes + 1):
            shape = reader.Shape(i)
            builder.Add(compound, shape)

        shape = compound

    logger.info(f"Loaded STEP file with {nb_shapes} shape(s)")
    return shape


def _load_iges(file_path: Path) -> "TopoDS_Shape":
    """Load an IGES file."""
    from OCC.Core.IGESControl import IGESControl_Reader
    from OCC.Core.IFSelect import IFSelect_RetDone

    logger.info(f"Loading IGES file: {file_path}")

    reader = IGESControl_Reader()

    # Read file
    status = reader.ReadFile(str(file_path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to read IGES file: {file_path}")

    # Transfer all shapes (including surfaces and curves)
    reader.TransferRoots()

    # Get single shape or compound
    shape = reader.OneShape()

    logger.info(f"Loaded IGES file")
    return shape


def _load_brep(file_path: Path) -> "TopoDS_Shape":
    """Load a BREP file."""
    from OCC.Core.BRep import BRep_Builder
    from OCC.Core.TopoDS import TopoDS_Shape

    logger.info(f"Loading BREP file: {file_path}")

    shape = TopoDS_Shape()
    builder = BRep_Builder()

    # Read file
    success = builder.Read(shape, str(file_path))
    if not success:
        raise RuntimeError(f"Failed to read BREP file: {file_path}")

    logger.info(f"Loaded BREP file")
    return shape


def get_file_info(file_path: str | Path) -> dict:
    """
    Get basic information about a CAD file without loading the full shape.

    Args:
        file_path: Path to the CAD file

    Returns:
        Dictionary with file information
    """
    file_path = Path(file_path)

    info = {
        "path": str(file_path),
        "name": file_path.name,
        "suffix": file_path.suffix.lower(),
        "size_bytes": file_path.stat().st_size if file_path.exists() else 0,
    }

    # Determine type
    if info["suffix"] in [".step", ".stp"]:
        info["format"] = "STEP"
    elif info["suffix"] in [".iges", ".igs"]:
        info["format"] = "IGES"
    elif info["suffix"] == ".brep":
        info["format"] = "BREP"
    else:
        info["format"] = "Unknown"

    return info
