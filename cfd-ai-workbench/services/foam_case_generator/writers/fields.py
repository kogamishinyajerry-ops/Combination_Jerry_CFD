"""Fields Writer - Generates 0/ directory field files (U, p, k, epsilon, nut, omega, nuTilda)"""

from typing import Dict, Any, List, Optional, Set
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext
from ...case_planner.schemas import BoundaryRole, FieldType, BCType


class FieldsWriter(BaseWriter):
    """
    Writer for 0/ directory containing initial field files.

    v2 supported fields:
    - U: velocity [0 1 -1 0 0 0 0] (volVectorField)
    - p: pressure [0 2 -2 0 0 0 0] (volScalarField) - kinematic pressure
    - k: turbulent kinetic energy [0 2 -2 0 0 0 0] (volScalarField) - kEpsilon, kOmegaSST, LES
    - epsilon: dissipation rate [0 2 -3 0 0 0 0] (volScalarField) - kEpsilon
    - omega: specific dissipation rate [0 0 -1 0 0 0 0] (volScalarField) - kOmegaSST
    - nut: eddy viscosity [0 2 -1 0 0 0 0] (volScalarField) - all RANS models
    - nuTilda: modified viscosity [0 2 -1 0 0 0 0] (volScalarField) - SpalartAllmaras
    - nuSgs: sub-grid scale viscosity [0 2 -1 0 0 0 0] (volScalarField) - LES
    """

    # Field specifications for v2
    FIELD_SPECS = {
        "U": {
            "field_class": "volVectorField",
            "dimensions": [0, 1, -1, 0, 0, 0, 0],
            "default_internal": [0.0, 0.0, 0.0],
        },
        "p": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -2, 0, 0, 0, 0],
            "default_internal": 0.0,
        },
        "k": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -2, 0, 0, 0, 0],
            "default_internal": 0.1,
        },
        "epsilon": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -3, 0, 0, 0, 0],
            "default_internal": 0.01,
        },
        "omega": {
            "field_class": "volScalarField",
            "dimensions": [0, 0, -1, 0, 0, 0, 0],
            "default_internal": 0.1,
        },
        "nut": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -1, 0, 0, 0, 0],
            "default_internal": 0.0,
        },
        "nuTilda": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -1, 0, 0, 0, 0],
            "default_internal": 0.0,
        },
        "nuSgs": {
            "field_class": "volScalarField",
            "dimensions": [0, 2, -1, 0, 0, 0, 0],
            "default_internal": 0.0,
        },
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write all field files to 0/ directory"""
        zero_dir = self._create_directory(ctx, "0")

        file_results = []

        # Get boundary conditions from case_plan
        boundary_conditions = ctx.case_plan.get("boundary_conditions", [])
        patches = self._convert_bcs_to_patches(boundary_conditions)

        # Determine which fields to write based on solver and turbulence model
        solver = ctx.case_plan.get("solver", "simpleFoam")
        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")
        fields_to_write = self._get_fields_for_model(solver, turbulence_model)

        for field_name in fields_to_write:
            if field_name in self.FIELD_SPECS:
                result = self._write_field_file(ctx, zero_dir, field_name, patches)
                file_results.append(result)
            else:
                # Reserved fields - log warning
                file_results.append(FileWriteResult(
                    file_path=f"0/{field_name}",
                    status=WriteStatus.SKIPPED,
                    error_message=f"Field '{field_name}' is reserved for future implementation",
                ))

        return DirectoryWriteResult(
            directory="0",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def get_directory_name(self) -> str:
        return "0"

    def _convert_bcs_to_patches(self, boundary_conditions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert boundary conditions from case_plan to patch format"""
        patches = {}
        for bc in boundary_conditions:
            patch_name = bc.get("patch_name")
            if not patch_name:
                continue

            if patch_name not in patches:
                patches[patch_name] = {
                    "patch_name": patch_name,
                    "patch_type": bc.get("role", "wall"),
                    "field_values": {},
                }

            # Store the value for this field
            field_name = bc.get("field_name", "")
            if field_name:
                patches[patch_name]["field_values"][field_name] = {
                    "type": bc.get("bc_type", "zeroGradient"),
                    "value": bc.get("value"),
                }

        return list(patches.values())

    def _get_fields_for_model(self, solver: str, turbulence_model: str) -> Set[str]:
        """Get set of required field files for solver/turbulence combination"""
        # Always write U and p
        fields = {"U", "p"}

        # Add turbulence fields based on model
        if turbulence_model == "kEpsilon":
            # Standard k-epsilon model: k, epsilon, nut
            fields.update({"k", "epsilon", "nut"})
        elif turbulence_model == "kOmegaSST":
            # k-omega SST model: k, omega, nut
            fields.update({"k", "omega", "nut"})
        elif turbulence_model in ("SpalartAllmaras", "SpalartAllmaras_reserved"):
            # Spalart-Allmaras model: nuTilda, nut
            fields.update({"nuTilda", "nut"})
        elif turbulence_model in ("Smagorinsky", "LES_SMAGORINSKY", "dynamicKEqn", "LES_DYNAMIC_K_EQN", "kEqn", "LES_K_EQN"):
            # LES models: no k/epsilon, use nuSgs
            fields.update({"nut", "nuSgs"})
        elif turbulence_model == "laminar":
            # Laminar flow: no turbulence fields
            pass

        return fields

    def _write_field_file(
        self,
        ctx: CaseWriteContext,
        zero_dir: Path,
        field_name: str,
        patches: List[Dict[str, Any]],
    ) -> FileWriteResult:
        """Write a single field file"""
        spec = self.FIELD_SPECS[field_name]
        content = self._generate_field_content(field_name, spec, patches, ctx)
        file_path = zero_dir / field_name
        return self._write_file(file_path, content, ctx)

    def _generate_field_content(
        self,
        field_name: str,
        spec: Dict[str, Any],
        patches: List[Dict[str, Any]],
        ctx: CaseWriteContext,
    ) -> str:
        """Generate content for a field file"""
        lines = []

        # Header
        lines.append(self._format_foam_header(
            file_class=spec["field_class"],
            object=field_name,
            location="0",
        ))

        # Dimensions
        lines.append(f"dimensions {self._format_dimensions(spec['dimensions'])};")
        lines.append("")

        # Internal field
        internal_value = self._resolve_internal_field_value(ctx, field_name, spec["default_internal"])
        if isinstance(internal_value, list):
            lines.append(f"internalField uniform {self._format_vector(internal_value)};")
        else:
            lines.append(f"internalField uniform {internal_value};")
        lines.append("")

        # Boundary field
        lines.append(self._format_boundary_field(patches, field_name, ctx))
        lines.append("")

        # Footer
        lines.append(self._format_footer())

        return "\n".join(lines)

    def _format_boundary_field(
        self,
        patches: List[Dict[str, Any]],
        field_type: str,
        ctx: CaseWriteContext,
    ) -> str:
        """Format boundaryField section using boundary mapper"""
        from ..boundary.mapper import BoundaryConditionMapper

        mapper = BoundaryConditionMapper()
        lines = ["boundaryField", "{"]

        # Get boundary conditions from case_plan
        boundary_conditions = ctx.case_plan.get("boundary_conditions", [])

        # Create a map of patch_name to BC data for this field
        patch_bcs = {}
        for bc in boundary_conditions:
            if bc.get("field_name") == field_type:
                patch_bcs[bc["patch_name"]] = bc

        for patch in patches:
            patch_name = patch["patch_name"]
            patch_role = patch["patch_type"]

            lines.append(f"    {patch_name}")
            lines.append("    {")

            patch_role_enum = None
            try:
                patch_role_enum = BoundaryRole(patch_role)
            except ValueError:
                patch_role_enum = None

            use_explicit_bc = patch_name in patch_bcs and patch_role_enum not in {
                BoundaryRole.SYMMETRY,
                BoundaryRole.EMPTY,
            }

            # Check if we have explicit BC from case_plan
            if use_explicit_bc:
                bc_data = patch_bcs[patch_name]
                bc_type_str = bc_data.get("bc_type", "zeroGradient")
                bc_value = bc_data.get("value")
            else:
                # Use default mapping
                try:
                    role = BoundaryRole(patch_role)
                    field = FieldType(field_type)
                    bc_type_str, bc_value = mapper.map_boundary_condition(
                        patch_name=patch_name,
                        role=role,
                        field_type=field,
                    )
                except ValueError:
                    bc_type_str, bc_value = "zeroGradient", None

            lines.append(f"        type {bc_type_str};")

            # P0-3: Do not output value for zeroGradient type
            if bc_type_str != "zeroGradient" and bc_value is not None:
                formatted_value = self._format_bc_value(bc_value, field_type)
                lines.append(f"        value {formatted_value};")

            lines.append("    }")

        lines.append("}")
        return "\n".join(lines)

    def _resolve_internal_field_value(
        self,
        ctx: CaseWriteContext,
        field_name: str,
        default_value: Any,
    ) -> Any:
        """Prefer geometry-intake initial field priors over writer defaults."""
        geometry_inputs = ctx.case_plan.get("geometry_planning_inputs") or {}
        priors_artifact = geometry_inputs.get("initial_field_priors") or {}
        priors = priors_artifact.get("priors", [])

        for prior in priors:
            if prior.get("field_name") != field_name:
                continue
            if prior.get("region_selector") != "internalField":
                continue

            vector_value = prior.get("vector_value")
            scalar_value = prior.get("scalar_value")
            if self._is_vector_field(field_name) and vector_value is not None:
                return vector_value
            if (not self._is_vector_field(field_name)) and scalar_value is not None:
                return scalar_value

        return default_value

    def _format_bc_value(self, value: Any, field_name: str = "") -> str:
        """
        Format a boundary condition value.

        P0-1: For vector fields (U), ensure scalar values are converted to vector format.
        """
        if isinstance(value, str):
            return value
        if isinstance(value, (list, tuple)):
            return f"uniform {self._format_vector(list(value))}"
        if isinstance(value, (int, float)):
            # P0-1: If this is a vector field, convert scalar to vector
            if self._is_vector_field(field_name):
                # Assume flow in x-direction for scalar inlet velocity
                if value != 0:
                    return f"uniform ({value} 0 0)"
                return f"uniform (0 0 0)"
            return f"uniform {value}"
        return str(value)

    def _is_vector_field(self, field_name: str) -> bool:
        """Check if a field is a vector field (volVectorField)"""
        return field_name == "U"  # Only U is volVectorField in v1

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class VelocityFieldWriter(FieldsWriter):
    """Specialized writer for velocity field U only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only U field"""
        zero_dir = self._create_directory(ctx, "0")
        boundary_conditions = ctx.case_plan.get("boundary_conditions", [])
        patches = self._convert_bcs_to_patches(boundary_conditions)

        result = self._write_field_file(ctx, zero_dir, "U", patches)

        return DirectoryWriteResult(
            directory="0",
            file_results=[result],
        )


class PressureFieldWriter(FieldsWriter):
    """Specialized writer for pressure field p only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only p field"""
        zero_dir = self._create_directory(ctx, "0")
        boundary_conditions = ctx.case_plan.get("boundary_conditions", [])
        patches = self._convert_bcs_to_patches(boundary_conditions)

        result = self._write_field_file(ctx, zero_dir, "p", patches)

        return DirectoryWriteResult(
            directory="0",
            file_results=[result],
        )


class TurbulenceFieldsWriter(FieldsWriter):
    """Specialized writer for turbulence fields (k, epsilon, nut)"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only turbulence fields"""
        zero_dir = self._create_directory(ctx, "0")
        boundary_conditions = ctx.case_plan.get("boundary_conditions", [])
        patches = self._convert_bcs_to_patches(boundary_conditions)

        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")
        fields = self._get_fields_for_model("simpleFoam", turbulence_model)
        turbulence_fields = fields - {"U", "p"}

        file_results = []
        for field_name in turbulence_fields:
            if field_name in self.FIELD_SPECS:
                result = self._write_field_file(ctx, zero_dir, field_name, patches)
                file_results.append(result)

        return DirectoryWriteResult(
            directory="0",
            file_results=file_results,
        )
