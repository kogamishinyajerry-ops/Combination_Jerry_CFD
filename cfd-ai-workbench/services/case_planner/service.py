"""Case Planner Service with integrated geometry-intake orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
import json

import yaml
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence.governance import get_governance
from core.persistence.helpers import EventRecorder
from core.storage.paths import get_path_manager
from services.case_learning import CaseKnowledgeEntry, CaseLearningLoopService
from services.geometry_intake import (
    BCStrategyArtifact,
    BoundaryRole as IntakeBoundaryRole,
    GeometryIntakeReport,
    GeometryIntakeService,
    GeometrySemanticTag,
    GeometrySemanticsArtifact,
    InitialFieldPriorsArtifact,
    MeshStrategyArtifact,
    RepairPlanArtifact,
)
from services.preflight.schemas import PhysicsPlanArtifact

from .config import (
    CasePlannerConfig,
    TemplateConfig,
    create_default_physical_properties,
    get_default_numerical_settings,
    get_default_runtime_settings,
)
from .schemas import (
    BCType,
    BoundaryConditionSpec,
    BoundaryRole,
    CasePlan,
    CaseType,
    FieldType,
    GeometryPlanningInputs,
    NumericalSettings,
    PlanningAdvisoryBlock,
    PlanningAdvisoryHint,
    PlanningAdvisoryMatch,
    PlanningAdvisoryQuery,
    PhysicalProperties,
    RuntimeSettings,
    SolverType,
    TemporalMode,
    TurbulenceModel,
)


@dataclass(frozen=True)
class PersistedArtifactSpec:
    """Internal helper for canonical artifact persistence."""

    artifact_type: ArtifactType
    file_path: Path
    relative_path: str
    metadata: dict[str, Any]


class GeometryIntakePlanningError(ValueError):
    """Raised when geometry intake blocks downstream planning."""

    def __init__(self, report: GeometryIntakeReport):
        self.report = report
        super().__init__("Geometry intake blocked downstream planning")


class CasePlannerService:
    def __init__(
        self,
        config: CasePlannerConfig | None = None,
        case_learning_service: CaseLearningLoopService | None = None,
    ) -> None:
        self.config = config or CasePlannerConfig()
        self.case_learning_service = case_learning_service or CaseLearningLoopService()

    def plan_case(
        self,
        case_id: int,
        mesh_readiness_path: str,
        patch_map_path: str,
        mesh_quality_path: str | None = None,
        user_overrides: dict[str, Any] | None = None,
        output_dir: str | None = None,
        planning_inputs: GeometryPlanningInputs | None = None,
    ) -> CasePlan:
        mesh_readiness = self._load_mesh_readiness(mesh_readiness_path)
        patch_map = self._load_json(patch_map_path)
        mesh_quality = self._load_json(mesh_quality_path) if mesh_quality_path else {}
        overrides = user_overrides or {}

        case_type = self._resolve_case_type(patch_map, overrides, planning_inputs)
        solver = self._coerce_enum(overrides.get("solver"), SolverType, self.config.default_solver)
        turbulence = self._coerce_enum(overrides.get("turbulence_model"), TurbulenceModel, self.config.default_turbulence)
        template = self._load_template(case_type, solver, turbulence)

        physical_properties = self._resolve_physical_properties(template, overrides)
        numerical_settings = self._resolve_numerical_settings(template, overrides)
        runtime_settings = self._resolve_runtime_settings(template, overrides)
        boundary_conditions = self._generate_boundary_conditions(patch_map, overrides, planning_inputs)
        assumptions, warnings = self._collect_notes(
            case_type=case_type,
            boundary_conditions=boundary_conditions,
            mesh_readiness=mesh_readiness,
            mesh_quality=mesh_quality,
            planning_inputs=planning_inputs,
        )
        planning_advisory = self._build_planning_advisory(
            case_type=case_type,
            turbulence=turbulence,
            boundary_conditions=boundary_conditions,
            planning_inputs=planning_inputs,
        )

        metadata = {
            "template_file": str(self._get_template_path(case_type, solver)),
            "planner_version": "v2",
            "mesh_readiness_path": mesh_readiness_path,
            "patch_map_path": patch_map_path,
            "mesh_quality_path": mesh_quality_path,
            "geometry_intake_enabled": planning_inputs is not None,
            "planning_advisory_status": planning_advisory.status,
            "planning_advisory_match_count": len(planning_advisory.hints),
        }
        if planning_inputs is not None:
            metadata.update(
                {
                    "geometry_id": planning_inputs.geometry_semantics.geometry_id,
                    "bc_strategy_name": planning_inputs.bc_strategy.strategy_name,
                    "mesh_strategy_name": planning_inputs.mesh_strategy.global_strategy,
                    "initial_field_prior_count": len(planning_inputs.initial_field_priors.priors),
                    "repair_action_count": len(planning_inputs.repair_plan.actions),
                }
            )
        if output_dir:
            metadata["case_plan_path"] = str(self.get_plan_path(output_dir, case_id))

        return CasePlan(
            case_id=case_id,
            case_type=case_type,
            solver=solver,
            temporal_mode=TemporalMode.STEADY,
            turbulence_model=turbulence,
            physical_properties=physical_properties,
            boundary_conditions=boundary_conditions,
            numerical_settings=numerical_settings,
            runtime_settings=runtime_settings,
            mesh_inputs=self._build_mesh_inputs(
                mesh_readiness_path=mesh_readiness_path,
                patch_map_path=patch_map_path,
                mesh_quality_path=mesh_quality_path,
                planning_inputs=planning_inputs,
            ),
            geometry_planning_inputs=planning_inputs,
            planning_advisory=planning_advisory,
            assumptions=assumptions,
            warnings=warnings,
            user_inputs=overrides,
            metadata=metadata,
        )

    def plan_case_with_intake(
        self,
        *,
        case: Case,
        db: Session,
        mesh_readiness_path: str,
        patch_map_path: str,
        mesh_quality_path: str | None = None,
        user_overrides: dict[str, Any] | None = None,
        geometry_bundle_path: str | None = None,
        geometry_id: str | None = None,
    ) -> CasePlan:
        """Run geometry intake plus case planning in the main orchestration path."""

        planning_gov = get_governance(db, "case_planner")
        intake_gov = get_governance(db, "geometry_intake")

        report_paths = self.get_report_paths(case.project_id, case.id)
        intake_paths = self.get_geometry_intake_paths(case.project_id, case.id)
        bundle_dir = Path(geometry_bundle_path) if geometry_bundle_path else intake_paths["bundle_dir"]
        resolved_geometry_id, geometry_id_source = self._resolve_geometry_id(
            case=case,
            requested_geometry_id=geometry_id,
            bundle_dir=bundle_dir,
        )

        planning_gov.emit_started(
            case_id=case.id,
            message="Starting case planning with geometry-intake inputs",
            metadata={
                "bundle_path": str(bundle_dir),
                "geometry_id_source": geometry_id_source,
            },
        )
        db.commit()

        intake_gov.emit_started(
            case_id=case.id,
            message="Starting geometry intake for planning path",
            metadata={
                "bundle_path": str(bundle_dir),
                "geometry_id": resolved_geometry_id,
            },
        )
        db.commit()

        intake_service = GeometryIntakeService()
        report = intake_service.run(
            case_id=case.id,
            project_id=case.project_id,
            geometry_id=resolved_geometry_id,
            case_status=case.status,
            bundle_path=bundle_dir,
        )
        report = report.model_copy(
            update={
                "metadata": {
                    **report.metadata,
                    "canonical_bundle_dir": str(intake_paths["bundle_dir"]),
                    "geometry_id_source": geometry_id_source,
                }
            }
        )

        self._write_model(intake_paths["geometry_intake_report"], report)
        self._upsert_artifact_record(
            case_id=case.id,
            artifact_type=ArtifactType.GEOMETRY_INTAKE_REPORT,
            relative_path="artifacts/geometry_intake/geometry_intake_report.json",
            file_path=intake_paths["geometry_intake_report"],
            db=db,
            metadata={
                "can_proceed": report.can_proceed,
                "blocking_failures": report.blocking_failures,
            },
        )

        if not report.can_proceed:
            intake_gov.emit_failed(
                case_id=case.id,
                message="Geometry intake failed and blocked planning",
                metadata={
                    "report_path": str(intake_paths["geometry_intake_report"]),
                    "blocking_failures": report.blocking_failures,
                },
            )
            planning_gov.emit_failed(
                case_id=case.id,
                message="Case planning blocked by geometry intake",
                metadata={
                    "blocked_by": ArtifactType.GEOMETRY_INTAKE_REPORT.value,
                    "report_path": str(intake_paths["geometry_intake_report"]),
                },
            )
            db.commit()
            raise GeometryIntakePlanningError(report)

        planning_inputs = self._load_geometry_planning_inputs(bundle_dir, report)
        intake_specs = self._persist_geometry_planning_inputs(
            case_id=case.id,
            planning_inputs=planning_inputs,
            intake_paths=intake_paths,
            db=db,
        )
        intake_gov.emit_completed(
            case_id=case.id,
            message="Geometry intake completed for planning path",
            metadata={
                "artifact_types": [spec.artifact_type.value for spec in intake_specs],
                "report_path": str(intake_paths["geometry_intake_report"]),
            },
        )
        db.commit()

        plan = self.plan_case(
            case_id=case.id,
            mesh_readiness_path=mesh_readiness_path,
            patch_map_path=patch_map_path,
            mesh_quality_path=mesh_quality_path,
            user_overrides=user_overrides,
            output_dir=str(report_paths["case_plan"].parent),
            planning_inputs=planning_inputs,
        )
        physics_plan = self._build_physics_plan(plan, planning_inputs)

        plan = plan.model_copy(
            update={
                "metadata": {
                    **plan.metadata,
                    "geometry_bundle_path": str(bundle_dir),
                    "geometry_intake_report_path": str(intake_paths["geometry_intake_report"]),
                    "physics_plan_path": str(report_paths["physics_plan"]),
                    "boundary_mapping_report_path": str(report_paths["boundary_mapping_report"]),
                    "solver_readiness_path": str(report_paths["solver_readiness"]),
                    "geometry_id_source": geometry_id_source,
                }
            }
        )

        self._write_model(report_paths["case_plan"], plan)
        self._write_model(report_paths["physics_plan"], physics_plan)

        self._upsert_artifact_record(
            case_id=case.id,
            artifact_type=ArtifactType.CASE_PLAN,
            relative_path="artifacts/case_generation/case_plan.json",
            file_path=report_paths["case_plan"],
            db=db,
            metadata={
                "case_type": plan.case_type.value,
                "solver": plan.solver.value,
                "turbulence_model": plan.turbulence_model.value,
                "boundary_conditions_count": len(plan.boundary_conditions),
                "geometry_intake_enabled": True,
            },
        )
        self._upsert_artifact_record(
            case_id=case.id,
            artifact_type=ArtifactType.PHYSICS_PLAN,
            relative_path="artifacts/case_generation/physics_plan.json",
            file_path=report_paths["physics_plan"],
            db=db,
            metadata={
                "solver": physics_plan.solver,
                "boundary_strategy": physics_plan.boundary_strategy,
                "mesh_strategy": physics_plan.mesh_strategy,
            },
        )

        completion_message = "Case plan created with geometry-intake runtime inputs"
        completion_metadata = {
            "case_plan_path": str(report_paths["case_plan"]),
            "physics_plan_path": str(report_paths["physics_plan"]),
            "geometry_intake_report_path": str(intake_paths["geometry_intake_report"]),
            "artifact_types": [
                ArtifactType.GEOMETRY_INTAKE_REPORT.value,
                ArtifactType.CASE_PLAN.value,
                ArtifactType.PHYSICS_PLAN.value,
            ],
        }

        if case.get_status() in {CaseStatus.MESHED, CaseStatus.MESH_VERIFIED}:
            CaseStateMachine(db).transition(
                case=case,
                new_status=CaseStatus.PLANNED,
                message=completion_message,
                event_type=EventType.PLANNING_COMPLETED,
                metadata=completion_metadata,
            )
        else:
            EventRecorder(db).record_event(
                case_id=case.id,
                event_type=EventType.PLANNING_COMPLETED,
                message=completion_message,
                metadata=completion_metadata,
            )
            db.commit()

        return plan

    @staticmethod
    def get_plan_path(output_dir: str, case_id: int) -> Path:
        return Path(output_dir) / "case_plan.json"

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        case_dir = get_path_manager().get_case_dir(project_id, case_id)
        step5_dir = case_dir / "artifacts" / "case_generation"
        step5_dir.mkdir(parents=True, exist_ok=True)
        return {
            "case_plan": step5_dir / "case_plan.json",
            "physics_plan": step5_dir / "physics_plan.json",
            "case_manifest": step5_dir / "case_manifest.json",
            "boundary_mapping_report": step5_dir / "boundary_mapping_report.json",
            "solver_readiness": step5_dir / "solver_readiness.json",
            "case_generation_report": step5_dir / "case_generation_report.json",
            "foam_case_dir": step5_dir / "openfoam_case",
        }

    @staticmethod
    def get_geometry_intake_paths(project_id: int, case_id: int) -> dict[str, Path]:
        case_dir = get_path_manager().get_case_dir(project_id, case_id)
        intake_dir = case_dir / "artifacts" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        return {
            "bundle_dir": intake_dir,
            "geometry_semantics": intake_dir / "geometry_semantics.json",
            "repair_plan": intake_dir / "repair_plan.json",
            "mesh_strategy": intake_dir / "mesh_strategy.json",
            "bc_strategy": intake_dir / "bc_strategy.json",
            "initial_field_priors": intake_dir / "initial_field_priors.json",
            "geometry_intake_report": intake_dir / "geometry_intake_report.json",
        }

    @classmethod
    def load_plan(cls, project_id: int, case_id: int) -> CasePlan:
        path = cls.get_report_paths(project_id, case_id)["case_plan"]
        return CasePlan.model_validate_json(path.read_text(encoding="utf-8"))

    def _load_mesh_readiness(self, path: str) -> dict[str, Any]:
        payload = self._load_json(path)
        if "summary" in payload and "readiness" in payload["summary"]:
            readiness = payload["summary"]["readiness"]
            if isinstance(readiness, dict):
                return readiness
        return payload

    @staticmethod
    def _load_json(path: str | None) -> dict[str, Any]:
        if not path:
            return {}
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def _resolve_case_type(
        self,
        patch_map: dict[str, Any],
        overrides: dict[str, Any],
        planning_inputs: GeometryPlanningInputs | None = None,
    ) -> CaseType:
        override = overrides.get("case_type")
        if override is not None:
            return self._coerce_enum(override, CaseType, CaseType.EXTERNAL_FLOW_STEADY)

        if planning_inputs is not None:
            intake_roles = {
                mapping.boundary_role.value
                for mapping in planning_inputs.bc_strategy.boundary_conditions
            }
            if IntakeBoundaryRole.FARFIELD.value in intake_roles:
                return CaseType.EXTERNAL_FLOW_STEADY

            strategy_name = planning_inputs.bc_strategy.strategy_name.lower()
            has_internal_semantics = any(
                GeometrySemanticTag.DUCT in component.tags
                or GeometrySemanticTag.BLADE in component.tags
                for component in planning_inputs.geometry_semantics.components
                if component.cfd_relevant
            )
            if "internal" in strategy_name or has_internal_semantics:
                return CaseType.INTERNAL_FLOW_STEADY

        patches = patch_map.get("patches", [])
        has_farfield = any("farfield" in str(item.get("patch_name", "")).lower() for item in patches)
        has_inlet = any(item.get("patch_type") == "inlet" for item in patches)
        has_outlet = any(item.get("patch_type") == "outlet" for item in patches)
        if has_farfield or (has_inlet and has_outlet):
            return CaseType.EXTERNAL_FLOW_STEADY
        return CaseType.INTERNAL_FLOW_STEADY

    def _load_template(self, case_type: CaseType, solver: SolverType, turbulence: TurbulenceModel) -> TemplateConfig:
        template_path = self._get_template_path(case_type, solver)
        if template_path.exists():
            data = yaml.safe_load(template_path.read_text(encoding="utf-8")) or {}
        else:
            data = {}
        return TemplateConfig(
            case_type=case_type,
            solver=solver,
            turbulence_model=turbulence,
            physical_properties=PhysicalProperties(**(data.get("physical_properties") or create_default_physical_properties(self.config.default_fluid).model_dump(mode="json"))),
            default_boundary_conditions=data.get("default_boundary_conditions") or {},
            numerical_settings=NumericalSettings(**(data.get("numerical_settings") or get_default_numerical_settings(solver).model_dump(mode="json"))),
            runtime_settings=RuntimeSettings(**(data.get("runtime_settings") or get_default_runtime_settings(TemporalMode.STEADY).model_dump(mode="json"))),
            notes=data.get("notes") or [],
        )

    def _get_template_path(self, case_type: CaseType, solver: SolverType) -> Path:
        return self.config.templates_dir / f"{case_type.value}_{solver.value}.yaml"

    def _resolve_physical_properties(self, template: TemplateConfig, overrides: dict[str, Any]) -> PhysicalProperties:
        value = overrides.get("physical_properties")
        if isinstance(value, dict):
            return PhysicalProperties(**value)
        if isinstance(value, PhysicalProperties):
            return value
        return template.physical_properties

    def _resolve_numerical_settings(self, template: TemplateConfig, overrides: dict[str, Any]) -> NumericalSettings:
        value = overrides.get("numerical_settings")
        if isinstance(value, dict):
            return NumericalSettings(**value)
        return template.numerical_settings

    def _resolve_runtime_settings(self, template: TemplateConfig, overrides: dict[str, Any]) -> RuntimeSettings:
        value = overrides.get("runtime_settings")
        if isinstance(value, dict):
            return RuntimeSettings(**value)
        return template.runtime_settings

    def _generate_boundary_conditions(
        self,
        patch_map: dict[str, Any],
        overrides: dict[str, Any],
        planning_inputs: GeometryPlanningInputs | None = None,
    ) -> list[BoundaryConditionSpec]:
        if planning_inputs is not None:
            intake_boundary_conditions = self._generate_boundary_conditions_from_strategy(
                patch_map=patch_map,
                overrides=overrides,
                planning_inputs=planning_inputs,
            )
            if intake_boundary_conditions:
                return intake_boundary_conditions
        return self._generate_boundary_conditions_from_patch_map(patch_map, overrides)

    def _generate_boundary_conditions_from_patch_map(
        self,
        patch_map: dict[str, Any],
        overrides: dict[str, Any],
    ) -> list[BoundaryConditionSpec]:
        inlet_velocity = float(overrides.get("inlet_velocity", 10.0))
        outlet_pressure = float(overrides.get("outlet_pressure", 0.0))
        boundary_conditions: list[BoundaryConditionSpec] = []
        for patch in patch_map.get("patches", []):
            patch_name = patch.get("patch_name", "unknown")
            role = self._role_from_patch_type(patch.get("patch_type"))
            if role in {BoundaryRole.INLET, BoundaryRole.FARFIELD}:
                field_name = FieldType.U
                bc_type = BCType.FIXED_VALUE
                value = inlet_velocity
            elif role == BoundaryRole.OUTLET:
                field_name = FieldType.P
                bc_type = BCType.FIXED_VALUE
                value = outlet_pressure
            elif role in {BoundaryRole.SYMMETRY, BoundaryRole.INTERFACE}:
                field_name = FieldType.U
                bc_type = BCType.ZERO_GRADIENT
                value = 0.0
            elif role == BoundaryRole.EMPTY:
                field_name = FieldType.U
                bc_type = BCType.EMPTY
                value = 0.0
            else:
                field_name = FieldType.U
                bc_type = BCType.FIXED_VALUE
                value = 0.0
            boundary_conditions.append(
                BoundaryConditionSpec(
                    patch_name=patch_name,
                    role=role,
                    field_name=field_name,
                    bc_type=bc_type,
                    value=value,
                    source_candidate_type=patch.get("candidate_type"),
                    confidence=float(patch.get("confidence", 0.8)),
                    notes=patch.get("notes"),
                    unresolved_items=[] if role != BoundaryRole.WALL else ["Confirm wall roughness if needed"],
                )
            )
        return boundary_conditions

    def _generate_boundary_conditions_from_strategy(
        self,
        *,
        patch_map: dict[str, Any],
        overrides: dict[str, Any],
        planning_inputs: GeometryPlanningInputs,
    ) -> list[BoundaryConditionSpec]:
        boundary_conditions: list[BoundaryConditionSpec] = []
        patches = patch_map.get("patches", [])
        used_patch_names: set[str] = set()

        for mapping in planning_inputs.bc_strategy.boundary_conditions:
            planner_role = self._planner_role_from_intake_role(mapping.boundary_role)
            patch_names = self._resolve_patch_names_for_mapping(
                boundary_name=mapping.boundary_name,
                planner_role=planner_role,
                patches=patches,
                used_patch_names=used_patch_names,
            )
            if not patch_names:
                patch_names = [mapping.boundary_name]

            for patch_name in patch_names:
                field_name, bc_type, value = self._default_condition_for_role(
                    role=planner_role,
                    condition_type=mapping.condition_type,
                    overrides=overrides,
                )
                boundary_conditions.append(
                    BoundaryConditionSpec(
                        patch_name=patch_name,
                        role=planner_role,
                        field_name=field_name,
                        bc_type=bc_type,
                        value=value,
                        value_reference=f"geometry_intake:{mapping.condition_type}",
                        source_candidate_type=mapping.condition_type,
                        confidence=mapping.confidence,
                        notes=f"Imported from bc_strategy boundary '{mapping.boundary_id}'",
                        unresolved_items=self._default_unresolved_items_for_boundary(
                            role=planner_role,
                            condition_type=mapping.condition_type,
                            planning_inputs=planning_inputs,
                        ),
                    )
                )
                used_patch_names.add(patch_name)

        for patch in patches:
            patch_name = str(patch.get("patch_name", "")).strip()
            if not patch_name or patch_name in used_patch_names:
                continue

            planner_role = self._role_from_patch_type(patch.get("patch_type"))
            if planner_role not in {
                BoundaryRole.INLET,
                BoundaryRole.OUTLET,
                BoundaryRole.FARFIELD,
                BoundaryRole.SYMMETRY,
                BoundaryRole.INTERFACE,
                BoundaryRole.EMPTY,
            }:
                continue

            field_name, bc_type, value = self._default_condition_for_role(
                role=planner_role,
                condition_type=str(patch.get("candidate_type", planner_role.value)),
                overrides=overrides,
            )
            boundary_conditions.append(
                BoundaryConditionSpec(
                    patch_name=patch_name,
                    role=planner_role,
                    field_name=field_name,
                    bc_type=bc_type,
                    value=value,
                    value_reference=f"runtime_domain:{planner_role.value}",
                    source_candidate_type=str(patch.get("candidate_type", "runtime_domain_policy")),
                    confidence=float(patch.get("confidence", 1.0)),
                    notes=(
                        f"Runtime-owned {planner_role.value} boundary synthesized from patch_map for geometry-intake planning."
                    ),
                    unresolved_items=self._default_unresolved_items_for_boundary(
                        role=planner_role,
                        condition_type=str(patch.get("candidate_type", planner_role.value)),
                        planning_inputs=planning_inputs,
                    ),
                )
            )
            used_patch_names.add(patch_name)

        return boundary_conditions

    def _resolve_patch_names_for_mapping(
        self,
        *,
        boundary_name: str,
        planner_role: BoundaryRole,
        patches: list[dict[str, Any]],
        used_patch_names: set[str],
    ) -> list[str]:
        normalized_boundary_name = boundary_name.strip().lower()
        exact_matches = [
            str(patch.get("patch_name"))
            for patch in patches
            if str(patch.get("patch_name", "")).strip().lower() == normalized_boundary_name
        ]
        if exact_matches:
            return exact_matches

        role_matches = [
            str(patch.get("patch_name"))
            for patch in patches
            if self._role_from_patch_type(patch.get("patch_type")) == planner_role
            and str(patch.get("patch_name")) not in used_patch_names
        ]
        if len(role_matches) == 1:
            return role_matches
        if planner_role in {BoundaryRole.WALL, BoundaryRole.FARFIELD, BoundaryRole.INTERFACE} and role_matches:
            return role_matches
        if role_matches:
            return [role_matches[0]]
        return []

    def _default_condition_for_role(
        self,
        *,
        role: BoundaryRole,
        condition_type: str,
        overrides: dict[str, Any],
    ) -> tuple[FieldType, BCType, float]:
        inlet_velocity = float(overrides.get("inlet_velocity", 10.0))
        lid_velocity = float(overrides.get("lid_velocity", inlet_velocity))
        outlet_pressure = float(overrides.get("outlet_pressure", 0.0))
        condition_hint = condition_type.lower()

        if role == BoundaryRole.WALL and "moving_wall_velocity" in condition_hint:
            return FieldType.U, BCType.MOVING_WALL_VELOCITY, lid_velocity
        if role in {BoundaryRole.INLET, BoundaryRole.FARFIELD} or "velocity" in condition_hint:
            return FieldType.U, BCType.FIXED_VALUE, inlet_velocity
        if role == BoundaryRole.OUTLET or "pressure" in condition_hint:
            return FieldType.P, BCType.FIXED_VALUE, outlet_pressure
        if role in {BoundaryRole.SYMMETRY, BoundaryRole.INTERFACE}:
            return FieldType.U, BCType.ZERO_GRADIENT, 0.0
        if role == BoundaryRole.EMPTY:
            return FieldType.U, BCType.EMPTY, 0.0
        return FieldType.U, BCType.FIXED_VALUE, 0.0

    @staticmethod
    def _planner_role_from_intake_role(role: IntakeBoundaryRole) -> BoundaryRole:
        return BoundaryRole(role.value)

    @staticmethod
    def _role_from_patch_type(value: Any) -> BoundaryRole:
        mapping = {
            "inlet": BoundaryRole.INLET,
            "outlet": BoundaryRole.OUTLET,
            "wall": BoundaryRole.WALL,
            "symmetry": BoundaryRole.SYMMETRY,
            "interface": BoundaryRole.INTERFACE,
            "farfield": BoundaryRole.FARFIELD,
            "empty": BoundaryRole.EMPTY,
        }
        return mapping.get(str(value), BoundaryRole.WALL)

    @staticmethod
    def _coerce_enum(value: Any, enum_cls: Any, default: Any) -> Any:
        if value is None:
            return default
        if isinstance(value, enum_cls):
            return value
        return enum_cls(value)

    def _collect_notes(
        self,
        *,
        case_type: CaseType,
        boundary_conditions: list[BoundaryConditionSpec],
        mesh_readiness: dict[str, Any],
        mesh_quality: dict[str, Any],
        planning_inputs: GeometryPlanningInputs | None,
    ) -> tuple[list[str], list[str]]:
        assumptions = [
            f"Case type inferred as {case_type.value}",
            (
                "Boundary conditions were generated from geometry_intake bc_strategy"
                if planning_inputs is not None
                else "Boundary conditions were generated mechanically from Step 4 patch_map"
            ),
        ]
        warnings = list(mesh_readiness.get("warnings", []))
        warnings.extend(mesh_quality.get("warnings", []))
        closed_cavity_mode = self._is_closed_cavity_fixture(planning_inputs)

        if planning_inputs is not None:
            assumptions.append(
                f"Mesh strategy '{planning_inputs.mesh_strategy.global_strategy}' passed through to planning"
            )
            assumptions.extend(planning_inputs.mesh_strategy.assumptions)
            assumptions.extend(planning_inputs.bc_strategy.assumptions)
            warnings.extend(planning_inputs.geometry_intake_report.warnings)
            warnings.extend(planning_inputs.repair_plan.open_questions)
            warnings.extend(planning_inputs.repair_plan.risk_notes)
            if closed_cavity_mode:
                assumptions.append(
                    "Closed cavity specialization is active: no inlet/outlet pair is expected and the lid is treated as a moving wall."
                )

        unresolved = [item.patch_name for item in boundary_conditions if item.unresolved_items]
        if unresolved:
            warnings.append(f"Manual review recommended for patches: {', '.join(unresolved)}")
        if (not closed_cavity_mode) and not any(item.role == BoundaryRole.INLET for item in boundary_conditions):
            warnings.append("No inlet boundary detected")
        if (not closed_cavity_mode) and not any(
            item.role in {BoundaryRole.OUTLET, BoundaryRole.FARFIELD} for item in boundary_conditions
        ):
            warnings.append("No outlet or farfield boundary detected")

        return self._dedupe_messages(assumptions), self._dedupe_messages(warnings)

    def _build_mesh_inputs(
        self,
        *,
        mesh_readiness_path: str,
        patch_map_path: str,
        mesh_quality_path: str | None,
        planning_inputs: GeometryPlanningInputs | None,
    ) -> dict[str, Any]:
        mesh_inputs: dict[str, Any] = {
            "mesh_readiness_path": mesh_readiness_path,
            "patch_map_path": patch_map_path,
            "mesh_quality_path": mesh_quality_path,
        }
        if planning_inputs is not None:
            mesh_inputs.update(
                {
                    "mesh_strategy": planning_inputs.mesh_strategy.model_dump(mode="json"),
                    "repair_plan": planning_inputs.repair_plan.model_dump(mode="json"),
                }
            )
        return mesh_inputs

    def _build_planning_advisory(
        self,
        *,
        case_type: CaseType,
        turbulence: TurbulenceModel,
        boundary_conditions: list[BoundaryConditionSpec],
        planning_inputs: GeometryPlanningInputs | None,
    ) -> PlanningAdvisoryBlock:
        candidate_entries = self.case_learning_service.retrieve_entries(recommended_consumer="planning")
        query = self._build_planning_advisory_query(
            case_type=case_type,
            turbulence=turbulence,
            boundary_conditions=boundary_conditions,
            planning_inputs=planning_inputs,
            candidate_entries=candidate_entries,
        )
        operator_notes = [
            "Case-learning planning hints are advisory only and did not mutate physics-critical settings.",
        ]

        if query.geometry_family is None:
            operator_notes.append(
                "Geometry family was not available from the current planning inputs, so case-learning retrieval was skipped."
            )
            return PlanningAdvisoryBlock(
                status="insufficient_context",
                query=query,
                operator_notes=self._dedupe_messages(operator_notes),
            )

        matched_entries = [
            entry
            for entry in candidate_entries
            if entry.geometry_family == query.geometry_family
            and entry.flow_domain == query.flow_domain
            and entry.flow_regime == query.flow_regime
        ]
        if not matched_entries:
            operator_notes.append(
                f"No planning learning entries matched geometry_family={query.geometry_family}, "
                f"flow_domain={query.flow_domain}, flow_regime={query.flow_regime}."
            )
            return PlanningAdvisoryBlock(
                status="no_match",
                query=query,
                operator_notes=self._dedupe_messages(operator_notes),
            )

        sorted_entries = sorted(matched_entries, key=self._planning_entry_sort_key)
        hints = [self._build_planning_advisory_hint(entry, query) for entry in sorted_entries]
        operator_notes.append(
            f"Matched {len(hints)} learning {'entry' if len(hints) == 1 else 'entries'} on "
            f"geometry_family={query.geometry_family}, flow_domain={query.flow_domain}, flow_regime={query.flow_regime}."
        )
        operator_notes.append(
            "Boundary-role and condition-type overlaps are reported per hint to explain why each entry was considered relevant."
        )
        return PlanningAdvisoryBlock(
            status="matched",
            query=query,
            matched_entry_ids=[entry.entry_id for entry in sorted_entries],
            hints=hints,
            operator_notes=self._dedupe_messages(operator_notes),
        )

    def _build_planning_advisory_query(
        self,
        *,
        case_type: CaseType,
        turbulence: TurbulenceModel,
        boundary_conditions: list[BoundaryConditionSpec],
        planning_inputs: GeometryPlanningInputs | None,
        candidate_entries: list[CaseKnowledgeEntry],
    ) -> PlanningAdvisoryQuery:
        return PlanningAdvisoryQuery(
            geometry_family=self._resolve_learning_geometry_family(planning_inputs, candidate_entries),
            flow_domain=(
                "external_flow"
                if case_type == CaseType.EXTERNAL_FLOW_STEADY
                else "internal_flow"
            ),
            flow_regime=turbulence.value,
            boundary_roles=sorted({item.role.value for item in boundary_conditions}),
            condition_types=sorted(
                {
                    str(item.source_candidate_type)
                    for item in boundary_conditions
                    if item.source_candidate_type
                }
            ),
            special_runtime_patches=self._extract_special_runtime_patches(boundary_conditions),
        )

    @staticmethod
    def _resolve_learning_geometry_family(
        planning_inputs: GeometryPlanningInputs | None,
        candidate_entries: list[CaseKnowledgeEntry],
    ) -> str | None:
        if planning_inputs is None:
            return None

        metadata = planning_inputs.geometry_semantics.metadata or {}
        simple_geometry = metadata.get("simple_geometry") or {}
        for candidate in (
            simple_geometry.get("fixture_type"),
            metadata.get("fixture_type"),
            metadata.get("fixture_name"),
        ):
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()

        geometry_id = planning_inputs.geometry_semantics.geometry_id
        for entry in candidate_entries:
            if entry.case_identity.geometry_id == geometry_id:
                return entry.geometry_family
        return None

    @staticmethod
    def _is_closed_cavity_fixture(
        planning_inputs: GeometryPlanningInputs | None,
    ) -> bool:
        if planning_inputs is None:
            return False
        metadata = planning_inputs.geometry_semantics.metadata or {}
        simple_geometry = metadata.get("simple_geometry") or {}
        fixture_type = str(simple_geometry.get("fixture_type") or metadata.get("fixture_type") or "")
        return fixture_type == "lid_driven_cavity"

    @staticmethod
    def _extract_special_runtime_patches(
        boundary_conditions: list[BoundaryConditionSpec],
    ) -> list[str]:
        special_runtime_patches: list[str] = []
        if any(item.role == BoundaryRole.EMPTY for item in boundary_conditions):
            special_runtime_patches.append("empty_planar_proxy")
        return special_runtime_patches

    def _default_unresolved_items_for_boundary(
        self,
        *,
        role: BoundaryRole,
        condition_type: str,
        planning_inputs: GeometryPlanningInputs | None,
    ) -> list[str]:
        if role != BoundaryRole.WALL:
            return []

        condition_hint = condition_type.lower()
        if "moving_wall_velocity" in condition_hint:
            return []
        if self._is_closed_cavity_fixture(planning_inputs) and "no_slip_wall" in condition_hint:
            return []
        return ["Confirm wall roughness if needed"]

    def _build_planning_advisory_hint(
        self,
        entry: CaseKnowledgeEntry,
        query: PlanningAdvisoryQuery,
    ) -> PlanningAdvisoryHint:
        return PlanningAdvisoryHint(
            source_entry_id=entry.entry_id,
            source_fixture_name=entry.case_identity.fixture_name,
            source_case_role=entry.benchmark_status.case_role,
            match=self._build_planning_advisory_match(entry, query),
            success_pattern=(
                self._first_non_empty_value(entry.success_lessons)
                or entry.bc_pattern.summary
            ),
            known_caveat=self._first_non_empty_value(
                entry.physics_validation_result.caveats,
                entry.failure_or_limit_lessons,
                entry.applicability_boundary,
            ),
            applicability_boundary=entry.applicability_boundary,
            confidence_level=entry.confidence_level.value,
            confidence_summary=self._build_confidence_summary(entry),
            evidence_summary=self._build_evidence_summary(entry),
            evidence_links=entry.evidence_links,
        )

    @staticmethod
    def _build_planning_advisory_match(
        entry: CaseKnowledgeEntry,
        query: PlanningAdvisoryQuery,
    ) -> PlanningAdvisoryMatch:
        matched_dimensions: list[str] = []
        if entry.geometry_family == query.geometry_family:
            matched_dimensions.append("geometry_family")
        if entry.flow_domain == query.flow_domain:
            matched_dimensions.append("flow_domain")
        if entry.flow_regime == query.flow_regime:
            matched_dimensions.append("flow_regime")

        boundary_roles_overlap = sorted(set(entry.bc_pattern.boundary_roles) & set(query.boundary_roles))
        if boundary_roles_overlap:
            matched_dimensions.append("boundary_roles")

        condition_types_overlap = sorted(set(entry.bc_pattern.condition_types) & set(query.condition_types))
        if condition_types_overlap:
            matched_dimensions.append("condition_types")

        special_runtime_patches_overlap = sorted(
            set(entry.bc_pattern.special_runtime_patches) & set(query.special_runtime_patches)
        )
        if special_runtime_patches_overlap:
            matched_dimensions.append("special_runtime_patches")

        return PlanningAdvisoryMatch(
            matched_dimensions=matched_dimensions,
            boundary_roles_overlap=boundary_roles_overlap,
            condition_types_overlap=condition_types_overlap,
            special_runtime_patches_overlap=special_runtime_patches_overlap,
        )

    @staticmethod
    def _build_confidence_summary(entry: CaseKnowledgeEntry) -> str:
        comparison_status = (
            entry.physics_validation_result.comparison_status
            or entry.physics_validation_result.validation_status
        )
        benchmark_mode = (
            "benchmark_case"
            if entry.benchmark_status.is_benchmark_case
            else (entry.benchmark_status.validation_mode or entry.benchmark_status.case_role)
        )
        return (
            f"{entry.confidence_level.value} confidence; eligibility={entry.eligibility.value}; "
            f"comparison_status={comparison_status or 'none'}; benchmark_mode={benchmark_mode}."
        )

    @staticmethod
    def _build_evidence_summary(entry: CaseKnowledgeEntry) -> str:
        qa = entry.physics_validation_result.qa_summary or {}
        qa_summary = (
            f"physics_can_proceed={qa.get('physics_can_proceed')}, "
            f"mesh_validation_passed={qa.get('mesh_validation_passed')}"
            if qa
            else "qa_summary=missing"
        )
        linked_artifacts = ", ".join(
            key
            for key in ("runtime_report", "comparison_artifact", "bc_strategy", "mesh_strategy")
            if key in entry.evidence_links
        )
        comparison_target = entry.physics_validation_result.comparison_target or "none"
        return (
            f"validation_status={entry.physics_validation_result.validation_status}; "
            f"comparison_target={comparison_target}; "
            f"{qa_summary}; linked_artifacts={linked_artifacts or 'none'}."
        )

    @staticmethod
    def _planning_entry_sort_key(entry: CaseKnowledgeEntry) -> tuple[int, int, str]:
        confidence_rank = {"high": 0, "medium": 1, "low": 2}
        case_role_rank = 0 if not entry.benchmark_status.is_benchmark_case else 1
        return (
            confidence_rank.get(entry.confidence_level.value, 3),
            case_role_rank,
            entry.entry_id,
        )

    @staticmethod
    def _first_non_empty_value(*candidates: Any) -> str | None:
        for candidate in candidates:
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
            if isinstance(candidate, (list, tuple)):
                for item in candidate:
                    if isinstance(item, str) and item.strip():
                        return item.strip()
        return None

    def _build_physics_plan(
        self,
        plan: CasePlan,
        planning_inputs: GeometryPlanningInputs,
    ) -> PhysicsPlanArtifact:
        return PhysicsPlanArtifact(
            case_id=plan.case_id,
            solver=plan.solver.value,
            turbulence_model=plan.turbulence_model.value,
            flow_regime=(
                "external_flow"
                if plan.case_type == CaseType.EXTERNAL_FLOW_STEADY
                else "internal_flow"
            ),
            boundary_strategy=planning_inputs.bc_strategy.strategy_name,
            mesh_strategy=planning_inputs.mesh_strategy.global_strategy,
            assumptions=self._dedupe_messages(
                [
                    *plan.assumptions,
                    *planning_inputs.mesh_strategy.assumptions,
                    *planning_inputs.bc_strategy.assumptions,
                    *planning_inputs.initial_field_priors.assumptions,
                ]
            ),
            source_artifacts={
                "geometry_semantics": planning_inputs.geometry_intake_report.source_artifacts.get("geometry_semantics", ""),
                "repair_plan": planning_inputs.geometry_intake_report.source_artifacts.get("repair_plan", ""),
                "mesh_strategy": planning_inputs.geometry_intake_report.source_artifacts.get("mesh_strategy", ""),
                "bc_strategy": planning_inputs.geometry_intake_report.source_artifacts.get("bc_strategy", ""),
                "initial_field_priors": planning_inputs.geometry_intake_report.source_artifacts.get("initial_field_priors", ""),
            },
            metadata={
                "case_type": plan.case_type.value,
                "initial_field_prior_count": len(planning_inputs.initial_field_priors.priors),
                "repair_action_count": len(planning_inputs.repair_plan.actions),
                "geometry_id": planning_inputs.geometry_semantics.geometry_id,
            },
        )

    def _load_geometry_planning_inputs(
        self,
        bundle_dir: Path,
        report: GeometryIntakeReport,
    ) -> GeometryPlanningInputs:
        return GeometryPlanningInputs(
            geometry_semantics=self._load_contract_artifact(
                bundle_dir / "geometry_semantics.json",
                GeometrySemanticsArtifact,
            ),
            repair_plan=self._load_contract_artifact(
                bundle_dir / "repair_plan.json",
                RepairPlanArtifact,
            ),
            mesh_strategy=self._load_contract_artifact(
                bundle_dir / "mesh_strategy.json",
                MeshStrategyArtifact,
            ),
            bc_strategy=self._load_contract_artifact(
                bundle_dir / "bc_strategy.json",
                BCStrategyArtifact,
            ),
            initial_field_priors=self._load_contract_artifact(
                bundle_dir / "initial_field_priors.json",
                InitialFieldPriorsArtifact,
            ),
            geometry_intake_report=report,
        )

    @staticmethod
    def _load_contract_artifact(path: Path, model_class: type[Any]) -> Any:
        return model_class.model_validate_json(path.read_text(encoding="utf-8"))

    def _persist_geometry_planning_inputs(
        self,
        *,
        case_id: int,
        planning_inputs: GeometryPlanningInputs,
        intake_paths: dict[str, Path],
        db: Session,
    ) -> list[PersistedArtifactSpec]:
        specs = [
            PersistedArtifactSpec(
                artifact_type=ArtifactType.GEOMETRY_SEMANTICS,
                file_path=intake_paths["geometry_semantics"],
                relative_path="artifacts/geometry_intake/geometry_semantics.json",
                metadata={"geometry_id": planning_inputs.geometry_semantics.geometry_id},
            ),
            PersistedArtifactSpec(
                artifact_type=ArtifactType.REPAIR_PLAN,
                file_path=intake_paths["repair_plan"],
                relative_path="artifacts/geometry_intake/repair_plan.json",
                metadata={"action_count": len(planning_inputs.repair_plan.actions)},
            ),
            PersistedArtifactSpec(
                artifact_type=ArtifactType.MESH_STRATEGY,
                file_path=intake_paths["mesh_strategy"],
                relative_path="artifacts/geometry_intake/mesh_strategy.json",
                metadata={"global_strategy": planning_inputs.mesh_strategy.global_strategy},
            ),
            PersistedArtifactSpec(
                artifact_type=ArtifactType.BC_STRATEGY,
                file_path=intake_paths["bc_strategy"],
                relative_path="artifacts/geometry_intake/bc_strategy.json",
                metadata={"strategy_name": planning_inputs.bc_strategy.strategy_name},
            ),
            PersistedArtifactSpec(
                artifact_type=ArtifactType.INITIAL_FIELD_PRIORS,
                file_path=intake_paths["initial_field_priors"],
                relative_path="artifacts/geometry_intake/initial_field_priors.json",
                metadata={"prior_count": len(planning_inputs.initial_field_priors.priors)},
            ),
            PersistedArtifactSpec(
                artifact_type=ArtifactType.GEOMETRY_INTAKE_REPORT,
                file_path=intake_paths["geometry_intake_report"],
                relative_path="artifacts/geometry_intake/geometry_intake_report.json",
                metadata={
                    "can_proceed": planning_inputs.geometry_intake_report.can_proceed,
                    "blocking_failures": planning_inputs.geometry_intake_report.blocking_failures,
                },
            ),
        ]
        payloads = {
            ArtifactType.GEOMETRY_SEMANTICS: planning_inputs.geometry_semantics,
            ArtifactType.REPAIR_PLAN: planning_inputs.repair_plan,
            ArtifactType.MESH_STRATEGY: planning_inputs.mesh_strategy,
            ArtifactType.BC_STRATEGY: planning_inputs.bc_strategy,
            ArtifactType.INITIAL_FIELD_PRIORS: planning_inputs.initial_field_priors,
            ArtifactType.GEOMETRY_INTAKE_REPORT: planning_inputs.geometry_intake_report,
        }

        for spec in specs:
            self._write_model(spec.file_path, payloads[spec.artifact_type])
            self._upsert_artifact_record(
                case_id=case_id,
                artifact_type=spec.artifact_type,
                relative_path=spec.relative_path,
                file_path=spec.file_path,
                db=db,
                metadata=spec.metadata,
            )

        return specs

    @staticmethod
    def _write_model(path: Path, model: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if hasattr(model, "model_dump_json"):
            path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
            return
        path.write_text(json.dumps(model, indent=2), encoding="utf-8")

    def _resolve_geometry_id(
        self,
        *,
        case: Case,
        requested_geometry_id: str | None,
        bundle_dir: Path,
    ) -> tuple[str, str]:
        if requested_geometry_id:
            return requested_geometry_id, "request"

        metadata = case.metadata_json or {}
        if isinstance(metadata, dict):
            for candidate_key in ("geometry_id", "source_geometry_id"):
                candidate = metadata.get(candidate_key)
                if candidate:
                    return str(candidate), f"case.metadata_json.{candidate_key}"

        inferred = self._infer_bundle_geometry_id(bundle_dir)
        if inferred:
            return inferred, "bundle"
        return f"case-{case.id}-geometry", "fallback"

    @staticmethod
    def _infer_bundle_geometry_id(bundle_dir: Path) -> str | None:
        if not bundle_dir.exists():
            return None
        for filename in (
            "geometry_semantics.json",
            "repair_plan.json",
            "mesh_strategy.json",
            "bc_strategy.json",
            "initial_field_priors.json",
        ):
            candidate = bundle_dir / filename
            if not candidate.exists():
                continue
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            geometry_id = payload.get("geometry_id")
            if geometry_id:
                return str(geometry_id)
        return None

    def _upsert_artifact_record(
        self,
        *,
        case_id: int,
        artifact_type: ArtifactType,
        relative_path: str,
        file_path: Path,
        db: Session,
        metadata: dict[str, Any] | None = None,
    ) -> Artifact:
        size_bytes = file_path.stat().st_size if file_path.exists() else None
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
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = metadata or {}
        artifact.size_bytes = size_bytes
        db.add(artifact)
        db.flush()
        return artifact

    @staticmethod
    def _dedupe_messages(messages: Iterable[str]) -> list[str]:
        deduped: list[str] = []
        for message in messages:
            if message and message not in deduped:
                deduped.append(message)
        return deduped
