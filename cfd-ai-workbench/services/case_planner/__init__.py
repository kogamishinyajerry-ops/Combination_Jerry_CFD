"""Case Planner Package - Generates case plans for OpenFOAM case generation"""

from .service import CasePlannerService
from .config import CasePlannerConfig, TemplateConfig, UserInputOverrides
from .schemas import (
    CaseType,
    TemporalMode,
    SolverType,
    TurbulenceModel,
    FluidType,
    BoundaryRole,
    FieldType,
    BCType,
    PhysicalProperties,
    BoundaryConditionSpec,
    NumericalSettings,
    PlanningAdvisoryBlock,
    PlanningAdvisoryHint,
    PlanningAdvisoryMatch,
    PlanningAdvisoryQuery,
    RuntimeSettings,
    CasePlan,
)

__all__ = [
    "CasePlannerService",
    "CasePlannerConfig",
    "TemplateConfig",
    "UserInputOverrides",
    "CaseType",
    "TemporalMode",
    "SolverType",
    "TurbulenceModel",
    "FluidType",
    "BoundaryRole",
    "FieldType",
    "BCType",
    "PhysicalProperties",
    "BoundaryConditionSpec",
    "NumericalSettings",
    "PlanningAdvisoryBlock",
    "PlanningAdvisoryHint",
    "PlanningAdvisoryMatch",
    "PlanningAdvisoryQuery",
    "RuntimeSettings",
    "CasePlan",
]
