"""
Tests for Correction Capture Service — Component 2 of Sprint P1-S3.

Covers:
  - Section deletion → REPORT_STRUCTURE correction
  - Section addition → REPORT_STRUCTURE correction
  - Chart replacement → VISUALIZATION correction
  - Explanation edit → EXPLANATION correction
  - Mandatory rationale enforcement
  - Batch correction recording
"""

from __future__ import annotations

import copy

import pytest

from core.governance.correction_recorder import CorrectionRecorder
from core.governance.evidence_logger import EvidenceLogger
from core.specs.correction_spec import CorrectionScope, CorrectionType

from services.reporter.correction_capture import CorrectionCaptureService
from services.reporter.report_draft_schemas import (
    DraftChart,
    DraftSection,
    DraftStatus,
    DraftTable,
    ReportDraft,
)


# ─── Fixtures ───────────────────────────────────────────────

def _make_draft(
    num_sections: int = 2,
    charts_per_section: int = 1,
    tables_per_section: int = 0,
) -> ReportDraft:
    """Create a test ReportDraft."""
    sections = []
    for i in range(num_sections):
        charts = []
        for j in range(charts_per_section):
            charts.append(DraftChart(
                chart_id=f"s{i}_chart_{j}",
                chart_type="line",
                title=f"Section {i} Chart {j}",
                artifact_path=f"/artifacts/s{i}_chart_{j}.png",
                rendered=True,
                explanation_text=f"Explanation for chart {j} in section {i}",
                explanation_evidence_refs=[f"evidence_{i}_{j}"],
                order=j,
                required=True,
            ))

        tables = []
        for j in range(tables_per_section):
            tables.append(DraftTable(
                table_id=f"s{i}_table_{j}",
                title=f"Section {i} Table {j}",
                data={"columns": ["a", "b"], "rows": [{"a": 1, "b": 2}]},
                rendered=True,
                explanation_text=f"Explanation for table {j} in section {i}",
                explanation_evidence_refs=[f"evidence_{i}_{j}"],
                order=j,
                required=True,
            ))

        sections.append(DraftSection(
            section_id=f"section_{i}",
            section_type="key_results",
            title=f"Section {i}",
            order=i,
            charts=charts,
            tables=tables,
            explanation_text=f"Section {i} overview",
            evidence_bundle_id="bundle_001",
        ))

    return ReportDraft(
        report_spec_id="spec_001",
        case_id="case_001",
        sections=sections,
        status=DraftStatus.ASSEMBLED,
    )


# ─── Tests ──────────────────────────────────────────────────

class TestCorrectionCapture:

    def setup_method(self):
        self.recorder = CorrectionRecorder()
        self.evidence_logger = EvidenceLogger()
        self.capture = CorrectionCaptureService(
            correction_recorder=self.recorder,
            evidence_logger=self.evidence_logger,
        )

    def test_no_changes_no_corrections(self):
        """If drafts are identical, no corrections should be generated."""
        original = _make_draft()
        modified = copy.deepcopy(original)

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        assert len(corrections) == 0

    def test_section_deleted(self):
        """Removing a section generates a REPORT_STRUCTURE correction."""
        original = _make_draft(num_sections=2)
        modified = copy.deepcopy(original)
        modified.sections = [modified.sections[0]]  # Remove section_1

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        structure_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.REPORT_STRUCTURE
        ]
        assert len(structure_corrections) >= 1
        assert any("removed" in c.error_description.lower() for c in structure_corrections)

    def test_section_added(self):
        """Adding a section generates a REPORT_STRUCTURE correction."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections.append(DraftSection(
            section_id="section_new",
            section_type="conclusions",
            title="New Conclusions Section",
            order=2,
        ))

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        structure_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.REPORT_STRUCTURE
        ]
        assert len(structure_corrections) >= 1
        assert any("added" in c.error_description.lower() for c in structure_corrections)

    def test_section_reordered(self):
        """Reordering sections generates a REPORT_STRUCTURE correction."""
        original = _make_draft(num_sections=2)
        modified = copy.deepcopy(original)
        modified.sections[0].order = 5  # Change order

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        structure_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.REPORT_STRUCTURE
        ]
        assert len(structure_corrections) >= 1
        assert any("reordered" in c.error_description.lower() for c in structure_corrections)

    def test_chart_removed(self):
        """Removing a chart generates a VISUALIZATION correction."""
        original = _make_draft(num_sections=1, charts_per_section=2)
        modified = copy.deepcopy(original)
        modified.sections[0].charts = [modified.sections[0].charts[0]]  # Remove second chart

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        viz_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.VISUALIZATION
        ]
        assert len(viz_corrections) >= 1

    def test_chart_type_changed(self):
        """Changing chart type generates a VISUALIZATION correction."""
        original = _make_draft(num_sections=1, charts_per_section=1)
        modified = copy.deepcopy(original)
        modified.sections[0].charts[0].chart_type = "bar"  # Was "line"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        viz_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.VISUALIZATION
        ]
        assert len(viz_corrections) >= 1

    def test_explanation_modified(self):
        """Modifying a chart explanation generates an EXPLANATION correction."""
        original = _make_draft(num_sections=1, charts_per_section=1)
        modified = copy.deepcopy(original)
        modified.sections[0].charts[0].explanation_text = "Updated explanation by engineer"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        explanation_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.EXPLANATION
        ]
        assert len(explanation_corrections) >= 1

    def test_section_explanation_modified(self):
        """Modifying section-level explanation generates an EXPLANATION correction."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections[0].explanation_text = "Engineer rewrote the section overview"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        explanation_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.EXPLANATION
        ]
        assert len(explanation_corrections) >= 1

    def test_table_data_modified(self):
        """Modifying table data generates a REPORT_CONTENT correction."""
        original = _make_draft(num_sections=1, charts_per_section=0, tables_per_section=1)
        modified = copy.deepcopy(original)
        modified.sections[0].tables[0].data = {"columns": ["x", "y"], "rows": [{"x": 99, "y": 100}]}

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        content_corrections = [
            c for c in corrections
            if c.correction_type == CorrectionType.REPORT_CONTENT
        ]
        assert len(content_corrections) >= 1

    def test_pending_rationale(self):
        """Corrections without rationale are tagged as pending."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections[0].explanation_text = "Changed"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
            default_rationale="",  # No explicit rationale
        )

        assert len(corrections) > 0
        for c in corrections:
            assert "pending_rationale" in c.tags

    def test_rationale_provided(self):
        """Corrections with rationale don't have pending tag."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections[0].explanation_text = "Changed"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
            default_rationale="Standard engineering practice requires this change",
        )

        assert len(corrections) > 0
        for c in corrections:
            assert "pending_rationale" not in c.tags

    def test_corrections_persisted(self):
        """Corrections should be persisted via CorrectionRecorder."""
        original = _make_draft(num_sections=2)
        modified = copy.deepcopy(original)
        modified.sections = [modified.sections[0]]

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        # Check recorder has the corrections
        for c in corrections:
            assert c.spec_id in self.recorder._corrections

    def test_default_scope_is_case(self):
        """All auto-generated corrections should default to CASE scope."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections[0].title = "New Title"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
        )

        for c in corrections:
            assert c.scope == CorrectionScope.CASE

    def test_engineer_name_recorded(self):
        """Engineer name should be recorded in correction."""
        original = _make_draft(num_sections=1)
        modified = copy.deepcopy(original)
        modified.sections[0].title = "New Title"

        corrections = self.capture.capture_corrections(
            original_draft=original,
            modified_draft=modified,
            engineer_name="Jerry",
        )

        for c in corrections:
            assert c.created_by == "Jerry"


class TestCorrectionRecorderBatch:
    """Test batch methods added to CorrectionRecorder."""

    def test_record_batch(self):
        recorder = CorrectionRecorder()
        batch = [
            {
                "correction_type": CorrectionType.REPORT_CONTENT,
                "error_description": f"Test error {i}",
                "human_rationale": f"Test rationale {i}",
                "case_id": "case_001",
            }
            for i in range(3)
        ]

        results = recorder.record_batch(batch)
        assert len(results) == 3

    def test_get_by_case(self):
        recorder = CorrectionRecorder()
        recorder.record_correction(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Error 1",
            human_rationale="Rationale 1",
            case_id="case_A",
        )
        recorder.record_correction(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Error 2",
            human_rationale="Rationale 2",
            case_id="case_B",
        )

        results = recorder.get_by_case("case_A")
        assert len(results) == 1

    def test_get_by_type(self):
        recorder = CorrectionRecorder()
        recorder.record_correction(
            correction_type=CorrectionType.VISUALIZATION,
            error_description="Viz error",
            human_rationale="Viz rationale",
        )
        recorder.record_correction(
            correction_type=CorrectionType.EXPLANATION,
            error_description="Exp error",
            human_rationale="Exp rationale",
        )

        viz = recorder.get_by_type(CorrectionType.VISUALIZATION)
        assert len(viz) == 1
        assert viz[0].correction_type == CorrectionType.VISUALIZATION
