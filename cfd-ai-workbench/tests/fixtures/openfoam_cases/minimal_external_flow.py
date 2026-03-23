"""Minimal External Flow Case Fixture (P2-M3A)

Provides a minimal external flow case for happy path regression testing.
This case is designed to be:
1. Fast to generate (blockMesh with few cells)
2. Quick to solve (10 iterations max)
3. Version-agnostic (works on 1912 → 2406)
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Optional
import shutil


MINIMAL_EXTERNAL_FLOW_TEMPLATE: Dict[str, Any] = {
    "case_name": "minimal_external_flow",
    "description": "Minimal external flow over a flat plate for regression testing",
    "version_compatibility": ["1912", "2006", "2106", "2206", "2306", "2406"],

    "control_dict": {
        "application": "simpleFoam",
        "startFrom": "latestTime",
        "startTime": 0,
        "stopAt": "writeNow",
        "endTime": 10,
        "deltaT": 1,
        "writeControl": "timeStep",
        "writeInterval": 10,
        "purgeWrite": 0,
        "writeFormat": "ascii",
        "writePrecision": 6,
        "writeCompression": "off",
        "timeFormat": "general",
        "timePrecision": 6,
        "runTimeModifiable": "true",
    },

    "fv_schemes": {
        "format": "version_agnostic",
        "ddtSchemes": {
            "default": "steadyState"
        },
        "gradSchemes": {
            "default": "Gauss linear",
            "grad(p)": "Gauss linear"
        },
        "divSchemes": {
            "default": "none",
            "div(phi,U)": "bounded Gauss upwind",
            "div(phi,epsilon)": "bounded Gauss upwind",
            "div(phi,k)": "bounded Gauss upwind",
            "div((nuEff*dev(grad(U))),T())": "bounded Gauss upwind",
            "div(((rho*nuEff)*dev(grad(U))),U)": "bounded Gauss upwind"
        },
        "laplacianSchemes": {
            "default": "Gauss linear corrected"
        },
        "interpolationSchemes": {
            "default": "linear"
        },
        "snGradSchemes": {
            "default": "corrected"
        },
        "wallDist": {
            "method": "meshWave"
        }
    },

    "fv_solution": {
        "solvers": {
            "p": {
                "solver": "GAMG",
                "tolerance": "1e-06",
                "relTol": "0.1",
                "smoother": "GaussSeidel",
            },
            "U": {
                "solver": "PBiCGStab",
                "tolerance": "1e-05",
                "relTol": "0.1",
                "smoother": "GaussSeidel",
            },
            "k": {
                "solver": "PBiCGStab",
                "tolerance": "1e-05",
                "relTol": "0.1",
                "smoother": "GaussSeidel",
            },
            "epsilon": {
                "solver": "PBiCGStab",
                "tolerance": "1e-05",
                "relTol": "0.1",
                "smoother": "GaussSeidel",
            },
        },
        "algorithms": {
            "SIMPLE": {
                "nNonOrthogonalCorrectors": 0,
            }
        },
        "relaxationFactors": {
            "p": 0.3,
            "U": 0.7,
            "k": 0.7,
            "epsilon": 0.7,
        }
    },

    "turbulence_properties": {
        "simulationType": "RAS",
        "RAS": {
            "model": "kEpsilon",
            "turbulence": "on",
            "printCoeffs": "on",
        }
    },

    "transport_properties": {
        "transportModel": "Newtonian",
        "nu": "[0 1 0 0 0 0 0]",
        "beta": "1e-05",
    },

    "boundary_conditions": {
        "U": {
            "internalField": "uniform (1 0 0)",
            "boundaryField": {
                "inlet": {
                    "type": "fixedValue",
                    "value": "uniform (1 0 0)",
                },
                "outlet": {
                    "type": "zeroGradient",
                },
                "walls": {
                    "type": "noSlip",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
        "p": {
            "internalField": "uniform 0",
            "boundaryField": {
                "inlet": {
                    "type": "zeroGradient",
                },
                "outlet": {
                    "type": "fixedValue",
                    "value": "uniform 0",
                },
                "walls": {
                    "type": "zeroGradient",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
        "k": {
            "internalField": "uniform 0.00375",
            "boundaryField": {
                "inlet": {
                    "type": "fixedValue",
                    "value": "uniform 0.00375",
                },
                "outlet": {
                    "type": "zeroGradient",
                },
                "walls": {
                    "type": "kqRWallFunction",
                    "value": "uniform 0",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
        "epsilon": {
            "internalField": "uniform 0.000156",
            "boundaryField": {
                "inlet": {
                    "type": "fixedValue",
                    "value": "uniform 0.000156",
                },
                "outlet": {
                    "type": "zeroGradient",
                },
                "walls": {
                    "type": "epsilonWallFunction",
                    "value": "uniform 0",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
        "nut": {
            "internalField": "uniform 0",
            "boundaryField": {
                "inlet": {
                    "type": "calculated",
                    "value": "uniform 0",
                },
                "outlet": {
                    "type": "calculated",
                    "value": "uniform 0",
                },
                "walls": {
                    "type": "nutUSpaldingWallFunction",
                    "value": "uniform 0",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
        "nuTilda": {
            "internalField": "uniform 0",
            "boundaryField": {
                "inlet": {
                    "type": "fixedValue",
                    "value": "uniform 0",
                },
                "outlet": {
                    "type": "zeroGradient",
                },
                "walls": {
                    "type": "zeroGradient",
                },
                "frontAndBack": {
                    "type": "empty",
                },
            }
        },
    },

    "block_mesh_dict": {
        "convertToMeters": 1,
        "vertices": [
            "(0 0 0)",
            "(1 0 0)",
            "(1 0.1 0)",
            "(0 0.1 0)",
            "(0 0 0.01)",
            "(1 0 0.01)",
            "(1 0.1 0.01)",
            "(0 0.1 0.01)",
        ],
        "blocks": [
            {
                "name": "block0",
                "type": "hex",
                "vertices": "(0 1 2 3 4 5 6 7)",
                "cells": "(10 10 1)",
            }
        ],
        "edges": [],
        "faces": [],
        "boundary": [
            {
                "name": "inlet",
                "type": "patch",
                "faces": ["(0 4 7 3)"],
            },
            {
                "name": "outlet",
                "type": "patch",
                "faces": ["(1 2 6 5)"],
            },
            {
                "name": "walls",
                "type": "wall",
                "faces": ["(0 3 2 1)", "(0 1 5 4)"],
            },
            {
                "name": "frontAndBack",
                "type": "empty",
                "faces": ["(3 7 6 2)", "(4 5 6 7)"],
            },
        ],
        "mergePatchPairs": [],
    },
}


def get_minimal_external_flow_template() -> Dict[str, Any]:
    """Get the minimal external flow case template."""
    return MINIMAL_EXTERNAL_FLOW_TEMPLATE.copy()


def create_minimal_external_flow_case(
    output_dir: Path,
    version: Optional[str] = None,
) -> Path:
    """
    Create a minimal external flow case on disk.

    Args:
        output_dir: Directory to create the case in
        version: OpenFOAM version (for version-specific formatting if needed)

    Returns:
        Path to the created case directory
    """
    output_dir = Path(output_dir)
    case_name = MINIMAL_EXTERNAL_FLOW_TEMPLATE["case_name"]
    case_dir = output_dir / case_name

    # Clean existing case
    if case_dir.exists():
        shutil.rmtree(case_dir)

    # Create directory structure
    (case_dir / "constant" / "polyMesh").mkdir(parents=True, exist_ok=True)
    (case_dir / "constant" / "transportProperties.d").mkdir(parents=True, exist_ok=True)
    (case_dir / "system").mkdir(parents=True, exist_ok=True)
    (case_dir / "0").mkdir(parents=True, exist_ok=True)

    # Write controlDict
    control_dict = MINIMAL_EXTERNAL_FLOW_TEMPLATE["control_dict"]
    _write_foam_dict(
        case_dir / "system" / "controlDict",
        control_dict,
        header_class="dictionary",
        header_object="controlDict",
    )

    # Write fvSchemes
    fv_schemes = MINIMAL_EXTERNAL_FLOW_TEMPLATE["fv_schemes"]
    _write_foam_dict(
        case_dir / "system" / "fvSchemes",
        fv_schemes,
        header_class="dictionary",
        header_object="fvSchemes",
    )

    # Write fvSolution
    fv_solution = MINIMAL_EXTERNAL_FLOW_TEMPLATE["fv_solution"]
    _write_foam_dict(
        case_dir / "system" / "fvSolution",
        fv_solution,
        header_class="dictionary",
        header_object="fvSolution",
    )

    # Write turbulenceProperties
    turb_props = MINIMAL_EXTERNAL_FLOW_TEMPLATE["turbulence_properties"]
    _write_foam_dict(
        case_dir / "constant" / "turbulenceProperties",
        turb_props,
        header_class="dictionary",
        header_object="turbulenceProperties",
    )

    # Write transportProperties
    transport_props = MINIMAL_EXTERNAL_FLOW_TEMPLATE["transport_properties"]
    _write_foam_dict(
        case_dir / "constant" / "transportProperties",
        transport_props,
        header_class="dictionary",
        header_object="transportProperties",
    )

    # Write blockMeshDict
    block_mesh_dict = MINIMAL_EXTERNAL_FLOW_TEMPLATE["block_mesh_dict"]
    _write_foam_dict(
        case_dir / "system" / "blockMeshDict",
        block_mesh_dict,
        header_class="dictionary",
        header_object="blockMeshDict",
    )

    # Write initial/boundary conditions (0 directory)
    bc = MINIMAL_EXTERNAL_FLOW_TEMPLATE["boundary_conditions"]
    for field_name, field_data in bc.items():
        _write_foam_dict(
            case_dir / "0" / field_name,
            field_data,
            header_class="volVectorField" if field_name == "U" else "volScalarField",
            header_object=field_name,
        )

    return case_dir


def _write_foam_dict(
    file_path: Path,
    data: Dict[str, Any],
    header_class: str = "dictionary",
    header_object: str = "data",
) -> None:
    """Write an OpenFOAM dictionary file with proper format."""
    lines = [
        f"/*--------------------------------*- C++ -*----------------------------------*\\",
        "| =========                 |                                                 |",
        "| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |",
        "|  \\\\    /   O peration     | Version:  2406                                  |",
        "|   \\\\  /    A nd          | Web:      www.OpenFOAM.org                      |",
        "|    \\\\/     M anipulation  |                                                 |",
        "| \\*-----------------------------------------------------------------*- C++ -*|",
        f"| =========                 |                                                 |",
        f"| {header_class:<13}{header_object:<27} |                                 |",
        f"| \\\\ /     F ield             | OpenFOAM: The Open Source CFD Toolbox           |",
        f"|  \\\\ /     O peration         | Version:  2406                                  |",
        f"|   \\\\ /     A nd               | Web:      www.OpenFOAM.org                      |",
        f"|    \\\\/     M anipulation      |                                                 |",
        f"\\*---------------------------------------------------------------------------*|",
        f"// {header_object}",
        "",
        "",
    ]

    # Write dictionary content
    lines.extend(_dict_to_foam_lines(data, indent=0))

    # Close
    lines.append("")
    lines.append("// ************************************************************************* //")

    file_path.write_text("\n".join(lines), encoding="utf-8")


def _dict_to_foam_lines(data: Dict[str, Any], indent: int = 0) -> list:
    """Convert dictionary to OpenFOAM format lines."""
    lines = []
    prefix = "    " * indent

    for key, value in data.items():
        if isinstance(value, dict):
            if key == "solvers":
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}{{")
                for solver_name, solver_config in value.items():
                    lines.append(f"{prefix}    {solver_name}")
                    lines.append(f"{prefix}    {{")
                    for sk, sv in solver_config.items():
                        lines.append(f"{prefix}        {sk}        {sv};")
                    lines.append(f"{prefix}    }}")
                lines.append(f"{prefix}}};")
            elif key == "algorithms":
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}{{")
                for algo_name, algo_config in value.items():
                    lines.append(f"{prefix}    {algo_name}")
                    lines.append(f"{prefix}    {{")
                    for ak, av in algo_config.items():
                        lines.append(f"{prefix}        {ak}    {av};")
                    lines.append(f"{prefix}    }}")
                lines.append(f"{prefix}}};")
            elif key == "relaxationFactors":
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}{{")
                for rk, rv in value.items():
                    lines.append(f"{prefix}    {rk}        {RV};")
                lines.append(f"{prefix}}};")
            elif key == "boundaryField":
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}{{")
                for patch_name, patch_config in value.items():
                    lines.append(f"{prefix}    {patch_name}")
                    lines.append(f"{prefix}    {{")
                    for pk, pv in patch_config.items():
                        lines.append(f"{prefix}        {pk}        {pv};")
                    lines.append(f"{prefix}    }}")
                lines.append(f"{prefix}}};")
            else:
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}{{")
                lines.extend(_dict_to_foam_lines(value, indent + 1))
                lines.append(f"{prefix}}}")
        elif isinstance(value, list):
            if len(value) > 0 and isinstance(value[0], dict):
                # List of dicts (e.g., blocks, boundary)
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}(")
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        lines.append(f"{prefix}    {item.get('name', str(i))}")
                        lines.append(f"{prefix}    {{")
                        for ik, iv in item.items():
                            if ik != "name":
                                lines.append(f"{prefix}        {ik}    {iv};")
                        lines.append(f"{prefix}    }}")
                lines.append(f"{prefix});")
            else:
                # Simple list
                lines.append(f"{prefix}{key}")
                lines.append(f"{prefix}(")
                for item in value:
                    lines.append(f"{prefix}    {item}")
                lines.append(f"{prefix});")
        else:
            # Simple value
            lines.append(f"{prefix}{key}        {value};")

    return lines
