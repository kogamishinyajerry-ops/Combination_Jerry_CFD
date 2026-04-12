"""
Automation Levels — L0–L3 permission engine.

Per PRD Section 10:
  L0: Suggestion mode — only propose, never execute
  L1: Draft execution — auto-postprocess, auto-report-draft, auto-plan, but no formal run
  L2: Supervised execution — allow auto-run for learned cases, with human confirmation loop
  L3: Constrained exploration — only for unknowns, low-cost trials, no formal high-cost execution

Rules:
  - Default start at L0
  - Upgrade requires: benchmark pass + correction convergence + engineer authorization
  - Downgrade can be auto-triggered (by gate failures, divergence, etc.)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import IntEnum
from typing import Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class AutomationLevel(IntEnum):
    """Automation permission levels."""
    L0_SUGGEST = 0       # Suggestion mode only
    L1_DRAFT = 1         # Draft execution (postprocess, report, plan)
    L2_SUPERVISED = 2    # Supervised execution (learned cases)
    L3_EXPLORATION = 3   # Constrained exploration (unknown cases)

    @property
    def description(self) -> str:
        return {
            0: "Suggestion mode — propose only, no execution",
            1: "Draft execution — auto-postprocess, auto-report-draft, no solver run",
            2: "Supervised execution — auto-run learned cases with human confirmation",
            3: "Constrained exploration — low-cost trial runs for unknown cases",
        }[self.value]

    @property
    def allowed_actions(self) -> list[str]:
        """Actions allowed at this level."""
        base = ["suggest", "explain", "analyze"]
        if self >= AutomationLevel.L1_DRAFT:
            base.extend(["auto_postprocess", "auto_report_draft", "auto_plan"])
        if self >= AutomationLevel.L2_SUPERVISED:
            base.extend(["auto_mesh", "auto_case", "auto_run", "auto_postprocess_full"])
        if self >= AutomationLevel.L3_EXPLORATION:
            base.extend(["trial_mesh", "trial_run", "analogy_search"])
        return base


class PermissionRequest(BaseModel):
    """Request to perform an action or upgrade permission level."""

    requested_action: str = Field(description="Action being requested")
    requested_level: AutomationLevel = Field(
        description="Minimum level required for this action",
    )
    case_id: Optional[str] = Field(default=None)
    session_id: Optional[str] = Field(default=None)
    reason: str = Field(default="", description="Why this action is needed")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


class PermissionDecision(BaseModel):
    """Decision on a permission request."""

    request: PermissionRequest = Field(description="The original request")
    granted: bool = Field(description="Whether permission was granted")
    current_level: AutomationLevel = Field(
        description="Current automation level",
    )
    reason: str = Field(description="Reason for the decision")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    requires_engineer_approval: bool = Field(
        default=False,
        description="Whether engineer must explicitly approve",
    )


class LevelUpgradeCondition(BaseModel):
    """Conditions required for upgrading automation level."""

    target_level: AutomationLevel = Field(description="Level to upgrade to")
    benchmark_pass_required: bool = Field(
        default=True,
        description="Must pass golden benchmark replay",
    )
    min_benchmark_pass_rate: float = Field(
        default=0.8,
        ge=0.0, le=1.0,
        description="Minimum benchmark pass rate",
    )
    correction_convergence_required: bool = Field(
        default=True,
        description="Corrections must show convergence (fewer new corrections over time)",
    )
    max_unresolved_corrections: int = Field(
        default=3,
        description="Maximum unresolved corrections allowed",
    )
    engineer_authorization_required: bool = Field(
        default=True,
        description="Engineer must explicitly authorize",
    )


class AutomationPermissionEngine:
    """
    Engine for managing L0–L3 automation permissions.

    Tracks the current level, handles upgrade/downgrade requests,
    and enforces permission checks on all actions.

    Usage:
        engine = AutomationPermissionEngine()
        decision = engine.check_permission(PermissionRequest(
            requested_action="auto_run",
            requested_level=AutomationLevel.L2_SUPERVISED,
            case_id="case_001",
            reason="Learned case, all benchmarks pass",
        ))
        if decision.granted:
            # proceed with execution
            pass
    """

    def __init__(self, initial_level: AutomationLevel = AutomationLevel.L0_SUGGEST) -> None:
        self._current_level = initial_level
        self._decision_log: list[PermissionDecision] = []
        self._engineer_authorizations: dict[str, AutomationLevel] = {}
        self._upgrade_conditions = self._default_upgrade_conditions()

    @property
    def current_level(self) -> AutomationLevel:
        """Current automation level."""
        return self._current_level

    def check_permission(self, request: PermissionRequest) -> PermissionDecision:
        """
        Check if an action is permitted at the current level.

        Returns a PermissionDecision indicating whether the action is allowed.
        """
        if request.requested_level <= self._current_level:
            # Action is within current permission level
            decision = PermissionDecision(
                request=request,
                granted=True,
                current_level=self._current_level,
                reason=f"Action '{request.requested_action}' is allowed at "
                       f"current level {self._current_level.name}",
            )
        else:
            # Action requires higher permission
            decision = PermissionDecision(
                request=request,
                granted=False,
                current_level=self._current_level,
                reason=f"Action '{request.requested_action}' requires "
                       f"{request.requested_level.name} but current level is "
                       f"{self._current_level.name}",
                requires_engineer_approval=True,
            )

        self._decision_log.append(decision)
        logger.info(
            f"Permission {'GRANTED' if decision.granted else 'DENIED'}: "
            f"{request.requested_action} "
            f"(needs {request.requested_level.name}, "
            f"have {self._current_level.name})"
        )
        return decision

    def request_upgrade(
        self,
        target_level: AutomationLevel,
        *,
        benchmark_pass_rate: float = 0.0,
        unresolved_corrections: int = 999,
        engineer_authorized: bool = False,
    ) -> PermissionDecision:
        """
        Request an upgrade to a higher automation level.

        Checks all required conditions before granting the upgrade.
        """
        if target_level <= self._current_level:
            return PermissionDecision(
                request=PermissionRequest(
                    requested_action="upgrade",
                    requested_level=target_level,
                    reason="Already at or above requested level",
                ),
                granted=True,
                current_level=self._current_level,
                reason="Already at or above requested level",
            )

        # Check upgrade conditions
        conditions = self._upgrade_conditions.get(target_level)
        if conditions is None:
            return PermissionDecision(
                request=PermissionRequest(
                    requested_action="upgrade",
                    requested_level=target_level,
                ),
                granted=False,
                current_level=self._current_level,
                reason=f"No upgrade conditions defined for {target_level.name}",
            )

        blocking_reasons = []

        if conditions.benchmark_pass_required:
            if benchmark_pass_rate < conditions.min_benchmark_pass_rate:
                blocking_reasons.append(
                    f"Benchmark pass rate {benchmark_pass_rate:.0%} < "
                    f"required {conditions.min_benchmark_pass_rate:.0%}"
                )

        if conditions.correction_convergence_required:
            if unresolved_corrections > conditions.max_unresolved_corrections:
                blocking_reasons.append(
                    f"Unresolved corrections ({unresolved_corrections}) > "
                    f"max allowed ({conditions.max_unresolved_corrections})"
                )

        if conditions.engineer_authorization_required and not engineer_authorized:
            blocking_reasons.append("Engineer authorization required")

        granted = len(blocking_reasons) == 0

        if granted:
            old_level = self._current_level
            self._current_level = target_level
            logger.info(
                f"Automation level UPGRADED: {old_level.name} → {target_level.name}"
            )

        decision = PermissionDecision(
            request=PermissionRequest(
                requested_action="upgrade",
                requested_level=target_level,
            ),
            granted=granted,
            current_level=self._current_level,
            reason=(
                f"Upgraded to {target_level.name}"
                if granted
                else f"Blocked: {'; '.join(blocking_reasons)}"
            ),
            requires_engineer_approval=not engineer_authorized,
        )
        self._decision_log.append(decision)
        return decision

    def force_downgrade(
        self,
        target_level: AutomationLevel,
        reason: str,
    ) -> None:
        """
        Force downgrade to a lower level (can be auto-triggered).

        This does NOT require engineer approval — the system can
        automatically downgrade when it detects problems.
        """
        if target_level >= self._current_level:
            return

        old_level = self._current_level
        self._current_level = target_level
        logger.warning(
            f"Automation level DOWNGRADED: {old_level.name} → "
            f"{target_level.name} — Reason: {reason}"
        )

        decision = PermissionDecision(
            request=PermissionRequest(
                requested_action="downgrade",
                requested_level=target_level,
                reason=reason,
            ),
            granted=True,
            current_level=self._current_level,
            reason=f"Auto-downgraded from {old_level.name}: {reason}",
        )
        self._decision_log.append(decision)

    def get_decision_log(self) -> list[PermissionDecision]:
        """Get the full decision log."""
        return list(self._decision_log)

    def _default_upgrade_conditions(self) -> dict[AutomationLevel, LevelUpgradeCondition]:
        """Default upgrade conditions per level."""
        return {
            AutomationLevel.L1_DRAFT: LevelUpgradeCondition(
                target_level=AutomationLevel.L1_DRAFT,
                benchmark_pass_required=False,
                min_benchmark_pass_rate=0.0,
                correction_convergence_required=False,
                max_unresolved_corrections=10,
                engineer_authorization_required=True,
            ),
            AutomationLevel.L2_SUPERVISED: LevelUpgradeCondition(
                target_level=AutomationLevel.L2_SUPERVISED,
                benchmark_pass_required=True,
                min_benchmark_pass_rate=0.8,
                correction_convergence_required=True,
                max_unresolved_corrections=3,
                engineer_authorization_required=True,
            ),
            AutomationLevel.L3_EXPLORATION: LevelUpgradeCondition(
                target_level=AutomationLevel.L3_EXPLORATION,
                benchmark_pass_required=True,
                min_benchmark_pass_rate=0.7,
                correction_convergence_required=True,
                max_unresolved_corrections=5,
                engineer_authorization_required=True,
            ),
        }
