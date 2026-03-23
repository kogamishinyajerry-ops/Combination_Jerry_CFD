"""OpenFOAM Boundary Utilities

Utilities for working with OpenFOAM boundary conditions.
Provides isolation for boundary-related operations.
"""

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class FoamBCType(str, Enum):
    """OpenFOAM boundary condition types"""
    FIXED_VALUE = "fixedValue"
    ZERO_GRADIENT = "zeroGradient"
    FIXED_GRADIENT = "fixedGradient"
    CALCULATED = "calculated"
    EMPTY = "empty"
    SYMMETRY = "symmetry"
    CYCLIC = "cyclic"
    CYCLICAMI = "cyclicAMI"
    WALL = "wall"
    PATCH = "patch"
    PROCESSOR = "processor"
    PROCESSORAMI = "processorAMI"

    # Wall functions (v1)
    KQ_R_WALL_FUNCTION = "kqRWallFunction"
    EPSILON_WALL_FUNCTION = "epsilonWallFunction"
    NUT_K_WALL_FUNCTION = "nutkWallFunction"
    OMEGA_WALL_FUNCTION = "omegaWallFunction"

    # Reserved in v1
    TIME_VARYING = "timeVaryingFixedValue"
    EXTERNAL_WALL_FUNCTION = "externalWallFunction"
    ATMOSPHERIC = "atmBoundaryLayer"


class FoamFieldType(str, Enum):
    """OpenFOAM field types"""
    U = "U"  # Velocity
    P = "p"  # Pressure (kinematic)
    T = "T"  # Temperature
    K = "k"  # Turbulent kinetic energy
    EPSILON = "epsilon"  # Dissipation rate
    OMEGA = "omega"  # Specific dissipation rate
    NUT = "nut"  # Turbulent viscosity
    NU_TILDA = "nuTilda"  # Spalart-Allmaras viscosity
    ALPHAT = "alphat"  # Thermal turbulence


@dataclass
class BoundaryCondition:
    """Boundary condition specification"""
    patch_name: str
    field_type: FoamFieldType
    bc_type: FoamBCType
    value: Optional[Any] = None
    value_gradient: Optional[Any] = None
    comment: Optional[str] = None


@dataclass
class BoundaryPatch:
    """OpenFOAM boundary patch definition"""
    name: str
    type: str  # patch, wall, symmetry, empty, cyclic, etc.
    n_faces: int
    start_face: int


class BoundaryConditionMapper:
    """
    Maps abstract boundary conditions to OpenFOAM format.

    v1 scope:
    - Basic boundary condition types
    - Wall functions for kEpsilon
    - Inlet/outlet/wall/symmetry/empty patches

    v1 limitations:
    - Cyclic boundaries reserved
    - Time-varying BCs reserved
    - AMI boundaries reserved
    """

    # Default BC mappings for v1
    DEFAULT_MAPPINGS: Dict[Tuple[str, str], Tuple[FoamBCType, Optional[Any]]] = {
        # (patch_role, field_type) -> (bc_type, default_value)

        # Inlet
        ("inlet", "U"): (FoamBCType.FIXED_VALUE, (10.0, 0.0, 0.0)),
        ("inlet", "p"): (FoamBCType.ZERO_GRADIENT, None),
        ("inlet", "k"): (FoamBCType.FIXED_VALUE, 0.1),
        ("inlet", "epsilon"): (FoamBCType.FIXED_VALUE, 0.01),
        ("inlet", "nut"): (FoamBCType.CALCULATED, 0.0),

        # Outlet
        ("outlet", "U"): (FoamBCType.ZERO_GRADIENT, None),
        ("outlet", "p"): (FoamBCType.FIXED_VALUE, 0.0),
        ("outlet", "k"): (FoamBCType.ZERO_GRADIENT, None),
        ("outlet", "epsilon"): (FoamBCType.ZERO_GRADIENT, None),
        ("outlet", "nut"): (FoamBCType.CALCULATED, 0.0),

        # Wall
        ("wall", "U"): (FoamBCType.FIXED_VALUE, (0.0, 0.0, 0.0)),
        ("wall", "p"): (FoamBCType.ZERO_GRADIENT, None),
        ("wall", "k"): (FoamBCType.KQ_R_WALL_FUNCTION, 0.0),
        ("wall", "epsilon"): (FoamBCType.EPSILON_WALL_FUNCTION, 0.0),
        ("wall", "nut"): (FoamBCType.NUT_K_WALL_FUNCTION, 0.0),

        # Symmetry
        ("symmetry", "U"): (FoamBCType.SYMMETRY, None),
        ("symmetry", "p"): (FoamBCType.SYMMETRY, None),
        ("symmetry", "k"): (FoamBCType.SYMMETRY, None),
        ("symmetry", "epsilon"): (FoamBCType.SYMMETRY, None),
        ("symmetry", "nut"): (FoamBCType.SYMMETRY, None),

        # Empty
        ("empty", "U"): (FoamBCType.EMPTY, None),
        ("empty", "p"): (FoamBCType.EMPTY, None),
        ("empty", "k"): (FoamBCType.EMPTY, None),
        ("empty", "epsilon"): (FoamBCType.EMPTY, None),
        ("empty", "nut"): (FoamBCType.EMPTY, None),
    }

    def __init__(self):
        self.custom_mappings: Dict[Tuple[str, str], Tuple[FoamBCType, Optional[Any]]] = {}

    def map_bc(
        self,
        patch_role: str,
        field_type: FoamFieldType,
        value: Optional[Any] = None,
    ) -> BoundaryCondition:
        """
        Map a boundary condition to OpenFOAM format.

        Args:
            patch_role: Role of the patch (inlet, outlet, wall, etc.)
            field_type: Type of field
            value: Optional user-specified value

        Returns:
            BoundaryCondition specification
        """
        key = (patch_role, field_type.value)

        # Check custom mappings first
        if key in self.custom_mappings:
            bc_type, default_value = self.custom_mappings[key]
        elif key in self.DEFAULT_MAPPINGS:
            bc_type, default_value = self.DEFAULT_MAPPINGS[key]
        else:
            # Default to zeroGradient
            bc_type, default_value = FoamBCType.ZERO_GRADIENT, None

        # Use user value if provided, otherwise use default
        final_value = value if value is not None else default_value

        return BoundaryCondition(
            patch_name="",  # To be filled by caller
            field_type=field_type,
            bc_type=bc_type,
            value=final_value,
        )

    def add_custom_mapping(
        self,
        patch_role: str,
        field_type: str,
        bc_type: FoamBCType,
        value: Optional[Any] = None,
    ) -> None:
        """Add a custom boundary condition mapping"""
        self.custom_mappings[(patch_role, field_type)] = (bc_type, value)

    def format_bc_value(self, value: Any) -> str:
        """
        Format a boundary condition value for OpenFOAM.

        Args:
            value: Value to format

        Returns:
            Formatted value string
        """
        if value is None:
            return ""

        if isinstance(value, str):
            if value.startswith("uniform") or value.startswith("nonuniform"):
                return value
            return f"uniform {value}"

        if isinstance(value, (list, tuple)):
            return f"uniform ({' '.join(str(v) for v in value)})"

        if isinstance(value, (int, float)):
            return f"uniform {value}"

        return str(value)


class BoundaryFieldFormatter:
    """Formats OpenFOAM boundaryField sections"""

    def __init__(self):
        self.mapper = BoundaryConditionMapper()

    def format_boundary_field(
        self,
        bcs: List[BoundaryCondition],
        patch_names: Optional[List[str]] = None,
    ) -> str:
        """
        Format a complete boundaryField section.

        Args:
            bcs: List of boundary conditions
            patch_names: List of patch names (if not in BC objects)

        Returns:
            Formatted boundaryField string
        """
        lines = ["boundaryField", "{"]

        # Group BCs by patch name
        patch_bcs: Dict[str, List[BoundaryCondition]] = {}
        for bc in bcs:
            if bc.patch_name not in patch_bcs:
                patch_bcs[bc.patch_name] = []
            patch_bcs[bc.patch_name].append(bc)

        # Format each patch
        for patch_name, bc_list in patch_bcs.items():
            lines.append(f"    {patch_name}")
            lines.append("    {")

            for bc in bc_list:
                lines.append(f"        type {bc.bc_type.value};")

                if bc.value is not None:
                    formatted_value = self.mapper.format_bc_value(bc.value)
                    if formatted_value:
                        lines.append(f"        value {formatted_value};")

                if bc.comment:
                    lines.append(f"        // {bc.comment}")

            lines.append("    }")

        lines.append("}")
        return "\n".join(lines)

    def format_single_patch_bc(
        self,
        patch_name: str,
        bc_type: FoamBCType,
        value: Optional[Any] = None,
    ) -> str:
        """Format a single patch boundary condition"""
        lines = [
            f"    {patch_name}",
            "    {",
            f"        type {bc_type.value};",
        ]

        if value is not None:
            formatted_value = self.mapper.format_bc_value(value)
            if formatted_value:
                lines.append(f"        value {formatted_value};")

        lines.append("    }")
        return "\n".join(lines)


class DimensionFormatter:
    """Formats OpenFOAM dimension arrays"""

    # Dimension units: [mass, length, time, temperature, quantity, current, luminous]
    DIMENSION_UNITS = ["kg", "m", "s", "K", "mol", "A", "cd"]

    # Common dimension presets
    PRESETS = {
        "velocity": [0, 1, -1, 0, 0, 0, 0],
        "pressure": [0, 2, -2, 0, 0, 0, 0],  # kinematic pressure
        "kinematic_viscosity": [0, 2, -1, 0, 0, 0, 0],
        "turbulent_kinetic_energy": [0, 2, -2, 0, 0, 0, 0],
        "dissipation_rate": [0, 2, -3, 0, 0, 0, 0],
        "turbulent_viscosity": [0, 2, -1, 0, 0, 0, 0],
        "density": [1, -3, 0, 0, 0, 0, 0],
        "dynamic_viscosity": [1, -1, -1, 0, 0, 0, 0],
        "temperature": [0, 0, 0, 1, 0, 0, 0],
        "dimensionless": [0, 0, 0, 0, 0, 0, 0],
    }

    @classmethod
    def format(cls, dimensions: List[int]) -> str:
        """Format dimension array"""
        if len(dimensions) != 7:
            dimensions = [0] * 7
        return f"[{' '.join(str(d) for d in dimensions)}]"

    @classmethod
    def format_preset(cls, preset_name: str) -> str:
        """Format a preset dimension"""
        dimensions = cls.PRESETS.get(preset_name, [0, 0, 0, 0, 0, 0, 0])
        return cls.format(dimensions)

    @classmethod
    def get_preset(cls, field_type: FoamFieldType) -> str:
        """Get dimension preset for a field type"""
        mapping = {
            FoamFieldType.U: "velocity",
            FoamFieldType.P: "pressure",
            FoamFieldType.K: "turbulent_kinetic_energy",
            FoamFieldType.EPSILON: "dissipation_rate",
            FoamFieldType.NUT: "turbulent_viscosity",
            FoamFieldType.T: "temperature",
        }
        return cls.format_preset(mapping.get(field_type, "dimensionless"))


class VectorFormatter:
    """Formats OpenFOAM vectors and tensors"""

    @staticmethod
    def format_vector(vec: List[float]) -> str:
        """Format a 3D vector"""
        if len(vec) != 3:
            vec = list(vec) + [0.0] * (3 - len(vec))
        return f"({' '.join(str(v) for v in vec)})"

    @staticmethod
    def format_tensor(tensor: List[List[float]]) -> str:
        """Format a 3x3 tensor"""
        if len(tensor) != 3 or any(len(row) != 3 for row in tensor):
            raise ValueError("Tensor must be 3x3")

        elements = []
        for row in tensor:
            elements.extend(str(v) for v in row)

        return f"({' '.join(elements)})"

    @staticmethod
    def format_symm_tensor(tensor: List[List[float]]) -> str:
        """Format a symmetric 3x3 tensor"""
        # Symmetric tensor: xx xy xz yy yz zz
        if len(tensor) != 3:
            raise ValueError("Tensor must be 3x3")

        elements = [
            tensor[0][0],  # xx
            tensor[0][1],  # xy
            tensor[0][2],  # xz
            tensor[1][1],  # yy
            tensor[1][2],  # yz
            tensor[2][2],  # zz
        ]

        return f"({' '.join(str(v) for v in elements)})"
