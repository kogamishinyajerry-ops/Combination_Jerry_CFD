"""Case Planner Configuration."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .schemas import (
    CaseType,
    NumericalSettings,
    PhysicalProperties,
    RuntimeSettings,
    SolverType,
    TemporalMode,
    TurbulenceModel,
)


class CasePlannerConfig(BaseModel):
    templates_dir: Path = Field(default=Path("services/case_planner/templates"))
    default_fluid: str = Field(default="air")
    default_solver: SolverType = Field(default=SolverType.SIMPLE_FOAM)
    default_turbulence: TurbulenceModel = Field(default=TurbulenceModel.K_EPSILON)
    enable_auto_case_type_detection: bool = Field(default=True)
    enable_auto_bc_detection: bool = Field(default=True)
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    allow_partial_case_with_warnings: bool = Field(default=True)


class TemplateConfig(BaseModel):
    case_type: CaseType
    solver: SolverType
    turbulence_model: TurbulenceModel
    physical_properties: PhysicalProperties
    default_boundary_conditions: dict[str, Any] = Field(default_factory=dict)
    numerical_settings: NumericalSettings
    runtime_settings: RuntimeSettings
    notes: list[str] = Field(default_factory=list)


class UserInputOverrides(BaseModel):
    case_type: CaseType | None = None
    solver: SolverType | None = None
    turbulence_model: TurbulenceModel | None = None
    physical_properties: PhysicalProperties | None = None
    inlet_velocity: float | None = None
    outlet_pressure: float | None = None
    end_time: float | None = None
    write_interval: float | None = None
    max_iterations: int | None = None
    notes: str | None = None


def create_default_physical_properties(fluid_type: str = "air") -> PhysicalProperties:
    if fluid_type == "water":
        return PhysicalProperties(fluid_name="water", density=998.2, kinematic_viscosity=1.004e-6)
    if fluid_type == "user_defined":
        return PhysicalProperties(fluid_name="user_defined", density=1.0, kinematic_viscosity=1e-5)
    return PhysicalProperties(fluid_name="air", density=1.225, kinematic_viscosity=1.5e-5)


def get_default_numerical_settings(solver: SolverType) -> NumericalSettings:
    notes = None
    if solver == SolverType.PIMPLE_FOAM_RESERVED:
        notes = "pimpleFoam is reserved in v1; simpleFoam defaults are used"
    return NumericalSettings(
        div_schemes_profile="Gauss linear corrected",
        laplacian_profile="Gauss linear corrected",
        grad_schemes_profile="Gauss linear corrected",
        solver_tolerances={"p": 1e-6, "U": 1e-6, "k": 1e-6, "epsilon": 1e-6},
        relaxation_factors={"p": 0.3, "U": 0.7, "k": 0.7, "epsilon": 0.7},
        max_iterations=500,
        notes=notes,
    )


def get_default_runtime_settings(temporal_mode: TemporalMode) -> RuntimeSettings:
    if temporal_mode == TemporalMode.TRANSIENT_RESERVED:
        return RuntimeSettings(
            start_time=0.0,
            end_time=1.0,
            write_interval=0.01,
            end_condition="endTime",
            notes="Transient mode is reserved in v1",
        )
    return RuntimeSettings(
        start_time=0.0,
        end_time=1000.0,
        write_interval=100.0,
        end_condition="steadyState",
    )
