#!/usr/bin/env python3
import os
import math
import sys

# Constants
L = 3.76
W = 6.11
H = 3.5

# Standard Header
OPENFOAM_HEADER = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /    A nd           | Version:  10
     \\\\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    version     2.0;
    format      ascii;
    class       {obj_class};
    location    "{location}";
    object      {obj_name};
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //
"""

def write_blockMeshDict(target_dir):
    header = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="blockMeshDict", location="system")
    content = header + f"""
convertToMeters 1;
vertices
(
    (0 0 0) ({L} 0 0) ({L} {W} 0) (0 {W} 0)
    (0 0 {H}) ({L} 0 {H}) ({L} {W} {H}) (0 {W} {H})
);
blocks ( hex (0 1 2 3 4 5 6 7) (30 50 30) simpleGrading (1 1 1) );
edges () ;
boundary
(
    walls
    {{
        type wall;
        faces ( (0 3 2 1) (4 5 6 7) (0 4 7 3) (1 2 6 5) (3 7 6 2) );
    }}
    atmosphere
    {{
        type patch;
        faces ( (0 1 5 4) ); // The front wall
    }}
);
"""
    with open(f"{target_dir}/system/blockMeshDict", "w") as f:
        f.write(content)

def setup_fvOptions(target_dir, fan_Ct):
    header = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="fvOptions", location="system")
    fv = header + f"""
fanActuation
{{
    type            actuationDiskSource;
    active          true;
    actuationDiskSourceCoeffs
    {{
        selectionMode   cellSet;
        cellSet         fanCells;
        fieldNames      (U);
        diskDir         (0 -0.966 0.259); // 15 deg tilt UP
        Cp              0.5;
        Ct              {fan_Ct};
        diskArea        0.1256;
        upstreamPoint   (3.2 1.5 1.2);
    }}
}}
"""
    with open(f"{target_dir}/system/fvOptions", "w") as f:
        f.write(fv)

def setup_topoSet_createPatch(target_dir, door_width):
    x_min = 3.76 - door_width
    header_topo = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="topoSetDict", location="system")
    topo = header_topo + f"""
actions
(
    {{ name fanCells; type cellSet; action new; source boxToCell; sourceInfo {{ box (2.8 0.5 0.5) (3.6 1 1.5); }} }}
    {{ name doorFaces; type faceSet; action new; source patchToFace; sourceInfo {{ patch atmosphere; }} }}
    {{ name doorFaces; type faceSet; action subset; source boxToFace; sourceInfo {{ box ({x_min:.3f} -0.1 -0.1) (3.77 0.1 2.51); }} }}
);
"""
    with open(f"{target_dir}/system/topoSetDict", "w") as f:
        f.write(topo)

    header_create = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="createPatchDict", location="system")
    create = header_create + f"""
pointSync false;
patches
(
    {{
        name door;
        patchInfo {{ type patch; }}
        constructFrom set;
        set doorFaces;
    }}
);
"""
    with open(f"{target_dir}/system/createPatchDict", "w") as f:
        f.write(create)

def setup_zero(target_dir):
    zero_dir = f"{target_dir}/0"
    os.makedirs(zero_dir, exist_ok=True)
    
    fields = {
        'T': {'class':'volScalarField', 'dim':'[0 0 0 1 0 0 0]', 'int':'303.15', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 295.15; value uniform 303.15;', 'atm':'type zeroGradient;'},
        'U': {'class':'volVectorField', 'dim':'[0 1 -1 0 0 0 0]', 'int':'(0 0 0)', 'walls':'type noSlip;', 'door':'type pressureInletOutletVelocity; value uniform (0 0 0);', 'atm':'type noSlip;'},
        'p_rgh': {'class':'volScalarField', 'dim':'[1 -1 -2 0 0 0 0]', 'int':'100000', 'walls':'type fixedFluxPressure; value uniform 100000;', 'door':'type totalPressure; p0 uniform 100000; value uniform 100000;', 'atm':'type fixedFluxPressure; value uniform 100000;'},
        'p': {'class':'volScalarField', 'dim':'[1 -1 -2 0 0 0 0]', 'int':'100000', 'walls':'type zeroGradient;', 'door':'type totalPressure; p0 uniform 100000; value uniform 100000;', 'atm':'type zeroGradient;'},
        'k': {'class':'volScalarField', 'dim':'[0 2 -2 0 0 0 0]', 'int':'0.01', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 0.01; value uniform 0.01;', 'atm':'type zeroGradient;'},
        'epsilon': {'class':'volScalarField', 'dim':'[0 2 -3 0 0 0 0]', 'int':'0.01', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 0.01; value uniform 0.01;', 'atm':'type zeroGradient;'},
        'nut': {'class':'volScalarField', 'dim':'[0 2 -1 0 0 0 0]', 'int':'0.01', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 0.01; value uniform 0.01;', 'atm':'type zeroGradient;'},
        'alphat': {'class':'volScalarField', 'dim':'[1 -1 -1 0 0 0 0]', 'int':'0.01', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 0.01; value uniform 0.01;', 'atm':'type zeroGradient;'},
        'omega': {'class':'volScalarField', 'dim':'[0 0 -1 0 0 0 0]', 'int':'0.01', 'walls':'type zeroGradient;', 'door':'type inletOutlet; inletValue uniform 0.01; value uniform 0.01;', 'atm':'type zeroGradient;'}
    }

    for name, cfg in fields.items():
        with open(f"{zero_dir}/{name}", "w") as f:
            header = OPENFOAM_HEADER.format(obj_class=cfg['class'], obj_name=name, location="0")
            f.write(header)
            f.write(f"dimensions {cfg['dim']};\n")
            f.write(f"internalField uniform {cfg['int']};\n")
            f.write("boundaryField\n{\n")
            f.write(f"    walls {{ {cfg['walls']} }}\n")
            f.write(f"    door {{ {cfg['door']} }}\n")
            f.write(f"    atmosphere {{ {cfg['atm']} }}\n")
            f.write("}\n")

def modify_system(target_dir):
    ctrl = f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /    A nd           | Version:  10
     \\\\/     M anipulation  |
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
application     buoyantFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         500;
deltaT          1;
writeControl    runTime;
writeInterval   100;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
adjustTimeStep  no;
"""
    with open(f"{target_dir}/system/controlDict", "w") as f:
        f.write(ctrl)

    schemes = f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /    A nd           | Version:  10
     \\\\/     M anipulation  |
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
ddtSchemes {{ default steadyState; }}
gradSchemes {{ default Gauss linear; grad(U) Gauss linear; }}
divSchemes
{{
    default         none;
    div(phi,U)      bounded Gauss upwind;
    div(phi,h)      bounded Gauss upwind;
    div(phi,K)      Gauss upwind;
    div(phi,k)      bounded Gauss upwind;
    div(phi,epsilon) bounded Gauss upwind;
    div(phi,omega)   bounded Gauss upwind;
    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}}
laplacianSchemes {{ default Gauss linear orthogonal; }}
interpolationSchemes {{ default linear; }}
snGradSchemes {{ default orthogonal; }}
wallDist {{ method meshWave; }}
"""
    with open(f"{target_dir}/system/fvSchemes", "w") as f:
        f.write(schemes)

    sol = f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /    A nd           | Version:  10
     \\\\/     M anipulation  |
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
    "p_rgh.*" {{ solver GAMG; tolerance 1e-7; relTol 0.01; smoother DICGaussSeidel; }}
    "(U|h|k|epsilon|omega|rho).*" {{ solver PBiCGStab; preconditioner DILU; tolerance 1e-8; relTol 0.1; }}
}}
PIMPLE
{{
    momentumPredictor yes;
    nOuterCorrectors 1;
    nCorrectors     2;
    nNonOrthogonalCorrectors 0;
}}
relaxationFactors
{{
    fields {{ p_rgh 0.7; rho 0.1; }}
    equations {{ U 0.3; h 0.3; "(k|epsilon|omega).*" 0.5; }}
}}
"""
    with open(f"{target_dir}/system/fvSolution", "w") as f:
        f.write(sol)

def run_setup(target_dir, fan_Ct=0.5, door_width=1.08):
    os.makedirs(f"{target_dir}/system", exist_ok=True)
    os.makedirs(f"{target_dir}/constant", exist_ok=True)
    
    write_blockMeshDict(target_dir)
    setup_fvOptions(target_dir, fan_Ct)
    setup_topoSet_createPatch(target_dir, door_width)
    setup_zero(target_dir)
    modify_system(target_dir)
    
    # physicalProperties - OpenFOAM 10 Foundation Style
    header_phys = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="physicalProperties", location="constant")
    
    with open(f"{target_dir}/constant/physicalProperties", "w") as f:
        f.write(header_phys + """
thermoType
{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          hConst;
    equationOfState perfectGas;
    specie          specie;
    energy          sensibleEnthalpy;
}

pRef            100000;

mixture
{
    specie
    {
        molWeight       28.97;
    }
    thermodynamics
    {
        Cp              1004.5;
        Hf              0;
    }
    transport
    {
        mu              1.8e-05;
        Pr              0.7;
    }
}
""")

    header_turb = OPENFOAM_HEADER.format(obj_class="dictionary", obj_name="momentumTransport", location="constant")
    with open(f"{target_dir}/constant/momentumTransport", "w") as f:
        f.write(header_turb + """
simulationType  RAS;
RAS
{
    model           kOmegaSST;
    turbulence      on;
    printCoeffs     on;
}
""")
    header_g = OPENFOAM_HEADER.format(obj_class="uniformDimensionedVectorField", obj_name="g", location="constant")
    with open(f"{target_dir}/constant/g", "w") as f:
        f.write(header_g + """
dimensions      [0 1 -2 0 0 0 0];
value           (0 0 -9.81);
""")
    header_pref = OPENFOAM_HEADER.format(obj_class="uniformDimensionedScalarField", obj_name="pRef", location="constant")
    with open(f"{target_dir}/constant/pRef", "w") as f:
        f.write(header_pref + """
dimensions      [1 -1 -2 0 0 0 0];
value           1e5;
""")
    
    print(f"Setup complete for {target_dir} (Ct={fan_Ct}, Door={door_width}m)")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1]
        ct = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
        dw = float(sys.argv[3]) if len(sys.argv) > 3 else 1.08
        run_setup(target, ct, dw)
    else:
        # Default baseline
        default_target = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007100/cases_new/case4_cd_nozzle/room_3d_high_res"
        run_setup(default_target)
