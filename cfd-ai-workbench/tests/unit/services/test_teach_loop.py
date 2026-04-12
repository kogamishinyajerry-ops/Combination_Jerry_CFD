"""
Tests for Teach Loop Service — Component 4 of Sprint P1-S3.

Covers:
  - Full teach cycle: assemble → gate check → return TeachCycleResult
  - Correction submission flow
  - Promotion candidate identification
"""

from __future__ import annotations

import copy

import pytest

from core.governance.correction_recorder import CorrectionRecorder
from core.governance.evidence_logger import EvidenceLogger
from core.governance.gate_engine import GateEngine
from core.specs.correction_spec import CorrectionScope
from core.specs.report_spec import (
    ChartRequirement,
    ReportSection,
    ReportSectionType,
    ReportSpec,
    TableRequirement,
)
from services.nl_postprocess.schemas import (
    ExecutionResult,
    StepResult,
)
from services.reporter.report_draft_schemas import (
    DraftChart,
    DraftSection,
    DraftStatus,
    ReportDraft,
)
from services.reporter.teach_loop import TeachLoopService
from services.reporter.teach_loop_schemas import (
    CorrectionCaptureResult,
    TeachCycleResult,
)


# ─── Fixtures ───────────────────────────────────────────────

def _make_spec_and_result():
    """Create matching ReportSpec and ExecutionResult for testing."""
    spec = ReportSpec(
        report_name="Test Teach Report",
        description="Test template",
        sections=[
            ReportSection(
                section_id="sec_convergence",
                section_type=ReportSectionType.CONVERGENCE,
                title="Convergence Analysis",
                order=1,
                charts=[
                    ChartRequirement(
                        chart_id="residual_plot",
                        chart_type="line",
                        title="Residual Plot",
                        fields=["Ux", "Uy", "p"],
                        required=True,
                        order=1,
                        explanation_required=True,
                    ),
                ],
                tables=[
                    TableRequirement(
                        table_id="convergence_table",
                        title="Final Residuals",
                        columns=["field", "initial", "final"],
                        required=True,
                        order=1,
                    ),
                ],
            ),
            ReportSection(
                section_id="sec_results",
                section_type=ReportSectionType.KEY_RESULTS,
                title="Key Results",
                order=2,
                charts=[
                    ChartRequirement(
                        chart_id="pressure_contour",
                        chart_type="contour",
                        title="Pressure Distribution",
                        fields=["p"],
                        required=True,
                        order=1,
                        explanation_required=True,
                    ),
                ],
            ),
        ],
        title_template="Report — {case_name}",
    )

    exec_result = ExecutionResult(
        plan_id="plan_001",
        success=True,
        step_results=[
            StepResult(
                step_id="residual_plot",
                success=True,
                artifact_path="/artifacts/residual_plot.png",
                artifact_type="chart",
            ),
            StepResult(
                step_id="convergence_table",
                success=True,
                artifact_type="table",
                data={"columns": ["field", "initial", "final"],
                      "rows": [{"field": "p", "initial": 1.0, "final": 1e-4}]},
            ),
            StepResult(
                step_id="pressure_contour",
                success=True,
                artifact_path="/artifacts/pressure_contour.png",
                artifact_type="chart",
            ),
        ],
        charts_generated=2,
        tables_generated=1,
    )

    return spec, exec_result


# ─── Tests: Teach Cycle ────────────────────────────────────

class TestTeachCycle:

    def test_full_teach_cycle(self):
        """Test complete assemble + gate check cycle."""
        spec, exec_result = _make_spec_and_result()
        teach = TeachLoopService()

        result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )

        assert isinstance(result, TeachCycleResult)
        assert result.draft is not None
        assert result.draft.status == DraftStatus.ASSEMBLED
        assert len(result.gate_results) == 2  # G2-P1, G3-P1

    def test_all_gates_pass_complete(self):
        """With all charts/tables rendered and evidence, all gates should pass."""
        spec, exec_result = _make_spec_and_result()
        teach = TeachLoopService()

        result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )

        assert result.all_gates_passed is True
        assert len(result.warnings) == 0

    def test_missing_chart_gate_fails(self):
        """If a required chart is missing, G2-P1 should fail."""
        spec, exec_result = _make_spec_and_result()

        # Remove one chart from execution result
        exec_result.step_results = [
            sr for sr in exec_result.step_results
            if sr.step_id != "pressure_contour"
        ]

        teach = TeachLoopService()
        result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )

        assert result.all_gates_passed is False
        assert any("chart" in w.lower() for w in result.warnings)

    def test_draft_case_id_set(self):
        """Draft should have the case_id set."""
        spec, exec_result = _make_spec_and_result()
        teach = TeachLoopService()

        result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="room_cooling_v1",
        )

        assert result.draft.case_id == "room_cooling_v1"
        assert "room_cooling_v1" in result.draft.title


# ─── Tests: Correction Submission ──────────────────────────

class TestCorrectionSubmission:

    def _get_draft(self) -> ReportDraft:
        """Get a complete draft from the teach cycle."""
        spec, exec_result = _make_spec_and_result()
        teach = TeachLoopService()
        result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )
        return result.draft

    def test_submit_corrections_basic(self):
        """Test basic correction submission with a modified draft."""
        original_draft = self._get_draft()
        modified_draft = copy.deepcopy(original_draft)

        # Engineer modifies explanation
        modified_draft.sections[0].explanation_text = "Engineer edited this explanation"

        teach = TeachLoopService()
        result = teach.submit_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
            engineer_name="Jerry",
        )

        assert isinstance(result, CorrectionCaptureResult)
        assert result.total_corrections > 0
        assert result.gate_result is not None

    def test_draft_status_updated(self):
        """After correction submission, draft status should be CORRECTED."""
        original_draft = self._get_draft()
        modified_draft = copy.deepcopy(original_draft)
        modified_draft.sections[0].title = "Updated Title"

        teach = TeachLoopService()
        teach.submit_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
            engineer_name="Jerry",
        )

        assert modified_draft.status == DraftStatus.CORRECTED
        assert modified_draft.reviewed_by == "Jerry"
        assert modified_draft.version == 2

    def test_promotion_candidate_family_scope(self):
        """Corrections with FAMILY scope should be promotion candidates."""
        original_draft = self._get_draft()
        modified_draft = copy.deepcopy(original_draft)
        modified_draft.sections[0].explanation_text = "Changed"

        teach = TeachLoopService()
        result = teach.submit_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
            engineer_name="Jerry",
            default_rationale="Standard practice",
        )

        # By default, scope=CASE, so no promotion candidates
        assert len(result.promotion_candidates) == 0

        # Manually set scope to FAMILY on one correction
        if result.corrections:
            result.corrections[0].scope = CorrectionScope.FAMILY
            # Re-identify candidates
            candidates = teach._identify_promotion_candidates(result.corrections)
            assert len(candidates) >= 1

    def test_pending_rationale_count(self):
        """Should count corrections missing explicit rationale."""
        original_draft = self._get_draft()
        modified_draft = copy.deepcopy(original_draft)
        modified_draft.sections[0].title = "New Title"
        modified_draft.sections[0].explanation_text = "New Explanation"

        teach = TeachLoopService()
        result = teach.submit_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
            default_rationale="",  # No rationale
        )

        assert result.pending_rationale_count > 0

    def test_no_changes_no_corrections(self):
        """If drafts are identical, no corrections captured."""
        original_draft = self._get_draft()
        modified_draft = copy.deepcopy(original_draft)

        teach = TeachLoopService()
        result = teach.submit_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
        )

        assert result.total_corrections == 0
