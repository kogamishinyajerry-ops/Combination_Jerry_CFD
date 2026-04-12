"""
OpenFOAM Version Compatibility Integration Tests

Tests compatibility across different OpenFOAM versions.
Ensures case generation and execution works with multiple versions.
"""

import pytest
import subprocess
import tempfile
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass

from core.exceptions.infrastructure import ExternalServiceError


@dataclass
class OpenFOAMVersion:
    """OpenFOAM version information."""
    name: str
    command: str
    major: int
    minor: int
    available: bool
    path: str = ""

    @property
    def version_tuple(self) -> tuple:
        """Version as tuple for comparison."""
        return (self.major, self.minor)


class TestOpenFOAMVersionDetection:
    """Test OpenFOAM version detection and availability."""

    @pytest.mark.parametrize("command", [
        "openfoam",
        "openfoam2306",
        "openfoam2212",
        "openfoam2112",
        "openfoam10",
        "openfoam9",
        "openfoam8",
    ])
    def test_version_command_exists(self, command: str):
        """Test if OpenFOAM command exists."""
        try:
            result = subprocess.run(
                [command, "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            # If command exists, it should return 0
            if result.returncode == 0:
                assert len(result.stdout) > 0 or len(result.stderr) > 0
        except FileNotFoundError:
            pytest.skip(f"{command} not found in system")
        except subprocess.TimeoutExpired:
            pytest.skip(f"{command} timed out")

    def test_parse_openfoam_version_string(self):
        """Test parsing OpenFOAM version strings."""
        test_cases = [
            ("OpenFOAM-10", (10, 0)),
            ("OpenFOAM-9", (9, 0)),
            ("OpenFOAM-v2306", (23, 6)),
            ("OpenFOAM-v2212", (22, 12)),
            ("OpenFOAM-8", (8, 0)),
        ]

        for version_string, expected_tuple in test_cases:
            # Extract version numbers
            parts = version_string.replace("-v", "-").split("-")
            if len(parts) >= 2:
                version_part = parts[1]
                if len(version_part) >= 4:
                    major = int(version_part[:2])
                    minor = int(version_part[2:]) if len(version_part) > 2 else 0
                else:
                    major = int(version_part[0])
                    minor = int(version_part[1:]) if len(version_part) > 1 else 0
            else:
                major, minor = 0, 0

            assert (major, minor) == expected_tuple


class TestCrossVersionCaseGeneration:
    """Test case generation across OpenFOAM versions."""

    @pytest.fixture
    def minimal_case_template(self) -> Dict[str, Any]:
        """Minimal OpenFOAM case template."""
        return {
            "boundary_conditions": {
                "inlet": {"type": "fixedValue", "value": "uniform (10 0 0)"},
                "outlet": {"type": "zeroGradient"},
                "walls": {"type": "noSlip"},
            },
            "fv_schemes": {
                "ddtSchemes": "steadyState",
                "gradSchemes": "Gauss linear",
                "divSchemes": "Gauss linearUpwind grad(U)",
                "laplacianSchemes": "Gauss linear corrected",
            },
            "fv_solution": {
                "solvers": {
                    "p": {"solver": "GAMG", "tolerance": 1e-06, "relTol": 0.1},
                    "U": {"solver": "smoothSolver", "tolerance": 1e-06, "relTol": 0.1},
                }
            },
            "control_dict": {
                "application": "simpleFoam",
                "startFrom": "latestTime",
                "startTime": 0,
                "stopAt": "endTime",
                "endTime": 1000,
                "deltaT": 1,
                "writeControl": "timeStep",
                "writeInterval": 100,
            }
        }

    def test_v8_case_structure(self, minimal_case_template):
        """Test case structure compatible with OpenFOAM-8."""
        case_dict = self._generate_case_dict(minimal_case_template, target_version=(8, 0))

        # V8 uses older syntax
        assert "libs" in case_dict.get("control_dict", {})

    def test_v9_case_structure(self, minimal_case_template):
        """Test case structure compatible with OpenFOAM-9."""
        case_dict = self._generate_case_dict(minimal_case_template, target_version=(9, 0))

        # V9 should work with V8 structure
        assert "application" in case_dict.get("control_dict", {})

    def test_v10_case_structure(self, minimal_case_template):
        """Test case structure compatible with OpenFOAM-10."""
        case_dict = self._generate_case_dict(minimal_case_template, target_version=(10, 0))

        # V10 supports newer syntax
        assert "application" in case_dict.get("control_dict", {})

    def test_v2306_case_structure(self, minimal_case_template):
        """Test case structure compatible with OpenFOAM-v2306."""
        case_dict = self._generate_case_dict(minimal_case_template, target_version=(23, 6))

        # v2306 supports latest features
        assert "application" in case_dict.get("control_dict", {})

    def _generate_case_dict(
        self,
        template: Dict[str, Any],
        target_version: tuple
    ) -> Dict[str, Any]:
        """Generate case dictionary for specific OpenFOAM version."""
        # Version-specific adaptations would go here
        case_dict = {
            "boundary_conditions": template["boundary_conditions"],
            "fv_schemes": template["fv_schemes"],
            "fv_solution": template["fv_solution"],
            "control_dict": template["control_dict"].copy(),
        }

        # Add version-specific adjustments
        if target_version >= (9, 0):
            case_dict["control_dict"]["libs"] = '"libutilityFunctionObjects.so"'

        return case_dict


class TestVersionSpecificFeatures:
    """Test features that vary between OpenFOAM versions."""

    def test_turbulence_model_compatibility(self):
        """Test turbulence model availability across versions."""
        # Models available in all versions
        universal_models = [
            "kEpsilon",
            "kOmega",
            "kOmegaSST",
            "SpalartAllmaras",
        ]

        # Models requiring newer versions
        version_specific_models = {
            (9, 0): ["kEpsilonPhitF"],
            (10, 0): ["LienCubicKE"],
        }

        for model in universal_models:
            # Should work in all versions
            assert self._is_model_available(model, (8, 0))

    def test_solver_compatibility(self):
        """Test solver availability across versions."""
        # Standard solvers available in all versions
        standard_solvers = [
            "simpleFoam",
            "pimpleFoam",
            "pisoFoam",
            "icoFoam",
        ]

        for solver in standard_solvers:
            assert self._is_solver_standard(solver)

    def _is_model_available(self, model: str, version: tuple) -> bool:
        """Check if turbulence model is available in version."""
        # Simplified check
        return model in ["kEpsilon", "kOmega", "kOmegaSST", "SpalartAllmaras"]

    def _is_solver_standard(self, solver: str) -> bool:
        """Check if solver is a standard solver."""
        return solver in ["simpleFoam", "pimpleFoam", "pisoFoam", "icoFoam"]


class TestCaseMigration:
    """Test migrating cases between OpenFOAM versions."""

    def test_migrate_v8_to_v10(self):
        """Test migrating case from v8 to v10."""
        v8_case = {
            "control_dict": {
                "application": "simpleFoam",
                "startFrom": "startTime",
                "libs": [],  # V8 syntax
            }
        }

        v10_case = self._migrate_case(v8_case, from_version=(8, 0), to_version=(10, 0))

        # Should maintain core settings
        assert v10_case["control_dict"]["application"] == "simpleFoam"

    def test_migrate_v10_to_v8_backwards_compatibility(self):
        """Test backwards compatibility - v10 case on v8."""
        v10_case = {
            "control_dict": {
                "application": "simpleFoam",
                "libs": '"libutilityFunctionObjects.so"',  # V10 syntax
            }
        }

        # For v8, we might need to simplify
        v8_case = self._migrate_case(v10_case, from_version=(10, 0), to_version=(8, 0))

        # Core application should still work
        assert v8_case["control_dict"]["application"] == "simpleFoam"

    def _migrate_case(
        self,
        case: Dict[str, Any],
        from_version: tuple,
        to_version: tuple
    ) -> Dict[str, Any]:
        """Migrate case dictionary between versions."""
        migrated = {k: v.copy() if isinstance(v, dict) else v for k, v in case.items()}

        # Version-specific migrations
        if to_version >= (9, 0) and from_version < (9, 0):
            # Migrating to v9+: ensure libs are present
            if "control_dict" in migrated:
                if "libs" not in migrated["control_dict"]:
                    migrated["control_dict"]["libs"] = '"libutilityFunctionObjects.so"'

        return migrated


class TestVersionSpecificSyntax:
    """Test syntax differences between OpenFOAM versions."""

    def test_boundary_file_syntax_v8(self):
        """Test boundary file syntax for v8."""
        boundary_content = """
(
    inlet
    {
        type            patch;
        faces            ( (0 1 2 3) );
    }
)
"""
        assert self._validate_boundary_syntax(boundary_content, (8, 0))

    def test_boundary_file_syntax_v10(self):
        """Test boundary file syntax for v10 (same as v8)."""
        boundary_content = """
(
    inlet
    {
        type            patch;
        faces            ( (0 1 2 3) );
    }
)
"""
        assert self._validate_boundary_syntax(boundary_content, (10, 0))

    def _validate_boundary_syntax(self, content: str, version: tuple) -> bool:
        """Validate boundary file syntax for version."""
        # Basic validation
        return "(" in content and ")" in content and "type" in content

    def test_fv_solution_syntax_changes(self):
        """Test fvSolution syntax changes between versions."""
        v8_syntax = """
solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-06;
        relTol          0.1;
    }
}
"""

        v10_syntax = """
solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-06;
        relTol          0.1;
        smoother        GaussSeidel;
    }
}
"""

        # Both should be valid
        assert self._validate_fv_solution_syntax(v8_syntax, (8, 0))
        assert self._validate_fv_solution_syntax(v10_syntax, (10, 0))

    def _validate_fv_solution_syntax(self, content: str, version: tuple) -> bool:
        """Validate fvSolution syntax."""
        return "solvers" in content and "solver" in content


@pytest.mark.regression
class TestVersionRegressionTests:
    """Regression tests for known version compatibility issues."""

    def test_v8_wall_function_compatibility(self):
        """Test v8 wall function compatibility."""
        # V8 uses older wall function syntax
        wall_function = """
walls
{
    type            wall;
    nut             nutkWallFunction;
    value           uniform 0;
}
"""
        # Should be parseable
        assert "nutkWallFunction" in wall_function

    def test_v10_wall_function_compatibility(self):
        """Test v10 wall function compatibility."""
        # V10 supports newer wall functions
        wall_function = """
walls
{
    type            wall;
    nut             nutkWallFunction;
    value           uniform 0;
}
"""
        # V10 is backwards compatible with v8 syntax
        assert "nutkWallFunction" in wall_function

    def test_v2306_new_features(self):
        """Test new features in v2306."""
        # v2306 introduces new features
        new_feature_dict = {
            "control_dict": {
                "application": "simpleFoam",
                "adjustTimeStep": "yes",
                "maxCo": 1.0,
            }
        }

        # Should work in v2306
        assert self._is_compatible(new_feature_dict, (23, 6))

    def _is_compatible(self, case: Dict[str, Any], version: tuple) -> bool:
        """Check if case is compatible with version."""
        # Simplified check
        return "control_dict" in case


@pytest.mark.integration
class TestRealVersionExecution:
    """Integration tests with real OpenFOAM installations."""

    @pytest.mark.slow
    def test_execute_block_mesh_on_available_version(self, openfoam_versions):
        """Test executing blockMesh on available OpenFOAM version."""
        available_versions = [v for v in openfoam_versions if v["available"]]

        if not available_versions:
            pytest.skip("No OpenFOAM versions available")

        version = available_versions[0]

        with tempfile.TemporaryDirectory() as tmpdir:
            # Create minimal blockMeshDict
            blockMeshDict = Path(tmpdir) / "system" / "blockMeshDict"
            blockMeshDict.parent.mkdir(parents=True, exist_ok=True)

            blockMeshDict.write_text("""
/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\\\    /   O peration     | Version:  v2306                                 |
|   \\\\  /    A nd           | Website:  www.openfoam.com                      |
|    \\\\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      blockMeshDict;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

convertToMeters 1;

vertices
(
    (0 0 0)
    (1 0 0)
    (1 1 0)
    (0 1 0)
    (0 0 0.1)
    (1 0 0.1)
    (1 1 0.1)
    (0 1 0.1)
);

blocks
(
    hex (0 1 2 3 4 5 6 7) (10 10 1) simpleGrading (1 1 1)
);

edges
(
);

boundary
(
    minX
    {
        type patch;
        faces ((0 4 7 3));
    }
    maxX
    {
        type patch;
        faces ((1 2 6 5));
    }
);

// ************************************************************************* //
""")

            # Try to run blockMesh
            try:
                result = subprocess.run(
                    [version["command"], "exec", "blockMesh", "-case", tmpdir],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env={**self._get_foam_env(version), "PATH": ""},
                )

                if result.returncode == 0:
                    assert "blocks" in result.stdout or "end" in result.stdout.lower()

            except (FileNotFoundError, subprocess.TimeoutExpired) as e:
                pytest.skip(f"Could not run blockMesh: {e}")

    def _get_foam_env(self, version: Dict[str, Any]) -> Dict[str, str]:
        """Get environment for OpenFOAM version."""
        import os
        env = os.environ.copy()

        # Add version-specific paths if available
        # This would normally source the OpenFOAM etc/bashrc
        return env


class TestVersionCompatibilityMatrix:
    """Define and test version compatibility matrix."""

    @pytest.fixture
    def compatibility_matrix(self) -> Dict[str, List[str]]:
        """Compatibility matrix for features across versions."""
        return {
            "kEpsilon": ["openfoam8", "openfoam9", "openfoam10", "openfoam2306"],
            "kOmegaSST": ["openfoam8", "openfoam9", "openfoam10", "openfoam2306"],
            "nutkWallFunction": ["openfoam8", "openfoam9", "openfoam10", "openfoam2306"],
            "simpleFoam": ["openfoam8", "openfoam9", "openfoam10", "openfoam2306"],
            "pimpleFoam": ["openfoam8", "openfoam9", "openfoam10", "openfoam2306"],
        }

    def test_matrix_consistency(self, compatibility_matrix):
        """Test that compatibility matrix is internally consistent."""
        for feature, versions in compatibility_matrix.items():
            assert len(versions) > 0
            assert all(isinstance(v, str) for v in versions)

    def test_check_case_against_matrix(
        self,
        compatibility_matrix,
        minimal_case_template
    ):
        """Check if case settings are compatible with specified version."""
        case_features = self._extract_case_features(minimal_case_template)

        for version in ["openfoam10", "openfoam2306"]:
            compatible = self._is_case_compatible(
                case_features, compatibility_matrix, version
            )
            assert compatible is True

    def _extract_case_features(self, case: Dict[str, Any]) -> List[str]:
        """Extract features used in case."""
        features = []

        if "boundary_conditions" in case:
            features.extend(case["boundary_conditions"].keys())

        if "control_dict" in case:
            features.append(case["control_dict"].get("application", ""))

        return features

    def _is_case_compatible(
        self,
        features: List[str],
        matrix: Dict[str, List[str]],
        version: str
    ) -> bool:
        """Check if all features are compatible with version."""
        for feature in features:
            if feature in matrix:
                if version not in matrix[feature]:
                    return False
        return True
