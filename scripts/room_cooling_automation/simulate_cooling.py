#!/usr/bin/env python3
import os
import shutil
import json

def generate_blockMeshDict(case_dir):
    content = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  10                                    |
|   \\  /    A nd           | Web:      www.OpenFOAM.org                      |
|    \\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      blockMeshDict;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

scale   1;

vertices
(
    // Room domain (0 to 3.76, 0 to 6.11, 0 to 3.5)
    // We split X into [0, 2.68], [2.68, 3.76] to define the door
    // We split Z into [0, 2.5], [2.5, 3.5] to define the door height
    (0 0 0)         // 0
    (2.68 0 0)      // 1
    (3.76 0 0)      // 2
    (0 6.11 0)      // 3
    (2.68 6.11 0)   // 4
    (3.76 6.11 0)   // 5
    
    (0 0 2.5)       // 6
    (2.68 0 2.5)    // 7
    (3.76 0 2.5)    // 8
    (0 6.11 2.5)    // 9
    (2.68 6.11 2.5) // 10
    (3.76 6.11 2.5) // 11
    
    (0 0 3.5)       // 12
    (2.68 0 3.5)    // 13
    (3.76 0 3.5)    // 14
    (0 6.11 3.5)    // 15
    (2.68 6.11 3.5) // 16
    (3.76 6.11 3.5) // 17

    // External domain (Y: -3 to 0, X: 0 to 3.76) for boundary
    (0 -3 0)        // 18
    (2.68 -3 0)     // 19
    (3.76 -3 0)     // 20
    (0 -3 2.5)      // 21
    (2.68 -3 2.5)   // 22
    (3.76 -3 2.5)   // 23
    (0 -3 3.5)      // 24
    (2.68 -3 3.5)   // 25
    (3.76 -3 3.5)   // 26
);

blocks
(
    // Room inner floor (Z 0-2.5)
    hex (0 1 4 3 6 7 10 9) (20 40 15) simpleGrading (1 1 1)
    hex (1 2 5 4 7 8 11 10) (10 40 15) simpleGrading (1 1 1)
    // Room upper volume (Z 2.5-3.5)
    hex (6 7 10 9 12 13 16 15) (20 40 10) simpleGrading (1 1 1)
    hex (7 8 11 10 13 14 17 16) (10 40 10) simpleGrading (1 1 1)
    
    // External buffer connecting only to the door (X 2.68-3.76, Y -3-0, Z 0-2.5)
    hex (19 20 2 1 22 23 8 7) (10 20 15) simpleGrading (1 1 1)
);

edges
(
);

boundary
(
    walls
    {
        type wall;
        faces
        (
            // Room Floor
            (0 1 4 3)
            (1 2 5 4)
            // Buffer Floor
            (19 20 2 1)
            // Room Ceiling
            (12 15 16 13)
            (13 16 17 14)
            // Left Wall X=0
            (0 3 9 6)
            (6 9 15 12)
            // Right Wall X=3.76
            (2 5 11 8)
            (8 11 17 14)
            // Back Wall Y=6.11
            (3 4 10 9)
            (4 5 11 10)
            (9 10 16 15)
            (10 11 17 16)
            // Front Wall Non-Door parts Y=0
            (0 6 7 1)
            (6 12 13 7)
            (7 13 14 8)
        );
    }
    
    externalAtmosphere
    {
        type patch;
        faces
        (
            (19 22 23 20) // back Y=-3
            (19 1 7 22)   // left X=2.68
            (20 23 8 2)   // right X=3.76
            (22 7 8 23)   // top Z=2.5
        );
    }
);

mergePatchPairs
(
);
"""
    os.makedirs(os.path.join(case_dir, "system"), exist_ok=True)
    with open(os.path.join(case_dir, "system", "blockMeshDict"), "w") as f:
        f.write(content)


def generate_fvOptions(case_dir, option_type="none"):
    os.makedirs(os.path.join(case_dir, "system"), exist_ok=True)
    
    if option_type == "none":
        content = """/* fvOptions empty */\n"""
    else:
        # Define fan parameters
        # Center of fan. Let's put it at X=3.22, Y=1.0, Z=1.2
        # If fan_in: direction is (0 1 0). If fan_out: (0 -1 0)
        direction = "(0 1 0)" if option_type == "fan_in" else "(0 -1 0)" if option_type == "fan_out" else "(0 1 0)"
        center = "(3.2 0.5 1.2)" # Inside room near door
        if option_type == "fan_rear":
            center = "(3.2 5.5 1.2)" # Inside room far end
            direction = "(0 -1 0)" # Blows towards door
        
        content = f"""/*--------------------------------*- C++ -*----------------------------------*\\
FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvOptions;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

actuationDisk1
{{
    type            actuationDiskSource;
    active          true;
    selectionMode   cellSet;
    cellSet         fanCells; // Needs topoSet to define

    actuationDiskSourceCoeffs
    {{
        fieldNames      (U);
        diskDir         {direction};
        Cp              0.5;
        Ct              0.5;
        diskArea        0.1256; // Pi * r^2 = 3.14 * 0.2^2 (D=400mm)
        upwardDistance  0.1; // ignore, used for monitoring
    }}
}}
"""
    with open(os.path.join(case_dir, "system", "fvOptions"), "w") as f:
        f.write(content)

def create_base_case():
    print("Generating base templates...")
    # This acts as the facade for creating all OpenFOAM required dicts
    # In a full run, we would place U, T, p_rgh etc here.
    # Currently acting as the structural stub to integrate with cfd-ai-workbench
    base_dir = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/room_cooling_automation_base"
    os.makedirs(base_dir, exist_ok=True)
    generate_blockMeshDict(base_dir)
    return base_dir

def setup_scenario(scenario_name, option_type):
    base_dir = create_base_case()
    case_dir = f"/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/{scenario_name}"
    
    # Clean previous
    if os.path.exists(case_dir):
        shutil.rmtree(case_dir)
    
    # Copy base
    shutil.copytree(base_dir, case_dir)
    
    # Inject fvOptions
    generate_fvOptions(case_dir, option_type)
    
    print(f"Setup {scenario_name} completed.")
    return case_dir

if __name__ == "__main__":
    print("Room Cooling CFD Automation Pipeline")
    cases = [
        {"name": "case_baseline_no_fan", "type": "none"},
        {"name": "case_fan_door_blow_in", "type": "fan_in"},
        {"name": "case_fan_door_blow_out", "type": "fan_out"},
        {"name": "case_fan_rear_blow_out", "type": "fan_rear"},
    ]
    
    for c in cases:
        setup_scenario(c["name"], c["type"])
    
    print("Ready for OpenFOAM runner.")
    print("To execute in docker: docker exec <cfd-container> /bin/bash -c 'cd /case/... && blockMesh && buoyantPimpleFoam'")
