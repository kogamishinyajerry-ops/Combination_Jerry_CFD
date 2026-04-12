"""
Correction Recorder — Mandatory correction capture service.

Enforces PRD Section 9: "任何人工发现的问题，不能只改结果，
必须留下 CorrectionSpec，必须判断它影响个例、家族还是全局。"

This service:
1. Creates CorrectionSpec records from engineer corrections
2. Forces scope assessment (case/family/global)
3. Tracks remediation actions
4. Manages replay requirements
5. Handles promotion to standard knowledge
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.specs.correction_spec import (
    CorrectionImpact,
    CorrectionScope,
    CorrectionSpec,
    CorrectionType,
    RemediationAction,
    RootCause,
)

logger = logging.getLogger(__name__)


class CorrectionRecorder:
    """
    Service for recording and managing corrections.

    Every engineer correction flows through this service. It enforces
    that corrections are structured, scoped, and actionable.

    Usage:
        recorder = CorrectionRecorder(storage_path=Path("./corrections"))
        correction = recorder.record_correction(
            correction_type=CorrectionType.REPORT_CONTENT,
            error_description="Pressure contour uses wrong colormap",
            correct_output={"colormap": "viridis", "range": [0, 1000]},
            human_rationale="Standard practice for pressure visualization",
            scope=CorrectionScope.FAMILY,
            case_id="case_001",
        )
        recorder.add_remediation(correction, RemediationAction(...))
        recorder.save(correction)
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self._storage_path = storage_path or Path("./workspace/corrections")
        self._corrections: dict[str, CorrectionSpec] = {}
        self._pending_replay: list[str] = []

    def record_correction(
        self,
        correction_type: CorrectionType,
        error_description: str,
        human_rationale: str,
        *,
        erroneous_output: Any = None,
        correct_output: Any = None,
        scope: CorrectionScope = CorrectionScope.CASE,
        impact: CorrectionImpact = CorrectionImpact.MINOR,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
        phase: Optional[str] = None,
        evidence_refs: Optional[list[str]] = None,
        created_by: Optional[str] = None,
    ) -> CorrectionSpec:
        """
        Record a new correction. This is the primary entry point.

        All parameters that are required by PRD Section 9.2 are captured here.
        """
        correction = CorrectionSpec(
            correction_type=correction_type,
            error_description=error_description,
            erroneous_output=erroneous_output,
            correct_output=correct_output,
            human_rationale=human_rationale,
            scope=scope,
            impact=impact,
            case_id=case_id,
            session_id=session_id,
            phase=phase,
            evidence_refs=evidence_refs or [],
            created_by=created_by,
        )

        self._corrections[correction.spec_id] = correction
        logger.info(
            f"Correction recorded: {correction.spec_id} "
            f"[{correction_type.value}] scope={scope.value} "
            f"impact={impact.value}"
        )
        return correction

    def add_root_cause(
        self,
        correction: CorrectionSpec,
        category: str,
        description: str,
        affected_spec_ids: Optional[list[str]] = None,
        preventive_action: Optional[str] = None,
    ) -> None:
        """Add root cause analysis to a correction."""
        correction.root_cause = RootCause(
            category=category,
            description=description,
            affected_specs=affected_spec_ids or [],
            preventive_action=preventive_action,
        )

    def add_remediation(
        self,
        correction: CorrectionSpec,
        action: RemediationAction,
    ) -> None:
        """Add a remediation action to a correction."""
        correction.add_remediation(action)
        if action.requires_replay:
            self._pending_replay.append(correction.spec_id)

    def mark_remediation_applied(
        self,
        correction: CorrectionSpec,
        action_index: int,
    ) -> None:
        """Mark a specific remediation action as applied."""
        if 0 <= action_index < len(correction.remediation_actions):
            correction.remediation_actions[action_index].applied = True
            correction.updated_at = datetime.now(timezone.utc)

    def mark_replay_result(
        self,
        correction: CorrectionSpec,
        passed: bool,
    ) -> None:
        """Record the result of a benchmark replay for this correction."""
        correction.replay_passed = passed
        correction.updated_at = datetime.now(timezone.utc)
        if passed and correction.spec_id in self._pending_replay:
            self._pending_replay.remove(correction.spec_id)
        logger.info(
            f"Replay result for {correction.spec_id}: "
            f"{'PASSED' if passed else 'FAILED'}"
        )

    def promote_to_standard(
        self,
        correction: CorrectionSpec,
        promoted_spec_ids: list[str],
    ) -> bool:
        """
        Attempt to promote a correction to standard knowledge.

        Returns True if promotion was successful, False if conditions not met.
        """
        if not correction.should_promote:
            logger.warning(
                f"Correction {correction.spec_id} is not eligible for promotion: "
                f"scope={correction.scope.value}, resolved={correction.is_resolved}, "
                f"replay_passed={correction.replay_passed}"
            )
            return False

        correction.promoted_to_standard = True
        correction.promoted_spec_ids = promoted_spec_ids
        correction.updated_at = datetime.now(timezone.utc)
        logger.info(
            f"Correction {correction.spec_id} promoted to standard, "
            f"updated specs: {promoted_spec_ids}"
        )
        return True

    def record_batch(
        self,
        corrections_data: list[dict],
    ) -> list[CorrectionSpec]:
        """
        Record multiple corrections in a single call.

        Each dict in corrections_data should contain the same kwargs
        accepted by record_correction().

        Returns:
            List of created CorrectionSpec records.
        """
        results = []
        for data in corrections_data:
            correction = self.record_correction(**data)
            results.append(correction)
        logger.info(f"Batch recorded {len(results)} corrections")
        return results

    def get_by_case(self, case_id: str) -> list[CorrectionSpec]:
        """Get all corrections for a specific case."""
        return [
            c for c in self._corrections.values()
            if c.case_id == case_id
        ]

    def get_by_type(self, correction_type: CorrectionType) -> list[CorrectionSpec]:
        """Get all corrections of a specific type."""
        return [
            c for c in self._corrections.values()
            if c.correction_type == correction_type
        ]

    def get_pending_replays(self) -> list[str]:
        """Get correction IDs that need benchmark replay."""
        return list(self._pending_replay)

    def get_unresolved(self) -> list[CorrectionSpec]:
        """Get all corrections that are not yet fully resolved."""
        return [
            c for c in self._corrections.values()
            if not c.is_resolved
        ]

    def get_promotable(self) -> list[CorrectionSpec]:
        """Get all corrections eligible for promotion to standard."""
        return [
            c for c in self._corrections.values()
            if c.should_promote
        ]

    def save(self, correction: CorrectionSpec) -> Path:
        """Persist a correction to disk."""
        self._storage_path.mkdir(parents=True, exist_ok=True)
        file_path = self._storage_path / f"{correction.spec_id}.json"
        file_path.write_text(
            correction.model_dump_json(indent=2), encoding="utf-8"
        )
        logger.debug(f"Saved correction: {correction.spec_id} → {file_path}")
        return file_path

    def load(self, spec_id: str) -> Optional[CorrectionSpec]:
        """Load a correction from disk."""
        file_path = self._storage_path / f"{spec_id}.json"
        if not file_path.exists():
            return None
        correction = CorrectionSpec.model_validate_json(
            file_path.read_text(encoding="utf-8")
        )
        self._corrections[spec_id] = correction
        return correction

    def load_all(self) -> list[CorrectionSpec]:
        """Load all corrections from disk."""
        if not self._storage_path.exists():
            return []
        corrections = []
        for file_path in self._storage_path.glob("*.json"):
            try:
                correction = CorrectionSpec.model_validate_json(
                    file_path.read_text(encoding="utf-8")
                )
                self._corrections[correction.spec_id] = correction
                corrections.append(correction)
            except Exception as e:
                logger.warning(f"Failed to load correction {file_path}: {e}")
        return corrections
