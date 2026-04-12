"""
ProcedureSpec — Procedure standard knowledge object.

Captures the engineering workflow knowledge for a specific type of
CFD analysis — the "how to do it" knowledge, including step ordering,
parameter rules, and gate conditions.

Used by:
  - Teach Bench (Phase 2): Knowledge compilation target
  - Autopilot (Phase 2): Execution plan source
  - Analogy (Phase 3): Procedure similarity matching
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class ProcedureCategory(str, Enum):
    """Category of the procedure."""
    PREPROCESSING = "preprocessing"      # Geometry prep, domain building
    MESHING = "meshing"                  # Mesh generation
    CASE_SETUP = "case_setup"            # Case configuration
    SOLVING = "solving"                  # Solver execution
    POSTPROCESSING = "postprocessing"    # Result extraction
    REPORTING = "reporting"              # Report generation
    FULL_WORKFLOW = "full_workflow"       # End-to-end pipeline
    VALIDATION = "validation"            # Result validation


class ProcedureStep(BaseModel):
    """A single step within a procedure."""

    step_id: str = Field(description="Unique step identifier within procedure")
    step_name: str = Field(description="Human-readable step name")
    step_order: int = Field(description="Execution order (1-based)")
    category: ProcedureCategory = Field(description="Step category")
    description: str = Field(description="What this step does")

    # Execution details
    tool: str = Field(
        default="",
        description="Tool to execute (e.g., 'blockMesh', 'simpleFoam', 'paraview')",
    )
    command_template: Optional[str] = Field(
        default=None,
        description="Command template with parameter placeholders",
    )
    input_artifacts: list[str] = Field(
        default_factory=list,
        description="Expected input artifact types",
    )
    output_artifacts: list[str] = Field(
        default_factory=list,
        description="Expected output artifact types",
    )

    # Parameters
    parameters: dict = Field(
        default_factory=dict,
        description="Step parameters with defaults",
    )
    parameter_rules: list[str] = Field(
        default_factory=list,
        description="Rules for parameter selection (human-readable)",
    )

    # Gate conditions
    pre_conditions: list[str] = Field(
        default_factory=list,
        description="Conditions that must be true before this step",
    )
    post_conditions: list[str] = Field(
        default_factory=list,
        description="Conditions that must be true after this step",
    )
    failure_actions: list[str] = Field(
        default_factory=list,
        description="Actions to take on failure (retry, rollback, escalate)",
    )

    # Cost estimation
    estimated_duration_minutes: Optional[float] = Field(
        default=None,
        description="Estimated execution duration",
    )
    computational_cost: str = Field(
        default="low",
        description="Computational cost level (low/medium/high/very_high)",
    )

    # Dependencies
    depends_on_steps: list[str] = Field(
        default_factory=list,
        description="Step IDs that must complete before this step",
    )


class ExecutableTemplate(BaseModel):
    """
    Compiled executable template from a ProcedureSpec.

    This is the machine-ready version that the Autopilot can directly execute.
    """

    template_id: str = Field(description="Unique template identifier")
    procedure_spec_ref: str = Field(description="Source ProcedureSpec spec_id")
    version: int = Field(default=1, description="Template version")

    # Execution plan
    steps: list[dict] = Field(
        default_factory=list,
        description="Compiled execution steps with resolved parameters",
    )

    # Parameter schema
    required_inputs: dict = Field(
        default_factory=dict,
        description="Required input parameter schema",
    )
    default_values: dict = Field(
        default_factory=dict,
        description="Default parameter values",
    )

    # Validation
    validated_on_benchmarks: list[str] = Field(
        default_factory=list,
        description="Benchmark case IDs this template has been validated on",
    )
    last_validation_result: Optional[str] = Field(
        default=None,
        description="Result of last benchmark validation (pass/fail)",
    )


class ProcedureSpec(SpecBase):
    """
    Standard knowledge about how to execute a type of CFD analysis.

    This is the "recipe" — the ordered sequence of steps, parameters,
    tools, gates, and failure handling for a specific workflow type.

    Compiled from engineer teaching and corrections. Can be compiled
    into an ExecutableTemplate for Autopilot execution.
    """

    # Identity
    procedure_name: str = Field(
        description="Human-readable procedure name",
    )
    category: ProcedureCategory = Field(
        default=ProcedureCategory.FULL_WORKFLOW,
        description="Primary category of this procedure",
    )
    description: str = Field(
        default="",
        description="Engineering description of this procedure",
    )

    # Applicable context
    applicable_simulation_types: list[str] = Field(
        default_factory=list,
        description="Simulation types this procedure applies to",
    )
    applicable_solver_types: list[str] = Field(
        default_factory=list,
        description="Solver types this procedure works with",
    )
    applicable_component_types: list[str] = Field(
        default_factory=list,
        description="Component types this procedure handles",
    )

    # Steps
    steps: list[ProcedureStep] = Field(
        default_factory=list,
        description="Ordered list of procedure steps",
    )

    # Compiled template
    executable_template: Optional[ExecutableTemplate] = Field(
        default=None,
        description="Compiled executable template (if available)",
    )

    # Quality standards
    acceptance_criteria: dict = Field(
        default_factory=dict,
        description="Overall acceptance criteria for this procedure",
    )
    known_pitfalls: list[str] = Field(
        default_factory=list,
        description="Known failure modes and pitfalls",
    )
    recommended_practices: list[str] = Field(
        default_factory=list,
        description="Best practices for this procedure",
    )

    # Embedding for similarity search (Phase 3)
    embedding_text: Optional[str] = Field(
        default=None,
        description="Text for vector embedding in similarity search",
    )

    def get_step_by_id(self, step_id: str) -> Optional[ProcedureStep]:
        """Get a step by its ID."""
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None

    def get_steps_by_category(self, category: ProcedureCategory) -> list[ProcedureStep]:
        """Get all steps of a given category."""
        return [s for s in self.steps if s.category == category]

    @property
    def total_estimated_duration(self) -> float:
        """Sum of estimated durations across all steps (minutes)."""
        return sum(
            s.estimated_duration_minutes
            for s in self.steps
            if s.estimated_duration_minutes is not None
        )
