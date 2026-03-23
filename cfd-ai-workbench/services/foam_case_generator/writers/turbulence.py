"""Turbulence Properties Writer - Generates constant/turbulenceProperties"""

from typing import Dict, Any
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class TurbulencePropertiesWriter(BaseWriter):
    """
    Writer for constant/turbulenceProperties file.

    v1 supported:
    - RAS (Reynolds-Averaged Simulation) simulation type
    - kEpsilon turbulence model
    - LES (Large Eddy Simulation) reserved

    v1 limitations:
    - kOmegaSST reserved (not implemented)
    - SpalartAllmaras reserved (not implemented)
    - DES (Detached Eddy Simulation) reserved
    - LES models reserved
    """

    # Supported turbulence models and their OpenFOAM names
    RAS_MODELS = {
        "kEpsilon": "kEpsilon",
        "kOmega": "kOmega",
        "kOmegaSST": "kOmegaSST",  # Reserved in v1
        "SpalartAllmaras": "SpalartAllmaras",  # Reserved in v1
        "LRR": "LRR",  # Reserved in v1
        "LaunderSharmaKE": "LaunderSharmaKE",  # Reserved in v1
    }

    # LES models (all reserved in v1)
    LES_MODELS = [
        "Smagorinsky",
        "kEqn",
        "dynamicKEqn",
        "dynamicLagrangian",
    ]

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write turbulenceProperties file to constant/ directory"""
        constant_dir = self._create_directory(ctx, "constant")

        result = self._write_turbulence_properties(ctx, constant_dir)

        return DirectoryWriteResult(
            directory="constant",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "constant"

    def _write_turbulence_properties(
        self,
        ctx: CaseWriteContext,
        constant_dir: Path,
    ) -> FileWriteResult:
        """Write turbulenceProperties file"""
        content = self._generate_content(ctx)
        file_path = constant_dir / "turbulenceProperties"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate turbulenceProperties content"""
        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")

        # Determine simulation type and model
        simulation_type = self._get_simulation_type(turbulence_model)
        ras_model = self._get_ras_model_name(turbulence_model)

        return self._format_turbulence_properties(simulation_type, ras_model, turbulence_model)

    def _get_simulation_type(self, turbulence_model: str) -> str:
        """Determine simulation type (RAS, LES, or laminar)"""
        if turbulence_model == "laminar":
            return "laminar"
        # v1: Only RAS is supported
        return "RAS"

    def _get_ras_model_name(self, turbulence_model: str) -> str:
        """Get OpenFOAM RAS model name"""
        return self.RAS_MODELS.get(turbulence_model, "kEpsilon")

    def _format_turbulence_properties(
        self,
        simulation_type: str,
        ras_model: str,
        turbulence_model: str,
    ) -> str:
        """Format complete turbulenceProperties file"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="turbulenceProperties",
                location="constant",
            ),
        ]

        if simulation_type == "RAS":
            lines.append(self._format_ras_model(ras_model, turbulence_model))
        elif simulation_type == "LES":
            lines.append(self._format_les_model_reserved(turbulence_model))
        else:  # laminar
            lines.append(self._format_laminar())

        lines.append(self._format_footer())

        return "\n".join(lines)

    def _format_ras_model(self, ras_model: str, turbulence_model: str) -> str:
        """Format RAS turbulence model section"""
        if turbulence_model == "kEpsilon":
            # Fully supported in v1
            return f"""simulationType  RAS;

RAS
{{
    RASModel        {ras_model};

    turbulence      on;

    printCoeffs     on;
}}"""
        elif turbulence_model == "kOmegaSST":
            # Reserved in v1
            return f"""simulationType  RAS;

RAS
{{
    RASModel        {ras_model};

    turbulence      on;

    printCoeffs     on;

    // kOmegaSST is reserved in v1
    // TODO: Implement kOmegaSST boundary conditions and coefficients
    // For now, using kOmegaSST model with default coefficients
}}"""
        elif turbulence_model == "SpalartAllmaras":
            # Reserved in v1
            return f"""simulationType  RAS;

RAS
{{
    RASModel        {ras_model};

    turbulence      on;

    printCoeffs     on;

    // SpalartAllmaras is reserved in v1
    // TODO: Implement SpalartAllmaras boundary conditions
    // For now, using SpalartAllmaras model with default coefficients
}}"""
        else:
            # Generic RAS model (reserved)
            return f"""simulationType  RAS;

RAS
{{
    RASModel        {ras_model};

    turbulence      on;

    printCoeffs     on;

    // {turbulence_model} is reserved in v1
    // TODO: Implement {turbulence_model} model
    // Using default OpenFOAM coefficients
}}"""

    def _format_les_model_reserved(self, turbulence_model: str) -> str:
        """Format LES turbulence model section (reserved in v1)"""
        return """simulationType  LES;

LES
{
    // LES models are reserved in v1
    // TODO: Implement LES models
    // Supported models (for future):
    //   - Smagorinsky
    //   - kEqn
    //   - dynamicKEqn
    //   - dynamicLagrangian
    //
    // For now, falling back to RAS with kEpsilon
}

// Fallback to RAS for v1
simulationType  RAS;

RAS
{
    RASModel        kEpsilon;
    turbulence      on;
    printCoeffs     on;
}"""

    def _format_laminar(self) -> str:
        """Format laminar (no turbulence model)"""
        return """simulationType  laminar;

// Laminar flow - no turbulence model
// v1 note: laminar is reserved, kEpsilon will be used by default"""

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class TurbulenceCoefficientsWriter(BaseWriter):
    """
    Writer for additional turbulence coefficient files (reserved in v1).

    Some turbulence models require additional coefficient files:
    - kOmegaSST: may require specific coefficient tuning
    - LES: requires SGS model coefficients

    TODO: Implement when these models are fully supported
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write turbulence coefficient files if needed"""
        # v1: No additional coefficient files needed
        return DirectoryWriteResult(
            directory="constant",
            file_results=[],
            total_files=0,
        )

    def get_directory_name(self) -> str:
        return "constant"


class RASPropertiesWriter(TurbulencePropertiesWriter):
    """
    Alias for TurbulencePropertiesWriter for RAS models.

    In OpenFOAM, RAS properties can be in a separate RASProperties file
    or included in turbulenceProperties. v1 uses the latter.
    """

    def _write_turbulence_properties(
        self,
        ctx: CaseWriteContext,
        constant_dir: Path,
    ) -> FileWriteResult:
        """Write RASProperties file (alternative location)"""
        content = self._generate_content(ctx)
        file_path = constant_dir / "RASProperties"
        return self._write_file(file_path, content, ctx)
