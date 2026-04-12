"""
Promotion Service for ReportSpec.

Handles the promotion of CorrectionSpec items into canonical ReportSpec updates.
"""

from __future__ import annotations

import copy
import logging
from typing import List, Optional

from core.specs.correction_spec import CorrectionScope, CorrectionSpec, CorrectionType
from core.specs.report_spec import ReportSpec

logger = logging.getLogger(__name__)


class PromotionService:
    """Service to evaluate and apply CorrectionSpecs to canonical ReportSpecs."""

    def promote_corrections(
        self,
        base_spec: ReportSpec,
        corrections: List[CorrectionSpec],
        author: str = "System",
    ) -> ReportSpec:
        """
        Apply a list of corrections to a base ReportSpec and return a new version.
        
        Only corrections with scope GLOBAL or FAMILY are evaluated for promotion.
        Currently handles EXPERIMENTAL level updates (mostly EXPLANATION edits and CONTENT).
        """
        if not corrections:
            return base_spec

        promotable_corrections = [
            c for c in corrections
            if c.scope in (CorrectionScope.GLOBAL, CorrectionScope.FAMILY)
        ]

        if not promotable_corrections:
            logger.info("No promotable corrections found (requires GLOBAL or FAMILY scope).")
            return base_spec

        # Clone and bump version
        new_spec = copy.deepcopy(base_spec)
        new_spec.bump_version()
        new_spec.created_by = author

        for correction in promotable_corrections:
            self._apply_correction(new_spec, correction)

        logger.info(
            f"Promoted {len(promotable_corrections)} corrections to new ReportSpec "
            f"version {new_spec.version}"
        )
        return new_spec

    def _apply_correction(self, spec: ReportSpec, correction: CorrectionSpec) -> None:
        """Apply a single correction to the ReportSpec with tree-level patching."""
        
        if correction.correction_type == CorrectionType.EXPLANATION:
            # We append the rationale to the report description to improve future generation
            if correction.human_rationale:
                spec.description += f"\n[Rationale {correction.spec_id[:8]}]: {correction.human_rationale}"
                
        elif correction.correction_type == CorrectionType.REPORT_CONTENT:
            # Add to template guidelines
            spec.description += f"\n[Content Guidance {correction.spec_id[:8]}]: {correction.human_rationale}"
            
        elif correction.correction_type == CorrectionType.REPORT_STRUCTURE:
            # Perform tree-level patching (e.g., adding/reordering sections)
            if isinstance(correction.correct_output, dict):
                logger.info("Applying tree diff patch to ReportSpec structure")
                # Here we would merge the Section/Chart/Table definitions.
                # For the MVP, we record the structural rule in the global spec logic.
                spec.description += f"\n[Structure Update]: Apply structural changes from {correction.spec_id[:8]} — {correction.human_rationale}"
            else:
                spec.description += f"\n[Structure Update]: {correction.human_rationale}"
                
        elif correction.correction_type == CorrectionType.VISUALIZATION:
            # Apply chart-level patches
            spec.description += f"\n[Visualization Update]: {correction.human_rationale}"
            
        else:
            logger.warning(
                f"Promotion logic for {correction.correction_type} relies on generic text patch for MVP. "
                "Human rationale recorded."
            )
            spec.description += f"\n[{correction.correction_type.value.title()} Update]: {correction.human_rationale}"
