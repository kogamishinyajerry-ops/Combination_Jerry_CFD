"""
Test fixtures for CFD-AI Workbench.

This module provides access to test fixtures for integration and regression testing.
Fixtures are organized by workflow stage:
- cad/: Raw CAD geometry files
- healed/: Healed geometry files
- domains/: Domain boundary/region definitions
- meshes/: Mesh files
- openfoam_cases/: Complete OpenFOAM case directories
- logs/: Solver log files
- reports/: JSON report templates
- error_cases/: Error state fixtures
- golden/: Expected outputs for comparison
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Dict, List
import json
import shutil

# Base fixtures directory
FIXTURES_DIR = Path(__file__).parent


def get_fixture_path(fixture_type: str, filename: str) -> Path:
    """
    Get path to a fixture file.

    Args:
        fixture_type: Type of fixture (cad, healed, domains, meshes, etc.)
        filename: Name of the fixture file

    Returns:
        Path to the fixture file
    """
    return FIXTURES_DIR / fixture_type / filename


def load_json_fixture(fixture_type: str, filename: str) -> Dict[str, Any]:
    """
    Load a JSON fixture file.

    Args:
        fixture_type: Type of fixture (reports, domains, etc.)
        filename: Name of the fixture file

    Returns:
        Dictionary with fixture contents
    """
    path = get_fixture_path(fixture_type, filename)
    if not path.exists():
        raise FileNotFoundError(f"Fixture not found: {path}")

    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_text_fixture(fixture_type: str, filename: str) -> str:
    """
    Load a text fixture file.

    Args:
        fixture_type: Type of fixture (cad, logs, etc.)
        filename: Name of the fixture file

    Returns:
        String contents of the fixture
    """
    path = get_fixture_path(fixture_type, filename)
    if not path.exists():
        raise FileNotFoundError(f"Fixture not found: {path}")

    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def save_fixture(fixture_type: str, filename: str, content: Any) -> Path:
    """
    Save content to a fixture file.

    Args:
        fixture_type: Type of fixture
        filename: Name of the fixture file
        content: Content to save

    Returns:
        Path to saved file
    """
    path = get_fixture_path(fixture_type, filename)
    path.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(content, (dict, list)):
        content = json.dumps(content, indent=2, default=str)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
    elif isinstance(content, str):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
    elif isinstance(content, bytes):
        with open(path, 'wb') as f:
            f.write(content)
    else:
        raise TypeError(f"Unsupported content type: {type(content)}")

    return path


def copy_fixture_to_temp(fixture_type: str, filename: str, temp_dir: Path) -> Path:
    """
    Copy a fixture to a temporary directory.

    Args:
        fixture_type: Type of fixture
        filename: Name of the fixture file
        temp_dir: Temporary directory to copy to

    Returns:
        Path to copied file in temp directory
    """
    src = get_fixture_path(fixture_type, filename)
    if not src.exists():
        raise FileNotFoundError(f"Fixture not found: {src}")

    dest = temp_dir / filename
    shutil.copy2(src, dest)

    return dest


def list_fixtures(fixture_type: str) -> List[str]:
    """
    List available fixtures of a given type.

    Args:
        fixture_type: Type of fixture

    Returns:
        List of fixture filenames
    """
    fixture_dir = FIXTURES_DIR / fixture_type
    if not fixture_dir.exists():
        return []

    return [p.name for p in fixture_dir.iterdir() if p.is_file()]


# =============================================================================
# Domain Fixture Helpers
# =============================================================================

def get_simple_external_flow_domain() -> Dict[str, Any]:
    """
    Get simple external flow domain fixture.

    Returns:
        Domain definition for simple external flow case
    """
    return {
        "case_id": 1,
        "name": "simple_external_flow",
        "description": "Simple external flow domain with inlet, outlet, and walls",
        "bounding_box": {
            "min": [-1.0, -1.0, -1.0],
            "max": [1.0, 1.0, 1.0],
        },
        "boundaries": [
            {
                "name": "inlet",
                "type": "patch",
                "role": "inlet",
                "patch_type": "inlet",
            },
            {
                "name": "outlet",
                "type": "patch",
                "role": "outlet",
                "patch_type": "outlet",
            },
            {
                "name": "walls",
                "type": "patch",
                "role": "wall",
                "patch_type": "wall",
            },
            {
                "name": "frontAndBack",
                "type": "patch",
                "role": "wall",
                "patch_type": "symmetryPlane",
            },
        ],
        "regions": [
            {
                "name": "fluid",
                "type": "fluid_region",
                "material": "air",
            },
        ],
        "mesh_settings": {
            "max_cell_size": 0.01,
            "min_cell_size": 0.001,
            "boundary_layers": [
                {"name": "inlet", "n_layers": 5},
                {"name": "outlet", "n_layers": 5},
                {"name": "walls", "n_layers": 3},
            ],
        },
    }


def get_simple_internal_flow_domain() -> Dict[str, Any]:
    """
    Get simple internal flow domain fixture.

    Returns:
        Domain definition for simple internal flow case
    """
    return {
        "case_id": 2,
        "name": "simple_internal_flow",
        "description": "Simple internal flow domain with inlet, outlet, and internal walls",
        "bounding_box": {
            "min": [0.0, 0.0, 0.0],
            "max": [0.5, 0.5, 0.5],
        },
        "boundaries": [
            {
                "name": "inlet",
                "type": "patch",
                "role": "inlet",
                "patch_type": "inlet",
            },
            {
                "name": "outlet",
                "type": "patch",
                "role": "outlet",
                "patch_type": "outlet",
            },
            {
                "name": "walls",
                "type": "patch",
                "role": "wall",
                "patch_type": "wall",
            },
        ],
        "regions": [
            {
                "name": "fluid",
                "type": "fluid_region",
                "material": "water",
            },
        ],
        "mesh_settings": {
            "max_cell_size": 0.02,
            "min_cell_size": 0.001,
            "boundary_layers": [
                {"name": "inlet", "n_layers": 5},
                {"name": "outlet", "n_layers": 5},
                {"name": "walls", "n_layers": 3},
            ],
        },
    }


# =============================================================================
# Report Fixture Helpers
# =============================================================================

def get_quality_report_template() -> Dict[str, Any]:
    """
    Get quality report template fixture.

    Returns:
        Quality report template for testing
    """
    return {
        "report_type": "quality_report",
        "generated_at": "2024-01-15T10:30:00Z",
        "case_id": 1,
        "summary": {
            "total_issues": 0,
            "blocking_issues": 0,
            "warnings": 0,
            "checks_performed": [
                "non_manifold_check",
                "intersecting_faces_check",
                "sliver_face_check",
                "small_edge_check",
                "gap_check",
            ],
        },
        "issues": [],
        "recommendations": [
            "Geometry is clean and ready for next steps",
        ],
        "overall_status": "passed",
    }


def get_healing_report_template() -> Dict[str, Any]:
    """
    Get healing report template fixture.

    Returns:
        Healing report template for testing
    """
    return {
        "report_type": "healing_report",
        "generated_at": "2024-01-15T10:30:00Z",
        "case_id": 1,
        "summary": {
            "issues_detected": 0,
            "issues_healed": 0,
            "healing_actions_applied": 0,
            "remaining_issues": 0,
        },
        "issues": [],
        "healing_actions": [],
        "overall_status": "healed",
    }


def get_mesh_report_template() -> Dict[str, Any]:
    """
    Get mesh report template fixture.

    Returns:
        Mesh report template for testing
    """
    return {
        "report_type": "mesh_report",
        "generated_at": "2024-01-15T10:30:00Z",
        "case_id": 1,
        "summary": {
            "total_cells": 10000,
            "hex_cells": 9000,
            "poly_cells": 1000,
            "max_aspect_ratio": 5.2,
            "min_aspect_ratio": 0.8,
            "non_orthogonal_cells": 50,
        },
        "quality_metrics": {
            "mesh_ok": True,
            "check_mesh_passed": True,
            "warnings": [],
        },
        "boundaries": [
            {"name": "inlet", "cells": 500, "faces": 1000},
            {"name": "outlet", "cells": 500, "faces": 1000},
            {"name": "walls", "cells": 2000, "faces": 4000},
        ],
        "overall_status": "passed",
    }


def get_case_plan_template() -> Dict[str, Any]:
    """
    Get case plan template fixture.

    Returns:
        Case plan template for testing
    """
    return {
        "case_id": 1,
        "generated_at": "2024-01-15T10:30:00Z",
        "solver": "simpleFoam",
        "turbulence_model": "kEpsilon",
        "boundary_conditions": [
            {
                "patch_name": "inlet",
                "field_name": "U",
                "bc_type": "fixedValue",
                "value": "(1 0 0)",
            },
            {
                "patch_name": "outlet",
                "field_name": "p",
                "bc_type": "fixedValue",
                "value": "0",
            },
        ],
        "initial_conditions": {
            "U": "(0 0 0)",
            "p": "0",
            "k": "0.1",
            "epsilon": "0.01",
        },
        "solver_settings": {
            "start_time": 0,
            "end_time": 1000,
            "write_interval": 100,
        },
    }


def get_sanity_report_template() -> Dict[str, Any]:
    """
    Get sanity report template fixture (low risk).

    Returns:
        Sanity report template for testing
    """
    return {
        "report_type": "sanity_report",
        "generated_at": "2024-01-15T10:30:00Z",
        "case_id": 1,
        "overall_passed": True,
        "checks": [
            {
                "name": "residual_decrease",
                "passed": True,
                "value": 0.001,
                "threshold": 0.01,
            },
            {
                "name": "continuity_check",
                "passed": True,
                "value": 0.0001,
                "threshold": 0.001,
            },
            {
                "name": "boundary_condition_check",
                "passed": True,
                "message": "All boundaries properly defined",
            },
        ],
        "risk_flags": [],
        "recommendations": [
            "Results look reasonable",
            "Ready for final report generation",
        ],
    }


def get_high_risk_sanity_report_template() -> Dict[str, Any]:
    """
    Get high risk sanity report template fixture.

    Returns:
        High risk sanity report for testing
    """
    return {
        "report_type": "sanity_report",
        "generated_at": "2024-01-15T10:30:00Z",
        "case_id": 2,
        "overall_passed": False,
        "checks": [
            {
                "name": "residual_decrease",
                "passed": False,
                "value": 0.5,
                "threshold": 0.01,
            },
            {
                "name": "continuity_check",
                "passed": False,
                "value": 1.0,
                "threshold": 0.001,
            },
        ],
        "risk_flags": [
            "HIGH_RESIDUAL",
            "POSSIBLE_DIVERGENCE",
        ],
        "recommendations": [
            "Review solver settings",
            "Consider reducing time step",
            "Check boundary conditions",
        ],
    }


# =============================================================================
# Log File Helpers
# =============================================================================

def get_converged_log_sample() -> str:
    """
    Get a sample converged solver log.

    Returns:
        Sample log content showing successful convergence
    """
    return """
Starting simulation
Time = 0s

Courant Number 0: 0.5
Time = 0s

    Smooth solver: simpleFoam
Starting time loop

Time = 1s

    Courant Number 0: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 1, Final residual = 0.001, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 1, Final residual = 0.0001, No Iterations 3
    DILUP BiCGstab:  Solving for k, Initial residual = 0.1, Final residual = 0.001, No Iterations 2
    DILUP BiCGstab:  Solving for epsilon, Initial residual = 0.1, Final residual = 0.001, No Iterations 2
Time = 2s

    Courant Number 1: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 0.1, Final residual = 0.0001, No Iterations 4
    DILUP BiCGstab:  Solving for p, Initial residual = 0.01, Final residual = 0.00001, No Iterations 3
    DILUP BiCGstab:  Solving for k, Initial residual = 0.01, Final residual = 0.0001, No Iterations 2
    DILUP BiCGstab:  Solving for epsilon, Initial residual = 0.01, Final residual = 0.0001, No Iterations 2

... (continuing for more iterations)

Time = 100s

    Courant Number 100: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 0.001, Final residual = 0.00001, No Iterations 3
    DILUP BiCGstab:  Solving for p, Initial residual = 0.001, Final residual = 0.00001, No Iterations 2
    DILUP BiCGstab:  Solving for k, Initial residual = 0.001, Final residual = 0.00001, No Iterations 2
    DILUP BiCGstab:  Solving for epsilon, Initial residual = 0.001, Final residual = 0.00001, No Iterations 2

ExecutionTime = 10.5 s  ClockTime = 12.5 s

End

simpleFoam Completed
"""


def get_diverged_log_sample() -> str:
    """
    Get a sample diverged solver log.

    Returns:
        Sample log content showing divergence
    """
    return """
Starting simulation
Time = 0s

Courant Number 0: 0.5
Time = 0s

    Smooth solver: simpleFoam
Starting time loop

Time = 1s

    Courant Number 1: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 1, Final residual = 10, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 1, Final residual = 5, No Iterations 3

Time = 2s

    Courant Number 2: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 10, Final residual = 100, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 5, Final residual = 50, No Iterations 3

GAMG: Solving for U, Initial residual = 100, Final residual = 500, No Iterations 5
GAMG: Solving for p, Initial residual = 50, Final residual = 200, No Iterations 3

Time = 5s

    Courant Number 5: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 500, Final residual = 1000, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 200, Final residual = 500, No Iterations 3

[WARNING] Matrix coefficients are becoming too large
[ERROR] Solution diverged
ExecutionTime = 5.5 s  ClockTime = 5.5 s

End

simpleFoam exited with error
"""


def get_timeout_log_sample() -> str:
    """
    Get a sample timeout solver log.

    Returns:
        Sample log content showing timeout
    """
    return """
Starting simulation
Time = 0s

Courant Number 0: 0.5
Time = 0s

    Smooth solver: simpleFoam
Starting time loop

Time = 1s

    Courant Number 1: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 1, Final residual = 0.5, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 1, Final residual = 0.5, No Iterations 3
Time = 2s

    Courant Number 2: 0.5
    DILUP BiCGstab:  Solving for U, Initial residual = 0.5, Final residual = 0.3, No Iterations 5
    DILUP BiCGstab:  Solving for p, Initial residual = 0.5, Final residual = 0.2, No Iterations 3

... (continuing slowly)

Time = 3500s

[WARNING] Maximum execution time exceeded
[ERROR] Solver terminated due to timeout
ExecutionTime = 3600.5 s  ClockTime = 3600.5 s
End

simpleFoam terminated (timeout)
"""


# =============================================================================
# OpenFOAM Case Directory Helpers
# =============================================================================

def create_minimal_openfoam_case(case_dir: Path) -> None:
    """
    Create a minimal valid OpenFOAM case directory structure.

    Args:
        case_dir: Directory to create case in
    """
    case_dir.mkdir(parents=True, exist_ok=True)

    # Create 0/ directory
    zero_dir = case_dir / "0"
    zero_dir.mkdir(parents=True, exist_ok=True)

    # Create minimal U file
    u_file = zero_dir / "U"
    u_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  v2406                                  |
|   \\  /    A nd           | Web:      www.openfoam.org                       |
|    \\ /     N d /       |                                                 |
|     \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
Object      U;
dimensions      [3];
internalField   uniform (1 0 0);
boundaryField
{
    inlet
    {
        type            fixedValue;
        value           uniform (1 0 0);
    }
    outlet
    {
        type            fixedValue;
        value           uniform (0 0 0);
    }
    walls
    {
        type            noSlip;
    }
}
// ************************************************************************* //
""", encoding="utf-8")

    # Create minimal p file
    p_file = zero_dir / "p"
    p_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
| \\    /   O peration     | Version:  v2406                                  |
|  \\  /    A nd           | Web:      www.openfoam.org                       |
|   \\ /    N d /       |                                                 |
|    \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
Object      p;
dimensions      [3];
internalField   uniform 0;
boundaryField
{
    inlet
    {
        type            fixedValue;
        value           uniform 1;
    }
    outlet
    {
        type            fixedValue;
        value           uniform 0;
    }
    walls
    {
        type            zeroGradient;
    }
}
// ************************************************************************* //
""", encoding="utf-8")

    # Create constant directory
    constant_dir = case_dir / "constant"
    constant_dir.mkdir(parents=True, exist_ok=True)

    # Create minimal transportProperties
    transport_file = constant_dir / "transportProperties"
    transport_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
| \\    /   O peration     | Version:  v2406                                  |
|  \\  /    A nd           | Web:      www.openfoam.org                       |
|   \\ /     N d /       |                                                 |
|    \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
transportModel  Newtonian;
nu              [1.5e-05 0 0 0 0 ];
// ************************************************************************* //
""", encoding="utf-8")

    # Create system directory
    system_dir = case_dir / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    # Create minimal controlDict
    control_file = system_dir / "controlDict"
    control_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
| \\    /   O peration     | Version:  v2406                                  |
|  \\  /    A nd           | Web:      www.openfoam.org                       |
|   \\ /     N d /       |                                                 |
|    \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
application     simpleFoam;
startFrom       0;
stopAt          1000;
writeInterval   100;
// ************************************************************************* //
""", encoding="utf-8")

    # Create minimal fvSchemes
    schemes_file = system_dir / "fvSchemes"
    schemes_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
| \\    /   O peration     | Version:  v2406                                  |
|  \\  /    A nd           | Web:      www.openfoam.org                       |
|   \\ /     N d /       |                                                 |
|    \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
ddtSchemes
{
    default         Euler;
}
gradSchemes
{
    default         Gauss linear;
}
laplacianSchemes
{
    default         Gauss linear corrected;
}
interpolationSchemes
{
    default         linear;
}
snGradSchemes
{
    default         corrected;
}
// ************************************************************************* //
""", encoding="utf-8")

    # Create minimal fvSolution
    solution_file = system_dir / "fvSolution"
    solution_file.write_text("""
/*--------------------------------*- C++ -*----------------------------------*
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
| \\    /   O peration     | Version:  v2406                                  |
|  \\  /    A nd           | Web:      www.openfoam.org                       |
|   \\ /     N d /       |                                                 |
|    \\    M   N          | FoamFile:                                    |
|      \\  P    O           |                                               |
|       |     |                                               |
|       |     |                                               |
|       '--------'                                                |
`----------------------------------------------------------------------------*
solvers
{
    p
    {
        solver          PCG;
        preconditioner DIC;
    }
    U
    {
        solver          PBiCG;
        preconditioner DILU;
    }
}
SIMPLE
{
    nNonOrthogonalCorrectors 0;
}
// ************************************************************************* //
""", encoding="utf-8")


# =============================================================================
# Database Fixture Helpers
# =============================================================================

def create_project_with_cases(
    db_session,
    num_cases: int = 3,
) -> tuple:
    """
    Create a project with multiple cases in different states.

    Args:
        db_session: Database session
        num_cases: Number of cases to create

    Returns:
        Tuple of (project, list of cases)
    """
    from core.domain.models import Project, Case
    from core.domain.enums import CaseStatus

    import datetime

    project = Project(
        name=f"Test Project {datetime.datetime.now().timestamp()}",
        description="Project with multiple cases for integration testing",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    cases = []
    statuses = [
        CaseStatus.UPLOADED,
        CaseStatus.CAD_CHECKED,
        CaseStatus.HEALED,
        CaseStatus.DOMAIN_READY,
        CaseStatus.MESHED,
        CaseStatus.GENERATED,
    ]

    for i in range(num_cases):
        case = Case(
            project_id=project.id,
            name=f"Test Case {i+1}",
            status=statuses[i % len(statuses)].value,
        )
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        cases.append(case)

    return project, cases


def create_case_with_artifacts(
    db_session,
    case_id: int,
    artifact_types: list[str],
) -> tuple:
    """
    Create a case with pre-created artifacts.

    Args:
        db_session: Database session
        case_id: Case ID
        artifact_types: List of artifact types to create

    Returns:
        Tuple of (case, list of artifacts)
    """
    from core.domain.models import Case, Artifact
    from core.domain.enums import ArtifactType, ArtifactStatus

    import datetime

    case = db_session.query(Case).filter(Case.id == case_id).first()
    if not case:
        case = Case(
            id=case_id,
            project_id=1,
            name="Case with artifacts",
            status="meshed",
        )
        db_session.add(case)
        db_session.commit()

    artifacts = []
    for artifact_type in artifact_types:
        artifact = Artifact(
            case_id=case_id,
            artifact_type=artifact_type,
            status=ArtifactStatus.COMPLETED.value,
            relative_path=f"artifacts/{artifact_type}/file.json",
            file_path=f"/tmp/artifacts/{artifact_type}/file.json",
        created_at=datetime.datetime.utcnow(),
        )
        db_session.add(artifact)
        db_session.commit()
        db_session.refresh(artifact)
        artifacts.append(artifact)

    return case, artifacts
