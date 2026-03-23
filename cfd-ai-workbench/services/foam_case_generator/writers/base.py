"""Base Writer Class and Registry"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pathlib import Path

from ..schemas import (
    DirectoryWriteResult,
    FileWriteResult,
    WriteStatus,
    CaseWriteContext,
)


class BaseWriter(ABC):
    """
    Base class for all OpenFOAM directory/file writers.

    Writers are responsible for generating specific parts of an OpenFOAM case:
    - 0/ directory: Initial field files (U, p, k, epsilon, nut)
    - constant/ directory: Transport properties, turbulence properties
    - system/ directory: controlDict, fvSchemes, fvSolution
    """

    @abstractmethod
    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """
        Write all files for this writer's directory.

        Args:
            ctx: CaseWriteContext with all case information

        Returns:
            DirectoryWriteResult with status of each file written
        """
        pass

    @abstractmethod
    def get_directory_name(self) -> str:
        """Return the directory name this writer handles (e.g., '0', 'constant', 'system')"""
        pass

    def _create_directory(self, ctx: CaseWriteContext, dirname: str) -> Path:
        """Create directory if it doesn't exist"""
        dir_path = ctx.case_directory / dirname
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path

    def _write_file(
        self,
        file_path: Path,
        content: str,
        ctx: CaseWriteContext,
    ) -> FileWriteResult:
        """
        Write a single file, handling overwrite logic.

        Args:
            file_path: Full path to file
            content: File content
            ctx: CaseWriteContext

        Returns:
            FileWriteResult with status
        """
        # Check if file exists
        if file_path.exists() and not ctx.write_options.get("overwrite_existing", False):
            return FileWriteResult(
                file_path=str(file_path),
                status=WriteStatus.SKIPPED,
                error_message="File exists and overwrite_existing=False",
            )

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            return FileWriteResult(
                file_path=str(file_path),
                status=WriteStatus.SUCCESS,
                content_preview=content[:200] if content else None,
                file_size_bytes=len(content.encode('utf-8')),
            )
        except Exception as e:
            return FileWriteResult(
                file_path=str(file_path),
                status=WriteStatus.FAILED,
                error_message=str(e),
            )

    def _format_foam_header(self, file_class: str, object: str, location: str = "0") -> str:
        """
        Generate standard OpenFOAM file header.

        Example:
            FoamFile
            {
                version     2.0;
                format      ascii;
                class       volVectorField;
                object      U;
            }
        """
        return f'''/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\\\    /   O peration     | Version:  v2112                                 |
|   \\\\  /    A nd           | Web:      www.openfoam.com                      |
|    \\\\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    version     2.0;
    format      ascii;
    class       {file_class};
    location    "{location}";
    object      {object};
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

'''

    def _format_foam_footer(self) -> str:
        """Generate standard OpenFOAM file footer"""
        return "\n// ************************************************************************* //\n"

    def _format_dimensions(self, dims: List[int]) -> str:
        """
        Format dimensions array for OpenFOAM.

        OpenFOAM uses [mass, length, time, temperature, quantity, current, luminous]
        Example: kinematic viscosity [0 2 -1 0 0 0 0]
        """
        if len(dims) != 7:
            dims = [0, 0, 0, 0, 0, 0, 0]
        return f"[{' '.join(str(d) for d in dims)}]"

    def _format_vector(self, vec: List[float]) -> str:
        """Format a vector for OpenFOAM (e.g., (10 0 0))"""
        return f"({' '.join(str(v) for v in vec)})"

    def _format_boundary_field(
        self,
        patches: List[Dict[str, Any]],
        field_type: str,
        default_value: Any = None,
    ) -> str:
        """
        Format boundaryField section for OpenFOAM field files.

        Args:
            patches: List of patch dictionaries from patch_map
            field_type: Type of field (U, p, k, epsilon, nut)
            default_value: Default value for unspecified types

        Returns:
            Formatted boundaryField string
        """
        lines = ["boundaryField"]
        lines.append("{")

        for patch in patches:
            patch_name = patch.get("patch_name", "unknown")
            patch_type = patch.get("patch_type", "wall")

            lines.append(f"    {patch_name}")
            lines.append("    {")

            # Set boundary condition type based on patch type and field
            bc_type, bc_value = self._get_bc_for_patch_field(patch_type, field_type, patch)

            lines.append(f"        type {bc_type};")

            if bc_value is not None:
                if isinstance(bc_value, list):
                    lines.append(f"        value {self._format_vector(bc_value)};")
                else:
                    lines.append(f"        value uniform {bc_value};")

            lines.append("    }")

        lines.append("}")

        return "\n".join(lines)

    def _get_bc_for_patch_field(
        self,
        patch_type: str,
        field_type: str,
        patch: Dict[str, Any],
    ) -> tuple[str, Any]:
        """
        Get boundary condition type and value for a patch/field combination.

        Returns:
            (bc_type, bc_value) tuple
        """
        # v1 simple mappings
        bc_mappings = {
            ("inlet", "U"): ("fixedValue", [10.0, 0.0, 0.0]),
            ("inlet", "p"): ("zeroGradient", None),
            ("inlet", "k"): ("fixedValue", 0.1),
            ("inlet", "epsilon"): ("fixedValue", 0.01),
            ("inlet", "nut"): ("calculated", 0.0),

            ("outlet", "U"): ("zeroGradient", None),
            ("outlet", "p"): ("fixedValue", 0.0),
            ("outlet", "k"): ("zeroGradient", None),
            ("outlet", "epsilon"): ("zeroGradient", None),
            ("outlet", "nut"): ("calculated", 0.0),

            ("wall", "U"): ("fixedValue", [0.0, 0.0, 0.0]),
            ("wall", "p"): ("zeroGradient", None),
            ("wall", "k"): ("kqRWallFunction", 0.0),
            ("wall", "epsilon"): ("epsilonWallFunction", 0.0),
            ("wall", "nut"): ("nutkWallFunction", 0.0),

            ("symmetry", "U"): ("symmetry", None),
            ("symmetry", "p"): ("symmetry", None),
            ("symmetry", "k"): ("symmetry", None),
            ("symmetry", "epsilon"): ("symmetry", None),
            ("symmetry", "nut"): ("symmetry", None),

            ("empty", "U"): ("empty", None),
            ("empty", "p"): ("empty", None),
            ("empty", "k"): ("empty", None),
            ("empty", "epsilon"): ("empty", None),
            ("empty", "nut"): ("empty", None),
        }

        return bc_mappings.get((patch_type, field_type), ("zeroGradient", None))


class FieldFileSpec:
    """Specification for generating a field file"""

    def __init__(
        self,
        field_name: str,
        field_class: str,
        dimensions: List[int],
        internal_value: Any,
    ):
        self.field_name = field_name
        self.field_class = field_class
        self.dimensions = dimensions
        self.internal_value = internal_value


class WriterCapability:
    """Description of a writer's capabilities"""

    def __init__(
        self,
        supported_solvers: List[str],
        supported_case_types: List[str],
        required_fields: List[str],
    ):
        self.supported_solvers = supported_solvers
        self.supported_case_types = supported_case_types
        self.required_fields = required_fields
