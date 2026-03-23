"""System Writer - Generates system/ directory files (controlDict, fvSchemes, fvSolution)"""

from typing import Dict, Any, List
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class SystemWriter(BaseWriter):
    """
    Writer for system/ directory containing control dictionaries.

    v1 supported files:
    - controlDict: Simulation control parameters
    - fvSchemes: Discretization schemes
    - fvSolution: Linear solver settings
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write all system/ directory files"""
        system_dir = self._create_directory(ctx, "system")

        file_results = []

        # Write controlDict
        control_result = self._write_control_dict(ctx, system_dir)
        file_results.append(control_result)

        # Write fvSchemes
        schemes_result = self._write_fv_schemes(ctx, system_dir)
        file_results.append(schemes_result)

        # Write fvSolution
        solution_result = self._write_fv_solution(ctx, system_dir)
        file_results.append(solution_result)

        return DirectoryWriteResult(
            directory="system",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_control_dict(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write controlDict file"""
        runtime_settings = ctx.case_plan.get("runtime_settings", {})

        content = self._generate_control_dict_content(runtime_settings)
        file_path = system_dir / "controlDict"
        return self._write_file(file_path, content, ctx)

    def _generate_control_dict_content(self, runtime_settings: Dict[str, Any]) -> str:
        """Generate controlDict content"""
        start_time = runtime_settings.get("start_time", 0.0)
        end_time = runtime_settings.get("end_time", 1000.0)
        write_interval = runtime_settings.get("write_interval", 100.0)
        max_iterations = runtime_settings.get("max_iterations", 500)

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
    location    "system";
    object      controlDict;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

application     simpleFoam;

startFrom       latestTime;

startTime       {start_time};

stopAt          endTime;

endTime         {end_time};

deltaT          1;

writeControl    timeStep;

writeInterval   {int(write_interval)};

purgeWrite      0;

writeFormat     ascii;

writePrecision  6;

writeCompression off;

timeFormat      general;

timePrecision   6;

runTimeModifiable true;

// Optional: functions for output
functions
{{
    // Forces output
    forces
    {{
        type        forces;
        functionObjectLibs ("libforces.so");
        writeControl   timeStep;
        writeInterval  1;
        patches        (walls);
    }}

    // Force coefficients
    forceCoeffs
    {{
        type        forceCoeffs;
        functionObjectLibs ("libforces.so");
        writeControl   timeStep;
        writeInterval  1;
        patches        (walls);
        liftDir        (0 1 0);
        dragDir        (1 0 0);
        pitchAxis      (0 0 1);
        magUInf        10.0;
        lRef           1.0;
        Aref           1.0;
    }}
}}

// ************************************************************************* //
'''

    def _write_fv_schemes(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write fvSchemes file"""
        numerical_settings = ctx.case_plan.get("numerical_settings", {})

        content = self._generate_fv_schemes_content(numerical_settings)
        file_path = system_dir / "fvSchemes"
        return self._write_file(file_path, content, ctx)

    def _generate_fv_schemes_content(self, numerical_settings: Dict[str, Any]) -> str:
        """Generate fvSchemes content"""
        div_scheme = numerical_settings.get("div_schemes_profile", "Gauss linear corrected")
        laplacian_scheme = numerical_settings.get("laplacian_profile", "Gauss linear corrected")
        grad_scheme = numerical_settings.get("grad_schemes_profile", "Gauss linear corrected")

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
    location    "system";
    object      fvSchemes;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

ddtSchemes
{{
    default     steadyState;
}}

gradSchemes
{{
    default     {grad_scheme};
    grad(U)     {grad_scheme};
}}

divSchemes
{{
    div(phi,U)  {div_scheme};
    div(phi,k)  {div_scheme};
    div(phi,epsilon) {div_scheme};
}}

laplacianSchemes
{{
    laplacian(nu,U) {laplacian_scheme};
    laplacian((1|A(U)),p) {laplacian_scheme};
    laplacian(DkEff,k) {laplacian_scheme};
    laplacian(DepsilonEff,epsilon) {laplacian_scheme};
}}

interpolationSchemes
{{
    default     linear;
}}

snGradSchemes
{{
    default     corrected;
}}

// ************************************************************************* //
'''

    def _write_fv_solution(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write fvSolution file"""
        numerical_settings = ctx.case_plan.get("numerical_settings", {})

        content = self._generate_fv_solution_content(numerical_settings)
        file_path = system_dir / "fvSolution"
        return self._write_file(file_path, content, ctx)

    def _generate_fv_solution_content(self, numerical_settings: Dict[str, Any]) -> str:
        """Generate fvSolution content"""
        solver_tolerances = numerical_settings.get("solver_tolerances", {"p": 1e-6, "U": 1e-6})
        relaxation_factors = numerical_settings.get("relaxation_factors", {"p": 0.3, "U": 0.7})
        max_iterations = numerical_settings.get("max_iterations", 500)

        p_tol = solver_tolerances.get("p", 1e-6)
        u_tol = solver_tolerances.get("U", 1e-6)
        p_relax = relaxation_factors.get("p", 0.3)
        u_relax = relaxation_factors.get("U", 0.7)
        k_relax = relaxation_factors.get("k", 0.7)
        epsilon_relax = relaxation_factors.get("epsilon", 0.7)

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
    location    "system";
    object      fvSolution;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

solvers
{{
    p
    {{
        solver          GAMG;
        tolerance       {p_tol};
        relTol          0.01;
        smoother        GaussSeidel;
        nPreSweeps      0;
        nPostSweeps     2;
        cacheAgglomeration on;
        agglomerator    faceAreaPair;
        nCellsInCoarsestLevel 10;
        mergeLevels     1;
    }}

    "(U|k|epsilon)"
    {{
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       {u_tol};
        relTol          0.1;
        nSweeps         1;
    }}
}}

SIMPLE
{{
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;

    residualControl
    {{
        p               1e-4;
        U               1e-4;
        "(k|epsilon)"   1e-4;
    }}
}}

relaxationFactors
{{
    p               {p_relax};
    U               {u_relax};
    k               {k_relax};
    epsilon         {epsilon_relax};
}}

// ************************************************************************* //
'''


class ControlDictWriter(SystemWriter):
    """Specialized writer for controlDict only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only controlDict"""
        system_dir = self._create_directory(ctx, "system")
        result = self._write_control_dict(ctx, system_dir)
        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
        )


class FvSchemesWriter(SystemWriter):
    """Specialized writer for fvSchemes only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only fvSchemes"""
        system_dir = self._create_directory(ctx, "system")
        result = self._write_fv_schemes(ctx, system_dir)
        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
        )


class FvSolutionWriter(SystemWriter):
    """Specialized writer for fvSolution only"""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write only fvSolution"""
        system_dir = self._create_directory(ctx, "system")
        result = self._write_fv_solution(ctx, system_dir)
        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
        )
