"""OpenFOAM Case Generator Service - Step 5 orchestration with modular writers."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import shutil
from typing import Any, Optional, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence import get_governance
from core.persistence.helpers import EventRecorder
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
from services.foam_case_generator.writers.block_mesh import BlockMeshDictWriter
from services.preflight.schemas import CaseManifestArtifact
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
        gov = get_governance(db, "foam_case_generator")
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        started_at = datetime.utcnow()
        report_paths = self.get_report_paths(case.project_id, case_id)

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

            generated_case_dir = Path(output_dir) / f"case_{case_plan.case_id}"
            if generated_case_dir.exists() and self.config.overwrite_existing:
                shutil.rmtree(generated_case_dir)

            case_structure = CaseStructure(
                case_id=case_plan.case_id,
                base_path=Path(output_dir),
            )
            case_structure.create_directories()
            generated_case_dir = case_structure.get_case_directory()

            ctx = self._create_write_context(
                case_dir=generated_case_dir,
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

            canonical_case_dir = self._canonicalize_case_directory(
                generated_case_dir=generated_case_dir,
                canonical_case_dir=report_paths["foam_case_dir"],
            )
            boundary_mapping = self.build_boundary_mapping_report(case_plan, patch_map)
            solver_readiness = self.build_solver_readiness(case_plan, canonical_case_dir, patch_map)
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
                case_dir=canonical_case_dir,
                writer_records=writer_records,
                solver_readiness=solver_readiness,
                started_at=started_at,
                finished_at=finished_at,
            )
            case_manifest = self.build_case_manifest(
                case_plan=case_plan,
                case_dir=canonical_case_dir,
                patch_map=patch_map,
            )

            self._write_model(report_paths["boundary_mapping_report"], boundary_mapping)
            self._write_model(report_paths["solver_readiness"], solver_readiness)
            self._write_model(report_paths["case_generation_report"], generation_report)
            self._write_model(report_paths["case_manifest"], case_manifest)

            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=ArtifactType.FOAM_CASE,
                file_path=canonical_case_dir,
                relative_path="artifacts/case_generation/openfoam_case",
                db=db,
                metadata={
                    "solver": case_plan.solver.value,
                    "case_type": case_plan.case_type.value,
                },
            )
            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=ArtifactType.BOUNDARY_MAPPING_REPORT,
                file_path=report_paths["boundary_mapping_report"],
                relative_path="artifacts/case_generation/boundary_mapping_report.json",
                db=db,
                metadata={"case_id": case_id},
            )
            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=ArtifactType.SOLVER_READINESS,
                file_path=report_paths["solver_readiness"],
                relative_path="artifacts/case_generation/solver_readiness.json",
                db=db,
                metadata={
                    "solver_ready": solver_readiness.solver_ready,
                    "can_run_with_warnings": solver_readiness.can_run_with_warnings,
                },
            )
            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=ArtifactType.CASE_GENERATION_REPORT,
                file_path=report_paths["case_generation_report"],
                relative_path="artifacts/case_generation/case_generation_report.json",
                db=db,
                metadata={
                    "solver_ready": solver_readiness.solver_ready,
                    "can_run_with_warnings": solver_readiness.can_run_with_warnings,
                },
            )
            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=ArtifactType.CASE_MANIFEST,
                file_path=report_paths["case_manifest"],
                relative_path="artifacts/case_generation/case_manifest.json",
                db=db,
                metadata={
                    "solver": case_manifest.solver,
                    "required_files": len(case_manifest.required_files),
                },
            )

            result = CaseGenerationResult(
                case_id=case_plan.case_id,
                case_directory=str(canonical_case_dir),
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
                    "case_manifest": case_manifest.model_dump(mode="json"),
                    "boundary_mapping_report": boundary_mapping.model_dump(mode="json"),
                    "case_generation_report": generation_report.model_dump(mode="json"),
                    "solver_readiness_report": solver_readiness.model_dump(mode="json"),
                },
            )

            if status == WriteStatus.SUCCESS:
                completion_message = f"Case generation completed: {total_files} files written"
                completion_metadata = {
                    "total_files": total_files,
                    "solver_ready": solver_readiness.solver_ready,
                    "solver": case_plan.solver.value,
                    "generated_case_path": str(canonical_case_dir),
                }
                if case.get_status() != CaseStatus.CASE_GENERATED:
                    CaseStateMachine(db).transition(
                        case=case,
                        new_status=CaseStatus.CASE_GENERATED,
                        message=completion_message,
                        event_type=EventType.CASE_GEN_COMPLETED,
                        metadata=completion_metadata,
                    )
                else:
                    EventRecorder(db).record_event(
                        case_id=case_id,
                        event_type=EventType.CASE_GEN_COMPLETED,
                        message=completion_message,
                        metadata=completion_metadata,
                    )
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

        # blockMeshDict for simple-geometry structured demos
        block_mesh_writer = BlockMeshDictWriter()
        block_mesh_result = block_mesh_writer.write_directory(ctx)
        file_results.extend(block_mesh_result.file_results)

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
    def build_case_manifest(
        *,
        case_plan: CasePlan,
        case_dir: Path,
        patch_map: dict,
    ) -> CaseManifestArtifact:
        field_files = FoamCaseGeneratorService._list_relative_files(case_dir / "0", case_dir)
        system_files = FoamCaseGeneratorService._list_relative_files(case_dir / "system", case_dir)
        constant_files = FoamCaseGeneratorService._list_relative_files(case_dir / "constant", case_dir)
        required_files = sorted(
            {
                "0/U",
                "0/p",
                "constant/transportProperties",
                "system/controlDict",
                "system/fvSchemes",
                "system/fvSolution",
                *field_files,
                *system_files,
                *constant_files,
            }
        )
        return CaseManifestArtifact(
            case_id=case_plan.case_id,
            case_directory=str(case_dir),
            solver=case_plan.solver.value,
            required_files=required_files,
            field_files=field_files,
            system_files=system_files,
            constant_files=constant_files,
            patches=[
                item.get("patch_name")
                for item in patch_map.get("patches", [])
                if item.get("patch_name")
            ],
            source_artifacts={
                "case_plan": case_plan.metadata.get("case_plan_path", ""),
                "physics_plan": case_plan.metadata.get("physics_plan_path", ""),
                "geometry_intake_report": case_plan.metadata.get("geometry_intake_report_path", ""),
            },
            metadata={
                "case_type": case_plan.case_type.value,
                "turbulence_model": case_plan.turbulence_model.value,
            },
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

    @staticmethod
    def _write_model(path: Path, model: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if hasattr(model, "model_dump_json"):
            path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
            return
        path.write_text(json.dumps(model, indent=2), encoding="utf-8")

    @staticmethod
    def _list_relative_files(directory: Path, case_dir: Path) -> list[str]:
        if not directory.exists():
            return []
        return sorted(
            str(path.relative_to(case_dir))
            for path in directory.rglob("*")
            if path.is_file()
        )

    @staticmethod
    def _canonicalize_case_directory(generated_case_dir: Path, canonical_case_dir: Path) -> Path:
        canonical_case_dir.parent.mkdir(parents=True, exist_ok=True)
        if generated_case_dir == canonical_case_dir:
            return generated_case_dir
        if canonical_case_dir.exists():
            shutil.rmtree(canonical_case_dir)
        shutil.copytree(generated_case_dir, canonical_case_dir)
        return canonical_case_dir

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        artifact_type: ArtifactType,
        file_path: Path,
        relative_path: str,
        db: Session,
        metadata: dict[str, Any] | None = None,
    ) -> Artifact:
        size_bytes = None
        if file_path.exists() and file_path.is_file():
            size_bytes = file_path.stat().st_size
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == artifact_type.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=artifact_type.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path) if file_path.is_file() else None
        artifact.metadata_json = metadata or {}
        artifact.size_bytes = size_bytes
        db.add(artifact)
        db.flush()
        return artifact
