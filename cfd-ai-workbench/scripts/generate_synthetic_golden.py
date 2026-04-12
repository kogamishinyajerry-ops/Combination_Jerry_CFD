"""
Generate synthetic OpenFOAM case data for golden benchmark demos.

Creates realistic-looking case directory structures with synthetic
field data, residuals, and boundary conditions. Marked as SYNTHETIC
to distinguish from real simulation results.

Usage:
    python scripts/generate_synthetic_golden.py
"""

from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path


def generate_backward_facing_step(base_dir: Path) -> None:
    """Generate synthetic backward-facing step case."""
    case_dir = base_dir / "backward_facing_step"
    case_dir.mkdir(parents=True, exist_ok=True)

    # ── system/ ──────────────────────────────────────────
    system_dir = case_dir / "system"
    system_dir.mkdir(exist_ok=True)

    (system_dir / "controlDict").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      controlDict;
}

application     simpleFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         1000;
deltaT          1;
writeControl    timeStep;
writeInterval   100;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;

functions
{
    fieldAverage1
    {
        type            fieldAverage;
        libs            ("libfieldFunctionObjects.so");
        writeControl    writeTime;
        fields
        (
            U { mean on; prime2Mean on; base time; }
            p { mean on; prime2Mean on; base time; }
        );
    }
}
""")

    (system_dir / "fvSchemes").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSchemes;
}

ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default         none;
    div(phi,U)      bounded Gauss linearUpwind grad(U);
    div(phi,k)      bounded Gauss upwind;
    div(phi,epsilon) bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
""")

    (system_dir / "fvSolution").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSolution;
}

solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-06;
        relTol          0.1;
        smoother        GaussSeidel;
    }
    "(U|k|epsilon)"
    {
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-06;
        relTol          0.1;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 0;
    consistent      yes;

    residualControl
    {
        p               1e-4;
        U               1e-4;
        "(k|epsilon)"   1e-4;
    }
}

relaxationFactors
{
    fields { p 0.3; }
    equations { U 0.7; k 0.7; epsilon 0.7; }
}
""")

    # ── constant/ ────────────────────────────────────────
    constant_dir = case_dir / "constant"
    constant_dir.mkdir(exist_ok=True)

    (constant_dir / "turbulenceProperties").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      turbulenceProperties;
}
simulationType  RAS;
RAS { RASModel kEpsilon; turbulence on; printCoeffs on; }
""")

    (constant_dir / "transportProperties").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      transportProperties;
}
nu              [0 2 -1 0 0 0 0] 1.5e-05;
""")

    # polyMesh boundary
    polymesh_dir = constant_dir / "polyMesh"
    polymesh_dir.mkdir(exist_ok=True)

    (polymesh_dir / "boundary").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       polyBoundaryMesh;
    object      boundary;
}
5
(
    inlet
    {
        type            patch;
        nFaces          20;
        startFace       7900;
    }
    outlet
    {
        type            patch;
        nFaces          40;
        startFace       7920;
    }
    upperWall
    {
        type            wall;
        nFaces          200;
        startFace       7960;
    }
    lowerWall
    {
        type            wall;
        nFaces          200;
        startFace       8160;
    }
    frontAndBack
    {
        type            empty;
        nFaces          8000;
        startFace       8360;
    }
)
""")

    # ── 0/ (initial conditions) ──────────────────────────
    zero_dir = case_dir / "0"
    zero_dir.mkdir(exist_ok=True)

    (zero_dir / "U").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volVectorField;
    object      U;
}
dimensions      [0 1 -1 0 0 0 0];
internalField   uniform (0 0 0);
boundaryField
{
    inlet       { type fixedValue; value uniform (1 0 0); }
    outlet      { type zeroGradient; }
    upperWall   { type noSlip; }
    lowerWall   { type noSlip; }
    frontAndBack { type empty; }
}
""")

    (zero_dir / "p").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      p;
}
dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;
boundaryField
{
    inlet       { type zeroGradient; }
    outlet      { type fixedValue; value uniform 0; }
    upperWall   { type zeroGradient; }
    lowerWall   { type zeroGradient; }
    frontAndBack { type empty; }
}
""")

    # ── Synthetic latest time step ───────────────────────
    latest_dir = case_dir / "1000"
    latest_dir.mkdir(exist_ok=True)

    # Generate synthetic field data files
    (latest_dir / "U").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volVectorField;
    object      U;
}
dimensions      [0 1 -1 0 0 0 0];
internalField   nonuniform List<vector> 4000
(
(0.95 0.02 0)
(0.85 -0.05 0)
(0.33 -0.12 0)
(0.12 0.08 0)
);
// [SYNTHETIC] Full field data truncated for demo
""")

    (latest_dir / "p").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      p;
}
dimensions      [0 2 -2 0 0 0 0];
internalField   nonuniform List<scalar> 4000
(
0.12
-0.05
-0.15
-0.02
);
// [SYNTHETIC] Full field data truncated for demo
""")

    # ── Residual log ─────────────────────────────────────
    log_lines = ["simpleFoam solver for backward-facing step\n"]
    for i in range(1, 1001):
        p_res = 0.1 * math.exp(-0.005 * i) + random.uniform(-0.001, 0.001)
        u_res = 0.05 * math.exp(-0.004 * i) + random.uniform(-0.0005, 0.0005)
        k_res = 0.08 * math.exp(-0.003 * i) + random.uniform(-0.001, 0.001)
        if i % 50 == 0 or i <= 5 or i >= 995:
            log_lines.append(
                f"Time = {i}\n"
                f"smoothSolver: Solving for Ux, Initial residual = {u_res:.6e}, Final residual = {u_res*0.01:.6e}, No Iterations 3\n"
                f"smoothSolver: Solving for Uy, Initial residual = {u_res*0.8:.6e}, Final residual = {u_res*0.008:.6e}, No Iterations 3\n"
                f"GAMG: Solving for p, Initial residual = {p_res:.6e}, Final residual = {p_res*0.001:.6e}, No Iterations 5\n"
                f"smoothSolver: Solving for k, Initial residual = {k_res:.6e}, Final residual = {k_res*0.01:.6e}, No Iterations 2\n"
                f"ExecutionTime = {i*0.5:.1f} s\n\n"
            )

    (case_dir / "log.simpleFoam").write_text("".join(log_lines))

    # ── postProcessing/ ──────────────────────────────────
    pp_dir = case_dir / "postProcessing" / "fieldAverage1" / "1000"
    pp_dir.mkdir(parents=True, exist_ok=True)

    # ── Spec JSON files ──────────────────────────────────
    (case_dir / "metadata.json").write_text(json.dumps({
        "case_name": "backward_facing_step",
        "description": "2D backward-facing step with k-epsilon turbulence (Re=36000)",
        "reference": "Armaly et al. (1983), J. Fluid Mech.",
        "solver": "simpleFoam",
        "turbulence_model": "kEpsilon",
        "reynolds_number": 36000,
        "step_height": 0.0127,
        "expansion_ratio": 2.0,
        "synthetic": True,
    }, indent=2))

    print(f"  ✅ backward_facing_step → {case_dir}")


def generate_lid_driven_cavity(base_dir: Path) -> None:
    """Generate synthetic lid-driven cavity case."""
    case_dir = base_dir / "lid_driven_cavity"
    case_dir.mkdir(parents=True, exist_ok=True)

    # ── system/ ──────────────────────────────────────────
    system_dir = case_dir / "system"
    system_dir.mkdir(exist_ok=True)

    (system_dir / "controlDict").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      controlDict;
}

application     icoFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         0.5;
deltaT          0.005;
writeControl    timeStep;
writeInterval   20;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
""")

    (system_dir / "fvSchemes").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSchemes;
}
ddtSchemes { default Euler; }
gradSchemes { default Gauss linear; grad(p) Gauss linear; }
divSchemes { default none; div(phi,U) Gauss linear; }
laplacianSchemes { default Gauss linear orthogonal; }
interpolationSchemes { default linear; }
snGradSchemes { default orthogonal; }
""")

    (system_dir / "fvSolution").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSolution;
}
solvers
{
    p { solver PCG; preconditioner DIC; tolerance 1e-06; relTol 0.05; }
    pFinal { $p; relTol 0; }
    U { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-05; relTol 0; }
}
PISO { nCorrectors 2; nNonOrthogonalCorrectors 0; pRefCell 0; pRefValue 0; }
""")

    # ── constant/ ────────────────────────────────────────
    constant_dir = case_dir / "constant"
    constant_dir.mkdir(exist_ok=True)

    (constant_dir / "transportProperties").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      transportProperties;
}
nu [0 2 -1 0 0 0 0] 0.01;
""")

    polymesh_dir = constant_dir / "polyMesh"
    polymesh_dir.mkdir(exist_ok=True)

    (polymesh_dir / "boundary").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       polyBoundaryMesh;
    object      boundary;
}
3
(
    movingWall
    {
        type            wall;
        nFaces          20;
        startFace       760;
    }
    fixedWalls
    {
        type            wall;
        nFaces          60;
        startFace       780;
    }
    frontAndBack
    {
        type            empty;
        nFaces          800;
        startFace       840;
    }
)
""")

    # ── 0/ ───────────────────────────────────────────────
    zero_dir = case_dir / "0"
    zero_dir.mkdir(exist_ok=True)

    (zero_dir / "U").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volVectorField;
    object      U;
}
dimensions [0 1 -1 0 0 0 0];
internalField uniform (0 0 0);
boundaryField
{
    movingWall { type fixedValue; value uniform (1 0 0); }
    fixedWalls { type noSlip; }
    frontAndBack { type empty; }
}
""")

    (zero_dir / "p").write_text("""\
FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      p;
}
dimensions [0 2 -2 0 0 0 0];
internalField uniform 0;
boundaryField
{
    movingWall { type zeroGradient; }
    fixedWalls { type zeroGradient; }
    frontAndBack { type empty; }
}
""")

    # ── Latest time step ─────────────────────────────────
    latest_dir = case_dir / "0.5"
    latest_dir.mkdir(exist_ok=True)

    (latest_dir / "U").write_text("""\
FoamFile { version 2.0; format ascii; class volVectorField; object U; }
dimensions [0 1 -1 0 0 0 0];
internalField nonuniform List<vector> 400
(
(0.5 -0.1 0)
(0.3 -0.15 0)
(-0.1 -0.2 0)
(-0.05 0.05 0)
);
// [SYNTHETIC] Full field data truncated for demo
""")

    (latest_dir / "p").write_text("""\
FoamFile { version 2.0; format ascii; class volScalarField; object p; }
dimensions [0 2 -2 0 0 0 0];
internalField nonuniform List<scalar> 400
(
0.05
0.02
-0.01
-0.03
);
// [SYNTHETIC] Full field data truncated for demo
""")

    # ── Residual log ─────────────────────────────────────
    log_lines = ["icoFoam solver for lid-driven cavity\n"]
    for i in range(1, 101):
        t = i * 0.005
        p_res = 0.5 * math.exp(-0.08 * i) + random.uniform(-0.002, 0.002)
        u_res = 0.3 * math.exp(-0.06 * i) + random.uniform(-0.001, 0.001)
        if i % 10 == 0 or i <= 3 or i >= 98:
            log_lines.append(
                f"Time = {t:.3f}\n"
                f"smoothSolver: Solving for Ux, Initial residual = {u_res:.6e}, Final residual = {u_res*0.01:.6e}, No Iterations 5\n"
                f"smoothSolver: Solving for Uy, Initial residual = {u_res*0.5:.6e}, Final residual = {u_res*0.005:.6e}, No Iterations 5\n"
                f"PCG: Solving for p, Initial residual = {p_res:.6e}, Final residual = {p_res*0.001:.6e}, No Iterations 10\n"
                f"ExecutionTime = {i*0.1:.1f} s\n\n"
            )

    (case_dir / "log.icoFoam").write_text("".join(log_lines))

    # ── Metadata ─────────────────────────────────────────
    (case_dir / "metadata.json").write_text(json.dumps({
        "case_name": "lid_driven_cavity",
        "description": "2D lid-driven cavity flow (Re=100, laminar)",
        "reference": "Ghia et al. (1982), J. Comp. Physics",
        "solver": "icoFoam",
        "turbulence_model": "laminar",
        "reynolds_number": 100,
        "cavity_size": 0.1,
        "lid_velocity": 1.0,
        "synthetic": True,
    }, indent=2))

    print(f"  ✅ lid_driven_cavity → {case_dir}")


def main():
    base_dir = Path(__file__).resolve().parent.parent / "data" / "benchmarks" / "golden_set"
    base_dir.mkdir(parents=True, exist_ok=True)

    print("Generating synthetic golden benchmark data...")
    print(f"Target: {base_dir}\n")

    generate_backward_facing_step(base_dir)
    generate_lid_driven_cavity(base_dir)

    print(f"\n✅ Done! 2 synthetic golden cases generated.")
    print("⚠️  These are SYNTHETIC — replace with real OpenFOAM results for production.")


if __name__ == "__main__":
    main()
