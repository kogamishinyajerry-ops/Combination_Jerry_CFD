"""Solver Readiness Checker - Assesses if case is ready to run"""

from typing import Dict, Any, List, Optional, Set
from pathlib import Path

from ..schemas import SolverReadiness


class SolverReadinessChecker:
    """
    Assesses whether a generated OpenFOAM case is ready to run.

    Checks for:
    - Required directory structure
    - Required field files (U, p)
    - Required boundary conditions
    - Mesh files present
    - Configuration consistency
    """

    # Required files for v1
    REQUIRED_FIELD_FILES = {
        "simpleFoam": ["U", "p"],
        "pimpleFoam": ["U", "p"],
    }

    # Turbulence-specific field files
    TURBULENCE_FIELD_FILES = {
        "kEpsilon": ["k", "epsilon", "nut"],
        "kOmega": ["k", "omega", "nut"],
        "kOmegaSST": ["k", "omega", "nut"],
        "SpalartAllmaras": ["nuTilda", "nut"],
    }

    # Required constant/ directory files
    REQUIRED_CONSTANT_FILES = ["transportProperties", "turbulenceProperties"]

    # Required system/ directory files
    REQUIRED_SYSTEM_FILES = ["controlDict", "fvSchemes", "fvSolution"]

    # Required mesh files
    REQUIRED_MESH_FILES = ["points", "faces", "owner", "neighbour", "boundary"]

    def assess_readiness(
        self,
        case_dir: Path,
        case_plan: Dict[str, Any],
        patch_map: Dict[str, Any],
    ) -> SolverReadiness:
        """
        Assess solver readiness for a case.

        Args:
            case_dir: Path to generated case directory
            case_plan: Case plan dictionary
            patch_map: Patch map from Step 4

        Returns:
            SolverReadiness assessment
        """
        missing_files = []
        missing_bcs = []
        missing_field_files = []
        config_warnings = []
        mesh_issues = []

        solver = case_plan.get("solver", "simpleFoam")
        turbulence_model = case_plan.get("turbulence_model", "kEpsilon")

        # Check directory structure
        case_path = Path(case_dir)
        if not case_path.exists():
            return SolverReadiness(
                solver_ready=False,
                missing_required_files=[str(case_dir)],
                recommendation="Case directory does not exist",
            )

        # Check 0/ directory
        zero_dir = case_path / "0"
        if not zero_dir.exists():
            missing_files.append("0/")
        else:
            # Check required field files
            required_fields = self._get_required_fields(solver, turbulence_model)
            for field in required_fields:
                field_file = zero_dir / field
                if not field_file.exists():
                    missing_field_files.append(f"0/{field}")

        # Check constant/ directory
        constant_dir = case_path / "constant"
        if not constant_dir.exists():
            missing_files.append("constant/")
        else:
            # Check required constant files
            for filename in self.REQUIRED_CONSTANT_FILES:
                file_path = constant_dir / filename
                if not file_path.exists():
                    missing_files.append(f"constant/{filename}")

            # Check mesh
            poly_mesh_dir = constant_dir / "polyMesh"
            if not poly_mesh_dir.exists():
                mesh_issues.append("constant/polyMesh directory missing")
            else:
                for mesh_file in self.REQUIRED_MESH_FILES:
                    mesh_file_path = poly_mesh_dir / mesh_file
                    if not mesh_file_path.exists():
                        mesh_issues.append(f"constant/polyMesh/{mesh_file}")

        # Check system/ directory
        system_dir = case_path / "system"
        if not system_dir.exists():
            missing_files.append("system/")
        else:
            for filename in self.REQUIRED_SYSTEM_FILES:
                file_path = system_dir / filename
                if not file_path.exists():
                    missing_files.append(f"system/{filename}")

        # Check boundary conditions coverage
        boundary_conditions = case_plan.get("boundary_conditions", [])
        missing_bcs = self._check_boundary_coverage(boundary_conditions, patch_map)

        # Check configuration consistency
        config_warnings = self._check_configuration(case_plan)

        # Determine overall readiness
        solver_ready = (
            len(missing_files) == 0 and
            len(missing_field_files) == 0 and
            len(mesh_issues) == 0
        )

        can_run_with_warnings = (
            solver_ready or
            (len(missing_files) == 0 and len(mesh_issues) == 0 and len(missing_field_files) < 2)
        )

        # Generate recommendation
        recommendation = self._generate_recommendation(
            solver_ready=solver_ready,
            can_run_with_warnings=can_run_with_warnings,
            missing_files=missing_files,
            missing_field_files=missing_field_files,
            mesh_issues=mesh_issues,
            config_warnings=config_warnings,
        )

        return SolverReadiness(
            solver_ready=solver_ready,
            missing_required_files=missing_files,
            missing_boundary_conditions=missing_bcs,
            missing_field_files=missing_field_files,
            configuration_warnings=config_warnings,
            mesh_compatibility_issues=mesh_issues,
            can_run_with_warnings=can_run_with_warnings,
            recommendation=recommendation,
        )

    def _get_required_fields(self, solver: str, turbulence_model: str) -> Set[str]:
        """Get set of required field files for solver/turbulence combination"""
        fields = set(self.REQUIRED_FIELD_FILES.get(solver, ["U", "p"]))

        # Add turbulence fields
        turb_fields = self.TURBULENCE_FIELD_FILES.get(turbulence_model, ["k", "epsilon", "nut"])
        fields.update(turb_fields)

        return fields

    def _check_boundary_coverage(
        self,
        boundary_conditions: List[Dict[str, Any]],
        patch_map: Dict[str, Any],
    ) -> List[str]:
        """Check if all patches have boundary conditions"""
        missing = []

        # Get patches from patch_map
        patches = patch_map.get("patches", [])
        patch_names = {p.get("patch_name") for p in patches}

        # Get BC patch names
        bc_patches = {bc.get("patch_name") for bc in boundary_conditions}

        # Find patches without BCs
        for patch_name in patch_names:
            if patch_name not in bc_patches:
                missing.append(f"No BC defined for patch: {patch_name}")

        return missing

    def _check_configuration(self, case_plan: Dict[str, Any]) -> List[str]:
        """Check configuration consistency"""
        warnings = []

        solver = case_plan.get("solver", "")
        turbulence = case_plan.get("turbulence_model", "")
        temporal_mode = case_plan.get("temporal_mode", "")

        # Check v1 solver limitations
        if solver == "pimpleFoam":
            warnings.append("pimpleFoam is reserved in v1 - using simpleFoam defaults")

        if temporal_mode == "transient":
            warnings.append("Transient mode is reserved in v1")

        # Check turbulence model compatibility
        if turbulence == "kOmegaSST" and solver == "simpleFoam":
            warnings.append("kOmegaSST may have limited support in simpleFoam")

        # Check physical properties
        physical = case_plan.get("physical_properties", {})
        if not physical.get("kinematic_viscosity"):
            warnings.append("Missing kinematic viscosity in physical properties")

        return warnings

    def _generate_recommendation(
        self,
        solver_ready: bool,
        can_run_with_warnings: bool,
        missing_files: List[str],
        missing_field_files: List[str],
        mesh_issues: List[str],
        config_warnings: List[str],
    ) -> str:
        """Generate human-readable recommendation"""
        if solver_ready:
            if config_warnings:
                return (
                    "Case is ready to run with minor configuration warnings. "
                    "Review warnings before execution."
                )
            return "Case is ready to run."

        if can_run_with_warnings:
            return (
                f"Case can run with warnings. Missing: {', '.join(missing_field_files)}. "
                "Some fields will use default values."
            )

        if mesh_issues:
            return (
                f"Case cannot run - mesh files missing: {', '.join(mesh_issues[:3])}. "
                "Ensure mesh was properly copied from Step 4."
            )

        if missing_files:
            return (
                f"Case cannot run - required files missing: {', '.join(missing_files[:3])}. "
                "Re-run case generation."
            )

        return "Case cannot run - unknown issue. Review all errors."


class BoundaryReadinessReporter:
    """Reports on boundary condition readiness"""

    @staticmethod
    def generate_report(
        boundary_conditions: List[Dict[str, Any]],
        patch_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Generate a boundary condition readiness report.

        Returns:
            Dictionary with:
            - total_patches: Total number of patches
            - patches_with_bc: Number of patches with BCs
            - patches_without_bc: Number of patches without BCs
            - missing_bc_list: List of patches missing BCs
            - incomplete_bc_list: List of patches with incomplete BCs
        """
        patches = patch_map.get("patches", [])
        patch_names = {p.get("patch_name"): p for p in patches}

        bc_patches = {bc.get("patch_name"): bc for bc in boundary_conditions}

        patches_without_bc = []
        patches_with_incomplete_bc = []

        for patch_name, patch_data in patch_names.items():
            if patch_name not in bc_patches:
                patches_without_bc.append({
                    "patch_name": patch_name,
                    "patch_type": patch_data.get("patch_type", "unknown"),
                })
            else:
                bc = bc_patches[patch_name]
                if bc.get("unresolved_items"):
                    patches_with_incomplete_bc.append({
                        "patch_name": patch_name,
                        "unresolved_items": bc["unresolved_items"],
                    })

        return {
            "total_patches": len(patches),
            "patches_with_bc": len(bc_patches),
            "patches_without_bc": len(patches_without_bc),
            "missing_bc_list": patches_without_bc,
            "incomplete_bc_list": patches_with_incomplete_bc,
            "ready": len(patches_without_bc) == 0 and len(patches_with_incomplete_bc) == 0,
        }
