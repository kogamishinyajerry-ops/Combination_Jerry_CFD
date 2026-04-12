"""
Knowledge Parser for the Teach Bench.

Parses CorrectionSpecs (human teaching signals) to extract generic
knowledge that can be compiled into ProcedureSpecs or ReportSpecs.
"""

from __future__ import annotations

import logging
from typing import Optional

from core.specs.correction_spec import CorrectionSpec, CorrectionType, CorrectionScope, RemediationAction
from core.specs.procedure_spec import ProcedureSpec, ProcedureStep, ProcedureCategory
from core.specs.report_spec import ReportSpec

logger = logging.getLogger(__name__)


class KnowledgeParser:
    """
    Parses CorrectionSpecs into candidate specs or updates existing specs.
    
    This is the first step of the Teach Bench pipeline (D5).
    """

    def __init__(self) -> None:
        pass

    def parse_correction(self, correction: CorrectionSpec) -> Optional[RemediationAction]:
        """
        Analyze a CorrectionSpec and propose a RemediationAction
        if one isn't already defined.
        """
        if correction.remediation_actions:
            # Already has planned actions
            return correction.remediation_actions[0]

        logger.info(f"Parsing correction {correction.spec_id} ({correction.correction_type})")

        # Propose action based on correction type
        if correction.correction_type == CorrectionType.REPORT_STRUCTURE:
            return RemediationAction(
                action_type="update_spec",
                target_spec_type="ReportSpec",
                description="Update report structure based on corrected output",
                requires_replay=True,
            )
        
        elif correction.correction_type == CorrectionType.VISUALIZATION:
            return RemediationAction(
                action_type="update_spec",
                target_spec_type="ProcedureSpec",
                description="Update visualization parameters/type",
                requires_replay=True,
            )
            
        elif correction.correction_type == CorrectionType.EXPLANATION:
            return RemediationAction(
                action_type="update_rule",
                target_spec_type="ReportSpec",
                description="Add explanation rationale pattern",
                requires_replay=False,  # Text change doesn't need full rerun
            )

        return RemediationAction(
            action_type="manual_fix",
            description="Requires manual engineering review",
            requires_replay=False,
        )

    def extract_procedure_update(
        self, 
        correction: CorrectionSpec, 
        base_procedure: ProcedureSpec
    ) -> ProcedureSpec:
        """
        Extract updates from a correction and apply them to a base ProcedureSpec.
        Returns a new candidate ProcedureSpec.
        """
        # Create a deep copy for the candidate
        candidate = ProcedureSpec(**base_procedure.model_dump())
        candidate.spec_id = f"{base_procedure.spec_id}_update_{correction.spec_id[:6]}"
        candidate.description = f"Updated via correction {correction.spec_id}"

        # Apply basic updates based on the error
        if correction.correction_type == CorrectionType.VISUALIZATION and correction.correct_output:
            # Example: Engineer changed chart type from 'bar' to 'line'
            # We would theoretically parse `correct_output` to update `steps`
            pass

        return candidate

    def extract_report_update(
        self,
        correction: CorrectionSpec,
        base_report: ReportSpec
    ) -> ReportSpec:
        """
        Extract updates from a correction and apply them to a base ReportSpec.
        Returns a new candidate ReportSpec.
        """
        candidate = ReportSpec(**base_report.model_dump())
        candidate.spec_id = f"{base_report.spec_id}_update_{correction.spec_id[:6]}"
        
        # In a real scenario, we'd do a tree-diff here
        if correction.correction_type == CorrectionType.REPORT_STRUCTURE and correction.correct_output:
            logger.info("Applying report structure update...")

        return candidate
