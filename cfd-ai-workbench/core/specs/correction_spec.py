"""
CorrectionSpec — Correction record object.

The PRIMARY learning channel of the AI-CFD system. Every time an
engineer discovers an error and corrects the system's output, a
CorrectionSpec is mandatory — you cannot just fix the result and
move on.

Requirements (Section 9 of PRD):
  - Every correction must record: error type, erroneous output,
    correct output, human rationale, evidence, impact scope,
    root cause, remediation action, and replay requirement.
  - Must determine: affects this case only, this family, or globally.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class CorrectionType(str, Enum):
    """What kind of error was corrected."""
    BOUNDARY_CONDITION = "boundary_condition"    # Wrong BC
    MESH_STRATEGY = "mesh_strategy"              # Wrong mesh settings
    SOLVER_SETTING = "solver_setting"            # Wrong solver config
    PARAMETER_VALUE = "parameter_value"          # Wrong parameter value
    PROCEDURE_ORDER = "procedure_order"          # Wrong step ordering
    REPORT_CONTENT = "report_content"            # Wrong report content
    REPORT_STRUCTURE = "report_structure"        # Wrong report structure/order
    EXPLANATION = "explanation"                   # Wrong or misleading explanation
    VISUALIZATION = "visualization"              # Wrong chart/plot type or data
    ANALOGY_MAPPING = "analogy_mapping"           # Wrong similarity/analogy
    COMPONENT_CLASSIFICATION = "component_classification"  # Wrong component type
    GATE_DECISION = "gate_decision"              # Gate wrongly passed/blocked
    OTHER = "other"


class CorrectionScope(str, Enum):
    """Impact scope of the correction."""
    CASE = "case"         # Affects only this specific case
    FAMILY = "family"     # Affects a family of similar cases
    GLOBAL = "global"     # Affects all cases universally


class CorrectionImpact(str, Enum):
    """Severity of the impact."""
    COSMETIC = "cosmetic"       # Presentation-only issue
    MINOR = "minor"             # Minor numerical/config issue
    SIGNIFICANT = "significant" # Materially affects results
    CRITICAL = "critical"       # Could lead to wrong engineering decisions


class RootCause(BaseModel):
    """Structured root cause analysis."""

    category: str = Field(
        description="Root cause category (knowledge_gap, implementation_bug, "
                    "data_quality, model_limitation, ambiguity)",
    )
    description: str = Field(
        description="Human-readable root cause explanation",
    )
    affected_specs: list[str] = Field(
        default_factory=list,
        description="Spec IDs that need updating due to this root cause",
    )
    preventive_action: Optional[str] = Field(
        default=None,
        description="What should be done to prevent this class of errors",
    )


class RemediationAction(BaseModel):
    """Action taken to fix the spec/knowledge."""

    action_type: str = Field(
        description="Type of action (update_spec, add_rule, add_check, retrain, manual_fix)",
    )
    target_spec_type: Optional[str] = Field(
        default=None,
        description="Which spec type needs the fix",
    )
    target_spec_id: Optional[str] = Field(
        default=None,
        description="Specific spec ID to fix",
    )
    description: str = Field(
        description="What exactly was done",
    )
    applied: bool = Field(
        default=False,
        description="Whether this action has been applied",
    )
    requires_replay: bool = Field(
        default=False,
        description="Whether this fix requires benchmark replay",
    )


class CorrectionSpec(SpecBase):
    """
    Mandatory record of every human correction to the system.

    This is NOT optional. Section 9 of the PRD states:
    "任何人工发现的问题，不能只改结果，必须留下 CorrectionSpec，
     必须判断它影响个例、家族还是全局。"

    The system CANNOT learn without these records. Teaching is important,
    but correction is the PRIMARY learning channel.
    """

    # What went wrong
    correction_type: CorrectionType = Field(
        description="Classification of the error",
    )
    error_description: str = Field(
        description="Human-readable description of what was wrong",
    )
    erroneous_output: Optional[Any] = Field(
        default=None,
        description="The system's incorrect output (snapshot)",
    )
    correct_output: Optional[Any] = Field(
        default=None,
        description="The engineer's corrected output",
    )

    # Why it was wrong
    human_rationale: str = Field(
        description="Engineer's explanation of WHY it was wrong",
    )
    root_cause: Optional[RootCause] = Field(
        default=None,
        description="Structured root cause analysis",
    )

    # Impact assessment
    scope: CorrectionScope = Field(
        default=CorrectionScope.CASE,
        description="Does this affect one case, a family, or all cases?",
    )
    impact: CorrectionImpact = Field(
        default=CorrectionImpact.MINOR,
        description="Severity of the correction",
    )

    # Context
    case_id: Optional[str] = Field(
        default=None,
        description="Case where the error was discovered",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Session where the error was discovered",
    )
    phase: Optional[str] = Field(
        default=None,
        description="Phase where correction was made (P1/P2/P3)",
    )

    # Remediation
    remediation_actions: list[RemediationAction] = Field(
        default_factory=list,
        description="Actions taken or planned to fix the underlying issue",
    )
    requires_replay: bool = Field(
        default=False,
        description="Whether benchmark replay is required to validate the fix",
    )
    replay_passed: Optional[bool] = Field(
        default=None,
        description="Result of benchmark replay (None if not yet run)",
    )

    # Promotion tracking
    promoted_to_standard: bool = Field(
        default=False,
        description="Whether this correction has been promoted to standard knowledge",
    )
    promoted_spec_ids: list[str] = Field(
        default_factory=list,
        description="Spec IDs that were updated as a result of this correction",
    )

    def add_remediation(self, action: RemediationAction) -> None:
        """Add a remediation action."""
        self.remediation_actions.append(action)
        if action.requires_replay:
            self.requires_replay = True

    @property
    def is_resolved(self) -> bool:
        """Check if all remediation actions have been applied."""
        if not self.remediation_actions:
            return False
        return all(a.applied for a in self.remediation_actions)

    @property
    def needs_replay(self) -> bool:
        """Check if replay is needed and hasn't been done yet."""
        return self.requires_replay and self.replay_passed is None

    @property
    def should_promote(self) -> bool:
        """Check if this correction is eligible for promotion to standard."""
        return (
            self.scope in (CorrectionScope.FAMILY, CorrectionScope.GLOBAL)
            and self.is_resolved
            and (not self.requires_replay or self.replay_passed is True)
            and not self.promoted_to_standard
        )
