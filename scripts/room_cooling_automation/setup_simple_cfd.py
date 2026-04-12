#!/usr/bin/env python3
import os
import subprocess

TARGET_DIR = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007100/cases_new/case4_cd_nozzle/room_simple_cfd"

def write_blockMeshDict():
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
    hex (0 1 4 3 6 7 10 9) (20 40 10) simpleGrading (1 1 1)
    hex (1 2 5 4 7 8 11 10) (10 40 10) simpleGrading (1 1 1)
    hex (6 7 10 9 12 13 16 15) (20 40 4) simpleGrading (1 1 1)
    hex (7 8 11 10 13 14 17 16) (10 40 4) simpleGrading (1 1 1)
    hex (19 20 2 1 22 23 8 7) (10 10 10) simpleGrading (1 1 1)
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

def setup_boundaries():
    zero_dir = f"{TARGET_DIR}/0"
    for file in os.listdir(zero_dir):
        fp = os.path.join(zero_dir, file)
        if not os.path.isfile(fp): continue
        if file not in ['U', 'p', 'k', 'epsilon', 'nut', 'nuTilda', 'omega', 'f', 'v2', 'R']:
            continue
            
        with open(fp, "r") as f:
            content = f.read()

        # Find where boundaryField starts and remove it entirely
        idx = content.find("boundaryField")
        if idx != -1:
            header = content[:idx]
        else:
            header = content

        if file == 'U':
            walls_bc = "type noSlip;"
            ext_bc = "type pressureInletOutletVelocity; value uniform (0 -0.1 0);"
            header = header.replace("uniform (0 0 0)", "uniform (0 -0.1 0)")
            header = header.replace("uniform 0", "uniform (0 -0.1 0)") # Just in case it was scalar
        elif file == 'p':
            walls_bc = "type zeroGradient;"
            ext_bc = "type totalPressure; p0 uniform 0; value uniform 0;"
        elif file in ['k', 'epsilon', 'omega', 'nut', 'nuTilda', 'f', 'v2', 'R']:
            walls_bc = "type zeroGradient;"
            ext_bc = "type inletOutlet; inletValue uniform 1e-4; value uniform 1e-4;"
        else:
            walls_bc = "type zeroGradient;"
            ext_bc = "type zeroGradient;"

        new_content = header + f"""boundaryField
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
        with open(fp, "w") as f:
            f.write(new_content)

def create_topoSet_fvOptions():
    topo = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  10                                    |
|   \\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile { version 2.0; format ascii; class dictionary; object topoSetDict; }
actions ( { name fanCells; type cellSet; action new; source boxToCell; sourceInfo { box (3.0 0.8 1.0) (3.4 1.2 1.4); } } );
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
        diskDir         (0 -1 0);
        Cp              0.5;
        Ct              0.5;
        diskArea        0.1256;
        upstreamPoint   (3.2 1.5 1.2);
    }
}
"""
    with open(f"{TARGET_DIR}/system/fvOptions", "w") as f:
        f.write(fv)

    # In simpleFoam we must run up to 100 iterations
    ctrl = f"{TARGET_DIR}/system/controlDict"
    with open(ctrl, 'r') as f:
        c = f.read()
    c = c.replace("endTime         2000;", "endTime         200;")
    c = c.replace("endTime         288;", "endTime         200;")
    idx = c.find("functions")
    if idx != -1:
        c = c[:idx]
    with open(ctrl, 'w') as f:
        f.write(c)

if __name__ == "__main__":
    os.system(f"rm -rf {TARGET_DIR}")
    # copy simpleFoam pitzDaily
    os.system(f"/usr/local/bin/docker exec gifted_fermi /bin/bash -c 'cp -r /opt/openfoam10/tutorials/incompressible/simpleFoam/pitzDaily /case/room_simple_cfd'")
    write_blockMeshDict()
    setup_boundaries()
    create_topoSet_fvOptions()
    print("Setup done. Now run: blockMesh && topoSet && simpleFoam")
