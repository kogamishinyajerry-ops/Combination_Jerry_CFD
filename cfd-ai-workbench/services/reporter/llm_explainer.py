"""
LLM Explanation Generation Service for Report Drafts.

Mocks the process of taking StepResult data and dynamically
generating technical report text and associated evidence bundle linkage.
"""

from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any

from pydantic import BaseModel
from services.nl_postprocess.schemas import StepResult

logger = logging.getLogger(__name__)


class LLMExplanationResult(BaseModel):
    """Result of an LLM generation call."""
    explanation_text: str
    evidence_refs: List[str]


class LLMExplainService:
    """Service to generate explanations via LLM logic/mock."""

    def __init__(self, use_llm: bool = False, llm_client: Optional[object] = None):
        self.use_llm = use_llm
        self.llm_client = llm_client

    def generate_chart_explanation(self, step: StepResult, case_id: str) -> LLMExplanationResult:
        """
        Generate contextual explanation for a chart.
        """
        refs = []
        if step.artifact_path:
            refs.append(f"img_{step.step_id}_{case_id}")
            
        if self.use_llm and self.llm_client:
            # Here real LLM call would be made passing step.data
            text = f"[LLM Generated] Chart {step.step_id} indicates stable distribution across the field."
        else:
            text = f"As shown in {step.step_id}, the simulation reveals expected contours."

        return LLMExplanationResult(
            explanation_text=text,
            evidence_refs=refs
        )

    def generate_table_explanation(self, step: StepResult, case_id: str) -> LLMExplanationResult:
        """
        Generate contextual explanation for a table.
        """
        refs = [f"data_{step.step_id}_{case_id}"]
        
        if self.use_llm and self.llm_client:
            text = f"[LLM Generated] Table data for {step.step_id} confirms constraints are within error margins."
        else:
            text = f"Table {step.step_id} summarizes the quantitative metrics."

        return LLMExplanationResult(
            explanation_text=text,
            evidence_refs=refs
        )

    def generate_section_explanation(
        self, section_title: str, charts: int, tables: int, case_id: str
    ) -> str:
        """
        Generate an overview explanation for a section.
        """
        if self.use_llm and self.llm_client:
            return f"[LLM Generated] Section '{section_title}' provides a comprehensive breakdown of the results based on {charts} charts and {tables} tables."
        return f"This section reviews the {section_title} results."
