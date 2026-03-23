"""Solver Readiness Evaluator - Assesses if case is ready to run"""

from typing import Dict, Any, List, Optional, Set, Tuple
from pathlib import Path
from datetime import datetime
import json

from ...schemas import (
    SolverReadiness,
    BoundaryMappingReport,
    CaseGenerationReport,
    CaseGenerationSummary,
    WriterRecord,
)


class SolverReadinessEvaluator:
    """
    Evaluates whether a generated OpenFOAM case is ready to run.

    Checks for:
    - Required directory structure (0/, constant/, system/)
    - Required field files (U, p, k, epsilon, nut)
    - Required configuration files
    - Mesh files present
    - Boundary condition completeness
    - Configuration consistency

    v1 scope:
    - simpleFoam cases only
    - kEpsilon turbulence model
    - Basic validation

    v1 limitations:
    - Does not validate mesh quality
    - Does not check for solver compatibility
    - Does not validate physics parameters
    """

    # Required files for v1
    REQUIRED_FIELD_FILES = {
        "simpleFoam": {"U", "p", "k", "epsilon", "nut"},
        "pimpleFoam": {"U", "p", "k", "epsilon", "nut"},  # Reserved
    }

    # Required constant/ directory files
    REQUIRED_CONSTANT_FILES = {
        "transportProperties",
        "turbulenceProperties",
    }

    # Required system/ directory files
    REQUIRED_SYSTEM_FILES = {
        "controlDict",
        "fvSchemes",
        "fvSolution",
    }

    # Required mesh files (in constant/polyMesh/)
    REQUIRED_MESH_FILES = {
        "points",
        "faces",
        "owner",
        "neighbour",
        "boundary",
    }

    def __init__(self):
        self.validation_rules = self._get_validation_rules()

    def evaluate_readiness(
        self,
        case_directory: Path,
        case_plan: Dict[str, Any],
        patch_map: Dict[str, Any],
        verbose: bool = False,
    ) -> SolverReadiness:
        """
        Evaluate complete solver readiness for a case.

        Args:
            case_directory: Path to generated case directory
            case_plan: Case plan dictionary
            patch_map: Patch map from Step 4
            verbose: Enable verbose output

        Returns:
            SolverReadiness assessment
        """
        missing_files = []
        missing_bcs = []
        missing_field_files = []
        config_warnings = []
        mesh_issues = []

        # 1. Check directory structure
        dir_check = self._check_directory_structure(case_directory)
        if not dir_check["valid"]:
            missing_files.extend(dir_check["missing"])

        # 2. Check field files
        field_check = self._check_field_files(case_directory, case_plan)
        missing_field_files = field_check["missing"]

        # 3. Check constant/ files
        constant_check = self._check_constant_files(case_directory)
        missing_files.extend(constant_check["missing"])

        # 4. Check system/ files
        system_check = self._check_system_files(case_directory)
        missing_files.extend(system_check["missing"])

        # 5. Check mesh files
        mesh_check = self._check_mesh_files(case_directory)
        mesh_issues = mesh_check["issues"]

        # 6. Check boundary conditions
        bc_check = self._check_boundary_completeness(case_plan, patch_map)
        missing_bcs = bc_check["missing"]

        # 7. Check configuration consistency
        config_warnings = self._check_configuration(case_plan)

        # Determine overall readiness
        solver_ready = (
            len(missing_files) == 0 and
            len(missing_field_files) == 0 and
            len(mesh_issues) == 0
        )

        can_run_with_warnings = (
            len(missing_files) == 0 and
            len(mesh_issues) == 0 and
            len(missing_field_files) <= 1  # Allow one missing field file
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
            blocking_reasons=self._get_blocking_reasons(
                missing_files, missing_field_files, mesh_issues
            ),
            warnings=config_warnings,
            missing_inputs=self._format_missing_inputs(
                missing_files, missing_field_files, mesh_issues
            ),
            unresolved_boundary_items=missing_bcs,
            required_manual_inputs=self._get_manual_inputs(case_plan),
            recommended_next_step=self._get_next_step(solver_ready, can_run_with_warnings),
        )

    def _check_directory_structure(self, case_dir: Path) -> Dict[str, Any]:
        """Check required directories exist"""
        required_dirs = {"0", "constant", "system"}
        missing = []

        for dir_name in required_dirs:
            if not (case_dir / dir_name).exists():
                missing.append(f"{dir_name}/")

        return {"valid": len(missing) == 0, "missing": missing}

    def _check_field_files(
        self,
        case_dir: Path,
        case_plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Check required field files exist"""
        solver = case_plan.get("solver", "simpleFoam")
        turbulence = case_plan.get("turbulence_model", "kEpsilon")

        required = self._get_required_fields(solver, turbulence)
        zero_dir = case_dir / "0"

        missing = []
        if zero_dir.exists():
            for field in required:
                if not (zero_dir / field).exists():
                    missing.append(f"0/{field}")
        else:
            missing = [f"0/{f}" for f in required]

        return {"missing": missing}

    def _check_constant_files(self, case_dir: Path) -> Dict[str, Any]:
        """Check constant/ directory files"""
        constant_dir = case_dir / "constant"
        missing = []

        if constant_dir.exists():
            for filename in self.REQUIRED_CONSTANT_FILES:
                if not (constant_dir / filename).exists():
                    missing.append(f"constant/{filename}")
        else:
            missing = [f"constant/{f}" for f in self.REQUIRED_CONSTANT_FILES]

        return {"missing": missing}

    def _check_system_files(self, case_dir: Path) -> Dict[str, Any]:
        """Check system/ directory files"""
        system_dir = case_dir / "system"
        missing = []

        if system_dir.exists():
            for filename in self.REQUIRED_SYSTEM_FILES:
                if not (system_dir / filename).exists():
                    missing.append(f"system/{filename}")
        else:
            missing = [f"system/{f}" for f in self.REQUIRED_SYSTEM_FILES]

        return {"missing": missing}

    def _check_mesh_files(self, case_dir: Path) -> Dict[str, Any]:
        """Check mesh files in constant/polyMesh/"""
        poly_mesh_dir = case_dir / "constant" / "polyMesh"
        issues = []

        if not poly_mesh_dir.exists():
            issues.append("constant/polyMesh directory missing")
        else:
            for mesh_file in self.REQUIRED_MESH_FILES:
                if not (poly_mesh_dir / mesh_file).exists():
                    issues.append(f"constant/polyMesh/{mesh_file} missing")

        return {"issues": issues}

    def _check_boundary_completeness(
        self,
        case_plan: Dict[str, Any],
        patch_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Check boundary condition completeness"""
        missing = []

        # Get patches from patch_map
        patches = patch_map.get("patches", [])
        patch_names = {p.get("patch_name") for p in patches}

        # Get BCs from case_plan
        boundary_conditions = case_plan.get("boundary_conditions", [])
        bc_patches = {bc.get("patch_name") for bc in boundary_conditions}

        # Find patches without BCs
        for patch_name in patch_names:
            if patch_name not in bc_patches:
                missing.append(f"No BC for patch: {patch_name}")

        # Check for unresolved items
        for bc in boundary_conditions:
            if bc.get("unresolved_items"):
                for item in bc["unresolved_items"]:
                    missing.append(f"Unresolved: {bc.get('patch_name')} - {item}")

        return {"missing": missing}

    def _check_configuration(self, case_plan: Dict[str, Any]) -> List[str]:
        """Check configuration consistency"""
        warnings = []

        solver = case_plan.get("solver", "")
        turbulence = case_plan.get("turbulence_model", "")
        temporal = case_plan.get("temporal_mode", "")

        # Check v1 limitations
        if solver == "pimpleFoam":
            warnings.append("pimpleFoam is reserved in v1 - using simpleFoam defaults")

        if temporal == "transient":
            warnings.append("Transient mode is reserved in v1")

        if turbulence not in ["kEpsilon"]:
            warnings.append(f"{turbulence} turbulence model may have limited support in v1")

        # Check physical properties
        physical = case_plan.get("physical_properties", {})
        if not physical.get("kinematic_viscosity"):
            warnings.append("Missing kinematic viscosity - using default")

        return warnings

    def _get_required_fields(self, solver: str, turbulence: str) -> Set[str]:
        """Get required field files for solver/turbulence combination"""
        fields = {"U", "p"}  # Always required

        if turbulence == "kEpsilon":
            fields.update({"k", "epsilon", "nut"})
        elif turbulence == "kOmegaSST":
            fields.update({"k", "omega", "nut"})  # omega reserved
        elif turbulence == "SpalartAllmaras":
            fields.update({"nuTilda", "nut"})  # nuTilda reserved

        return fields

    def _get_blocking_reasons(
        self,
        missing_files: List[str],
        missing_field_files: List[str],
        mesh_issues: List[str],
    ) -> List[str]:
        """Get blocking reasons for solver execution"""
        reasons = []

        if mesh_issues:
            reasons.append("Mesh files missing or incomplete")
        if missing_field_files:
            reasons.append(f"Missing field files: {', '.join(missing_field_files[:3])}")
        if any(f.startswith("constant/") or f.startswith("system/") for f in missing_files):
            reasons.append("Missing required configuration files")

        return reasons

    def _format_missing_inputs(
        self,
        missing_files: List[str],
        missing_field_files: List[str],
        mesh_issues: List[str],
    ) -> List[str]:
        """Format missing inputs list"""
        return list(set(missing_files + missing_field_files + mesh_issues))

    def _get_manual_inputs(self, case_plan: Dict[str, Any]) -> List[str]:
        """Get list of inputs requiring manual specification"""
        manual = []

        # Check for unresolved boundary items
        for bc in case_plan.get("boundary_conditions", []):
            if bc.get("unresolved_items"):
                manual.append(f"Boundary value for {bc.get('patch_name')}")

        return manual

    def _get_next_step(self, solver_ready: bool, can_run_with_warnings: bool) -> str:
        """Get recommended next step"""
        if solver_ready:
            return "Case is ready to run. Execute solver."
        elif can_run_with_warnings:
            return "Review warnings and provide missing boundary values, then run."
        else:
            return "Fix blocking issues before attempting to run."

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
                    "Case is ready to run with minor warnings. "
                    "Review configuration warnings before execution."
                )
            return "Case is ready to run."

        if can_run_with_warnings:
            return (
                f"Case can run after addressing {len(missing_field_files)} missing field(s). "
                "Provide boundary values for unresolved patches."
            )

        if mesh_issues:
            return (
                f"Mesh issues detected: {mesh_issues[0]}. "
                "Ensure mesh was properly generated in Step 4."
            )

        if missing_files:
            return (
                f"Missing {len(missing_files)} required file(s). "
                "Re-run case generation."
            )

        return "Case has unresolved issues preventing execution."

    def _get_validation_rules(self) -> Dict[str, Any]:
        """Get validation rules for v1"""
        return {
            "min_mesh_quality": 0.1,
            "max_non_orthogonality": 70.0,
            "require_inlet": True,
            "require_outlet": True,
        }


class CaseGenerationEvaluator:
    """
    Evaluates the results of case generation.

    Provides:
    - Generation summary
    - File write results
    - Success/failure status
    """

    def evaluate_generation_result(
        self,
        generation_result: Dict[str, Any],
        case_plan: Dict[str, Any],
        started_at: datetime,
        finished_at: datetime,
    ) -> CaseGenerationReport:
        """
        Evaluate and create a generation report.

        Args:
            generation_result: Result from FoamCaseGeneratorService
            case_plan: The case plan used
            started_at: Generation start time
            finished_at: Generation end time

        Returns:
            CaseGenerationReport
        """
        duration = (finished_at - started_at).total_seconds()

        # Create summary
        summary = CaseGenerationSummary(
            success=generation_result.get("status") == "success",
            blocking_reason=self._get_blocking_reason(generation_result),
            files_generated=generation_result.get("total_files_written", []),
            unresolved_boundary_items=self._get_unresolved_items(generation_result),
            solver_readiness_result=generation_result.get("solver_ready", False),
        )

        # Create writer records
        writer_records = self._create_writer_records(generation_result)

        # Get artifact paths
        case_dir = generation_result.get("case_directory", "")

        return CaseGenerationReport(
            case_id=case_plan.get("case_id", 0),
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration,
            case_plan_path=case_plan.get("metadata", {}).get("case_plan_path", ""),
            generated_case_path=case_dir,
            summary=summary,
            boundary_mapping_report_path=case_plan.get("metadata", {}).get("boundary_mapping_path", ""),
            solver_readiness_path=case_plan.get("metadata", {}).get("solver_readiness_path", ""),
            writer_records=writer_records,
            metadata={
                "solver": case_plan.get("solver"),
                "case_type": case_plan.get("case_type"),
                "turbulence_model": case_plan.get("turbulence_model"),
            },
        )

    def _get_blocking_reason(self, result: Dict[str, Any]) -> Optional[str]:
        """Get blocking reason from generation result"""
        if result.get("status") != "success":
            errors = result.get("errors", [])
            if errors:
                return errors[0]
        return None

    def _get_unresolved_items(self, result: Dict[str, Any]) -> List[str]:
        """Get unresolved boundary items"""
        warnings = result.get("warnings", [])
        unresolved = [w for w in warnings if "unresolved" in w.lower()]
        return unresolved

    def _create_writer_records(self, result: Dict[str, Any]) -> List[WriterRecord]:
        """Create writer records from generation result"""
        records = []

        directories = result.get("directories", {})
        for dir_name, dir_result in directories.items():
            for file_result in dir_result.get("file_results", []):
                records.append(WriterRecord(
                    writer_name=f"{dir_name}_writer",
                    file_written=file_result.get("file_path", ""),
                    success=file_result.get("status") == "success",
                    message=file_result.get("error_message", "OK"),
                    parameters={},
                    warnings=[],
                ))

        return records
