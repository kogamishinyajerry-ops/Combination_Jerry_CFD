"""
Teach Loop Service — End-to-end orchestrator for the Report Teach cycle.

Orchestrates the full teach loop:
  Phase A: Assemble draft → run G2/G3 gates → return TeachCycleResult
  Phase B: Capture corrections → run G4 gate → identify promotion candidates

This service is the single entry point for the teach workflow.
It does NOT mutate any canonical spec — mutations happen only after
explicit engineer approval via the promotion path.
"""

from __future__ import annotations

import logging
from typing import Optional

from core.governance.correction_recorder import CorrectionRecorder
from core.governance.evidence_logger import EvidenceLogger
from core.governance.gate_engine import GateEngine
from core.specs.correction_spec import CorrectionScope, CorrectionSpec
from core.specs.report_spec import ReportSpec
from services.nl_postprocess.schemas import ExecutionResult

from .correction_capture import CorrectionCaptureService
from .report_draft_assembler import ReportDraftAssembler
from .report_draft_schemas import DraftStatus, ReportDraft
from .teach_loop_schemas import (
    CorrectionCaptureResult,
    PromotionCandidate,
    TeachCycleResult,
)

logger = logging.getLogger(__name__)


class TeachLoopService:
    """
    End-to-end teach loop orchestrator.

    Usage:
        teach = TeachLoopService()

        # Phase A: Assemble + Gate check
        cycle_result = teach.run_teach_cycle(
            execution_result=exec_result,
            report_spec=spec,
            case_id="case_001",
        )
        # cycle_result.draft → ready for engineer review

        # Phase B: After engineer edits
        capture_result = teach.submit_corrections(
            original_draft=cycle_result.draft,
            modified_draft=engineer_edited_draft,
            engineer_name="Jerry",
        )
        # capture_result.corrections → CorrectionSpec records
        # capture_result.promotion_candidates → candidates for ReportSpec update
    """

    def __init__(
        self,
        gate_engine: Optional[GateEngine] = None,
        correction_recorder: Optional[CorrectionRecorder] = None,
        evidence_logger: Optional[EvidenceLogger] = None,
    ) -> None:
        self._gate_engine = gate_engine or GateEngine()
        self._correction_recorder = correction_recorder or CorrectionRecorder()
        self._evidence_logger = evidence_logger or EvidenceLogger()

        self._assembler = ReportDraftAssembler(
            evidence_logger=self._evidence_logger,
        )
        self._capture = CorrectionCaptureService(
            correction_recorder=self._correction_recorder,
            evidence_logger=self._evidence_logger,
        )

    def run_teach_cycle(
        self,
        execution_result: ExecutionResult,
        report_spec: ReportSpec,
        *,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> TeachCycleResult:
        """
        Phase A: Assemble a report draft and run quality gates.

        Steps:
          1. Assemble ReportDraft from ExecutionResult + ReportSpec
          2. Run G2-P1 (Chart Completeness Gate)
          3. Run G3-P1 (Explanation Evidence Gate)
          4. Return TeachCycleResult

        Args:
            execution_result: Output from the NL postprocess pipeline
            report_spec: Report template for assembly
            case_id: Case identifier
            session_id: Session identifier

        Returns:
            TeachCycleResult with draft and gate results
        """
        logger.info(f"Running teach cycle for case={case_id}")

        # 1. Assemble draft
        draft = self._assembler.assemble_draft(
            execution_result=execution_result,
            report_spec=report_spec,
            case_id=case_id,
            session_id=session_id,
        )

        # 2. Build gate context
        gate_context = {
            "report_draft": draft,
            "report_spec": report_spec,
        }

        # 3. Run G2-P1: Chart Completeness Gate
        g2_result = self._gate_engine.evaluate("G2-P1", context=gate_context)

        # 4. Run G3-P1: Explanation Evidence Gate
        g3_result = self._gate_engine.evaluate("G3-P1", context=gate_context)

        gate_results = [g2_result, g3_result]
        all_passed = all(r.passed for r in gate_results)

        # Collect warnings
        warnings = []
        if not g2_result.passed:
            warnings.append(
                f"Chart completeness check failed: "
                f"{draft.total_charts_rendered}/{draft.total_required_charts} charts rendered"
            )
        if not g3_result.passed:
            warnings.append(
                "Some explanations lack evidence binding — review before publishing"
            )

        result = TeachCycleResult(
            draft=draft,
            gate_results=gate_results,
            all_gates_passed=all_passed,
            warnings=warnings,
        )

        logger.info(
            f"Teach cycle complete: all_gates_passed={all_passed}, "
            f"warnings={len(warnings)}"
        )
        return result

    def submit_corrections(
        self,
        original_draft: ReportDraft,
        modified_draft: ReportDraft,
        *,
        engineer_name: Optional[str] = None,
        case_id: Optional[str] = None,
        default_rationale: str = "",
    ) -> CorrectionCaptureResult:
        """
        Phase B: Capture engineer corrections and assess generalizability.

        Steps:
          1. Diff original vs modified draft → CorrectionSpec records
          2. Run G4-P1 (Generalizability Gate — advisory)
          3. Identify FAMILY/GLOBAL scope corrections as promotion candidates
          4. Return CorrectionCaptureResult

        Args:
            original_draft: System-generated draft
            modified_draft: Engineer-modified draft
            engineer_name: Name of the reviewing engineer
            case_id: Case identifier
            default_rationale: Default rationale text for corrections

        Returns:
            CorrectionCaptureResult with corrections and promotion candidates
        """
        case_id = case_id or original_draft.case_id

        logger.info(
            f"Submitting corrections for case={case_id}, "
            f"engineer={engineer_name}"
        )

        # 1. Capture corrections via diff engine
        corrections = self._capture.capture_corrections(
            original_draft=original_draft,
            modified_draft=modified_draft,
            engineer_name=engineer_name,
            case_id=case_id,
            default_rationale=default_rationale,
        )

        # 2. Run G4-P1 (Generalizability Gate — advisory)
        gate_context = {"corrections": corrections}
        g4_result = self._gate_engine.evaluate("G4-P1", context=gate_context)

        # 3. Identify promotion candidates
        promotion_candidates = self._identify_promotion_candidates(corrections)

        # 4. Count pending rationale
        pending_count = sum(
            1 for c in corrections
            if "pending_rationale" in c.tags
        )

        # 5. Update draft status
        modified_draft.status = DraftStatus.CORRECTED
        modified_draft.bump_version()
        modified_draft.reviewed_by = engineer_name

        # Collect warnings
        warnings = []
        if pending_count > 0:
            warnings.append(
                f"{pending_count} correction(s) need engineer rationale"
            )
        if not g4_result.passed:
            warnings.append(
                "Generalizability assessment incomplete — "
                "consider scoping corrections to FAMILY or GLOBAL"
            )
        if promotion_candidates:
            warnings.append(
                f"{len(promotion_candidates)} correction(s) identified as "
                f"candidates for ReportSpec promotion"
            )

        result = CorrectionCaptureResult(
            corrections=corrections,
            total_corrections=len(corrections),
            gate_result=g4_result,
            promotion_candidates=promotion_candidates,
            pending_rationale_count=pending_count,
            warnings=warnings,
        )

        logger.info(
            f"Correction capture complete: {len(corrections)} corrections, "
            f"{len(promotion_candidates)} promotion candidates, "
            f"{pending_count} pending rationale"
        )
        return result

    def _identify_promotion_candidates(
        self,
        corrections: list[CorrectionSpec],
    ) -> list[PromotionCandidate]:
        """
        Identify corrections eligible for ReportSpec promotion.

        A correction is a promotion candidate if its scope is FAMILY or GLOBAL.
        """
        candidates = []
        for correction in corrections:
            if correction.scope in (CorrectionScope.FAMILY, CorrectionScope.GLOBAL):
                candidate = PromotionCandidate(
                    correction_id=correction.spec_id,
                    correction_type=correction.correction_type.value,
                    scope=correction.scope.value,
                    description=correction.error_description,
                    promotion_rationale=(
                        f"Correction with scope={correction.scope.value} "
                        f"may apply beyond this case"
                    ),
                )
                candidates.append(candidate)
        return candidates
