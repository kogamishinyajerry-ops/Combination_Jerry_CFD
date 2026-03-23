"""Reviewer/Corrector Service - Error classification and automatic patching"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, EventType
from core.persistence import get_governance
from core.utils.logging import get_logger

from .schemas import (
    ErrorType,
    PatchType,
    ReviewReport,
    RetryDecision,
    PatchRecord,
    FinalRunOutcome,
    RetryableStatus,
)
from .log_classifier import LogClassifier
from .patchers.base import PatcherRegistry
from .patchers.boundary_patch import BoundaryPatcher
from .patchers.dictionary_patch import DictionaryPatcher
from .patchers.turbulence_patch import TurbulencePatcher

logger = get_logger(__name__)

if TYPE_CHECKING:
    pass

import logging
logger = logging.getLogger(__name__)


class ReviewerCorrectorService:
    """
    Service for reviewing run failures and applying corrections.

    Responsibilities:
    - Classify errors from run logs
    - Generate review reports
    - Determine retry eligibility
    - Apply whitelisted patches
    - Track retry attempts
    """

    def __init__(self, max_retry: int = 1, db: Optional[Session] = None):
        self.max_retry = max_retry
        self.db = db
        self.classifier = LogClassifier()
        self._review_reports: Dict[str, ReviewReport] = {}
        self._retry_decisions: Dict[str, RetryDecision] = {}
        self._patch_records: Dict[str, List[PatchRecord]] = {}

    def review(
        self,
        case_id: int,
        session_id: str,
        run_log: str,
        db: Session,
        error_log: Optional[str] = None,
        case_dir: Optional[Path] = None,
    ) -> ReviewReport:
        """
        Review a run session and classify errors.

        Args:
            case_id: Case identifier
            session_id: Session identifier
            run_log: Standard output from the run
            db: Database session for governance
            error_log: Optional standard error
            case_dir: Optional case directory for context

        Returns:
            ReviewReport with classification results
        """
        # Initialize governance
        gov = get_governance(db, "reviewer_corrector")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting review for session {session_id}",
            metadata={"session_id": session_id},
        )

        try:
            # Combine logs
            full_log = run_log
            if error_log:
                full_log += "\n" + error_log

            # Classify using rule-based classifier
            report = self.classifier.classify(
                log_content=full_log,
                case_id=case_id,
                session_id=session_id,
            )

            # Store report
            self._review_reports[session_id] = report

            # Emit completion event
            gov.emit_completed(
                case_id=case_id,
                message=f"Review completed: {report.primary_error_type.value if report.primary_error_type else 'no error'}",
                artifacts=[{
                    "artifact_type": ArtifactType.REVIEW_REPORT,
                    "content": report,
                    "relative_path": f"artifacts/reviews/{session_id}_review_report.json",
                    "metadata": {
                        "retryable": report.retryable.value,
                        "primary_error": report.primary_error_type.value if report.primary_error_type else None,
                    },
                }],
                metadata={
                    "session_id": session_id,
                    "retryable": report.retryable.value,
                    "confidence": report.confidence,
                },
            )

            return report

        except Exception as e:
            logger.error(f"Review failed for case {case_id}, session {session_id}: {e}")
            gov.emit_failed(
                case_id=case_id,
                message=f"Review failed: {str(e)}",
                error=e,
                metadata={"session_id": session_id},
            )
            raise

    def decide_retry(
        self,
        case_id: int,
        session_id: str,
        review_report: ReviewReport,
        retry_count: int = 0,
    ) -> RetryDecision:
        """
        Decide whether to retry the run.

        Args:
            case_id: Case identifier
            session_id: Session identifier
            review_report: Review report with error classification
            retry_count: Number of retries already attempted

        Returns:
            RetryDecision with retry recommendation
        """
        decision = RetryDecision(
            case_id=case_id,
            session_id=session_id,
            retry_count=retry_count,
            retries_remaining=max(0, self.max_retry - retry_count),
        )

        # Check if max retries exceeded
        if retry_count >= self.max_retry:
            decision.should_retry = False
            decision.reason = f"Max retries ({self.max_retry}) exceeded"
            decision.confidence = 1.0
            self._retry_decisions[session_id] = decision
            return decision

        # Check if error is retryable
        if review_report.retryable == RetryableStatus.NO:
            decision.should_retry = False
            decision.reason = f"Error type {review_report.primary_error_type.value} is not retryable"
            decision.confidence = review_report.confidence
            self._retry_decisions[session_id] = decision
            return decision

        # Check if patches are available
        if not review_report.recommended_patch_types:
            if review_report.retryable == RetryableStatus.MAYBE:
                decision.should_retry = False
                decision.reason = "No patches available for uncertain error type"
                decision.confidence = 0.5
            else:
                # Even if retryable, no patches means we can't fix it
                decision.should_retry = False
                decision.reason = "No automatic patches available for this error type"
                decision.confidence = 0.7
            self._retry_decisions[session_id] = decision
            return decision

        # Good to retry with patches
        decision.should_retry = True
        decision.patch_types = review_report.recommended_patch_types
        decision.reason = f"Applying patches: {[p.value for p in decision.patch_types]}"
        decision.confidence = review_report.confidence
        decision.max_retry_allowed = self.max_retry

        self._retry_decisions[session_id] = decision
        return decision

    def apply_patches(
        self,
        case_dir: Path,
        review_report: ReviewReport,
        session_id: str,
        target_patch_types: Optional[List[PatchType]] = None,
    ) -> List[PatchRecord]:
        """
        Apply patches to the case directory.

        Args:
            case_dir: Path to the case directory
            review_report: Review report with error classification
            session_id: Current session ID
            target_patch_types: Optional list of specific patches to apply

        Returns:
            List of PatchRecords for applied patches
        """
        patches = target_patch_types or review_report.recommended_patch_types
        records: List[PatchRecord] = []

        for patch_type in patches:
            patcher = PatcherRegistry.get_patcher(patch_type)
            if patcher is None:
                continue

            # Check if patcher can help
            if hasattr(patcher, 'can_apply'):
                if not patcher.can_apply(
                    case_dir=case_dir,
                    review_report=review_report,
                    evidence=review_report.evidence_lines,
                ):
                    continue

            # Apply the patch
            record = patcher.apply(
                case_dir=case_dir,
                review_report=review_report,
                evidence=review_report.evidence_lines,
                session_id=session_id,
            )
            records.append(record)

        self._patch_records[session_id] = records
        return records

    def get_review_report(self, session_id: str) -> Optional[ReviewReport]:
        """Get a stored review report"""
        return self._review_reports.get(session_id)

    def get_retry_decision(self, session_id: str) -> Optional[RetryDecision]:
        """Get a stored retry decision"""
        return self._retry_decisions.get(session_id)

    def get_patch_records(self, session_id: str) -> List[PatchRecord]:
        """Get stored patch records for a session"""
        return self._patch_records.get(session_id, [])

    def build_final_outcome(
        self,
        case_id: int,
        original_session_id: str,
        final_session_id: Optional[str],
        run_success: bool,
        retry_attempted: bool,
        retry_count: int,
        retry_success: bool,
    ) -> FinalRunOutcome:
        """Build final outcome summary"""
        blocking_reasons = []

        if not run_success:
            review = self.get_review_report(original_session_id)
            if review:
                blocking_reasons.append(review.primary_error_type.value)
                if review.secondary_error_types:
                    blocking_reasons.extend([e.value for e in review.secondary_error_types])

        # Determine recommended next step
        if run_success:
            next_step = "proceed_to_step7"
        elif retry_attempted and not retry_success:
            next_step = "manual_review_required"
        elif not retry_attempted:
            decision = self.get_retry_decision(original_session_id)
            if decision and decision.should_retry:
                next_step = "apply_patches_and_retry"
            else:
                next_step = "manual_review_required"
        else:
            next_step = "review_run_output"

        return FinalRunOutcome(
            case_id=case_id,
            original_session_id=original_session_id,
            final_session_id=final_session_id,
            run_success=run_success,
            review_status="completed" if run_success else "reviewed",
            retry_attempted=retry_attempted,
            retry_count=retry_count,
            retry_success=retry_success,
            blocking_reasons=blocking_reasons,
            recommended_next_step=next_step,
        )
