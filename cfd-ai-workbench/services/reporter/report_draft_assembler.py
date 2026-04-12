"""
Report Draft Assembler — ReportSpec-driven draft assembly.

Reads an ExecutionResult (from the NL postprocess pipeline) and a
ReportSpec template, and produces a structured ReportDraft with
evidence binding.

Data Flow:
    ExecutionResult + ReportSpec → ReportDraft
    (each chart/table gets an explanation draft + evidence trail)

This service does NOT modify any canonical spec. It only produces
a working draft for the engineer to review, correct, and approve.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from core.governance.evidence_logger import EvidenceLogger
from core.specs.evidence_bundle import EvidenceSource
from core.specs.report_spec import (
    ChartRequirement,
    ReportSection as SpecSection,
    ReportSpec,
    TableRequirement,
)
from services.reporter.llm_explainer import LLMExplainService
from services.nl_postprocess.schemas import (
    ActionStepType,
    ExecutionResult,
    StepResult,
)

from .report_draft_schemas import (
    DraftChart,
    DraftSection,
    DraftStatus,
    DraftTable,
    ReportDraft,
)

logger = logging.getLogger(__name__)

# Mapping from ActionStepType to chart types for matching
_STEP_TO_CHART_TYPE = {
    ActionStepType.LINE_CHART: "line",
    ActionStepType.BAR_CHART: "bar",
    ActionStepType.CONTOUR_PLOT: "contour",
    ActionStepType.VECTOR_PLOT: "vector",
    ActionStepType.SCATTER_PLOT: "scatter",
    ActionStepType.HISTOGRAM: "histogram",
    ActionStepType.RESIDUAL_PLOT: "line",
    ActionStepType.PROFILE_PLOT: "line",
    ActionStepType.STREAMLINES: "vector",
}

# Template-based explanation generators (per chart type)
_EXPLANATION_TEMPLATES = {
    "line": "This chart shows the variation of {fields} across the domain. "
            "Key observations should be noted regarding trends and magnitudes.",
    "bar": "This chart compares {fields} across different configurations or locations. "
           "Relative differences indicate the sensitivity to the varied parameter.",
    "contour": "This contour plot illustrates the spatial distribution of {fields}. "
               "Regions of high and low values are visually identifiable.",
    "vector": "This vector plot shows the direction and magnitude of {fields}. "
              "Flow patterns such as recirculation zones or separation can be identified.",
    "scatter": "This scatter plot shows the relationship between the plotted variables. "
               "Clustering and outliers may indicate important physical phenomena.",
    "histogram": "This distribution shows the statistical spread of {fields}. "
                 "The shape of the distribution indicates uniformity or concentration.",
}

_DEFAULT_EXPLANATION = (
    "This visualization presents the requested data. "
    "Further analysis is recommended to draw engineering conclusions."
)

_TABLE_EXPLANATION_TEMPLATE = (
    "This table summarizes {title}. "
    "Values should be compared against design requirements and engineering judgment."
)


class ReportDraftAssembler:
    """
    Assembles a ReportDraft from ExecutionResult + ReportSpec.

    Usage:
        assembler = ReportDraftAssembler(evidence_logger=el)
        draft = assembler.assemble_draft(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )
    """

    def __init__(
        self,
        evidence_logger: Optional[EvidenceLogger] = None,
        llm_explainer: Optional[LLMExplainService] = None,
    ) -> None:
        self._evidence_logger = evidence_logger or EvidenceLogger()
        self._llm_explainer = llm_explainer or LLMExplainService(use_llm=False)

    def assemble_draft(
        self,
        execution_result: ExecutionResult,
        report_spec: ReportSpec,
        *,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> ReportDraft:
        """
        Assemble a ReportDraft from execution results and a report template.

        Args:
            execution_result: Results from the NL postprocess pipeline
            report_spec: Report template defining required sections/charts/tables
            case_id: Case identifier
            session_id: Session identifier

        Returns:
            A fully assembled ReportDraft ready for engineer review
        """
        logger.info(
            f"Assembling report draft from spec '{report_spec.report_name}' "
            f"with {len(execution_result.step_results)} step results"
        )

        # Create top-level evidence bundle
        evidence_bundle = self._evidence_logger.create_bundle(
            name=f"report_draft_{report_spec.report_name}",
            description=f"Evidence for report draft assembly from spec '{report_spec.report_name}'",
            related_spec_type="ReportSpec",
            related_spec_id=report_spec.spec_id,
        )

        # Build step result index for fast lookup
        step_result_index = self._build_step_result_index(execution_result)

        # Assemble sections
        draft_sections: list[DraftSection] = []
        for spec_section in report_spec.sections:
            draft_section = self._assemble_section(
                spec_section=spec_section,
                step_result_index=step_result_index,
                evidence_bundle_id=evidence_bundle.spec_id,
                case_id=case_id,
            )
            draft_sections.append(draft_section)

        # Generate title from template
        title = report_spec.title_template.format(
            case_name=case_id or "Unnamed",
        )

        # Create draft
        draft = ReportDraft(
            report_spec_id=report_spec.spec_id,
            case_id=case_id,
            session_id=session_id,
            title=title,
            sections=draft_sections,
            evidence_bundle_id=evidence_bundle.spec_id,
            status=DraftStatus.ASSEMBLED,
        )

        # Save evidence bundle
        self._evidence_logger.save(evidence_bundle)

        logger.info(
            f"Draft assembled: {draft.total_charts_rendered}/{draft.total_required_charts} charts, "
            f"{draft.total_tables_rendered}/{draft.total_required_tables} tables"
        )

        return draft

    def _build_step_result_index(
        self,
        execution_result: ExecutionResult,
    ) -> dict[str, StepResult]:
        """Build an index of step results by step_id for fast lookup."""
        return {sr.step_id: sr for sr in execution_result.step_results}

    def _assemble_section(
        self,
        spec_section: SpecSection,
        step_result_index: dict[str, StepResult],
        evidence_bundle_id: str,
        case_id: Optional[str] = None,
    ) -> DraftSection:
        """Assemble a single draft section from a spec section definition."""

        # Build charts
        draft_charts: list[DraftChart] = []
        for chart_req in spec_section.charts:
            draft_chart = self._assemble_chart(
                chart_req=chart_req,
                step_result_index=step_result_index,
                evidence_bundle_id=evidence_bundle_id,
                case_id=case_id,
            )
            draft_charts.append(draft_chart)

        # Build tables
        draft_tables: list[DraftTable] = []
        for table_req in spec_section.tables:
            draft_table = self._assemble_table(
                table_req=table_req,
                step_result_index=step_result_index,
                evidence_bundle_id=evidence_bundle_id,
                case_id=case_id,
            )
            draft_tables.append(draft_table)

        # Generate section explanation from template
        section_explanation = ""
        if spec_section.text_template:
            section_explanation = spec_section.text_template
        elif spec_section.description:
            section_explanation = spec_section.description
            
        # Optional LLM override for section explanation
        if section_explanation:
            section_explanation = self._llm_explainer.generate_section_explanation(
                section_title=spec_section.title,
                charts=len([c for c in draft_charts if c.rendered]),
                tables=len([t for t in draft_tables if t.rendered]),
                case_id=case_id or "unknown"
            )

        # Determine if section is complete
        charts_complete = all(c.rendered for c in draft_charts if c.required)
        tables_complete = all(t.rendered for t in draft_tables if t.required)

        return DraftSection(
            section_id=spec_section.section_id,
            section_type=spec_section.section_type.value,
            title=spec_section.title,
            order=spec_section.order,
            charts=draft_charts,
            tables=draft_tables,
            explanation_text=section_explanation,
            evidence_bundle_id=evidence_bundle_id,
            complete=charts_complete and tables_complete,
        )

    def _assemble_chart(
        self,
        chart_req: ChartRequirement,
        step_result_index: dict[str, StepResult],
        evidence_bundle_id: str,
        case_id: Optional[str] = None,
    ) -> DraftChart:
        """Assemble a single draft chart from a chart requirement."""

        # Try to find matching step result
        step_result = step_result_index.get(chart_req.chart_id)

        # If not found by chart_id, try to find by chart type matching
        if step_result is None:
            step_result = self._find_matching_step_result(
                chart_req, step_result_index
            )

        rendered = step_result is not None and step_result.success
        artifact_path = step_result.artifact_path if step_result else None

        # Create evidence reference
        evidence_refs: list[str] = []
        if rendered and artifact_path:
            evidence_item = self._evidence_logger.add_chart(
                bundle=self._get_or_create_bundle(evidence_bundle_id),
                chart_path=artifact_path,
                description=f"Chart: {chart_req.title}",
                case_id=case_id,
            )
            evidence_refs.append(evidence_item.item_id)

        # Generate explanation
        explanation_text = ""
        if chart_req.explanation_required and rendered and step_result:
            llm_result = self._llm_explainer.generate_chart_explanation(
                step=step_result, case_id=case_id or "unknown"
            )
            explanation_text = llm_result.explanation_text
            # Combine any extra LLM evidence refs with our base refs
            for ref in llm_result.evidence_refs:
                if ref not in evidence_refs:
                    evidence_refs.append(ref)
        elif chart_req.explanation_required:
            fields_str = ", ".join(chart_req.fields) if chart_req.fields else chart_req.title
            template = _EXPLANATION_TEMPLATES.get(chart_req.chart_type, _DEFAULT_EXPLANATION)
            explanation_text = template.format(fields=fields_str)



        return DraftChart(
            chart_id=chart_req.chart_id,
            chart_type=chart_req.chart_type,
            title=chart_req.title,
            artifact_path=artifact_path,
            rendered=rendered,
            source_step_id=step_result.step_id if step_result else None,
            explanation_text=explanation_text,
            explanation_evidence_refs=evidence_refs,
            order=chart_req.order,
            required=chart_req.required,
        )

    def _assemble_table(
        self,
        table_req: TableRequirement,
        step_result_index: dict[str, StepResult],
        evidence_bundle_id: str,
        case_id: Optional[str] = None,
    ) -> DraftTable:
        """Assemble a single draft table from a table requirement."""

        # Try to find matching step result
        step_result = step_result_index.get(table_req.table_id)
        rendered = step_result is not None and step_result.success
        data = step_result.data if step_result else None
        artifact_path = step_result.artifact_path if step_result else None

        # Create evidence reference
        evidence_refs: list[str] = []
        if rendered and data:
            evidence_item = self._evidence_logger.add_table(
                bundle=self._get_or_create_bundle(evidence_bundle_id),
                table_data=data,
                description=f"Table: {table_req.title}",
                case_id=case_id,
            )
            evidence_refs.append(evidence_item.item_id)

        # Generate explanation
        explanation_text = ""
        if rendered and step_result:
            llm_result = self._llm_explainer.generate_table_explanation(
                step=step_result, case_id=case_id or "unknown"
            )
            explanation_text = llm_result.explanation_text
            for ref in llm_result.evidence_refs:
                if ref not in evidence_refs:
                    evidence_refs.append(ref)
        else:
            explanation_text = _TABLE_EXPLANATION_TEMPLATE.format(title=table_req.title)



        return DraftTable(
            table_id=table_req.table_id,
            title=table_req.title,
            data=data,
            artifact_path=artifact_path,
            rendered=rendered,
            source_step_id=step_result.step_id if step_result else None,
            explanation_text=explanation_text,
            explanation_evidence_refs=evidence_refs,
            order=table_req.order,
            required=table_req.required,
        )

    def _find_matching_step_result(
        self,
        chart_req: ChartRequirement,
        step_result_index: dict[str, StepResult],
    ) -> Optional[StepResult]:
        """
        Try to find a step result that matches a chart requirement.

        Matching heuristics:
        1. Step ID matches chart_id
        2. Step artifact type matches chart_type
        3. Step data fields overlap with chart fields
        """
        for step_id, step_result in step_result_index.items():
            if not step_result.success:
                continue

            # Check if artifact type matches chart type
            if step_result.artifact_type == "chart" and step_result.artifact_path:
                # Check for field overlap in data snapshot
                if step_result.data and chart_req.fields:
                    step_fields = set(step_result.data.get("fields", []))
                    req_fields = set(chart_req.fields)
                    if step_fields & req_fields:
                        return step_result

        return None

    def _get_or_create_bundle(self, bundle_id: str):
        """Get an existing evidence bundle or return a minimal one."""
        bundle = self._evidence_logger.get_bundle(bundle_id)
        if bundle is None:
            bundle = self._evidence_logger.create_bundle(
                name="draft_evidence",
                description="Evidence for report draft items",
            )
        return bundle
