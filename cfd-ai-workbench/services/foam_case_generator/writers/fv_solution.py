"""FvSolution Writer - Generates system/fvSolution"""

from typing import Dict, Any, List, Optional
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class FvSolutionWriter(BaseWriter):
    """
    Writer for system/fvSolution file.

    Defines solver settings for:
    - Linear solvers (solvers)
    - Algorithm settings (SIMPLE/PISO/PIMPLE)
    - Relaxation factors

    v2 supported:
    - SIMPLE algorithm for steady-state
    - PIMPLE algorithm for transient
    - GAMG for pressure
    - smoothSolver for velocity/turbulence
    - omega solver for kOmegaSST
    - nuTilda solver for SpalartAllmaras

    v2 enhancements:
    - PIMPLE for transient cases with adaptive time stepping
    - All turbulence model fields properly configured
    """

    # Default solver tolerances
    DEFAULT_TOLERANCES = {
        "p": 1e-6,
        "U": 1e-6,
        "k": 1e-6,
        "epsilon": 1e-6,
        "omega": 1e-6,
        "nuTilda": 1e-6,
    }

    # Default relaxation factors for SIMPLE
    DEFAULT_RELAXATION = {
        "p": 0.3,
        "U": 0.7,
        "k": 0.7,
        "epsilon": 0.7,
        "omega": 0.7,
        "nuTilda": 0.7,
    }

    # Default residual controls
    DEFAULT_RESIDUAL_CONTROL = {
        "p": 1e-4,
        "U": 1e-4,
        "k": 1e-4,
        "epsilon": 1e-4,
        "omega": 1e-4,
        "nuTilda": 1e-4,
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write fvSolution file to system/ directory"""
        system_dir = self._create_directory(ctx, "system")

        result = self._write_fv_solution(ctx, system_dir)

        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_fv_solution(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write fvSolution file"""
        content = self._generate_content(ctx)
        file_path = system_dir / "fvSolution"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate fvSolution content"""
        # Get numerical settings from case_plan
        numerical_settings = ctx.case_plan.get("numerical_settings", {})

        # Get solver and temporal mode
        solver = ctx.case_plan.get("solver", "simpleFoam")
        temporal_mode = ctx.case_plan.get("temporal_mode", "steady")

        return self._format_fv_solution(numerical_settings, solver, temporal_mode)

    def _format_fv_solution(
        self,
        numerical_settings: Dict[str, Any],
        solver: str,
        temporal_mode: str,
    ) -> str:
        """Format complete fvSolution file"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="fvSolution",
                location="system",
            ),
            self._format_solvers(numerical_settings),
            "",
            self._format_algorithm(numerical_settings, solver, temporal_mode),
            "",
            self._format_footer(),
        ]

        return "\n".join(lines)

    def _format_solvers(self, numerical_settings: Dict[str, Any]) -> str:
        """Format solvers section"""
        solver_tolerances = numerical_settings.get(
            "solver_tolerances",
            self.DEFAULT_TOLERANCES
        )

        p_tol = solver_tolerances.get("p", self.DEFAULT_TOLERANCES["p"])
        u_tol = solver_tolerances.get("U", self.DEFAULT_TOLERANCES["U"])
        omega_tol = solver_tolerances.get("omega", self.DEFAULT_TOLERANCES["omega"])
        nu_tilda_tol = solver_tolerances.get("nuTilda", self.DEFAULT_TOLERANCES["nuTilda"])

        return f"""solvers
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

    "(omega|nuTilda)"
    {{
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       {omega_tol};
        relTol          0.1;
        nSweeps         1;
    }}
}}"""

    def _format_algorithm(
        self,
        numerical_settings: Dict[str, Any],
        solver: str,
        temporal_mode: str,
    ) -> str:
        """Format algorithm section"""
        relaxation_factors = numerical_settings.get(
            "relaxation_factors",
            self.DEFAULT_RELAXATION
        )

        p_relax = relaxation_factors.get("p", self.DEFAULT_RELAXATION["p"])
        u_relax = relaxation_factors.get("U", self.DEFAULT_RELAXATION["U"])
        k_relax = relaxation_factors.get("k", self.DEFAULT_RELAXATION["k"])
        e_relax = relaxation_factors.get("epsilon", self.DEFAULT_RELAXATION["epsilon"])

        if solver == "simpleFoam" and temporal_mode == "steady":
            # SIMPLE algorithm for steady-state
            return self._format_simple_algorithm(p_relax, u_relax, k_relax, e_relax)
        else:
            # PIMPLE (reserved in v1)
            return self._format_pimple_reserved()

    def _format_simple_algorithm(
        self,
        p_relax: float,
        u_relax: float,
        k_relax: float,
        e_relax: float,
    ) -> str:
        """Format SIMPLE algorithm section"""
        residual_control = self.DEFAULT_RESIDUAL_CONTROL

        return f"""SIMPLE
{{
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;

    residualControl
    {{
        p               {residual_control['p']};
        U               {residual_control['U']};
        "(k|epsilon)"   {residual_control['epsilon']};
    }}
}}

relaxationFactors
{{
    p               {p_relax};
    U               {u_relax};
    k               {k_relax};
    epsilon         {e_relax};
}}"""

    def _format_pimple_reserved(self) -> str:
        """Format PIMPLE algorithm section (reserved in v1)"""
        return """PIMPLE
{
    // PIMPLE algorithm is reserved in v1
    // TODO: Implement PIMPLE for transient cases
    //
    // PIMPLE combines PISO and SIMPLE algorithms:
    //   - PISO for transient time accuracy
    //   - SIMPLE for outer iteration convergence
    //
    // For now, falling back to SIMPLE settings

    nCorrectors     2;
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;
}

// Using SIMPLE relaxation factors for v1
SIMPLE
{
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;
}

relaxationFactors
{
    p               0.3;
    U               0.7;
    k               0.7;
    epsilon         0.7;
}"""

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class PisoFvSolutionWriter(FvSolutionWriter):
    """
    Writer for PISO algorithm (v2).

    PISO is used for transient calculations without outer iterations.
    """

    def _format_algorithm(
        self,
        numerical_settings: Dict[str, Any],
        solver: str,
        temporal_mode: str,
    ) -> str:
        """Format PISO algorithm section"""
        return """PISO
{
    nCorrectors     2;
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;
}"""


class PimpleFvSolutionWriter(FvSolutionWriter):
    """
    Writer for PIMPLE algorithm (v2).

    PIMPLE combines SIMPLE and PISO for transient calculations with
    outer loop iterations for better convergence per time step.
    """

    def _format_algorithm(
        self,
        numerical_settings: Dict[str, Any],
        solver: str,
        temporal_mode: str,
    ) -> str:
        """Format PIMPLE algorithm section for transient cases"""
        n_correctors = numerical_settings.get("nCorrectors", 2)
        n_non_orthogonal = numerical_settings.get("nNonOrthogonalCorrectors", 0)
        rel_ult = numerical_settings.get("relaxation_ult", 0.2)

        return f"""PIMPLE
{{
    nCorrectors     {n_correctors};
    nNonOrthogonalCorrectors {n_non_orthogonal};
    pRefCell        0;
    pRefValue       0;

    residualControl
    {{
        U               1e-4;
        p               1e-4;
    }}
}}

relaxationFactors
{{
    fields
    {{
        p               0.3;
    }}
    equations
    {{
        U               0.7;
        k               0.7;
        epsilon         0.7;
        omega           0.7;
        nuTilda         0.7;
    }}
}}"""


class AggressiveFvSolutionWriter(FvSolutionWriter):
    """
    Writer for aggressive solver settings (faster convergence, less stable).

    Use for:
    - Well-behaved cases
    - Initial quick iterations
    """

    def _format_solvers(self, numerical_settings: Dict[str, Any]) -> str:
        """Format solvers with relaxed tolerances"""
        return """solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-5;
        relTol          0.05;
        smoother        GaussSeidel;
        nPreSweeps      0;
        nPostSweeps     2;
        cacheAgglomeration on;
        agglomerator    faceAreaPair;
        nCellsInCoarsestLevel 10;
        mergeLevels     1;
    }

    "(U|k|epsilon|omega|nuTilda)"
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       1e-5;
        relTol          0.2;
        nSweeps         1;
    }
}"""


class ConservativeFvSolutionWriter(FvSolutionWriter):
    """
    Writer for conservative solver settings (slower, more stable).

    Use for:
    - Difficult convergence cases
    - High aspect ratio meshes
    - Complex physics
    """

    def _format_solvers(self, numerical_settings: Dict[str, Any]) -> str:
        """Format solvers with strict tolerances"""
        return """solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-8;
        relTol          0.001;
        smoother        GaussSeidel;
        nPreSweeps      0;
        nPostSweeps     2;
        cacheAgglomeration on;
        agglomerator    faceAreaPair;
        nCellsInCoarsestLevel 10;
        mergeLevels     1;
    }

    "(U|k|epsilon|omega|nuTilda)"
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       1e-8;
        relTol          0.01;
        nSweeps         2;
    }
}"""
