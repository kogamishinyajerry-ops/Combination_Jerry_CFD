"""
Gate Engine — Declarative gate evaluation for Phase 1–3.

Gates are named checkpoints that BLOCK state advancement unless
all conditions pass. Each gate is configured with rules that
check evidence, completeness, and quality.

Phase 1 Gates: G1-P1 through G4-P1
Phase 2 Gates: G1-P2 through G5-P2
Phase 3 Gates: G1-P3 through G4-P3
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class GatePhase(str, Enum):
    """Which phase this gate belongs to."""
    PHASE_1 = "P1"
    PHASE_2 = "P2"
    PHASE_3 = "P3"


class GateResult(BaseModel):
    """Result of a gate evaluation."""

    gate_id: str = Field(description="Gate identifier (e.g., 'G1-P1')")
    gate_name: str = Field(description="Human-readable gate name")
    phase: GatePhase = Field(description="Phase this gate belongs to")
    passed: bool = Field(description="Whether the gate passed")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    # Details
    checks_passed: list[str] = Field(
        default_factory=list,
        description="List of checks that passed",
    )
    checks_failed: list[str] = Field(
        default_factory=list,
        description="List of checks that failed",
    )
    evidence_refs: list[str] = Field(
        default_factory=list,
        description="EvidenceBundle IDs used for this gate evaluation",
    )
    blocking_reasons: list[str] = Field(
        default_factory=list,
        description="Human-readable reasons for blocking (if any)",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Recommendations for passing the gate",
    )


class GateRule(BaseModel):
    """A single evaluable rule within a gate."""

    rule_id: str = Field(description="Unique rule identifier")
    rule_name: str = Field(description="Human-readable rule name")
    description: str = Field(description="What this rule checks")
    required: bool = Field(
        default=True,
        description="Whether this rule must pass for the gate to pass",
    )

    # Evaluation function name (resolved at runtime)
    evaluator: str = Field(
        description="Name of the evaluator function to call",
    )
    parameters: dict = Field(
        default_factory=dict,
        description="Parameters to pass to the evaluator",
    )


class GateDefinition(BaseModel):
    """Complete definition of a gate with all its rules."""

    gate_id: str = Field(description="Gate identifier (e.g., 'G1-P1')")
    gate_name: str = Field(description="Human-readable gate name")
    phase: GatePhase = Field(description="Phase this gate belongs to")
    description: str = Field(description="What this gate protects")
    rules: list[GateRule] = Field(
        default_factory=list,
        description="Rules to evaluate",
    )
    blocks_transition_to: Optional[str] = Field(
        default=None,
        description="State/phase this gate blocks transition to",
    )


class GateEngine:
    """
    Declarative gate evaluation engine.

    Gates are defined as collections of named rules. The engine
    evaluates each rule and produces a GateResult indicating
    pass/fail with detailed evidence.

    Usage:
        engine = GateEngine()
        engine.register_evaluator("has_nl_action", check_nl_action_fn)
        result = engine.evaluate("G1-P1", context={"task_spec": task})
    """

    def __init__(self) -> None:
        self._gates: dict[str, GateDefinition] = {}
        self._evaluators: dict[str, Callable] = {}
        self._results_log: list[GateResult] = []
        self._register_default_gates()
        self._register_default_evaluators()

    def register_gate(self, gate: GateDefinition) -> None:
        """Register a gate definition."""
        self._gates[gate.gate_id] = gate
        logger.debug(f"Registered gate: {gate.gate_id} — {gate.gate_name}")

    def register_evaluator(self, name: str, fn: Callable[..., bool]) -> None:
        """Register a rule evaluator function."""
        self._evaluators[name] = fn

    def evaluate(self, gate_id: str, context: dict[str, Any] | None = None) -> GateResult:
        """
        Evaluate a gate against the given context.

        Args:
            gate_id: Gate identifier to evaluate
            context: Dictionary of context objects for evaluation

        Returns:
            GateResult with pass/fail and details
        """
        context = context or {}

        gate = self._gates.get(gate_id)
        if gate is None:
            return GateResult(
                gate_id=gate_id,
                gate_name=f"Unknown gate: {gate_id}",
                phase=GatePhase.PHASE_1,
                passed=False,
                blocking_reasons=[f"Gate '{gate_id}' is not registered"],
            )

        result = GateResult(
            gate_id=gate.gate_id,
            gate_name=gate.gate_name,
            phase=gate.phase,
            passed=True,
        )

        for rule in gate.rules:
            evaluator = self._evaluators.get(rule.evaluator)
            if evaluator is None:
                # Missing evaluator — treat as fail if required
                if rule.required:
                    result.passed = False
                    result.checks_failed.append(rule.rule_name)
                    result.blocking_reasons.append(
                        f"No evaluator registered for rule '{rule.rule_id}' "
                        f"({rule.evaluator})"
                    )
                continue

            try:
                rule_passed = evaluator(context=context, **rule.parameters)
            except Exception as e:
                logger.error(f"Gate rule evaluation failed: {rule.rule_id}: {e}")
                rule_passed = False

            if rule_passed:
                result.checks_passed.append(rule.rule_name)
            else:
                result.checks_failed.append(rule.rule_name)
                if rule.required:
                    result.passed = False
                    result.blocking_reasons.append(
                        f"Required rule failed: {rule.rule_name} — {rule.description}"
                    )

        self._results_log.append(result)
        logger.info(
            f"Gate {gate_id} ({'PASSED' if result.passed else 'BLOCKED'}): "
            f"{len(result.checks_passed)} passed, {len(result.checks_failed)} failed"
        )
        return result

    def get_history(self, gate_id: Optional[str] = None) -> list[GateResult]:
        """Get evaluation history, optionally filtered by gate ID."""
        if gate_id:
            return [r for r in self._results_log if r.gate_id == gate_id]
        return list(self._results_log)

    def _register_default_gates(self) -> None:
        """Register the default Phase 1–3 gate definitions."""

        # === Phase 1 Gates ===
        self.register_gate(GateDefinition(
            gate_id="G1-P1",
            gate_name="Action Executability Gate",
            phase=GatePhase.PHASE_1,
            description="Can the NL input be parsed into a clear postprocess action?",
            rules=[
                GateRule(
                    rule_id="G1-P1-R1",
                    rule_name="NL → ActionPlan parseable",
                    description="Natural language can be parsed to an explicit postprocess action plan",
                    evaluator="check_nl_action_parseable",
                ),
                GateRule(
                    rule_id="G1-P1-R2",
                    rule_name="ActionPlan has targets",
                    description="Action plan contains at least one target field/operation",
                    evaluator="check_action_plan_has_targets",
                ),
            ],
            blocks_transition_to="postprocess_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G2-P1",
            gate_name="Chart Completeness Gate",
            phase=GatePhase.PHASE_1,
            description="Does the output meet the minimum chart/table set?",
            rules=[
                GateRule(
                    rule_id="G2-P1-R1",
                    rule_name="Minimum charts generated",
                    description="At least the required set of charts has been generated",
                    evaluator="check_minimum_charts",
                ),
                GateRule(
                    rule_id="G2-P1-R2",
                    rule_name="Required tables generated",
                    description="At least the required set of tables has been generated",
                    evaluator="check_tables_present",
                ),
            ],
            blocks_transition_to="report_draft",
        ))

        self.register_gate(GateDefinition(
            gate_id="G3-P1",
            gate_name="Explanation Evidence Gate",
            phase=GatePhase.PHASE_1,
            description="Is each explanation bound to a chart/metric/comparison source?",
            rules=[
                GateRule(
                    rule_id="G3-P1-R1",
                    rule_name="Explanations have evidence",
                    description="Every explanation references at least one evidence source",
                    evaluator="check_explanation_evidence",
                ),
            ],
            blocks_transition_to="report_publish",
        ))

        self.register_gate(GateDefinition(
            gate_id="G4-P1",
            gate_name="Generalizability Gate",
            phase=GatePhase.PHASE_1,
            description="Can this correction be promoted to a ReportSpec candidate?",
            rules=[
                GateRule(
                    rule_id="G4-P1-R1",
                    rule_name="Correction has scope assessment",
                    description="Correction has been assessed for scope (case/family/global)",
                    evaluator="check_correction_scope_assessed",
                    required=False,  # Advisory for now
                ),
            ],
        ))

        # === Phase 2 Gates ===
        self.register_gate(GateDefinition(
            gate_id="G1-P2",
            gate_name="Knowledge Completeness Gate",
            phase=GatePhase.PHASE_2,
            description="Is the standard knowledge complete enough for Autopilot?",
            rules=[
                GateRule(
                    rule_id="G1-P2-R1",
                    rule_name="ComponentSpecs complete",
                    description="All required ComponentSpecs exist and are approved",
                    evaluator="check_component_specs_complete",
                ),
                GateRule(
                    rule_id="G1-P2-R2",
                    rule_name="ProcedureSpec exists",
                    description="A matching ProcedureSpec with executable template exists",
                    evaluator="check_procedure_spec_exists",
                ),
            ],
            blocks_transition_to="autopilot_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G2-P2",
            gate_name="Authorization Gate",
            phase=GatePhase.PHASE_2,
            description="Has the engineer authorized automatic execution?",
            rules=[
                GateRule(
                    rule_id="G2-P2-R1",
                    rule_name="Engineer authorization",
                    description="Engineer has explicitly authorized execution at the requested level",
                    evaluator="check_engineer_authorization",
                ),
            ],
            blocks_transition_to="autopilot_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G3-P2",
            gate_name="Pre-Execution Check Gate",
            phase=GatePhase.PHASE_2,
            description="Do mesh/case/solver settings meet minimum standards?",
            rules=[
                GateRule(
                    rule_id="G3-P2-R1",
                    rule_name="Mesh quality acceptable",
                    description="Mesh meets minimum quality standards",
                    evaluator="check_mesh_quality",
                ),
                GateRule(
                    rule_id="G3-P2-R2",
                    rule_name="Case configuration valid",
                    description="OpenFOAM case configuration is valid",
                    evaluator="check_case_configuration",
                ),
            ],
            blocks_transition_to="solver_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G4-P2",
            gate_name="Runtime Gate",
            phase=GatePhase.PHASE_2,
            description="Are residuals, resources, and numerics healthy?",
            rules=[
                GateRule(
                    rule_id="G4-P2-R1",
                    rule_name="No divergence detected",
                    description="Solver has not diverged",
                    evaluator="check_no_divergence",
                ),
            ],
            blocks_transition_to="postprocess",
        ))

        self.register_gate(GateDefinition(
            gate_id="G5-P2",
            gate_name="Correction Upgrade Gate",
            phase=GatePhase.PHASE_2,
            description="Should this correction be promoted to standard knowledge?",
            rules=[
                GateRule(
                    rule_id="G5-P2-R1",
                    rule_name="Correction eligible for promotion",
                    description="Correction has family/global scope and replay passed",
                    evaluator="check_correction_promotable",
                    required=False,  # Advisory
                ),
            ],
        ))

        # === Phase 3 Gates ===
        self.register_gate(GateDefinition(
            gate_id="G1-P3",
            gate_name="Similarity Credibility Gate",
            phase=GatePhase.PHASE_3,
            description="Is the similarity high enough to proceed with analogy?",
            rules=[
                GateRule(
                    rule_id="G1-P3-R1",
                    rule_name="Minimum similarity threshold",
                    description="Overall similarity score meets minimum threshold",
                    evaluator="check_similarity_threshold",
                    parameters={"min_threshold": 0.4},
                ),
            ],
            blocks_transition_to="analogy_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G2-P3",
            gate_name="Exploration Budget Gate",
            phase=GatePhase.PHASE_3,
            description="Are trial costs within budget?",
            rules=[
                GateRule(
                    rule_id="G2-P3-R1",
                    rule_name="Trial budget check",
                    description="Trial mesh/iterations/time within budget constraints",
                    evaluator="check_trial_budget",
                ),
            ],
            blocks_transition_to="trial_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G3-P3",
            gate_name="Formal Execution Block Gate",
            phase=GatePhase.PHASE_3,
            description="Unknown cases CANNOT directly enter formal high-cost execution",
            rules=[
                GateRule(
                    rule_id="G3-P3-R1",
                    rule_name="No direct formal execution",
                    description="Unknown cases must go through trial first, never directly to production",
                    evaluator="check_not_formal_execution",
                ),
            ],
            blocks_transition_to="formal_execution",
        ))

        self.register_gate(GateDefinition(
            gate_id="G4-P3",
            gate_name="Analogy Failure Gate",
            phase=GatePhase.PHASE_3,
            description="If trial deviation is too large, must reflow to human/Teach",
            rules=[
                GateRule(
                    rule_id="G4-P3-R1",
                    rule_name="Trial deviation check",
                    description="Trial results are within acceptable deviation",
                    evaluator="check_trial_deviation",
                ),
            ],
        ))

    def _register_default_evaluators(self) -> None:
        """Auto-register all Phase 1 gate evaluator functions."""
        try:
            from .gate_evaluators import get_default_evaluators
            evaluators = get_default_evaluators()
            for name, fn in evaluators.items():
                self.register_evaluator(name, fn)
            logger.debug(f"Registered {len(evaluators)} default evaluators")
        except ImportError:
            logger.warning("gate_evaluators module not found; no default evaluators registered")
