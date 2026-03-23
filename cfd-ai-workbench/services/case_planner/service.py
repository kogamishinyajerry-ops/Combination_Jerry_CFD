"""Case Planner Service - minimal Step 5 orchestration."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any

import yaml

from core.storage.paths import get_path_manager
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
    NumericalSettings,
    PhysicalProperties,
    RuntimeSettings,
    SolverType,
    TemporalMode,
    TurbulenceModel,
)


class CasePlannerService:
    def __init__(self, config: CasePlannerConfig | None = None) -> None:
        self.config = config or CasePlannerConfig()

    def plan_case(
        self,
        case_id: int,
        mesh_readiness_path: str,
        patch_map_path: str,
        mesh_quality_path: str | None = None,
        user_overrides: dict[str, Any] | None = None,
        output_dir: str | None = None,
    ) -> CasePlan:
        mesh_readiness = self._load_mesh_readiness(mesh_readiness_path)
        patch_map = self._load_json(patch_map_path)
        mesh_quality = self._load_json(mesh_quality_path) if mesh_quality_path else {}
        overrides = user_overrides or {}

        case_type = self._resolve_case_type(patch_map, overrides)
        solver = self._coerce_enum(overrides.get("solver"), SolverType, self.config.default_solver)
        turbulence = self._coerce_enum(overrides.get("turbulence_model"), TurbulenceModel, self.config.default_turbulence)
        template = self._load_template(case_type, solver, turbulence)

        physical_properties = self._resolve_physical_properties(template, overrides)
        numerical_settings = self._resolve_numerical_settings(template, overrides)
        runtime_settings = self._resolve_runtime_settings(template, overrides)
        boundary_conditions = self._generate_boundary_conditions(patch_map, overrides)
        assumptions, warnings = self._collect_notes(case_type, boundary_conditions, mesh_readiness, mesh_quality)

        metadata = {
            "template_file": str(self._get_template_path(case_type, solver)),
            "planner_version": "v1",
            "mesh_readiness_path": mesh_readiness_path,
            "patch_map_path": patch_map_path,
            "mesh_quality_path": mesh_quality_path,
        }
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
            mesh_inputs={
                "mesh_readiness_path": mesh_readiness_path,
                "patch_map_path": patch_map_path,
                "mesh_quality_path": mesh_quality_path,
            },
            assumptions=assumptions,
            warnings=warnings,
            user_inputs=overrides,
            metadata=metadata,
        )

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
            "boundary_mapping_report": step5_dir / "boundary_mapping_report.json",
            "solver_readiness": step5_dir / "solver_readiness.json",
            "case_generation_report": step5_dir / "case_generation_report.json",
            "foam_case_dir": step5_dir / "openfoam_case",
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

    def _resolve_case_type(self, patch_map: dict[str, Any], overrides: dict[str, Any]) -> CaseType:
        override = overrides.get("case_type")
        if override is not None:
            return self._coerce_enum(override, CaseType, CaseType.EXTERNAL_FLOW_STEADY)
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

    def _generate_boundary_conditions(self, patch_map: dict[str, Any], overrides: dict[str, Any]) -> list[BoundaryConditionSpec]:
        inlet_velocity = float(overrides.get("inlet_velocity", 10.0))
        outlet_pressure = float(overrides.get("outlet_pressure", 0.0))
        boundary_conditions: list[BoundaryConditionSpec] = []
        for patch in patch_map.get("patches", []):
            patch_name = patch.get("patch_name", "unknown")
            role = self._role_from_patch_type(patch.get("patch_type"))
            if role == BoundaryRole.INLET:
                field_name = FieldType.U
                bc_type = BCType.FIXED_VALUE
                value = inlet_velocity
            elif role == BoundaryRole.OUTLET:
                field_name = FieldType.P
                bc_type = BCType.FIXED_VALUE
                value = outlet_pressure
            elif role == BoundaryRole.SYMMETRY:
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

    @staticmethod
    def _role_from_patch_type(value: Any) -> BoundaryRole:
        mapping = {
            "inlet": BoundaryRole.INLET,
            "outlet": BoundaryRole.OUTLET,
            "wall": BoundaryRole.WALL,
            "symmetry": BoundaryRole.SYMMETRY,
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

    @staticmethod
    def _collect_notes(
        case_type: CaseType,
        boundary_conditions: list[BoundaryConditionSpec],
        mesh_readiness: dict[str, Any],
        mesh_quality: dict[str, Any],
    ) -> tuple[list[str], list[str]]:
        assumptions = [
            f"Case type inferred as {case_type.value}",
            "Boundary conditions were generated mechanically from Step 4 patch_map",
        ]
        warnings = list(mesh_readiness.get("warnings", []))
        warnings.extend(mesh_quality.get("warnings", []))
        unresolved = [item.patch_name for item in boundary_conditions if item.unresolved_items]
        if unresolved:
            warnings.append(f"Manual review recommended for patches: {', '.join(unresolved)}")
        if not any(item.role == BoundaryRole.INLET for item in boundary_conditions):
            warnings.append("No inlet boundary detected")
        if not any(item.role == BoundaryRole.OUTLET for item in boundary_conditions):
            warnings.append("No outlet boundary detected")
        return assumptions, warnings
