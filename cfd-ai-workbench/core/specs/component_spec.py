"""
ComponentSpec — Component standard knowledge object.

Captures the engineering knowledge about a specific CFD component
(geometry, boundary conditions, mesh strategy, solver settings).

Used by:
  - Teach Bench (Phase 2): Knowledge compilation target
  - Autopilot (Phase 2): Parameter assembly source
  - Analogy (Phase 3): Similarity target for component matching
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class ComponentType(str, Enum):
    """Type of CFD component."""
    INLET = "inlet"
    OUTLET = "outlet"
    WALL = "wall"
    SYMMETRY = "symmetry"
    PERIODIC = "periodic"
    INTERFACE = "interface"
    BAFFLE = "baffle"
    FAN = "fan"
    POROUS_ZONE = "porous_zone"
    HEAT_SOURCE = "heat_source"
    FLUID_REGION = "fluid_region"
    SOLID_REGION = "solid_region"
    FARFIELD = "farfield"
    CUSTOM = "custom"


class BoundaryConditionDef(BaseModel):
    """Standard boundary condition definition for a component."""

    bc_name: str = Field(description="Boundary condition name (e.g., 'fixedValue')")
    field: str = Field(description="Field name (e.g., 'U', 'p', 'T')")
    bc_type: str = Field(description="OpenFOAM BC type string")
    value: Optional[str] = Field(
        default=None,
        description="Value expression (may contain placeholders)",
    )
    parameters: dict = Field(
        default_factory=dict,
        description="Additional BC parameters",
    )
    rationale: Optional[str] = Field(
        default=None,
        description="Engineering rationale for this BC choice",
    )


class MeshStrategyDef(BaseModel):
    """Standard mesh strategy for a component."""

    mesh_type: str = Field(
        default="snappyHexMesh",
        description="Mesh generation strategy",
    )
    refinement_level: int = Field(
        default=2,
        ge=0,
        le=10,
        description="Refinement level near this component",
    )
    boundary_layers: Optional[int] = Field(
        default=None,
        description="Number of boundary layer cells",
    )
    y_plus_target: Optional[float] = Field(
        default=None,
        description="Target y+ value for wall resolution",
    )
    growth_ratio: float = Field(
        default=1.2,
        description="Boundary layer growth ratio",
    )
    max_cell_size: Optional[float] = Field(
        default=None,
        description="Maximum cell size near this component (m)",
    )
    parameters: dict = Field(
        default_factory=dict,
        description="Additional mesh parameters",
    )


class SolverSettingDef(BaseModel):
    """Standard solver settings relevant to this component."""

    turbulence_model: Optional[str] = Field(
        default=None,
        description="Recommended turbulence model",
    )
    wall_function: Optional[str] = Field(
        default=None,
        description="Wall function type if wall component",
    )
    numerical_schemes: dict = Field(
        default_factory=dict,
        description="Recommended numerical schemes near this component",
    )
    relaxation_factors: dict = Field(
        default_factory=dict,
        description="Recommended relaxation factors",
    )


class GeometryFeature(BaseModel):
    """Geometric feature description for a component."""

    feature_type: str = Field(description="Feature type (edge, face, region, etc.)")
    description: str = Field(description="Human-readable description")
    dimensions: Optional[dict] = Field(
        default=None,
        description="Key dimensions (length, area, etc.)",
    )
    location: Optional[dict] = Field(
        default=None,
        description="Spatial location or bounds",
    )


class ComponentSpec(SpecBase):
    """
    Standard knowledge about a CFD component.

    This is the "what it is and how to treat it" knowledge:
    - What type of component
    - How to set up its boundary conditions
    - How to mesh around it
    - What solver settings work best
    - What geometric features matter

    Compiled from engineer teaching sessions and corrections.
    """

    # Identity
    component_name: str = Field(
        description="Human-readable component name (e.g., 'velocity_inlet', 'wing_wall')",
    )
    component_type: ComponentType = Field(
        description="Classified component type",
    )
    description: str = Field(
        default="",
        description="Engineering description of this component",
    )

    # Applicable context
    applicable_simulation_types: list[str] = Field(
        default_factory=list,
        description="Simulation types this component is relevant to",
    )
    applicable_solver_types: list[str] = Field(
        default_factory=list,
        description="Solvers this component works with",
    )

    # Standard knowledge
    boundary_conditions: list[BoundaryConditionDef] = Field(
        default_factory=list,
        description="Standard boundary conditions for this component",
    )
    mesh_strategy: Optional[MeshStrategyDef] = Field(
        default=None,
        description="Standard mesh strategy for this component",
    )
    solver_settings: Optional[SolverSettingDef] = Field(
        default=None,
        description="Standard solver settings for this component",
    )

    # Geometry
    geometry_features: list[GeometryFeature] = Field(
        default_factory=list,
        description="Key geometric features of this component",
    )

    # Quality criteria
    quality_checks: list[str] = Field(
        default_factory=list,
        description="Quality checks that should pass for this component",
    )
    acceptance_criteria: dict = Field(
        default_factory=dict,
        description="Quantitative acceptance criteria (e.g., max y+, min mesh quality)",
    )

    # Embedding for similarity search (Phase 3)
    embedding_text: Optional[str] = Field(
        default=None,
        description="Text representation for vector embedding in similarity search",
    )

    def get_bc_for_field(self, field: str) -> Optional[BoundaryConditionDef]:
        """Get boundary condition definition for a specific field."""
        for bc in self.boundary_conditions:
            if bc.field == field:
                return bc
        return None
