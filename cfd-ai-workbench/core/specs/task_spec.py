"""
TaskSpec — Task definition object.

Captures the full lifecycle of a CFD task from natural language input
through structured decomposition to execution planning.

Used by:
  - Task Intake (Phase 1): NL → structured task
  - TaskSpec Builder: Enrichment and validation
  - Task State Machine: Execution tracking
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class TaskType(str, Enum):
    """Type of CFD task being requested."""
    POSTPROCESS = "postprocess"          # Phase 1: Post-processing only
    REPORT = "report"                    # Phase 1: Report generation
    FULL_PIPELINE = "full_pipeline"      # Phase 2: Complete CFD pipeline
    PARAMETER_STUDY = "parameter_study"  # Phase 2: Parametric sweep
    ANALOGICAL = "analogical"            # Phase 3: Unknown case analogy
    EXPLORATORY = "exploratory"          # Phase 3: Low-cost trial


class TaskPriority(str, Enum):
    """Task priority level."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskDecomposition(BaseModel):
    """Structured breakdown of a task into sub-steps."""

    step_id: str = Field(description="Unique step identifier")
    step_name: str = Field(description="Human-readable step name")
    step_type: str = Field(description="Step category (mesh, case, run, postprocess, report)")
    description: str = Field(description="What this step accomplishes")
    depends_on: list[str] = Field(
        default_factory=list,
        description="Step IDs this step depends on",
    )
    estimated_cost: Optional[str] = Field(
        default=None,
        description="Estimated computational cost (low/medium/high)",
    )
    automation_level: Optional[str] = Field(
        default=None,
        description="Required automation level (L0/L1/L2/L3)",
    )
    parameters: dict = Field(
        default_factory=dict,
        description="Step-specific parameters",
    )
    completed: bool = Field(default=False, description="Whether this step is done")


class NLInput(BaseModel):
    """Natural language input from engineer."""

    raw_text: str = Field(description="Original natural language instruction")
    language: str = Field(default="zh", description="Language code (zh/en)")
    context_case_id: Optional[str] = Field(
        default=None,
        description="Case context if operating on existing case",
    )
    context_fields: list[str] = Field(
        default_factory=list,
        description="Available fields/variables in context",
    )


class TaskSpec(SpecBase):
    """
    Complete task definition from NL input through structured decomposition.

    Lifecycle:
    1. Engineer provides NL input
    2. System parses into structured task_type + parameters
    3. System decomposes into steps
    4. Gate engine validates completeness
    5. Execution proceeds through Task State Machine
    """

    # Input
    nl_input: Optional[NLInput] = Field(
        default=None,
        description="Original natural language input from engineer",
    )

    # Structured interpretation
    task_type: TaskType = Field(
        default=TaskType.POSTPROCESS,
        description="Classified task type",
    )
    task_name: str = Field(
        default="",
        description="Derived task name",
    )
    priority: TaskPriority = Field(
        default=TaskPriority.MEDIUM,
        description="Task priority",
    )

    # Domain context
    simulation_type: Optional[str] = Field(
        default=None,
        description="Simulation type (external_flow, internal_flow, etc.)",
    )
    solver_type: Optional[str] = Field(
        default=None,
        description="Target solver (simpleFoam, pimpleFoam, etc.)",
    )
    case_directory: Optional[str] = Field(
        default=None,
        description="Path to the case or results directory",
    )

    # Decomposition
    decomposition: list[TaskDecomposition] = Field(
        default_factory=list,
        description="Structured breakdown of the task",
    )

    # Linked specs
    component_spec_refs: list[str] = Field(
        default_factory=list,
        description="ComponentSpec IDs needed for this task",
    )
    procedure_spec_refs: list[str] = Field(
        default_factory=list,
        description="ProcedureSpec IDs needed for this task",
    )
    report_spec_ref: Optional[str] = Field(
        default=None,
        description="ReportSpec ID to apply for reporting",
    )

    # Execution state
    automation_level_required: str = Field(
        default="L0",
        description="Minimum automation level required (L0–L3)",
    )
    authorized: bool = Field(
        default=False,
        description="Whether engineer has authorized execution",
    )

    def add_step(self, step: TaskDecomposition) -> None:
        """Add a decomposition step."""
        self.decomposition.append(step)

    def mark_step_complete(self, step_id: str) -> None:
        """Mark a decomposition step as completed."""
        for step in self.decomposition:
            if step.step_id == step_id:
                step.completed = True
                break

    @property
    def is_fully_decomposed(self) -> bool:
        """Check if all steps are defined."""
        return len(self.decomposition) > 0

    @property
    def completion_ratio(self) -> float:
        """Fraction of completed steps."""
        if not self.decomposition:
            return 0.0
        return sum(1 for s in self.decomposition if s.completed) / len(self.decomposition)
