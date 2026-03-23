"""OpenFOAM Case Generator Service - Step 5 orchestration with modular writers."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import shutil
from typing import Optional, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, CaseStatus
from core.domain.models import Case
from core.persistence import get_governance
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger

from services.case_planner.schemas import (
    BoundaryMappingEntry,
    BoundaryMappingReport,
    BoundaryRole,
    CaseGenerationReport,
    CaseGenerationSummary,
    CasePlan,
    FieldType,
    SolverReadiness as PlannerSolverReadiness,
    WriterRecord,
)
from services.foam_case_generator.schemas import (
    CaseGenerationConfig,
    CaseGenerationResult,
    DirectoryWriteResult,
    FileWriteResult,
    SolverReadiness,
    WriteStatus,
    CaseWriteContext,
)
from services.foam_case_generator.writers.fields import FieldsWriter
from services.foam_case_generator.writers.transport import TransportPropertiesWriter
from services.foam_case_generator.writers.turbulence import TurbulencePropertiesWriter
from services.foam_case_generator.writers.fv_schemes import FvSchemesWriter
from services.foam_case_generator.writers.fv_solution import FvSolutionWriter
from services.foam_case_generator.writers.control_dict import ControlDictWriter
from adapters.openfoam import CaseStructure

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


class FoamCaseGeneratorService:
    def __init__(
        self,
        config: CaseGenerationConfig | None = None,
        db: Optional[Session] = None,
    ) -> None:
        self.config = config or CaseGenerationConfig()
        self.db = db

    def generate_case(
        self,
        case_id: int,
        case_plan_path: str,
        mesh_readiness_path: str,
        patch_map_path: str,
        output_dir: str,
        db: Session,
    ) -> CaseGenerationResult:
        """
        Generate OpenFOAM case directory using modular writers.

        Delegates to specialized writers for each directory:
        - 0/ directory: FieldsWriter (U, p, k, epsilon, nut)
        - constant/ directory: TransportWriter, TurbulenceWriter
        - system/ directory: ControlDict, FvSchemes, FvSolution

        Args:
            case_id: Case ID
            case_plan_path: Path to case plan JSON
            mesh_readiness_path: Path to mesh readiness JSON
            patch_map_path: Path to patch map JSON
            output_dir: Output directory for generated case
            db: Database session for governance
        """
        # Initialize governance
        gov = get_governance(db, "foam_case_generator")

        # Get case
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        started_at = datetime.utcnow()

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting OpenFOAM case generation",
            metadata={
                "case_plan_path": case_plan_path,
                "output_dir": output_dir,
            },
        )

        try:
            case_plan = self._load_case_plan(case_plan_path)
            mesh_readiness = self._load_mesh_readiness(mesh_readiness_path)
            patch_map = self._load_json(patch_map_path)

            case_dir = Path(output_dir) / f"case_{case_plan.case_id}"
            if case_dir.exists() and self.config.overwrite_existing:
                shutil.rmtree(case_dir)

            # Create case structure using adapter
            case_structure = CaseStructure(
                case_id=case_plan.case_id,
                base_path=Path(output_dir),
            )
            case_structure.create_directories()
            case_dir = case_structure.get_case_directory()

            # Create unified context for all writers
            ctx = self._create_write_context(
                case_dir=case_dir,
                case_plan=case_plan,
                mesh_readiness=mesh_readiness,
                patch_map=patch_map,
            )

            results: dict[str, DirectoryWriteResult] = {}
            writer_records: list[WriterRecord] = []
            warnings: list[str] = []
            errors: list[str] = []

            # Delegate to modular writers
            results["0"] = self._write_zero_directory_with_writer(ctx, writer_records)
            results["constant"] = self._write_constant_directory_with_writer(ctx, mesh_readiness, writer_records)
            results["system"] = self._write_system_directory_with_writer(ctx, writer_records)

            boundary_mapping = self.build_boundary_mapping_report(case_plan, patch_map)
            solver_readiness = self.build_solver_readiness(case_plan, case_dir, patch_map)
            if solver_readiness.configuration_warnings:
                warnings.extend(solver_readiness.configuration_warnings)
            if solver_readiness.mesh_compatibility_issues:
                errors.extend(solver_readiness.mesh_compatibility_issues)

            finished_at = datetime.utcnow()
            total_files = sum(item.total_files for item in results.values())
            successful = sum(item.successful for item in results.values())
            failed = sum(item.failed for item in results.values())
            status = WriteStatus.SUCCESS if failed == 0 else WriteStatus.FAILED

            generation_report = self.build_generation_report(
                case_plan=case_plan,
                case_dir=case_dir,
                writer_records=writer_records,
                solver_readiness=solver_readiness,
                started_at=started_at,
                finished_at=finished_at,
            )

            result = CaseGenerationResult(
                case_id=case_plan.case_id,
                case_directory=str(case_dir),
                status=status,
                directories=results,
                total_files_written=total_files,
                successful_files=successful,
                failed_files=failed,
                warnings=warnings,
                errors=errors,
                generation_duration_seconds=(finished_at - started_at).total_seconds(),
                metadata={
                    "solver": case_plan.solver.value,
                    "case_type": case_plan.case_type.value,
                    "solver_ready": solver_readiness.solver_ready,
                    "can_run_with_warnings": solver_readiness.can_run_with_warnings,
                    "boundary_mapping_report": boundary_mapping.model_dump(mode="json"),
                    "case_generation_report": generation_report.model_dump(mode="json"),
                    "solver_readiness_report": solver_readiness.model_dump(mode="json"),
                },
            )

            # Emit completion event with artifacts
            if status == WriteStatus.SUCCESS:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Case generation completed: {total_files} files written",
                    artifacts=[
                        {
                            "artifact_type": ArtifactType.CASE_GENERATION_REPORT,
                            "content": generation_report,
                            "relative_path": "artifacts/case_generation/case_generation_report.json",
                            "metadata": {"solver": case_plan.solver.value},
                        },
                        {
                            "artifact_type": ArtifactType.BOUNDARY_MAPPING_REPORT,
                            "content": boundary_mapping,
                            "relative_path": "artifacts/case_generation/boundary_mapping.json",
                        },
                        {
                            "artifact_type": ArtifactType.SOLVER_READINESS,
                            "content": solver_readiness,
                            "relative_path": "artifacts/case_generation/solver_readiness.json",
                        },
                    ],
                    metadata={
                        "total_files": total_files,
                        "solver_ready": solver_readiness.solver_ready,
                        "solver": case_plan.solver.value,
                    },
                )

                # Update case status
                case.set_status(CaseStatus.GENERATED)
                db.add(case)
                db.commit()
            else:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Case generation failed: {failed} files failed",
                    metadata={
                        "total_files": total_files,
                        "failed_files": failed,
                        "errors": errors,
                    },
                )

            return result

        except Exception as e:
            logger.error(f"Case generation failed for case {case_id}: {e}")
            gov.emit_failed(
                case_id=case_id,
                message=f"Case generation failed: {str(e)}",
                error=e,
                metadata={"case_plan_path": case_plan_path},
            )
            raise

    def _create_write_context(
        self,
        case_dir: Path,
        case_plan: CasePlan,
        mesh_readiness: dict,
        patch_map: dict,
    ) -> CaseWriteContext:
        """Create unified context for all writers."""
        return CaseWriteContext(
            case_id=case_plan.case_id,
            case_directory=case_dir,
            case_plan=case_plan.model_dump(mode="json"),
            mesh_readiness=mesh_readiness,
            patch_map=patch_map,
            write_options={"overwrite_existing": self.config.overwrite_existing},
        )

    def _write_zero_directory_with_writer(
        self,
        ctx: CaseWriteContext,
        writer_records: list[WriterRecord],
    ) -> DirectoryWriteResult:
        """Write 0/ directory using FieldsWriter."""
        writer = FieldsWriter()
        result = writer.write_directory(ctx)

        # Record writer activity
        for file_result in result.file_results:
            writer_records.append(
                WriterRecord(
                    writer_name="FieldsWriter",
                    file_written=file_result.file_path,
                    success=file_result.status == WriteStatus.SUCCESS,
                    message=f"Generated {file_result.file_path}",
                )
            )

        return result

    def _write_constant_directory_with_writer(
        self,
        ctx: CaseWriteContext,
        mesh_readiness: dict,
        writer_records: list[WriterRecord],
    ) -> DirectoryWriteResult:
        """Write constant/ directory using modular writers."""
        file_results = []

        # Transport properties
        transport_writer = TransportPropertiesWriter()
        transport_result = transport_writer.write_directory(ctx)
        file_results.extend(transport_result.file_results)

        # Turbulence properties
        turbulence_writer = TurbulencePropertiesWriter()
        turbulence_result = turbulence_writer.write_directory(ctx)
        file_results.extend(turbulence_result.file_results)

        # Copy mesh to constant/polyMesh/ (NOT mesh_input!)
        mesh_result = self._copy_mesh_to_polymesh(ctx, mesh_readiness)
        if mesh_result:
            file_results.append(mesh_result)

        # Record writer activity
        for file_result in file_results:
            writer_records.append(
                WriterRecord(
                    writer_name="ConstantWriter",
                    file_written=file_result.file_path,
                    success=file_result.status == WriteStatus.SUCCESS,
                    message=f"Generated {file_result.file_path}",
                )
            )

        return DirectoryWriteResult(
            directory="constant",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def _write_system_directory_with_writer(
        self,
        ctx: CaseWriteContext,
        writer_records: list[WriterRecord],
    ) -> DirectoryWriteResult:
        """Write system/ directory using modular writers."""
        file_results = []

        # controlDict
        control_writer = ControlDictWriter()
        control_result = control_writer.write_directory(ctx)
        file_results.extend(control_result.file_results)

        # fvSchemes
        schemes_writer = FvSchemesWriter()
        schemes_result = schemes_writer.write_directory(ctx)
        file_results.extend(schemes_result.file_results)

        # fvSolution
        solution_writer = FvSolutionWriter()
        solution_result = solution_writer.write_directory(ctx)
        file_results.extend(solution_result.file_results)

        # Record writer activity
        for file_result in file_results:
            writer_records.append(
                WriterRecord(
                    writer_name="SystemWriter",
                    file_written=file_result.file_path,
                    success=file_result.status == WriteStatus.SUCCESS,
                    message=f"Generated {file_result.file_path}",
                )
            )

        return DirectoryWriteResult(
            directory="system",
            file_results=file_results,
            total_files=len(file_results),
            successful=len([r for r in file_results if r.status == WriteStatus.SUCCESS]),
            failed=len([r for r in file_results if r.status == WriteStatus.FAILED]),
        )

    def _copy_mesh_to_polymesh(
        self,
        ctx: CaseWriteContext,
        mesh_readiness: dict,
    ) -> FileWriteResult | None:
        """
        Copy mesh files to constant/polyMesh/.

        OpenFOAM requires mesh files in constant/polyMesh/, NOT constant/mesh_input/.
        """
        mesh_source = mesh_readiness.get("raw_mesh_path")
        if not mesh_source or not Path(mesh_source).exists():
            return None

        # Use adapter to get polyMesh directory
        case_structure = CaseStructure(
            case_id=ctx.case_id,
            base_path=ctx.case_directory.parent,
        )
        polymesh_dir = case_structure.get_poly_mesh_directory()
        polymesh_dir.mkdir(parents=True, exist_ok=True)

        source_path = Path(mesh_source)
        dest_path = polymesh_dir / source_path.name

        try:
            shutil.copy(source_path, dest_path)
            return FileWriteResult(
                file_path=str(dest_path),
                status=WriteStatus.SUCCESS,
                content_preview=f"Mesh file copied from {mesh_source}",
                file_size_bytes=dest_path.stat().st_size,
            )
        except Exception as e:
            return FileWriteResult(
                file_path=str(dest_path),
                status=WriteStatus.FAILED,
                error_message=str(e),
            )

    @staticmethod
    def build_boundary_mapping_report(case_plan: CasePlan, patch_map: dict) -> BoundaryMappingReport:
        mappings: list[BoundaryMappingEntry] = []
        patch_by_name = {item.get("patch_name"): item for item in patch_map.get("patches", [])}
        for boundary in case_plan.boundary_conditions:
            patch = patch_by_name.get(boundary.patch_name, {})
            mappings.append(
                BoundaryMappingEntry(
                    source_patch=boundary.patch_name,
                    mapped_role=boundary.role,
                    field_bcs={boundary.field_name: boundary.bc_type},
                    assumptions=["Mapped mechanically from case_plan boundary_conditions"],
                    confidence=float(patch.get("confidence", boundary.confidence)),
                    warnings=boundary.unresolved_items,
                    unresolved_items=boundary.unresolved_items,
                )
            )
        return BoundaryMappingReport(
            case_id=case_plan.case_id,
            mappings=mappings,
            unmapped_patches=[p.get("patch_name") for p in patch_map.get("patches", []) if p.get("patch_name") not in {m.source_patch for m in mappings}],
            assumptions=["Boundary mapping report generated from Step 5 placeholder mapping"],
            warnings=[item for mapping in mappings for item in mapping.warnings],
        )

    @staticmethod
    def build_solver_readiness(case_plan: CasePlan, case_dir: Path, patch_map: dict) -> SolverReadiness:
        missing_required_files: list[str] = []
        required_files = [
            case_dir / "0" / "U",
            case_dir / "0" / "p",
            case_dir / "constant" / "transportProperties",
            case_dir / "system" / "controlDict",
            case_dir / "system" / "fvSchemes",
            case_dir / "system" / "fvSolution",
        ]
        for path in required_files:
            if not path.exists():
                missing_required_files.append(str(path.relative_to(case_dir)))

        patch_names = {item.get("patch_name") for item in patch_map.get("patches", [])}
        missing_boundary_conditions = [bc.patch_name for bc in case_plan.boundary_conditions if bc.patch_name not in patch_names]
        missing_field_files: list[str] = []
        configuration_warnings = list(case_plan.warnings)
        mesh_compatibility_issues: list[str] = []
        if missing_required_files:
            mesh_compatibility_issues.append("Required OpenFOAM files are missing")
        solver_ready = not missing_required_files and not missing_boundary_conditions
        can_run_with_warnings = solver_ready or not missing_required_files
        recommendation = "proceed_to_step6" if solver_ready else "review_case_generation_outputs"
        return SolverReadiness(
            solver_ready=solver_ready,
            missing_required_files=missing_required_files,
            missing_boundary_conditions=missing_boundary_conditions,
            missing_field_files=missing_field_files,
            configuration_warnings=configuration_warnings,
            mesh_compatibility_issues=mesh_compatibility_issues,
            can_run_with_warnings=can_run_with_warnings,
            recommendation=recommendation,
        )

    @staticmethod
    def build_generation_report(
        *,
        case_plan: CasePlan,
        case_dir: Path,
        writer_records: list[WriterRecord],
        solver_readiness: SolverReadiness,
        started_at: datetime,
        finished_at: datetime,
    ) -> CaseGenerationReport:
        summary = CaseGenerationSummary(
            success=solver_readiness.can_run_with_warnings,
            blocking_reason=None if solver_readiness.can_run_with_warnings else "Solver readiness check failed",
            files_generated=[record.file_written for record in writer_records if record.success],
            unresolved_boundary_items=[item for bc in case_plan.boundary_conditions for item in bc.unresolved_items],
            solver_readiness_result=solver_readiness.solver_ready,
        )
        return CaseGenerationReport(
            case_id=case_plan.case_id,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            case_plan_path=case_plan.metadata.get("case_plan_path", ""),
            generated_case_path=str(case_dir),
            summary=summary,
            boundary_mapping_report_path=case_plan.metadata.get("boundary_mapping_report_path", ""),
            solver_readiness_path=case_plan.metadata.get("solver_readiness_path", ""),
            writer_records=writer_records,
            metadata={"solver": case_plan.solver.value, "case_type": case_plan.case_type.value},
        )

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        from services.case_planner.service import CasePlannerService

        return CasePlannerService.get_report_paths(project_id, case_id)

    @classmethod
    def load_generation_report(cls, project_id: int, case_id: int) -> CaseGenerationReport:
        path = cls.get_report_paths(project_id, case_id)["case_generation_report"]
        return CaseGenerationReport.model_validate_json(path.read_text(encoding="utf-8"))

    @staticmethod
    def _load_json(path: str) -> dict:
        return json.loads(Path(path).read_text(encoding="utf-8"))

    @classmethod
    def _load_case_plan(cls, path: str) -> CasePlan:
        return CasePlan.model_validate_json(Path(path).read_text(encoding="utf-8"))

    @classmethod
    def _load_mesh_readiness(cls, path: str) -> dict:
        payload = cls._load_json(path)
        if "summary" in payload and "readiness" in payload["summary"]:
            return {
                **payload["summary"]["readiness"],
                "raw_mesh_path": payload.get("raw_mesh_path", ""),
            }
        return payload
