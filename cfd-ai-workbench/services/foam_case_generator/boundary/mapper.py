"""Boundary Condition Mapper - Maps case_plan BCs to OpenFOAM format"""

from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

from ...case_planner.schemas import BoundaryRole, FieldType, BCType


class BoundaryConditionMapper:
    """
    Maps boundary conditions from case_plan to OpenFOAM format.

    This mapper is used during case generation to convert the abstract
    boundary condition specifications into concrete OpenFOAM dictionary
    entries for field files.

    v2 scope:
    - Maps inlet/outlet/wall/symmetry/empty boundary roles
    - Handles U, p, k, epsilon, nut fields (kEpsilon)
    - Handles omega field (kOmegaSST)
    - Handles nuTilda field (SpalartAllmaras)
    - Handles nuSgs field (LES)
    """

    # OpenFOAM boundary condition types
    BC_TYPE_MAP = {
        BCType.FIXED_VALUE: "fixedValue",
        BCType.ZERO_GRADIENT: "zeroGradient",
        BCType.EMPTY: "empty",
        BCType.MOVING_WALL_VELOCITY: "movingWallVelocity",
    }

    # Additional OpenFOAM BC types (not in BCType enum, used for defaults)
    ADDITIONAL_BC_TYPES = {
        "fixedGradient": "fixedGradient",
        "calculated": "calculated",
        "movingWallVelocity": "movingWallVelocity",
        "symmetry": "symmetry",
        "omegaWallFunction": "omegaWallFunction",
        "kqRWallFunction": "kqRWallFunction",
        "nutkWallFunction": "nutkWallFunction",
        "nutUSpalartAllmarasWallFunction": "nutUSpalartAllmarasWallFunction",
    }

    # Default boundary condition for each (role, field) combination
    DEFAULT_BCS = {
        (BoundaryRole.INLET, FieldType.U): ("fixedValue", "uniform (10 0 0)"),
        (BoundaryRole.INLET, FieldType.P): ("zeroGradient", None),
        (BoundaryRole.INLET, FieldType.K): ("fixedValue", "uniform 0.1"),
        (BoundaryRole.INLET, FieldType.EPSILON): ("fixedValue", "uniform 0.01"),
        (BoundaryRole.INLET, FieldType.OMEGA): ("fixedValue", "uniform 0.1"),
        (BoundaryRole.INLET, FieldType.NU_TILDA): ("fixedValue", "uniform 0"),
        (BoundaryRole.INLET, FieldType.NUT): ("calculated", "uniform 0"),
        (BoundaryRole.INLET, FieldType.NU_SGS): ("calculated", "uniform 0"),

        (BoundaryRole.OUTLET, FieldType.U): ("zeroGradient", None),
        (BoundaryRole.OUTLET, FieldType.P): ("fixedValue", "uniform 0"),
        (BoundaryRole.OUTLET, FieldType.K): ("zeroGradient", None),
        (BoundaryRole.OUTLET, FieldType.EPSILON): ("zeroGradient", None),
        (BoundaryRole.OUTLET, FieldType.OMEGA): ("zeroGradient", None),
        (BoundaryRole.OUTLET, FieldType.NU_TILDA): ("zeroGradient", None),
        (BoundaryRole.OUTLET, FieldType.NUT): ("calculated", "uniform 0"),
        (BoundaryRole.OUTLET, FieldType.NU_SGS): ("calculated", "uniform 0"),

        (BoundaryRole.WALL, FieldType.U): ("fixedValue", "uniform (0 0 0)"),
        (BoundaryRole.WALL, FieldType.P): ("zeroGradient", None),
        (BoundaryRole.WALL, FieldType.K): ("kqRWallFunction", "uniform 0"),
        (BoundaryRole.WALL, FieldType.EPSILON): ("epsilonWallFunction", "uniform 0"),
        (BoundaryRole.WALL, FieldType.OMEGA): ("omegaWallFunction", "uniform 0.1"),
        (BoundaryRole.WALL, FieldType.NU_TILDA): ("nutUSpalartAllmarasWallFunction", "uniform 0"),
        (BoundaryRole.WALL, FieldType.NUT): ("nutkWallFunction", "uniform 0"),
        (BoundaryRole.WALL, FieldType.NU_SGS): ("zeroGradient", None),

        (BoundaryRole.SYMMETRY, FieldType.U): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.P): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.K): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.EPSILON): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.OMEGA): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.NU_TILDA): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.NUT): ("symmetry", None),
        (BoundaryRole.SYMMETRY, FieldType.NU_SGS): ("symmetry", None),

        (BoundaryRole.INTERFACE, FieldType.U): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.P): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.K): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.EPSILON): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.OMEGA): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.NU_TILDA): ("zeroGradient", None),
        (BoundaryRole.INTERFACE, FieldType.NUT): ("calculated", "uniform 0"),
        (BoundaryRole.INTERFACE, FieldType.NU_SGS): ("calculated", "uniform 0"),

        (BoundaryRole.FARFIELD, FieldType.U): ("fixedValue", "uniform (10 0 0)"),
        (BoundaryRole.FARFIELD, FieldType.P): ("zeroGradient", None),
        (BoundaryRole.FARFIELD, FieldType.K): ("fixedValue", "uniform 0.1"),
        (BoundaryRole.FARFIELD, FieldType.EPSILON): ("fixedValue", "uniform 0.01"),
        (BoundaryRole.FARFIELD, FieldType.OMEGA): ("fixedValue", "uniform 0.1"),
        (BoundaryRole.FARFIELD, FieldType.NU_TILDA): ("fixedValue", "uniform 0"),
        (BoundaryRole.FARFIELD, FieldType.NUT): ("calculated", "uniform 0"),
        (BoundaryRole.FARFIELD, FieldType.NU_SGS): ("calculated", "uniform 0"),

        (BoundaryRole.EMPTY, FieldType.U): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.P): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.K): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.EPSILON): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.OMEGA): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.NU_TILDA): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.NUT): ("empty", None),
        (BoundaryRole.EMPTY, FieldType.NU_SGS): ("empty", None),
    }

    def __init__(self):
        self.custom_mappings: Dict[Tuple[str, str], Tuple[str, Any]] = {}

    def map_boundary_condition(
        self,
        patch_name: str,
        role: BoundaryRole,
        field_type: FieldType,
        value: Any = None,
        bc_type: Optional[BCType] = None,
    ) -> Tuple[str, Optional[str]]:
        """
        Map a boundary condition to OpenFOAM format.

        Args:
            patch_name: Name of the boundary patch
            role: Boundary role (inlet, outlet, wall, etc.)
            field_type: Type of field (U, p, k, epsilon, nut)
            value: Optional user-specified value
            bc_type: Optional user-specified BC type

        Returns:
            (foam_bc_type, foam_value) tuple
        """
        # Check for custom mapping
        key = (patch_name, field_type.value)
        if key in self.custom_mappings:
            return self.custom_mappings[key]

        # Get default BC for this role/field combination
        default_key = (role, field_type)

        if default_key in self.DEFAULT_BCS:
            bc_type_str, default_value = self.DEFAULT_BCS[default_key]
        else:
            # Fallback to zeroGradient
            bc_type_str, default_value = "zeroGradient", None

        # Override with user-specified BC type
        if bc_type and bc_type in self.BC_TYPE_MAP:
            bc_type_str = self.BC_TYPE_MAP[bc_type]

        # Format value
        foam_value = self._format_value(value, default_value)

        return bc_type_str, foam_value

    def _format_value(self, value: Any, default: Any) -> Optional[str]:
        """Format a value for OpenFOAM"""
        if value is None:
            if default is None:
                return None
            value = default

        if isinstance(value, str):
            return value

        if isinstance(value, (list, tuple)):
            # Format as vector: (x y z)
            return f"uniform ({' '.join(str(v) for v in value)})"

        if isinstance(value, (int, float)):
            return f"uniform {value}"

        return str(value)

    def add_custom_mapping(
        self,
        patch_name: str,
        field_type: str,
        bc_type: str,
        value: Any = None,
    ) -> None:
        """Add a custom boundary condition mapping"""
        self.custom_mappings[(patch_name, field_type)] = (bc_type, value)

    def map_boundary_field(
        self,
        boundary_conditions: List[Dict[str, Any]],
        field_type: FieldType,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Map all boundary conditions for a specific field.

        Args:
            boundary_conditions: List of BC specs from case_plan
            field_type: Field to map (U, p, k, epsilon, nut)

        Returns:
            Dictionary mapping patch_name -> {type, value}
        """
        result = {}

        for bc in boundary_conditions:
            patch_name = bc.get("patch_name", "")
            role_str = bc.get("role", "wall")

            try:
                role = BoundaryRole(role_str)
            except ValueError:
                role = BoundaryRole.WALL

            bc_type_str, foam_value = self.map_boundary_condition(
                patch_name=patch_name,
                role=role,
                field_type=field_type,
                value=bc.get("value"),
                bc_type=bc.get("bc_type"),
            )

            result[patch_name] = {
                "type": bc_type_str,
            }

            if foam_value is not None:
                result[patch_name]["value"] = foam_value

        return result

    def validate_boundary_conditions(
        self,
        boundary_conditions: List[Dict[str, Any]],
    ) -> List[str]:
        """
        Validate boundary conditions and return list of issues.

        Args:
            boundary_conditions: List of BC specs from case_plan

        Returns:
            List of validation error/warning messages
        """
        issues = []

        # Check for required boundary types
        roles = [bc.get("role") for bc in boundary_conditions]

        has_inlet = BoundaryRole.INLET.value in roles
        has_outlet = BoundaryRole.OUTLET.value in roles or BoundaryRole.FARFIELD.value in roles

        if not has_inlet:
            issues.append("Warning: No inlet boundary detected")

        if not has_outlet:
            issues.append("Warning: No outlet boundary detected")

        # Check for unresolved values
        for bc in boundary_conditions:
            if bc.get("unresolved_items"):
                issues.append(
                    f"Warning: Patch '{bc.get('patch_name')}' has unresolved items: "
                    f"{bc['unresolved_items']}"
                )

        return issues


class OpenFoamDictionaryFormatter:
    """Formats OpenFOAM dictionary entries"""

    @staticmethod
    def format_boundary_field_entry(
        patch_name: str,
        bc_type: str,
        value: Optional[str] = None,
    ) -> str:
        """Format a boundaryField entry for a patch"""
        lines = [
            f"    {patch_name}",
            "    {",
            f"        type {bc_type};",
        ]

        if value:
            lines.append(f"        value {value};")

        lines.append("    }")

        return "\n".join(lines)

    @staticmethod
    def format_boundary_field(
        patches: Dict[str, Dict[str, Any]],
    ) -> str:
        """Format a complete boundaryField section"""
        lines = ["boundaryField", "{"]
        lines.append("")

        for patch_name, patch_data in patches.items():
            entry = OpenFoamDictionaryFormatter.format_boundary_field_entry(
                patch_name=patch_name,
                bc_type=patch_data.get("type", "zeroGradient"),
                value=patch_data.get("value"),
            )
            lines.append(entry)
            lines.append("")

        lines.append("}")

        return "\n".join(lines)
