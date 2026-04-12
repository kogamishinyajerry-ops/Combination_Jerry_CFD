"""
Tests for Report Draft Assembly — Component 1 of Sprint P1-S3.

Covers:
  - Basic ReportDraft assembly from ExecutionResult + ReportSpec
  - Graceful degradation with missing execution results
  - Explanation text generation
  - Evidence bundle creation and reference binding
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from core.governance.evidence_logger import EvidenceLogger
from core.specs.report_spec import (
    ChartRequirement,
    ReportSection,
    ReportSectionType,
    ReportSpec,
    TableRequirement,
)
from services.nl_postprocess.schemas import (
    ActionPlan,
    ExecutionResult,
    NLInstruction,
    StepResult,
)
from services.reporter.report_draft_assembler import ReportDraftAssembler
from services.reporter.report_draft_schemas import (
    DraftStatus,
    ReportDraft,
)


# ─── Fixtures ───────────────────────────────────────────────

def _make_report_spec(
    num_charts: int = 2,
    num_tables: int = 1,
    include_optional_chart: bool = False,
) -> ReportSpec:
    """Create a test ReportSpec with configurable requirements."""
    charts = []
    for i in range(num_charts):
        charts.append(ChartRequirement(
            chart_id=f"chart_{i}",
            chart_type="line",
            title=f"Test Chart {i}",
            fields=[f"field_{i}"],
            required=True,
            order=i,
            explanation_required=True,
        ))
    if include_optional_chart:
        charts.append(ChartRequirement(
            chart_id="optional_chart",
            chart_type="contour",
            title="Optional Contour",
            fields=["p"],
            required=False,
            order=num_charts,
            explanation_required=True,
        ))

    tables = []
    for i in range(num_tables):
        tables.append(TableRequirement(
            table_id=f"table_{i}",
            title=f"Test Table {i}",
            columns=["col_a", "col_b"],
            required=True,
            order=i,
        ))

    section = ReportSection(
        section_id="sec_results",
        section_type=ReportSectionType.KEY_RESULTS,
        title="Key Results",
        order=1,
        charts=charts,
        tables=tables,
        text_template="This section presents the key results.",
    )

    return ReportSpec(
        report_name="Test Report Template",
        description="Test template for unit testing",
        sections=[section],
        title_template="Report — {case_name}",
    )


def _make_execution_result(
    chart_ids: list[str] | None = None,
    table_ids: list[str] | None = None,
    fail_chart_ids: list[str] | None = None,
) -> ExecutionResult:
    """Create a test ExecutionResult with configurable step results."""
    chart_ids = chart_ids or ["chart_0", "chart_1"]
    table_ids = table_ids or ["table_0"]
    fail_chart_ids = fail_chart_ids or []

    step_results = []
    for cid in chart_ids:
        step_results.append(StepResult(
            step_id=cid,
            success=cid not in fail_chart_ids,
            artifact_path=f"/artifacts/{cid}.png" if cid not in fail_chart_ids else None,
            artifact_type="chart",
        ))
    for tid in table_ids:
        step_results.append(StepResult(
            step_id=tid,
            success=True,
            artifact_type="table",
            data={"columns": ["col_a", "col_b"], "rows": [{"col_a": 1, "col_b": 2}]},
        ))

    return ExecutionResult(
        plan_id="test_plan_001",
        success=len(fail_chart_ids) == 0,
        step_results=step_results,
        charts_generated=len(chart_ids) - len(fail_chart_ids),
        tables_generated=len(table_ids),
    )


# ─── Tests: Basic Assembly ──────────────────────────────────

class TestReportDraftAssembler:

    def test_basic_assembly(self):
        """Test that a draft is correctly assembled from spec + execution result."""
        spec = _make_report_spec(num_charts=2, num_tables=1)
        exec_result = _make_execution_result()

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )

        assert isinstance(draft, ReportDraft)
        assert draft.status == DraftStatus.ASSEMBLED
        assert draft.case_id == "case_001"
        assert draft.report_spec_id == spec.spec_id
        assert len(draft.sections) == 1

    def test_chart_rendering(self):
        """Test charts are correctly matched and marked as rendered."""
        spec = _make_report_spec(num_charts=2)
        exec_result = _make_execution_result(chart_ids=["chart_0", "chart_1"])

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        section = draft.sections[0]
        assert section.charts_rendered_count == 2
        assert section.charts_required_count == 2
        assert all(c.rendered for c in section.charts)

    def test_missing_charts_graceful(self):
        """Test that missing charts don't crash assembly — they're marked as not rendered."""
        spec = _make_report_spec(num_charts=2)
        exec_result = _make_execution_result(
            chart_ids=["chart_0"],  # chart_1 is missing
        )

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        section = draft.sections[0]
        assert section.charts_rendered_count == 1
        assert section.charts_required_count == 2
        assert not section.all_required_rendered

    def test_failed_charts(self):
        """Test that failed step results produce unrendered charts."""
        spec = _make_report_spec(num_charts=2)
        exec_result = _make_execution_result(
            chart_ids=["chart_0", "chart_1"],
            fail_chart_ids=["chart_1"],
        )

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        section = draft.sections[0]
        assert section.charts_rendered_count == 1

    def test_explanation_generation(self):
        """Test that explanations are generated for charts with explanation_required=True."""
        spec = _make_report_spec(num_charts=1)
        exec_result = _make_execution_result(chart_ids=["chart_0"])

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        chart = draft.sections[0].charts[0]
        assert len(chart.explanation_text) > 0
        assert "As shown in chart_0, the simulation reveals expected contours." in chart.explanation_text

    def test_table_rendering(self):
        """Test table data binding."""
        spec = _make_report_spec(num_tables=1)
        exec_result = _make_execution_result(table_ids=["table_0"])

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        section = draft.sections[0]
        assert section.tables_rendered_count == 1
        assert section.tables[0].data is not None

    def test_completeness_ratio(self):
        """Test chart/table completeness ratios."""
        spec = _make_report_spec(num_charts=2, num_tables=1)
        exec_result = _make_execution_result(
            chart_ids=["chart_0"],  # Only 1 of 2 required charts
            table_ids=["table_0"],
        )

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        assert draft.chart_completeness_ratio == 0.5
        assert draft.table_completeness_ratio == 1.0

    def test_evidence_bundle_created(self):
        """Test that an evidence bundle is created during assembly."""
        spec = _make_report_spec(num_charts=1)
        exec_result = _make_execution_result(chart_ids=["chart_0"])

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        assert draft.evidence_bundle_id is not None

    def test_title_templating(self):
        """Test title is generated from template."""
        spec = _make_report_spec()
        exec_result = _make_execution_result()

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
            case_id="Room_Cooling",
        )

        assert "Room_Cooling" in draft.title

    def test_section_explanation_from_template(self):
        """Test section-level explanation comes from spec text_template."""
        spec = _make_report_spec()
        exec_result = _make_execution_result()

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        section = draft.sections[0]
        assert section.explanation_text == "This section reviews the Key Results results."

    def test_empty_execution_result(self):
        """Test assembly with no step results at all."""
        spec = _make_report_spec(num_charts=2, num_tables=1)
        exec_result = ExecutionResult(
            plan_id="empty_plan",
            success=False,
            step_results=[],
        )

        assembler = ReportDraftAssembler()
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
        )

        assert draft.total_charts_rendered == 0
        assert draft.total_tables_rendered == 0
        assert draft.chart_completeness_ratio == 0.0
