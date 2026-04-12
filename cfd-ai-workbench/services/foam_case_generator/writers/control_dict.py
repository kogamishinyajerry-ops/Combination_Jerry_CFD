"""ControlDict Writer - Generates system/controlDict"""

from typing import Dict, Any, List, Optional
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class ControlDictWriter(BaseWriter):
    """
    Writer for system/controlDict file.

    Controls:
    - Application (solver)
    - Time control
    - Output intervals
    - Sampling/function objects

    v2 supported:
    - simpleFoam application (steady-state)
    - pimpleFoam application (transient with PIMPLE algorithm)
    - Steady-state and transient time control
    - Adaptive time stepping for transient cases
    - Basic function objects (forces, forceCoeffs, residuals)

    v2 enhancements:
    - pimpleFoam fully supported for transient cases
    - Adaptive time step with Courant number control
    - Residual function object for monitoring convergence
    """

    # Default application settings
    APPLICATIONS = {
        "simpleFoam": "simpleFoam",
        "pimpleFoam": "pimpleFoam",
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write controlDict file to system/ directory"""
        system_dir = self._create_directory(ctx, "system")

        result = self._write_control_dict(ctx, system_dir)

        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_control_dict(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write controlDict file"""
        content = self._generate_content(ctx)
        file_path = system_dir / "controlDict"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate controlDict content"""
        # Get runtime settings from case_plan
        runtime_settings = ctx.case_plan.get("runtime_settings", {})

        # Get solver and temporal mode
        solver = ctx.case_plan.get("solver", "simpleFoam")
        temporal_mode = ctx.case_plan.get("temporal_mode", "steady")
        case_type = ctx.case_plan.get("case_type", "")

        return self._format_control_dict(runtime_settings, solver, temporal_mode, case_type)

    def _format_control_dict(
        self,
        runtime_settings: Dict[str, Any],
        solver: str,
        temporal_mode: str,
        case_type: str,
    ) -> str:
        """Format complete controlDict file"""
        application = self.APPLICATIONS.get(solver, "simpleFoam")

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="controlDict",
                location="system",
            ),
            "",
            f"application     {application};",
            "",
            self._format_start_from(runtime_settings),
            "",
            self._format_time_control(runtime_settings, temporal_mode),
            "",
            self._format_write_control(runtime_settings),
            "",
            self._format_write_options(),
            "",
            self._format_functions(case_type),
            "",
            self._format_footer(),
        ]

        return "\n".join(lines)

    def _format_start_from(self, runtime_settings: Dict[str, Any]) -> str:
        """Format startFrom section"""
        start_time = runtime_settings.get("start_time", 0.0)

        if start_time == 0.0:
            start_from = "startTime"
        else:
            start_from = "latestTime"

        return f"""startFrom       {start_from};

startTime       {start_time};"""

    def _format_time_control(
        self,
        runtime_settings: Dict[str, Any],
        temporal_mode: str,
    ) -> str:
        """Format time control section"""
        end_time = runtime_settings.get("end_time", 1000.0)
        delta_t = runtime_settings.get("delta_t", 0.001)
        adjust_time_step = runtime_settings.get("adjust_time_step", False)
        max_co = runtime_settings.get("max_Co", 1.0)

        if temporal_mode == "steady":
            # Steady-state - end_time is iteration count
            stop_at = "endTime"
            return f"""stopAt          {stop_at};

endTime         {end_time};

deltaT          1;

startFrom       startTime;"""
        else:
            # Transient with adaptive time stepping
            stop_at = "endTime"
            adjust_line = "on" if adjust_time_step else "off"
            if adjust_time_step:
                return f"""stopAt          {stop_at};

endTime         {end_time};

deltaT          {delta_t};

adjustTimeStep  {adjust_line};

maxCo           {max_co};

writeControl    runTime;

writeInterval  0.1;

startFrom       startTime;"""
            else:
                return f"""stopAt          {stop_at};

endTime         {end_time};

deltaT          {delta_t};

adjustTimeStep  off;

writeControl    timeStep;

writeInterval   100;

startFrom       startTime;"""

    def _format_write_control(self, runtime_settings: Dict[str, Any]) -> str:
        """Format write control section"""
        # P1-1: Use 100 as default, handle None explicitly
        write_interval = runtime_settings.get("write_interval") or 100
        purge_write = runtime_settings.get("purge_write", 0)

        return f"""writeControl    timeStep;

writeInterval   {int(write_interval)};

purgeWrite      {purge_write};"""

    def _format_write_options(self) -> str:
        """Format write options section"""
        return """writeFormat     ascii;

writePrecision  6;

writeCompression off;

timeFormat      general;

timePrecision   6;

runTimeModifiable true;"""

    def _format_functions(self, case_type: str = "") -> str:
        """Format function objects section."""
        if "internal_flow" in str(case_type):
            return """functions
{
    // Residual monitoring
    residuals
    {
        type            residuals;
        functionObjectLibs ("libutilityFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   1;
        fields          (p U);
    }
}"""

        return """functions
{
    // Force coefficients
    forceCoeffs
    {
        type            forceCoeffs;
        libs            ("libforces.so");
        writeControl    timeStep;
        writeInterval   1;
        patches         (walls);
        p               p;
        U               U;
        rho             rhoInf;
        rhoInf          1.0;
        CofR            (0 0 0);
        liftDir         (0 1 0);
        dragDir         (1 0 0);
        pitchAxis       (0 0 1);
        magUInf         1.0;
        lRef            1.0;
        Aref            1.0;
    }

    // Residual monitoring
    residuals
    {
        type            residuals;
        functionObjectLibs ("libutilityFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   1;
        fields          (p U);
    }
}"""

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class TransientControlDictWriter(ControlDictWriter):
    """
    Writer for transient controlDict (v2).

    Supports pimpleFoam with adaptive time stepping.
    """

    def _format_time_control(
        self,
        runtime_settings: Dict[str, Any],
        temporal_mode: str,
    ) -> str:
        """Format transient time control with adaptive stepping"""
        end_time = runtime_settings.get("end_time", 1.0)
        delta_t = runtime_settings.get("delta_t", 0.001)
        adjust_time_step = runtime_settings.get("adjust_time_step", True)
        max_co = runtime_settings.get("max_Co", 1.0)
        max_delta_t = runtime_settings.get("max_delta_t", 0.1)

        adjust_line = "on" if adjust_time_step else "off"

        return f"""stopAt          endTime;

endTime         {end_time};

deltaT          {delta_t};

adjustTimeStep  {adjust_line};

maxCo           {max_co};

maxDeltaT       {max_delta_t};

writeControl    runTime;

writeInterval   0.05;

startFrom       startTime;"""

    def _format_functions(self, case_type: str = "") -> str:
        """Format function objects for transient"""
        return """functions
{
    // Forces output
    forces
    {
        type        forces;
        functionObjectLibs ("libforces.so");
        writeControl   timeStep;
        writeInterval  1;
        patches        (walls);
    }

    // Force coefficients
    forceCoeffs
    {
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
    }

    // Time step stats
    streamFunction
    {
        type            streamFunction;
        functionObjectLibs ("libfieldFunctionObjects.so");
    }
}"""


class DecomposeParWriter(BaseWriter):
    """
    Writer for system/decomposeParDict for parallel runs.

    v1: Basic decomposition using scotch
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write decomposeParDict file if requested"""
        if not ctx.write_options.get("generate_decompose_par", False):
            return DirectoryWriteResult(
                directory="system",
                file_results=[],
                total_files=0,
            )

        system_dir = ctx.case_directory / "system"

        result = self._write_decompose_par_dict(ctx, system_dir)

        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_decompose_par_dict(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write decomposeParDict file"""
        content = self._generate_content(ctx)
        file_path = system_dir / "decomposeParDict"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate decomposeParDict content"""
        num_subdomains = ctx.write_options.get("number_of_subdomains", 4)

        return f"""/*--------------------------------*- C++ -*----------------------------------*\\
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
    object      decomposeParDict;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

numberOfSubdomains {num_subdomains};

method          scotch;

// Simple coefficients for scotch
scotchCoeffs
{{
}}

// ************************************************************************* //
"""


class SetFieldsDictWriter(BaseWriter):
    """
    Writer for system/setFieldsDict for initializing fields.

    v1: Reserved for future implementation
    """

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write setFieldsDict file (reserved)"""
        return DirectoryWriteResult(
            directory="system",
            file_results=[],
            total_files=0,
        )

    def get_directory_name(self) -> str:
        return "system"
