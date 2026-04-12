"""Reusable simple internal-flow MVP orchestration using existing harness services."""

from __future__ import annotations

from datetime import datetime
import json
import math
from pathlib import Path
from typing import Any, Type

from sqlalchemy.orm import Session, sessionmaker

from adapters.openfoam.docker_client import OpenFOAMDockerClient
from core.domain.enums import CaseStatus
from core.domain.models import Base, Case, Project
from core.storage.database import get_engine
from core.storage.paths import PathManager
import core.storage.paths as paths_module
from services.case_planner import CasePlannerService
from services.foam_case_generator import FoamCaseGeneratorService
from services.foam_case_generator.schemas import CaseGenerationConfig
from services.geometry_intake import BCStrategyArtifact, InitialFieldPriorsArtifact
from services.runner import RunnerService

from .schemas import SimpleGeometryMVPReport


class SimpleInternalFlowMVPService:
    """Parameterized simple-geometry internal-flow MVP orchestration."""

    fixture_name = "simple_internal_flow"
    report_model: Type[SimpleGeometryMVPReport] = SimpleGeometryMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Simple Geometry MVP"
    report_filename = "simple_geometry_mvp_report.json"
    default_end_time = 200
    default_write_interval = 200
    default_max_iterations = 200

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        container_name: str = "cfd-openfoam",
    ) -> None:
        self.repo_root = Path(repo_root or Path(__file__).resolve().parents[2])
        self.container_name = container_name

    def run(
        self,
        *,
        bundle_path: str | Path,
        project_name: str | None = None,
        case_name: str | None = None,
        db: Session | None = None,
        db_path: str | Path | None = None,
    ) -> SimpleGeometryMVPReport:
        started_at = datetime.utcnow()
        bundle_dir = Path(bundle_path)
        bundle_identity = self._load_bundle_identity(bundle_dir)
        created_session = False

        if db is None:
            database_name = started_at.strftime(f"{self.fixture_name}_mvp_%Y%m%d%H%M%S.db")
            database_path = Path(db_path or (self.repo_root / "workspace" / database_name))
            engine = get_engine(db_path=database_path)
            Base.metadata.create_all(bind=engine)
            session_local = sessionmaker(bind=engine)
            db = session_local()
            created_session = True

        try:
            paths_module._path_manager = PathManager(self.repo_root)
            project = self._create_project(
                db,
                project_id=bundle_identity["project_id"],
                project_name=project_name or self.default_project_name,
            )
            geometry_id = str(bundle_identity["geometry_id"])
            case = self._create_case(
                db,
                case_id=bundle_identity["case_id"],
                project_id=project.id,
                case_name=case_name or self.default_case_name,
                geometry_id=geometry_id,
            )

            runtime_input_paths = self._write_runtime_inputs(
                bundle_dir=bundle_dir,
                project_id=project.id,
                case_id=case.id,
            )

            planner = CasePlannerService()
            plan = planner.plan_case_with_intake(
                case=case,
                db=db,
                mesh_readiness_path=str(runtime_input_paths["mesh_readiness"]),
                patch_map_path=str(runtime_input_paths["patch_map"]),
                user_overrides=self._build_user_overrides(bundle_dir),
                geometry_bundle_path=str(bundle_dir),
            )

            report_paths = planner.get_report_paths(project.id, case.id)
            # MVP fixtures intentionally reuse stable case_ids so demo artifacts stay canonical.
            # Force regeneration to avoid stale OpenFOAM dictionaries surviving across reruns.
            generator = FoamCaseGeneratorService(
                config=CaseGenerationConfig(overwrite_existing=True)
            )
            generation = generator.generate_case(
                case_id=case.id,
                case_plan_path=str(report_paths["case_plan"]),
                mesh_readiness_path=str(runtime_input_paths["mesh_readiness"]),
                patch_map_path=str(runtime_input_paths["patch_map"]),
                output_dir=str(report_paths["case_plan"].parent),
                db=db,
            )

            case_dir = Path(generation.case_directory)
            docker_client = OpenFOAMDockerClient(
                container_name=self.container_name,
                workspace_host=self.repo_root,
            )
            container_case_dir = self._to_container_case_dir(case_dir)

            blockmesh_path = case_dir / "log.blockMesh"
            blockmesh_result = docker_client.execute(
                command="blockMesh",
                working_dir=container_case_dir,
                timeout=600,
                save_log=blockmesh_path,
            )
            if not blockmesh_result.success:
                raise RuntimeError(f"blockMesh failed: {blockmesh_result.stderr or blockmesh_result.stdout}")

            checkmesh_path = case_dir / "log.checkMesh"
            checkmesh_result = docker_client.execute(
                command="checkMesh",
                working_dir=container_case_dir,
                timeout=600,
                save_log=checkmesh_path,
            )
            if not checkmesh_result.success:
                raise RuntimeError(f"checkMesh failed: {checkmesh_result.stderr or checkmesh_result.stdout}")

            runner = RunnerService(db_session=db)
            runner_store = runner._get_artifact_store()
            mesh_metrics = runner.monitor.check_mesh_quality(checkmesh_result.stdout + checkmesh_result.stderr)

            preflight = runner.run_preflight(
                case_id=case.id,
                case_dir=case_dir,
                db=db,
                case_status=case.status,
            )
            if not preflight.can_proceed:
                raise RuntimeError(
                    f"Preflight blocked {self.fixture_name} demo with {preflight.blocking_failures} blocking failures."
                )

            mesh_validation = runner.run_mesh_validation(
                case_id=case.id,
                case_dir=case_dir,
                db=db,
                case_status=case.status,
                checkmesh_output=checkmesh_result.stdout + checkmesh_result.stderr,
                metrics=mesh_metrics,
            )
            if not mesh_validation.can_proceed:
                raise RuntimeError(
                    f"Mesh validation blocked {self.fixture_name} demo with {mesh_validation.blocking_failures} blocking failures."
                )

            solver_name = plan.solver.value
            solver_log_path = case_dir / f"log.{solver_name}"
            solver_result = docker_client.execute(
                command=solver_name,
                working_dir=container_case_dir,
                timeout=1800,
                save_log=solver_log_path,
            )
            if not solver_result.success:
                raise RuntimeError(f"{solver_name} failed: {solver_result.stderr or solver_result.stdout}")

            log_content = solver_result.stdout + "\n" + solver_result.stderr
            session_id = f"{self.fixture_name}-{case.id}"
            runtime_status, residual_summary = runner.monitor.analyze_log(
                log_content=log_content,
                session_id=session_id,
                case_id=case.id,
            )
            forces_summary = runner.monitor.parse_forces_summary(log_content)

            numerics = runner.run_numerics_validation(
                case_id=case.id,
                db=db,
                case_status=CaseStatus.RUNNING.value,
                session_id=session_id,
                runtime_status=runtime_status.model_dump(mode="json"),
                residual_summary=residual_summary.model_dump(mode="json"),
            )
            physics = runner.run_physics_validation(
                case_id=case.id,
                db=db,
                case_status=CaseStatus.NUMERICALLY_VALID.value,
                session_id=session_id,
                runtime_status=runtime_status.model_dump(mode="json"),
                residual_summary=residual_summary.model_dump(mode="json"),
                forces_summary=forces_summary,
            )
            intervention_artifacts: dict[str, str] = {}
            intervention_notes: list[str] = []
            db.refresh(case)
            if (
                case.get_status() == CaseStatus.NEEDS_REVIEW
                and runner_store.get_intervention_brief_path(case.id).exists()
            ):
                intervention_artifacts = {
                    "intervention_brief": str(runner_store.get_intervention_brief_path(case.id)),
                    "failure_attribution_report": str(
                        runner_store.get_failure_attribution_report_path(case.id)
                    ),
                    "recovery_recommendation": str(
                        runner_store.get_recovery_recommendation_path(case.id)
                    ),
                    "escalation_report": str(runner_store.get_escalation_report_path(case.id)),
                }
                intervention_notes.append(
                    "Intervention artifacts were generated by the governed runner-side QA trigger because the case entered needs_review."
                )

            demo_report_path = (
                PathManager(self.repo_root).get_case_artifacts_dir(project.id, case.id)
                / "demo"
                / self.report_filename
            )
            finished_at = datetime.utcnow()
            report = self.report_model(
                fixture_name=self.fixture_name,
                case_id=case.id,
                project_id=project.id,
                geometry_id=geometry_id,
                bundle_path=str(bundle_dir),
                generated_case_path=str(case_dir),
                report_path=str(demo_report_path),
                started_at=started_at,
                finished_at=finished_at,
                planning_artifacts={
                    "patch_map": str(runtime_input_paths["patch_map"]),
                    "mesh_readiness": str(runtime_input_paths["mesh_readiness"]),
                    "case_plan": str(report_paths["case_plan"]),
                    "physics_plan": str(report_paths["physics_plan"]),
                    "geometry_intake_report": str(
                        planner.get_geometry_intake_paths(project.id, case.id)["geometry_intake_report"]
                    ),
                    "case_generation_report": str(report_paths["case_generation_report"]),
                    "case_manifest": str(report_paths["case_manifest"]),
                },
                runtime_artifacts={
                    "blockmesh_log": str(blockmesh_path),
                    "checkmesh_log": str(checkmesh_path),
                    "solver_log": str(solver_log_path),
                    "preflight_report": str(runner_store.get_preflight_report_path(case.id)),
                    "mesh_validation_report": str(runner_store.get_mesh_validation_report_path(case.id)),
                    "numerics_validation_report": str(
                        runner_store.get_numerics_validation_report_path(case.id)
                    ),
                    "physics_validation_report": str(
                        runner_store.get_physics_validation_report_path(case.id)
                    ),
                    **intervention_artifacts,
                },
                blockmesh={
                    "success": blockmesh_result.success,
                    "exit_code": blockmesh_result.exit_code,
                    "duration_seconds": blockmesh_result.duration_seconds,
                },
                checkmesh={
                    "success": checkmesh_result.success,
                    "exit_code": checkmesh_result.exit_code,
                    "duration_seconds": checkmesh_result.duration_seconds,
                    "mesh_metrics": mesh_metrics,
                },
                solver={
                    "success": solver_result.success,
                    "solver_name": solver_name,
                    "exit_code": solver_result.exit_code,
                    "duration_seconds": solver_result.duration_seconds,
                    "runtime_status": runtime_status.model_dump(mode="json"),
                    "residual_summary": residual_summary.model_dump(mode="json"),
                },
                qa_summary={
                    "preflight_passed": preflight.can_proceed,
                    "mesh_validation_passed": mesh_validation.can_proceed,
                    "numerics_can_proceed": numerics.can_proceed,
                    "physics_can_proceed": physics.can_proceed,
                    "numerics_blocking_failures": numerics.blocking_failures,
                    "physics_blocking_failures": physics.blocking_failures,
                    "intervention_generated": bool(intervention_artifacts),
                },
                warnings=list(dict.fromkeys(plan.warnings + preflight.warnings + mesh_validation.warnings)),
                notes=self._report_notes() + intervention_notes,
            )
            demo_report_path.parent.mkdir(parents=True, exist_ok=True)
            demo_report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
            return report
        finally:
            if created_session and db is not None:
                db.close()

    def _create_project(self, db: Session, *, project_id: int, project_name: str) -> Project:
        project = Project(
            id=project_id,
            name=f"{project_name} {datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project

    def _create_case(
        self,
        db: Session,
        *,
        case_id: int,
        project_id: int,
        case_name: str,
        geometry_id: str,
    ) -> Case:
        case = Case(
            id=case_id,
            project_id=project_id,
            name=case_name,
            status=CaseStatus.MESHED.value,
            metadata_json={
                "geometry_id": geometry_id,
                "simple_geometry_fixture": self.fixture_name,
            },
        )
        db.add(case)
        db.commit()
        db.refresh(case)
        return case

    def _write_runtime_inputs(
        self,
        *,
        bundle_dir: Path,
        project_id: int,
        case_id: int,
    ) -> dict[str, Path]:
        case_dir = PathManager(self.repo_root).get_case_dir(project_id, case_id)
        runtime_dir = case_dir / "artifacts" / "runtime_inputs"
        runtime_dir.mkdir(parents=True, exist_ok=True)

        bc_strategy = BCStrategyArtifact.model_validate_json(
            (bundle_dir / "bc_strategy.json").read_text(encoding="utf-8")
        )
        patch_map = {
            "case_id": case_id,
            "patches": [
                {
                    "patch_name": boundary.boundary_name,
                    "patch_type": boundary.boundary_role.value,
                    "candidate_type": boundary.condition_type,
                    "confidence": boundary.confidence,
                    "notes": "; ".join(boundary.notes),
                }
                for boundary in bc_strategy.boundary_conditions
            ],
            "metadata": {
                "source": f"{self.fixture_name}_mvp_demo",
                "bundle_path": str(bundle_dir),
            },
        }
        mesh_readiness = {
            "summary": {
                "readiness": {
                    "mesh_ready": True,
                    "warnings": [],
                    "recommended_builder": "blockMesh",
                }
            },
            "metadata": {
                "source": f"{self.fixture_name}_mvp_demo",
            },
        }

        patch_map_path = runtime_dir / "patch_map.json"
        mesh_readiness_path = runtime_dir / "mesh_readiness.json"
        patch_map_path.write_text(json.dumps(patch_map, indent=2), encoding="utf-8")
        mesh_readiness_path.write_text(json.dumps(mesh_readiness, indent=2), encoding="utf-8")

        return {
            "patch_map": patch_map_path,
            "mesh_readiness": mesh_readiness_path,
        }

    def _build_user_overrides(self, bundle_dir: Path) -> dict[str, Any]:
        priors = InitialFieldPriorsArtifact.model_validate_json(
            (bundle_dir / "initial_field_priors.json").read_text(encoding="utf-8")
        )
        semantics = json.loads((bundle_dir / "geometry_semantics.json").read_text(encoding="utf-8"))
        simple_geometry = (
            semantics.get("metadata", {})
            .get("simple_geometry", {})
        )
        runtime_hints = simple_geometry.get("runtime_hints", {})

        inlet_speed = 1.0
        for prior in priors.priors:
            if prior.field_name == "U" and prior.vector_value:
                inlet_speed = math.sqrt(sum(value * value for value in prior.vector_value))
                break

        return {
            "turbulence_model": runtime_hints.get("turbulence_model_hint", "laminar"),
            "inlet_velocity": inlet_speed,
            "outlet_pressure": float(runtime_hints.get("outlet_pressure_pa", 0.0)),
            "runtime_settings": self._runtime_settings_overrides(),
            "numerical_settings": self._numerical_settings_overrides(),
        }

    def _load_bundle_identity(self, bundle_dir: Path) -> dict[str, Any]:
        payload = json.loads((bundle_dir / "geometry_semantics.json").read_text(encoding="utf-8"))
        return {
            "case_id": int(payload["case_id"]),
            "project_id": int(payload["project_id"]),
            "geometry_id": str(payload["geometry_id"]),
        }

    def _to_container_case_dir(self, case_dir: Path) -> str:
        relative = case_dir.resolve().relative_to(self.repo_root.resolve())
        return f"/workspace/projects/cfd-workbench/{relative.as_posix()}"

    def _report_notes(self) -> list[str]:
        return [
            f"{self.fixture_name} MVP run uses a structured blockMesh proxy for a deterministic demo path.",
            "Geometry bundle remained canonical across producer export, intake, planning, and runtime generation.",
        ]

    def _runtime_settings_overrides(self) -> dict[str, Any]:
        return {
            "start_time": 0.0,
            "end_time": float(self.default_end_time),
            "write_interval": float(self.default_write_interval),
            "end_condition": "steadyState",
        }

    def _numerical_settings_overrides(self) -> dict[str, Any]:
        return {
            "max_iterations": int(self.default_max_iterations),
        }
