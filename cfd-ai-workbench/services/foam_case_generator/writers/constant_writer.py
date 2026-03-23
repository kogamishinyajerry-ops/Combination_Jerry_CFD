"""Constant Writer - Generates constant/ directory files (transportProperties, turbulenceProperties)"""

from typing import Dict, Any, List
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class ConstantWriter(BaseWriter):
    """
    Writer for constant/ directory containing physical properties.

    v1 supported files:
    - transportProperties: Fluid transport properties (nu for incompressible)
    - turbulenceProperties: Turbulence model settings
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write all constant/ directory files (excluding polyMesh)"""
        constant_dir = self._create_directory(ctx, "constant")

        file_results = []

        # Write transportProperties
        transport_result = self._write_transport_properties(ctx, constant_dir)
        file_results.append(transport_result)

        # Write turbulenceProperties
        turbulence_result = self._write_turbulence_properties(ctx, constant_dir)
        file_results.append(turbulence_result)

        return DirectoryWriteResult(
            directory="constant",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def get_directory_name(self) -> str:
        return "constant"

    def _write_transport_properties(
        self,
        ctx: CaseWriteContext,
        constant_dir: Path,
    ) -> FileWriteResult:
        """Write transportProperties file"""
        physical_properties = ctx.case_plan.get("physical_properties", {})

        content = self._generate_transport_properties_content(physical_properties)
        file_path = constant_dir / "transportProperties"
        return self._write_file(file_path, content, ctx)

    def _generate_transport_properties_content(self, physical_properties: Dict[str, Any]) -> str:
        """Generate transportProperties content"""
        # For incompressible, we need kinematic viscosity (nu)
        nu = physical_properties.get("kinematic_viscosity", 1.5e-5)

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
    class       dictionary;
    location    "constant";
    object      transportProperties;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

transportModel  Newtonian;

nu              [0 2 -1 0 0 0 0]  {nu};

// ************************************************************************* //
'''

    def _write_turbulence_properties(
        self,
        ctx: CaseWriteContext,
        constant_dir: Path,
    ) -> FileWriteResult:
        """Write turbulenceProperties file"""
        turbulence_model = ctx.case_plan.get("turbulence_model", "kEpsilon")

        content = self._generate_turbulence_properties_content(turbulence_model)
        file_path = constant_dir / "turbulenceProperties"
        return self._write_file(file_path, content, ctx)

    def _generate_turbulence_properties_content(self, turbulence_model: str) -> str:
        """Generate turbulenceProperties content"""

        # Map turbulence model names to OpenFOAM format
        model_map = {
            "kEpsilon": "kEpsilon",
            "kEpsilon_LowRe": "kEpsilon",
            "kOmega": "kOmega",
            "kOmegaSST": "kOmegaSST",
            "SpalartAllmaras": "SpalartAllmaras",
        }

        foam_model = model_map.get(turbulence_model, "kEpsilon")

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
    class       dictionary;
    location    "constant";
    object      turbulenceProperties;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

simulationType  RAS;

RAS
{{
    RASModel        {foam_model};

    turbulence      on;

    printCoeffs     on;
}}

// ************************************************************************* //
'''


class TransportPropertiesWriter(ConstantWriter):
    """Specialized writer for transportProperties only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only transportProperties"""
        constant_dir = self._create_directory(ctx, "constant")
        result = self._write_transport_properties(ctx, constant_dir)
        return DirectoryWriteResult(
            directory="constant",
            file_results=[result],
        )


class TurbulencePropertiesWriter(ConstantWriter):
    """Specialized writer for turbulenceProperties only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only turbulenceProperties"""
        constant_dir = self._create_directory(ctx, "constant")
        result = self._write_turbulence_properties(ctx, constant_dir)
        return DirectoryWriteResult(
            directory="constant",
            file_results=[result],
        )
