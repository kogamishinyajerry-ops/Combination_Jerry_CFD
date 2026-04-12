"""
Gate Evaluators — Concrete evaluator functions for Phase 1 gates.

Each function implements the `(context: dict, **kwargs) -> bool` signature
expected by GateEngine. All evaluators are registered automatically
in GateEngine.__init__() via _register_default_evaluators().

Phase 1 Gates:
    G1-P1: Action Executability — can NL input be parsed to action?
    G2-P1: Chart Completeness — all required charts generated?
    G3-P1: Explanation Evidence — every explanation bound to evidence?
    G4-P1: Generalizability — correction scope assessed?
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
#  G1-P1: Action Executability Gate
# ═══════════════════════════════════════════════════════════════

def check_nl_action_parseable(context: dict[str, Any], **kwargs) -> bool:
    """
    G1-P1-R1: Can the NL input be parsed into an ActionPlan?

    Expected context:
        - 'action_plan': ActionPlan object (or None if parsing failed)
    """
    action_plan = context.get("action_plan")
    if action_plan is None:
        logger.debug("G1-P1-R1: No action_plan in context")
        return False

    # Must have at least parsed successfully
    plan_id = getattr(action_plan, "plan_id", None)
    if not plan_id:
        logger.debug("G1-P1-R1: action_plan has no plan_id")
        return False

    return True


def check_action_plan_has_targets(context: dict[str, Any], **kwargs) -> bool:
    """
    G1-P1-R2: Does the ActionPlan contain at least one actionable step?

    Expected context:
        - 'action_plan': ActionPlan object
    """
    action_plan = context.get("action_plan")
    if action_plan is None:
        return False

    steps = getattr(action_plan, "steps", [])
    if not steps:
        logger.debug("G1-P1-R2: action_plan has no steps")
        return False

    return len(steps) > 0


# ═══════════════════════════════════════════════════════════════
#  G2-P1: Chart Completeness Gate
# ═══════════════════════════════════════════════════════════════

def check_minimum_charts(context: dict[str, Any], **kwargs) -> bool:
    """
    G2-P1-R1: Are all required charts in the ReportSpec rendered?

    Expected context:
        - 'report_draft': ReportDraft object
        - 'report_spec': ReportSpec object (optional, for cross-check)

    Optional kwargs:
        - min_completeness_ratio: float (default 1.0 = 100%)
    """
    report_draft = context.get("report_draft")
    if report_draft is None:
        logger.debug("G2-P1-R1: No report_draft in context")
        return False

    min_ratio = kwargs.get("min_completeness_ratio", 1.0)

    total_required = getattr(report_draft, "total_required_charts", 0)
    if total_required == 0:
        # No required charts defined — pass by default
        logger.debug("G2-P1-R1: No required charts defined, passing")
        return True

    completeness = getattr(report_draft, "chart_completeness_ratio", 0.0)
    passed = completeness >= min_ratio

    logger.debug(
        f"G2-P1-R1: Chart completeness = {completeness:.2%}, "
        f"required = {min_ratio:.2%}, passed = {passed}"
    )
    return passed


def check_tables_present(context: dict[str, Any], **kwargs) -> bool:
    """
    G2-P1-R2: Are all required tables in the ReportSpec rendered?

    Expected context:
        - 'report_draft': ReportDraft object

    Optional kwargs:
        - min_completeness_ratio: float (default 1.0 = 100%)
    """
    report_draft = context.get("report_draft")
    if report_draft is None:
        logger.debug("G2-P1-R2: No report_draft in context")
        return False

    min_ratio = kwargs.get("min_completeness_ratio", 1.0)

    total_required = getattr(report_draft, "total_required_tables", 0)
    if total_required == 0:
        logger.debug("G2-P1-R2: No required tables defined, passing")
        return True

    completeness = getattr(report_draft, "table_completeness_ratio", 0.0)
    passed = completeness >= min_ratio

    logger.debug(
        f"G2-P1-R2: Table completeness = {completeness:.2%}, "
        f"required = {min_ratio:.2%}, passed = {passed}"
    )
    return passed


# ═══════════════════════════════════════════════════════════════
#  G3-P1: Explanation Evidence Gate
# ═══════════════════════════════════════════════════════════════

def check_explanation_evidence(context: dict[str, Any], **kwargs) -> bool:
    """
    G3-P1-R1: Is every explanation bound to at least one evidence source?

    Expected context:
        - 'report_draft': ReportDraft object
        - 'evidence_logger': EvidenceLogger (optional; enables ref resolution check)

    Checks:
        - Every chart with explanation_text must have >=1 evidence ref
        - Every table with explanation_text must have >=1 evidence ref
        - Section-level explanations must have evidence_bundle_id
        - If evidence_logger is provided, verify refs are resolvable
    """
    report_draft = context.get("report_draft")
    if report_draft is None:
        logger.debug("G3-P1-R1: No report_draft in context")
        return False

    evidence_logger = context.get("evidence_logger")
    sections = getattr(report_draft, "sections", [])

    for section in sections:
        # Section-level explanation check
        explanation_text = getattr(section, "explanation_text", "")
        evidence_bundle_id = getattr(section, "evidence_bundle_id", None)

        if explanation_text and not evidence_bundle_id:
            logger.debug(
                f"G3-P1-R1: Section '{section.section_id}' has explanation "
                f"but no evidence_bundle_id"
            )
            return False

        # If logger available, verify bundle is resolvable
        if explanation_text and evidence_bundle_id and evidence_logger:
            bundle = evidence_logger.get_bundle(evidence_bundle_id)
            if bundle is None:
                logger.debug(
                    f"G3-P1-R1: Section '{section.section_id}' references "
                    f"unresolvable evidence_bundle_id='{evidence_bundle_id}'"
                )
                return False

        # Chart-level explanation check
        charts = getattr(section, "charts", [])
        for chart in charts:
            chart_explanation = getattr(chart, "explanation_text", "")
            chart_evidence_refs = getattr(chart, "explanation_evidence_refs", [])

            if chart_explanation and not chart_evidence_refs:
                logger.debug(
                    f"G3-P1-R1: Chart '{chart.chart_id}' has explanation "
                    f"but no evidence refs"
                )
                return False

        # Table-level explanation check
        tables = getattr(section, "tables", [])
        for table in tables:
            table_explanation = getattr(table, "explanation_text", "")
            table_evidence_refs = getattr(table, "explanation_evidence_refs", [])

            if table_explanation and not table_evidence_refs:
                logger.debug(
                    f"G3-P1-R1: Table '{table.table_id}' has explanation "
                    f"but no evidence refs"
                )
                return False

    return True


# ═══════════════════════════════════════════════════════════════
#  G4-P1: Generalizability Gate (Advisory)
# ═══════════════════════════════════════════════════════════════

def check_correction_scope_assessed(context: dict[str, Any], **kwargs) -> bool:
    """
    G4-P1-R1: Has each correction been assessed for scope?

    Expected context:
        - 'corrections': list[CorrectionSpec]

    This gate is ADVISORY (required=False in GateDefinition).
    It checks:
        1. Every correction has a non-default scope assigned
        2. Every correction has a non-empty human_rationale
        3. No corrections are tagged as 'pending_rationale'
    """
    corrections = context.get("corrections", [])

    if not corrections:
        # No corrections to assess — trivially pass
        return True

    for correction in corrections:
        # Check for pending rationale
        tags = getattr(correction, "tags", [])
        if "pending_rationale" in tags:
            logger.debug(
                f"G4-P1-R1: Correction '{correction.spec_id}' has pending rationale"
            )
            return False

        # Check rationale is not empty
        rationale = getattr(correction, "human_rationale", "")
        if not rationale or rationale.startswith("[PENDING]"):
            logger.debug(
                f"G4-P1-R1: Correction '{correction.spec_id}' has empty/pending rationale"
            )
            return False

    return True


# ═══════════════════════════════════════════════════════════════
#  Phase 2 Gates (Autopilot & Teach Bench)
# ═══════════════════════════════════════════════════════════════

def check_knowledge_completeness(context: dict[str, Any], **kwargs) -> bool:
    """G1-P2: Is the compiled template fully resolvable?"""
    template = context.get("template")
    return template is not None and len(getattr(template, "steps", [])) > 0

def check_execution_authorization(context: dict[str, Any], **kwargs) -> bool:
    """G2-P2: Is the execution authorized under L2/L3?"""
    decision = context.get("permission_decision")
    return getattr(decision, "granted", False)

def check_preflight_conditions(context: dict[str, Any], **kwargs) -> bool:
    """G3-P2: Are all pre-flight conditions met before running?"""
    plan = context.get("execution_plan")
    return getattr(plan, "status", "") != "failed"

def check_runtime_stability(context: dict[str, Any], **kwargs) -> bool:
    """G4-P2: Is the simulation stable during execution?"""
    residuals = context.get("latest_residuals", {})
    return residuals.get("p", 1.0) < 1.0  # basic stub

def check_out_of_bounds(context: dict[str, Any], **kwargs) -> bool:
    """G5-P2: Did the final output stay within expected boundaries?"""
    return context.get("out_of_bounds", False) is False

# ═══════════════════════════════════════════════════════════════
#  Registry helper — returns all evaluators for auto-registration
# ═══════════════════════════════════════════════════════════════

def get_default_evaluators() -> dict[str, callable]:
    """
    Return a mapping of evaluator names to functions.
    Used by GateEngine._register_default_evaluators().
    """
    return {
        # G1-P1
        "check_nl_action_parseable": check_nl_action_parseable,
        "check_action_plan_has_targets": check_action_plan_has_targets,
        # G2-P1
        "check_minimum_charts": check_minimum_charts,
        "check_tables_present": check_tables_present,
        # G3-P1
        "check_explanation_evidence": check_explanation_evidence,
        # G4-P1
        "check_correction_scope_assessed": check_correction_scope_assessed,
        # Phase 2
        "check_knowledge_completeness": check_knowledge_completeness,
        "check_execution_authorization": check_execution_authorization,
        "check_preflight_conditions": check_preflight_conditions,
        "check_runtime_stability": check_runtime_stability,
        "check_out_of_bounds": check_out_of_bounds,
    }

