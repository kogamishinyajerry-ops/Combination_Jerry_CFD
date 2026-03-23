"""Field Writer - Generates 0/ directory files (U, p, k, epsilon, nut)"""

from typing import Dict, Any, List
from pathlib import Path

from .base import BaseWriter, FieldFileSpec
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class FieldWriter(BaseWriter):
    """
    Writer for 0/ directory containing initial field files.

    v1 supported fields:
    - U: velocity [0 1 -1 0 0 0 0] (volVectorField)
    - p: pressure [0 2 -2 0 0 0 0] (volScalarField) - kinematic pressure
    - k: turbulent kinetic energy [0 2 -2 0 0 0 0] (volScalarField)
    - epsilon: dissipation rate [0 2 -3 0 0 0 0] (volScalarField)
    - nut: eddy viscosity [0 2 -1 0 0 0 0] (volScalarField)
    """

    # Field specifications for v1
    FIELD_SPECS = {
        "U": FieldFileSpec(
            field_name="U",
            field_class="volVectorField",
            dimensions=[0, 1, -1, 0, 0, 0, 0],
            internal_value=[0.0, 0.0, 0.0],
        ),
        "p": FieldFileSpec(
            field_name="p",
            field_class="volScalarField",
            dimensions=[0, 2, -2, 0, 0, 0, 0],
            internal_value=0.0,
        ),
        "k": FieldFileSpec(
            field_name="k",
            field_class="volScalarField",
            dimensions=[0, 2, -2, 0, 0, 0, 0],
            internal_value=0.1,
        ),
        "epsilon": FieldFileSpec(
            field_name="epsilon",
            field_class="volScalarField",
            dimensions=[0, 2, -3, 0, 0, 0, 0],
            internal_value=0.01,
        ),
        "nut": FieldFileSpec(
            field_name="nut",
            field_class="volScalarField",
            dimensions=[0, 2, -1, 0, 0, 0, 0],
            internal_value=0.0,
        ),
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write all field files to 0/ directory"""
        zero_dir = self._create_directory(ctx, "0")

        file_results = []

        # Get patches from case_plan
        patches = self._get_patches(ctx)

        # Determine which fields to write based on turbulence model
        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")
        fields_to_write = self._get_fields_for_model(turbulence_model)

        for field_name in fields_to_write:
            spec = self.FIELD_SPECS.get(field_name)
            if spec:
                result = self._write_field_file(ctx, zero_dir, spec, patches)
                file_results.append(result)

        return DirectoryWriteResult(
            directory="0",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def get_directory_name(self) -> str:
        return "0"

    def _get_patches(self, ctx: CaseWriteContext) -> List[Dict[str, Any]]:
        """Get patch list from context"""
        # Try patch_map first
        if "patch_map" in ctx.patch_map:
            return ctx.patch_map.get("patches", [])

        # Try boundary_conditions from case_plan
        bcs = ctx.case_plan.get("boundary_conditions", [])
        patches = []
        for bc in bcs:
            patches.append({
                "patch_name": bc.get("patch_name", "unknown"),
                "patch_type": bc.get("role", "wall"),
            })
        return patches

    def _get_fields_for_model(self, turbulence_model: str) -> List[str]:
        """Get list of fields for given turbulence model"""
        # Always write U and p
        fields = ["U", "p"]

        # Add turbulence fields based on model
        if turbulence_model in ["kEpsilon", "kEpsilon_LowRe"]:
            fields.extend(["k", "epsilon", "nut"])
        elif turbulence_model in ["kOmega", "kOmegaSST"]:
            fields.extend(["k", "omega", "nut"])
        elif turbulence_model == "SpalartAllmaras":
            fields.extend(["nuTilda", "nut"])

        return fields

    def _write_field_file(
        self,
        ctx: CaseWriteContext,
        zero_dir: Path,
        spec: FieldFileSpec,
        patches: List[Dict[str, Any]],
    ) -> FileWriteResult:
        """Write a single field file"""
        content = self._generate_field_content(spec, patches)
        file_path = zero_dir / spec.field_name
        return self._write_file(file_path, content, ctx)

    def _generate_field_content(
        self,
        spec: FieldFileSpec,
        patches: List[Dict[str, Any]],
    ) -> str:
        """Generate content for a field file"""
        lines = []

        # Header
        lines.append(self._format_foam_header(
            file_class=spec.field_class,
            object=spec.field_name,
            location="0",
        ))

        # Dimensions
        lines.append(f"dimensions {self._format_dimensions(spec.dimensions)};")
        lines.append("")

        # Internal field
        if isinstance(spec.internal_value, list):
            lines.append(f"internalField uniform {self._format_vector(spec.internal_value)};")
        else:
            lines.append(f"internalField uniform {spec.internal_value};")
        lines.append("")

        # Boundary field
        lines.append(self._format_boundary_field(patches, spec.field_name))
        lines.append("")

        # Footer
        lines.append(self._format_footer())

        return "\n".join(lines)

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class VelocityFieldWriter(FieldWriter):
    """Specialized writer for velocity field U"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only U field"""
        zero_dir = self._create_directory(ctx, "0")
        patches = self._get_patches(ctx)
        spec = self.FIELD_SPECS["U"]
        result = self._write_field_file(ctx, zero_dir, spec, patches)

        return DirectoryWriteResult(
            directory="0",
            file_results=[result],
        )


class PressureFieldWriter(FieldWriter):
    """Specialized writer for pressure field p"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only p field"""
        zero_dir = self._create_directory(ctx, "0")
        patches = self._get_patches(ctx)
        spec = self.FIELD_SPECS["p"]
        result = self._write_field_file(ctx, zero_dir, spec, patches)

        return DirectoryWriteResult(
            directory="0",
            file_results=[result],
        )


class TurbulenceFieldWriter(FieldWriter):
    """Specialized writer for turbulence fields (k, epsilon, nut)"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only turbulence fields"""
        zero_dir = self._create_directory(ctx, "0")
        patches = self._get_patches(ctx)

        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")
        fields = self._get_fields_for_model(turbulence_model)
        # Remove U and p, keep only turbulence fields
        turbulence_fields = [f for f in fields if f not in ["U", "p"]]

        file_results = []
        for field_name in turbulence_fields:
            if field_name in self.FIELD_SPECS:
                spec = self.FIELD_SPECS[field_name]
                result = self._write_field_file(ctx, zero_dir, spec, patches)
                file_results.append(result)

        return DirectoryWriteResult(
            directory="0",
            file_results=file_results,
        )
