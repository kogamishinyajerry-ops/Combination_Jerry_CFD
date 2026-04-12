#!/usr/bin/env python3
import os
import glob
import subprocess

TARGET_DIR = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007100/cases_new/case4_cd_nozzle/room_fan_simulation"

def write_blockMeshDict():
    # Modified block coordinates for coarse mesh to save time, only one scenario "fan door blow out"
    content = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  10                                    |
|   \\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }
convertToMeters 1;
vertices
(
    (0 0 0) (2.68 0 0) (3.76 0 0) (0 6.11 0) (2.68 6.11 0) (3.76 6.11 0)
    (0 0 2.5) (2.68 0 2.5) (3.76 0 2.5) (0 6.11 2.5) (2.68 6.11 2.5) (3.76 6.11 2.5)
    (0 0 3.5) (2.68 0 3.5) (3.76 0 3.5) (0 6.11 3.5) (2.68 6.11 3.5) (3.76 6.11 3.5)
    (0 -3 0) (2.68 -3 0) (3.76 -3 0) (0 -3 2.5) (2.68 -3 2.5) (3.76 -3 2.5) (0 -3 3.5) (2.68 -3 3.5) (3.76 -3 3.5)
);

blocks
(
    hex (0 1 4 3 6 7 10 9) (12 24 10) simpleGrading (1 1 1)
    hex (1 2 5 4 7 8 11 10) (5 24 10) simpleGrading (1 1 1)
    hex (6 7 10 9 12 13 16 15) (12 24 4) simpleGrading (1 1 1)
    hex (7 8 11 10 13 14 17 16) (5 24 4) simpleGrading (1 1 1)
    hex (19 20 2 1 22 23 8 7) (5 12 10) simpleGrading (1 1 1)
);

edges () ;

boundary
(
    walls
    {
        type wall;
        faces
        (
            (0 1 4 3) (1 2 5 4) (19 20 2 1) // floors
            (12 15 16 13) (13 16 17 14) // ceilings
            (0 3 9 6) (6 9 15 12) (2 5 11 8) (8 11 17 14) // sides
            (3 4 10 9) (4 5 11 10) (9 10 16 15) (10 11 17 16) // back
            (0 6 7 1) (6 12 13 7) (7 13 14 8) // front non-door
        );
    }
    externalAtmosphere
    {
        type patch;
        faces ( (19 22 23 20) (19 1 7 22) (20 23 8 2) (22 7 8 23) );
    }
);
mergePatchPairs () ;
"""
    with open(f"{TARGET_DIR}/system/blockMeshDict", "w") as f:
        f.write(content)

def modify_boundary_condition(file_path, field):
    if not os.path.exists(file_path):
        return
        
    with open(file_path, 'r') as f:
        content = f.read()

    # The tutorial has "floor", "ceiling", "fixedWalls". We replace everything in boundaryField
    # with `walls` and `externalAtmosphere`
    
    if field == 'T':
        walls_bc = "type zeroGradient;"
        ext_bc = "type inletOutlet; inletValue uniform 295.15; value uniform 295.15;" # 22C
        internal = "295.15" # Set internal to 300? No, let's set internal to 303.15 below.
    elif field == 'U':
        walls_bc = "type noSlip;"
        ext_bc = "type pressureInletOutletVelocity; value uniform (0 0 0);"
    elif field in ['p', 'p_rgh']:
        walls_bc = "type fixedFluxPressure; value uniform 0;"
        ext_bc = "type totalPressure; p0 uniform 0; value uniform 0;"
    elif field in ['k', 'alphat', 'nut', 'epsilon', 'omega']:
        walls_bc = "type zeroGradient;"
        ext_bc = "type inletOutlet; inletValue uniform 0.01; value uniform 0.01;"
    else:
        walls_bc = "type zeroGradient;"
        ext_bc = "type zeroGradient;"

    new_boundary = f"""
boundaryField
{{
    walls
    {{
        {walls_bc}
    }}
    externalAtmosphere
    {{
        {ext_bc}
    }}
}}
"""
    
    # Strip existing boundaryField
    boundary_idx = content.find("boundaryField")
    if boundary_idx != -1:
        content = content[:boundary_idx] + new_boundary
        
    # Also change internalField for T to 303.15 (30C)
    if field == 'T':
        content = content.replace("uniform 300", "uniform 303.15")

    with open(file_path, 'w') as f:
        f.write(content)

def setup_zero_folder():
    zero_dir = f"{TARGET_DIR}/0"
    for file in os.listdir(zero_dir):
        fp = os.path.join(zero_dir, file)
        if os.path.isfile(fp):
            modify_boundary_condition(fp, file)

def create_topoSet_fvOptions():
    topo = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  10                                    |
|   \\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile { version 2.0; format ascii; class dictionary; object topoSetDict; }
actions
(
    { name fanCells; type cellSet; action new; source boxToCell; sourceInfo { box (3.0 0.8 1.0) (3.4 1.2 1.4); } }
);
"""
    with open(f"{TARGET_DIR}/system/topoSetDict", "w") as f:
        f.write(topo)

    fv = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  10                                    |
|   \\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile { version 2.0; format ascii; class dictionary; object fvOptions; }
actuationDisk1
{
    type            actuationDiskSource;
    active          true;
    actuationDiskSourceCoeffs
    {
        selectionMode   cellSet;
        cellSet         fanCells;
        fieldNames      (U);
        diskDir         (0 -1 0); // Blowing OUT towards external
        Cp              0.5;
        Ct              0.5;
        diskArea        0.1256;
        upstreamPoint   (3.2 1.5 1.2); // Point upstream to sample ref velocity
    }
}
"""
    with open(f"{TARGET_DIR}/system/fvOptions", "w") as f:
        f.write(fv)

def modify_controlDict_fvSolution():
    fp = f"{TARGET_DIR}/system/controlDict"
    with open(fp, "r") as f:
        content = f.read()
    content = content.replace("endTime         2000;", "endTime         2;")
    content = content.replace("deltaT          1;", "deltaT          0.005;\nadjustTimeStep  yes;\nmaxCo           0.5;\nmaxAlphaCo      0.5;")
    content = content.replace("writeInterval   100;", "writeInterval   1;")
    content = content.replace("startFrom       latestTime;", "startFrom       startTime;\nstartTime       0;")
    with open(fp, "w") as f:
        f.write(content)

    fp_sol = f"{TARGET_DIR}/system/fvSolution"
    with open(fp_sol, "r") as f:
        sol = f.read()
    # PIMPLE block to SIMPLE
    # sol = sol.replace("PIMPLE", "SIMPLE")
    sol = sol.replace("nOuterCorrectors 1;", "nOuterCorrectors 2;")
    with open(fp_sol, "w") as f:
        f.write(sol)

    fp_sch = f"{TARGET_DIR}/system/fvSchemes"
    with open(fp_sch, "r") as f:
        sch = f.read()
    sch = sch.replace("Euler;", "steadyState;")
    with open(fp_sch, "w") as f:
        f.write(sch)

if __name__ == "__main__":
    os.system(f"rm -rf {TARGET_DIR}/0.* {TARGET_DIR}/[1-9]* {TARGET_DIR}/postProcessing")
    os.system(f"cp -r /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007100/cases_new/case4_cd_nozzle/room_fan_simulation_base/0 {TARGET_DIR}/ 2>/dev/null || true")
    write_blockMeshDict()
    setup_zero_folder()
    create_topoSet_fvOptions()
    modify_controlDict_fvSolution()
    print("CFD files setup correctly! Ready to run topoSet and buoyantFoam.")
