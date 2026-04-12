"""Turbulence Properties Writer - Generates constant/turbulenceProperties"""

from typing import Dict, Any
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class TurbulencePropertiesWriter(BaseWriter):
    """
    Writer for constant/turbulenceProperties file.

    v2 supported:
    - RAS (Reynolds-Averaged Simulation) simulation type
    - kEpsilon turbulence model (fully implemented)
    - kOmegaSST turbulence model (fully implemented)
    - SpalartAllmaras turbulence model (fully implemented)
    - LES (Large Eddy Simulation)
    - Laminar flow

    Supported models:
    - RANS: kEpsilon, kOmegaSST, SpalartAllmaras, laminar
    - LES: Smagorinsky, kEqn, dynamicKEqn
    """

    # Supported turbulence models and their OpenFOAM names
    RAS_MODELS = {
        "kEpsilon": "kEpsilon",
        "kOmega": "kOmega",
        "kOmegaSST": "kOmegaSST",
        "SpalartAllmaras": "SpalartAllmaras",
        "SpalartAllmaras_reserved": "SpalartAllmaras",
        "LRR": "LRR",
        "LaunderSharmaKE": "LaunderSharmaKE",
    }

    # LES models
    LES_MODELS = {
        "Smagorinsky": "Smagorinsky",
        "LES_SMAGORINSKY": "Smagorinsky",
        "kEqn": "kEqn",
        "LES_K_EQN": "kEqn",
        "dynamicKEqn": "dynamicKEqn",
        "LES_DYNAMIC_K_EQN": "dynamicKEqn",
        "dynamicLagrangian": "dynamicLagrangian",
    }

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

        if simulation_type == "LES":
            les_model = self._get_les_model_name(turbulence_model)
            return self._format_turbulence_properties_les(les_model, turbulence_model)
        elif simulation_type == "RAS":
            ras_model = self._get_ras_model_name(turbulence_model)
            return self._format_turbulence_properties_ras(ras_model, turbulence_model)
        else:
            return self._format_turbulence_properties_laminar()

    def _get_simulation_type(self, turbulence_model: str) -> str:
        """Determine simulation type (RAS, LES, or laminar)"""
        if turbulence_model == "laminar":
            return "laminar"
        if turbulence_model in self.LES_MODELS:
            return "LES"
        return "RAS"

    def _get_ras_model_name(self, turbulence_model: str) -> str:
        """Get OpenFOAM RAS model name"""
        return self.RAS_MODELS.get(turbulence_model, "kEpsilon")

    def _get_les_model_name(self, turbulence_model: str) -> str:
        """Get OpenFOAM LES model name"""
        return self.LES_MODELS.get(turbulence_model, "Smagorinsky")

    def _format_turbulence_properties_ras(
        self,
        ras_model: str,
        turbulence_model: str,
    ) -> str:
        """Format complete turbulenceProperties file for RAS models"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="turbulenceProperties",
                location="constant",
            ),
            f"""simulationType  RAS;

RAS
{{
    RASModel        {ras_model};

    turbulence      on;

    printCoeffs     on;
}}""",
            self._format_footer(),
        ]
        return "\n".join(lines)

    def _format_turbulence_properties_les(
        self,
        les_model: str,
        turbulence_model: str,
    ) -> str:
        """Format complete turbulenceProperties file for LES models"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="turbulenceProperties",
                location="constant",
            ),
            f"""simulationType  LES;

LES
{{
    LESModel        {les_model};

    turbulence      on;

    printCoeffs     on;
}}""",
            self._format_footer(),
        ]
        return "\n".join(lines)

    def _format_turbulence_properties_laminar(self) -> str:
        """Format turbulenceProperties for laminar flow"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="turbulenceProperties",
                location="constant",
            ),
            """simulationType  laminar;

""",
            self._format_footer(),
        ]
        return "\n".join(lines)

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class TurbulenceCoefficientsWriter(BaseWriter):
    """
    Writer for additional turbulence coefficient files (v2).

    Some turbulence models require additional coefficient files:
    - LES models: require SGS model coefficients in constant/

    For kOmegaSST and SpalartAllmaras, coefficients are printed to log
    via printCoeffs on in turbulenceProperties.
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write turbulence coefficient files if needed for LES models"""
        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")

        if turbulence_model in ("Smagorinsky", "LES_SMAGORINSKY", "kEqn", "LES_K_EQN", "dynamicKEqn", "LES_DYNAMIC_K_EQN", "dynamicLagrangian"):
            # LES models need SGS model coefficients
            return self._write_les_coefficients(ctx, turbulence_model)

        return DirectoryWriteResult(
            directory="constant",
            file_results=[],
            total_files=0,
        )

    def _write_les_coefficients(self, ctx: CaseWriteContext, turbulence_model: str) -> DirectoryWriteResult:
        """Write LES model coefficient file"""
        file_results = []

        # Write Smagorinsky coefficients if needed
        if turbulence_model in ("Smagorinsky", "LES_SMAGORINSKY"):
            content = self._generate_smagorinsky_coeffs()
            file_path = ctx.case_directory / "constant" / "SmagorinskyCoeffs"
            result = self._write_file(file_path, content, ctx)
            file_results.append(result)

        return DirectoryWriteResult(
            directory="constant",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def _generate_smagorinsky_coeffs(self) -> str:
        """Generate Smagorinsky coefficient file"""
        return """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\\\    /   O peration     | Version:  10                                    |
|   \\\\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\\\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    location    "constant";
    object      SmagorinskyCoeffs;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

ce 1.05;
ck 0.07;

// ************************************************************************* //
"""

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
