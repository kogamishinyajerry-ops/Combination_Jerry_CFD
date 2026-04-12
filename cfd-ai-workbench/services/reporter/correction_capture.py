"""
Correction Capture Service — Diff engine for the Report Teach loop.

Compares an original ReportDraft with a modified version (after engineer
edits) and automatically generates structured CorrectionSpec records.

Design principles:
  - Every modification is classified (structure, visualization, explanation, content)
  - Rationale is mandatory; if missing, the correction is flagged as pending
  - Corrections are persisted via CorrectionRecorder
  - Evidence context is logged via EvidenceLogger
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from core.governance.correction_recorder import CorrectionRecorder
from core.governance.evidence_logger import EvidenceLogger
from core.specs.correction_spec import (
    CorrectionImpact,
    CorrectionScope,
    CorrectionSpec,
    CorrectionType,
)

from .report_draft_schemas import (
    DraftChart,
    DraftSection,
    DraftStatus,
    DraftTable,
    ReportDraft,
)

logger = logging.getLogger(__name__)


class CorrectionCaptureService:
    """
    Diff engine: compares original and modified ReportDraft to produce
    structured CorrectionSpec records.

    Usage:
        capture = CorrectionCaptureService(
            correction_recorder=recorder,
            evidence_logger=el,
        )
        corrections = capture.capture_corrections(
            original_draft=draft_v1,
            modified_draft=draft_v2,
            engineer_name="Jerry",
        )
    """

    # Fields that are engineer-editable and should be tracked
    _CHART_EDITABLE_FIELDS = {
        "chart_type", "title", "explanation_text", "artifact_path", "order",
    }
    _TABLE_EDITABLE_FIELDS = {
        "title", "explanation_text", "data", "artifact_path", "order",
    }
    _SECTION_EDITABLE_FIELDS = {
        "title", "explanation_text", "order",
    }

    def __init__(
        self,
        correction_recorder: Optional[CorrectionRecorder] = None,
        evidence_logger: Optional[EvidenceLogger] = None,
    ) -> None:
        self._recorder = correction_recorder or CorrectionRecorder()
        self._evidence_logger = evidence_logger or EvidenceLogger()

    def capture_corrections(
        self,
        original_draft: ReportDraft,
        modified_draft: ReportDraft,
        *,
        engineer_name: Optional[str] = None,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
        default_rationale: str = "",
    ) -> list[CorrectionSpec]:
        """
        Compare two draft versions and generate CorrectionSpec records.

        Args:
            original_draft: The system-generated draft
            modified_draft: The engineer-modified draft
            engineer_name: Name of the reviewing engineer
            case_id: Case identifier
            session_id: Session identifier
            default_rationale: Default rationale if engineer doesn't provide one

        Returns:
            List of CorrectionSpec records for all detected modifications.
        """
        case_id = case_id or original_draft.case_id
        session_id = session_id or original_draft.session_id

        corrections: list[CorrectionSpec] = []

        # 1. Detect section-level changes
        section_corrections = self._diff_sections(
            original_draft, modified_draft,
            engineer_name=engineer_name,
            case_id=case_id,
            session_id=session_id,
            default_rationale=default_rationale,
        )
        corrections.extend(section_corrections)

        # 2. Detect chart-level changes within matching sections
        chart_corrections = self._diff_charts(
            original_draft, modified_draft,
            engineer_name=engineer_name,
            case_id=case_id,
            session_id=session_id,
            default_rationale=default_rationale,
        )
        corrections.extend(chart_corrections)

        # 3. Detect table-level changes within matching sections
        table_corrections = self._diff_tables(
            original_draft, modified_draft,
            engineer_name=engineer_name,
            case_id=case_id,
            session_id=session_id,
            default_rationale=default_rationale,
        )
        corrections.extend(table_corrections)

        # 4. Persist all corrections
        for correction in corrections:
            self._recorder.save(correction)

        logger.info(
            f"Captured {len(corrections)} corrections "
            f"(sections: {len(section_corrections)}, "
            f"charts: {len(chart_corrections)}, "
            f"tables: {len(table_corrections)})"
        )

        return corrections

    def _diff_sections(
        self,
        original: ReportDraft,
        modified: ReportDraft,
        **kwargs,
    ) -> list[CorrectionSpec]:
        """Detect section-level structural changes."""
        corrections = []

        original_ids = {s.section_id for s in original.sections}
        modified_ids = {s.section_id for s in modified.sections}

        # Sections removed
        for section_id in original_ids - modified_ids:
            orig_section = original.get_section(section_id)
            correction = self._record(
                correction_type=CorrectionType.REPORT_STRUCTURE,
                error_description=f"Section '{orig_section.title}' (id={section_id}) was removed by engineer",
                erroneous_output={"section_id": section_id, "title": orig_section.title},
                correct_output=None,
                impact=CorrectionImpact.SIGNIFICANT,
                **kwargs,
            )
            corrections.append(correction)

        # Sections added
        for section_id in modified_ids - original_ids:
            mod_section = modified.get_section(section_id)
            correction = self._record(
                correction_type=CorrectionType.REPORT_STRUCTURE,
                error_description=f"Section '{mod_section.title}' (id={section_id}) was added by engineer",
                erroneous_output=None,
                correct_output={"section_id": section_id, "title": mod_section.title},
                impact=CorrectionImpact.SIGNIFICANT,
                **kwargs,
            )
            corrections.append(correction)

        # Sections reordered or edited
        for section_id in original_ids & modified_ids:
            orig_section = original.get_section(section_id)
            mod_section = modified.get_section(section_id)

            # Check order change
            if orig_section.order != mod_section.order:
                correction = self._record(
                    correction_type=CorrectionType.REPORT_STRUCTURE,
                    error_description=f"Section '{orig_section.title}' reordered: {orig_section.order} → {mod_section.order}",
                    erroneous_output={"order": orig_section.order},
                    correct_output={"order": mod_section.order},
                    impact=CorrectionImpact.MINOR,
                    **kwargs,
                )
                corrections.append(correction)

            # Check explanation text change
            if orig_section.explanation_text != mod_section.explanation_text:
                correction = self._record(
                    correction_type=CorrectionType.EXPLANATION,
                    error_description=f"Section '{orig_section.title}' explanation text modified",
                    erroneous_output={"explanation": orig_section.explanation_text},
                    correct_output={"explanation": mod_section.explanation_text},
                    impact=CorrectionImpact.MINOR,
                    **kwargs,
                )
                corrections.append(correction)

            # Check title change
            if orig_section.title != mod_section.title:
                correction = self._record(
                    correction_type=CorrectionType.REPORT_CONTENT,
                    error_description=f"Section title changed: '{orig_section.title}' → '{mod_section.title}'",
                    erroneous_output={"title": orig_section.title},
                    correct_output={"title": mod_section.title},
                    impact=CorrectionImpact.COSMETIC,
                    **kwargs,
                )
                corrections.append(correction)

        return corrections

    def _diff_charts(
        self,
        original: ReportDraft,
        modified: ReportDraft,
        **kwargs,
    ) -> list[CorrectionSpec]:
        """Detect chart-level changes within matching sections."""
        corrections = []

        for orig_section in original.sections:
            mod_section = modified.get_section(orig_section.section_id)
            if mod_section is None:
                continue  # Section was removed; already captured

            orig_chart_index = {c.chart_id: c for c in orig_section.charts}
            mod_chart_index = {c.chart_id: c for c in mod_section.charts}

            orig_ids = set(orig_chart_index.keys())
            mod_ids = set(mod_chart_index.keys())

            # Charts removed
            for chart_id in orig_ids - mod_ids:
                orig_chart = orig_chart_index[chart_id]
                correction = self._record(
                    correction_type=CorrectionType.VISUALIZATION,
                    error_description=f"Chart '{orig_chart.title}' (id={chart_id}) removed from section '{orig_section.title}'",
                    erroneous_output={"chart_id": chart_id, "title": orig_chart.title, "chart_type": orig_chart.chart_type},
                    correct_output=None,
                    impact=CorrectionImpact.SIGNIFICANT,
                    **kwargs,
                )
                corrections.append(correction)

            # Charts added
            for chart_id in mod_ids - orig_ids:
                mod_chart = mod_chart_index[chart_id]
                correction = self._record(
                    correction_type=CorrectionType.VISUALIZATION,
                    error_description=f"Chart '{mod_chart.title}' (id={chart_id}) added to section '{mod_section.title}'",
                    erroneous_output=None,
                    correct_output={"chart_id": chart_id, "title": mod_chart.title, "chart_type": mod_chart.chart_type},
                    impact=CorrectionImpact.SIGNIFICANT,
                    **kwargs,
                )
                corrections.append(correction)

            # Charts modified
            for chart_id in orig_ids & mod_ids:
                chart_corrections = self._diff_single_chart(
                    orig_chart_index[chart_id],
                    mod_chart_index[chart_id],
                    section_title=orig_section.title,
                    **kwargs,
                )
                corrections.extend(chart_corrections)

        return corrections

    def _diff_single_chart(
        self,
        original: DraftChart,
        modified: DraftChart,
        *,
        section_title: str = "",
        **kwargs,
    ) -> list[CorrectionSpec]:
        """Diff a single chart between original and modified versions."""
        corrections = []

        # Chart type change
        if original.chart_type != modified.chart_type:
            correction = self._record(
                correction_type=CorrectionType.VISUALIZATION,
                error_description=(
                    f"Chart '{original.title}' type changed: "
                    f"{original.chart_type} → {modified.chart_type} "
                    f"in section '{section_title}'"
                ),
                erroneous_output={"chart_type": original.chart_type},
                correct_output={"chart_type": modified.chart_type},
                impact=CorrectionImpact.SIGNIFICANT,
                **kwargs,
            )
            corrections.append(correction)

        # Explanation change
        if original.explanation_text != modified.explanation_text:
            correction = self._record(
                correction_type=CorrectionType.EXPLANATION,
                error_description=(
                    f"Chart '{original.title}' explanation modified "
                    f"in section '{section_title}'"
                ),
                erroneous_output={"explanation": original.explanation_text},
                correct_output={"explanation": modified.explanation_text},
                impact=CorrectionImpact.MINOR,
                **kwargs,
            )
            corrections.append(correction)

        # Artifact path change (chart replaced)
        if (
            original.artifact_path != modified.artifact_path
            and original.artifact_path is not None
            and modified.artifact_path is not None
        ):
            correction = self._record(
                correction_type=CorrectionType.VISUALIZATION,
                error_description=(
                    f"Chart '{original.title}' artifact replaced "
                    f"in section '{section_title}'"
                ),
                erroneous_output={"artifact_path": original.artifact_path},
                correct_output={"artifact_path": modified.artifact_path},
                impact=CorrectionImpact.SIGNIFICANT,
                **kwargs,
            )
            corrections.append(correction)

        return corrections

    def _diff_tables(
        self,
        original: ReportDraft,
        modified: ReportDraft,
        **kwargs,
    ) -> list[CorrectionSpec]:
        """Detect table-level changes within matching sections."""
        corrections = []

        for orig_section in original.sections:
            mod_section = modified.get_section(orig_section.section_id)
            if mod_section is None:
                continue

            orig_table_index = {t.table_id: t for t in orig_section.tables}
            mod_table_index = {t.table_id: t for t in mod_section.tables}

            orig_ids = set(orig_table_index.keys())
            mod_ids = set(mod_table_index.keys())

            # Tables removed
            for table_id in orig_ids - mod_ids:
                orig_table = orig_table_index[table_id]
                correction = self._record(
                    correction_type=CorrectionType.REPORT_CONTENT,
                    error_description=f"Table '{orig_table.title}' (id={table_id}) removed from section '{orig_section.title}'",
                    erroneous_output={"table_id": table_id, "title": orig_table.title},
                    correct_output=None,
                    impact=CorrectionImpact.SIGNIFICANT,
                    **kwargs,
                )
                corrections.append(correction)

            # Tables added
            for table_id in mod_ids - orig_ids:
                mod_table = mod_table_index[table_id]
                correction = self._record(
                    correction_type=CorrectionType.REPORT_CONTENT,
                    error_description=f"Table '{mod_table.title}' (id={table_id}) added to section '{mod_section.title}'",
                    erroneous_output=None,
                    correct_output={"table_id": table_id, "title": mod_table.title},
                    impact=CorrectionImpact.SIGNIFICANT,
                    **kwargs,
                )
                corrections.append(correction)

            # Tables modified (data or explanation)
            for table_id in orig_ids & mod_ids:
                orig_t = orig_table_index[table_id]
                mod_t = mod_table_index[table_id]

                if orig_t.data != mod_t.data:
                    correction = self._record(
                        correction_type=CorrectionType.REPORT_CONTENT,
                        error_description=f"Table '{orig_t.title}' data modified in section '{orig_section.title}'",
                        erroneous_output={"data": orig_t.data},
                        correct_output={"data": mod_t.data},
                        impact=CorrectionImpact.SIGNIFICANT,
                        **kwargs,
                    )
                    corrections.append(correction)

                if orig_t.explanation_text != mod_t.explanation_text:
                    correction = self._record(
                        correction_type=CorrectionType.EXPLANATION,
                        error_description=f"Table '{orig_t.title}' explanation modified in section '{orig_section.title}'",
                        erroneous_output={"explanation": orig_t.explanation_text},
                        correct_output={"explanation": mod_t.explanation_text},
                        impact=CorrectionImpact.MINOR,
                        **kwargs,
                    )
                    corrections.append(correction)

        return corrections

    def _record(
        self,
        correction_type: CorrectionType,
        error_description: str,
        erroneous_output,
        correct_output,
        impact: CorrectionImpact = CorrectionImpact.MINOR,
        *,
        engineer_name: Optional[str] = None,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
        default_rationale: str = "",
    ) -> CorrectionSpec:
        """
        Create a CorrectionSpec through the CorrectionRecorder.

        If no rationale is provided, marks the correction as needing rationale.
        """
        rationale = default_rationale or f"[PENDING] Engineer rationale required for: {error_description[:80]}"
        is_pending = not bool(default_rationale)

        correction = self._recorder.record_correction(
            correction_type=correction_type,
            error_description=error_description,
            human_rationale=rationale,
            erroneous_output=erroneous_output,
            correct_output=correct_output,
            scope=CorrectionScope.CASE,  # Default; engineer should confirm
            impact=impact,
            case_id=case_id,
            session_id=session_id,
            phase="P1",
            created_by=engineer_name,
        )

        if is_pending:
            correction.tags.append("pending_rationale")

        return correction
