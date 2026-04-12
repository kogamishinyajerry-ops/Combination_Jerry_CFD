"""
Tests for Gate Evaluators — Component 3 of Sprint P1-S3.

Covers:
  - G2-P1 (Chart Completeness): all required charts present → PASS / missing → FAIL
  - G2-P1-R2 (Table Completeness): all required tables present → PASS / missing → FAIL
  - G3-P1 (Explanation Evidence): explanations with/without evidence
  - G4-P1 (Generalizability): corrections with/without scope assessment
  - GateEngine auto-registration of evaluators
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from core.governance.gate_engine import GateEngine, GateResult
from core.governance.gate_evaluators import (
    check_correction_scope_assessed,
    check_explanation_evidence,
    check_minimum_charts,
    check_nl_action_parseable,
    check_action_plan_has_targets,
    check_tables_present,
    get_default_evaluators,
)
from core.specs.correction_spec import CorrectionScope, CorrectionSpec, CorrectionType

from services.reporter.report_draft_schemas import (
    DraftChart,
    DraftSection,
    DraftTable,
    ReportDraft,
)


# ─── Fixtures ───────────────────────────────────────────────

def _make_draft_with_charts(
    rendered_count: int,
    required_count: int,
) -> ReportDraft:
    """Create a draft with specified chart counts."""
    charts = []
    for i in range(required_count):
        charts.append(DraftChart(
            chart_id=f"chart_{i}",
            chart_type="line",
            title=f"Chart {i}",
            rendered=i < rendered_count,
            artifact_path=f"/path/chart_{i}.png" if i < rendered_count else None,
            explanation_text=f"Explanation {i}",
            explanation_evidence_refs=[f"evidence_{i}"] if i < rendered_count else [],
            required=True,
        ))

    section = DraftSection(
        section_id="sec_1",
        section_type="key_results",
        title="Results",
        order=1,
        charts=charts,
        explanation_text="Section explanation",
        evidence_bundle_id="bundle_001",
    )

    return ReportDraft(
        report_spec_id="spec_001",
        sections=[section],
    )


def _make_draft_with_tables(
    rendered_count: int,
    required_count: int,
) -> ReportDraft:
    """Create a draft with specified table counts."""
    tables = []
    for i in range(required_count):
        tables.append(DraftTable(
            table_id=f"table_{i}",
            title=f"Table {i}",
            rendered=i < rendered_count,
            data={"rows": []} if i < rendered_count else None,
            explanation_text=f"Table explanation {i}",
            explanation_evidence_refs=[f"evidence_{i}"] if i < rendered_count else [],
            required=True,
        ))

    section = DraftSection(
        section_id="sec_1",
        section_type="key_results",
        title="Results",
        order=1,
        tables=tables,
        explanation_text="Section explanation",
        evidence_bundle_id="bundle_001",
    )

    return ReportDraft(
        report_spec_id="spec_001",
        sections=[section],
    )


# ─── Tests: G1-P1 (Action Executability) ────────────────────

class TestG1Evaluators:

    def test_nl_action_parseable_success(self):
        action_plan = MagicMock()
        action_plan.plan_id = "plan_001"
        context = {"action_plan": action_plan}
        assert check_nl_action_parseable(context) is True

    def test_nl_action_parseable_no_plan(self):
        assert check_nl_action_parseable({}) is False

    def test_nl_action_parseable_no_plan_id(self):
        action_plan = MagicMock()
        action_plan.plan_id = None
        assert check_nl_action_parseable({"action_plan": action_plan}) is False

    def test_action_plan_has_targets_success(self):
        action_plan = MagicMock()
        action_plan.steps = [MagicMock()]
        assert check_action_plan_has_targets({"action_plan": action_plan}) is True

    def test_action_plan_has_targets_empty(self):
        action_plan = MagicMock()
        action_plan.steps = []
        assert check_action_plan_has_targets({"action_plan": action_plan}) is False


# ─── Tests: G2-P1 (Chart Completeness) ─────────────────────

class TestG2ChartCompleteness:

    def test_all_charts_rendered_pass(self):
        """G2-P1-R1: All required charts rendered → PASS."""
        draft = _make_draft_with_charts(rendered_count=3, required_count=3)
        context = {"report_draft": draft}
        assert check_minimum_charts(context) is True

    def test_missing_chart_fail(self):
        """G2-P1-R1: Missing required chart → FAIL."""
        draft = _make_draft_with_charts(rendered_count=1, required_count=3)
        context = {"report_draft": draft}
        assert check_minimum_charts(context) is False

    def test_no_required_charts_pass(self):
        """G2-P1-R1: No required charts defined → trivially PASS."""
        draft = ReportDraft(
            report_spec_id="spec_001",
            sections=[DraftSection(
                section_id="sec_1",
                section_type="overview",
                title="Overview",
                order=1,
            )],
        )
        context = {"report_draft": draft}
        assert check_minimum_charts(context) is True

    def test_custom_completeness_ratio(self):
        """G2-P1-R1: Custom min_completeness_ratio = 0.5 → 50% is enough."""
        draft = _make_draft_with_charts(rendered_count=1, required_count=2)
        context = {"report_draft": draft}
        assert check_minimum_charts(context, min_completeness_ratio=0.5) is True

    def test_no_draft_in_context_fail(self):
        """G2-P1-R1: No report_draft in context → FAIL."""
        assert check_minimum_charts({}) is False


class TestG2TableCompleteness:

    def test_all_tables_rendered_pass(self):
        """G2-P1-R2: All required tables rendered → PASS."""
        draft = _make_draft_with_tables(rendered_count=2, required_count=2)
        context = {"report_draft": draft}
        assert check_tables_present(context) is True

    def test_missing_table_fail(self):
        """G2-P1-R2: Missing required table → FAIL."""
        draft = _make_draft_with_tables(rendered_count=0, required_count=2)
        context = {"report_draft": draft}
        assert check_tables_present(context) is False


# ─── Tests: G3-P1 (Explanation Evidence) ────────────────────

class TestG3ExplanationEvidence:

    def test_all_explanations_have_evidence_pass(self):
        """G3-P1-R1: All explanations have evidence refs → PASS."""
        draft = _make_draft_with_charts(rendered_count=2, required_count=2)
        context = {"report_draft": draft}
        assert check_explanation_evidence(context) is True

    def test_chart_explanation_without_evidence_fail(self):
        """G3-P1-R1: Chart explanation without evidence → FAIL."""
        draft = _make_draft_with_charts(rendered_count=2, required_count=2)
        # Remove evidence refs from one chart
        draft.sections[0].charts[0].explanation_evidence_refs = []
        context = {"report_draft": draft}
        assert check_explanation_evidence(context) is False

    def test_section_explanation_without_bundle_fail(self):
        """G3-P1-R1: Section explanation without evidence_bundle_id → FAIL."""
        draft = _make_draft_with_charts(rendered_count=1, required_count=1)
        draft.sections[0].evidence_bundle_id = None  # Remove bundle
        context = {"report_draft": draft}
        assert check_explanation_evidence(context) is False

    def test_empty_explanation_passes(self):
        """G3-P1-R1: Empty explanation text needs no evidence."""
        draft = _make_draft_with_charts(rendered_count=1, required_count=1)
        draft.sections[0].charts[0].explanation_text = ""
        draft.sections[0].charts[0].explanation_evidence_refs = []
        context = {"report_draft": draft}
        assert check_explanation_evidence(context) is True

    def test_table_explanation_without_evidence_fail(self):
        """G3-P1-R1: Table explanation without evidence → FAIL."""
        draft = _make_draft_with_tables(rendered_count=1, required_count=1)
        draft.sections[0].tables[0].explanation_evidence_refs = []
        context = {"report_draft": draft}
        assert check_explanation_evidence(context) is False


# ─── Tests: G4-P1 (Generalizability — Advisory) ────────────

class TestG4Generalizability:

    def test_no_corrections_pass(self):
        """G4-P1-R1: No corrections → trivially PASS."""
        assert check_correction_scope_assessed({"corrections": []}) is True

    def test_corrections_with_rationale_pass(self):
        """G4-P1-R1: All corrections have rationale → PASS."""
        corrections = [
            CorrectionSpec(
                correction_type=CorrectionType.REPORT_CONTENT,
                error_description="Test",
                human_rationale="Good rationale",
            )
        ]
        assert check_correction_scope_assessed({"corrections": corrections}) is True

    def test_corrections_pending_rationale_fail(self):
        """G4-P1-R1: Correction with pending rationale → FAIL."""
        correction = CorrectionSpec(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Test",
            human_rationale="[PENDING] needs input",
        )
        correction.tags.append("pending_rationale")
        assert check_correction_scope_assessed({"corrections": [correction]}) is False

    def test_corrections_empty_rationale_fail(self):
        """G4-P1-R1: Correction with empty rationale → FAIL."""
        correction = CorrectionSpec(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Test",
            human_rationale="",
        )
        assert check_correction_scope_assessed({"corrections": [correction]}) is False


# ─── Tests: GateEngine Auto-Registration ────────────────────

class TestGateEngineRegistration:

    def test_default_evaluators_registered(self):
        """GateEngine should have all default evaluators registered."""
        engine = GateEngine()
        expected = get_default_evaluators()
        for name in expected:
            assert name in engine._evaluators, f"Evaluator '{name}' not registered"

    def test_g2_p1_evaluates_with_draft(self):
        """GateEngine.evaluate('G2-P1') should work with a report_draft context."""
        engine = GateEngine()
        draft = _make_draft_with_charts(rendered_count=2, required_count=2)
        result = engine.evaluate("G2-P1", context={"report_draft": draft})
        assert isinstance(result, GateResult)
        assert result.passed is True

    def test_g2_p1_fails_with_incomplete_draft(self):
        """GateEngine.evaluate('G2-P1') should fail with incomplete draft."""
        engine = GateEngine()
        draft = _make_draft_with_charts(rendered_count=0, required_count=2)
        result = engine.evaluate("G2-P1", context={"report_draft": draft})
        assert result.passed is False

    def test_g3_p1_evaluates(self):
        """GateEngine.evaluate('G3-P1') should work."""
        engine = GateEngine()
        draft = _make_draft_with_charts(rendered_count=2, required_count=2)
        result = engine.evaluate("G3-P1", context={"report_draft": draft})
        assert isinstance(result, GateResult)
        assert result.passed is True

    def test_g4_p1_is_advisory(self):
        """G4-P1 failure should not block (required=False)."""
        engine = GateEngine()
        correction = CorrectionSpec(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Test",
            human_rationale="[PENDING] needs input",
        )
        correction.tags.append("pending_rationale")
        result = engine.evaluate("G4-P1", context={"corrections": [correction]})
        # G4-P1 has required=False, so gate should still PASS overall
        assert result.passed is True
