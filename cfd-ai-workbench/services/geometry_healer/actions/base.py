"""
Base healing action abstraction.

This module defines the abstract interface for all healing actions.
"""

from abc import ABC, abstractmethod
from typing import Any, Optional
from dataclasses import dataclass
from datetime import datetime

from ..schemas import HealingActionType


@dataclass
class HealingActionContext:
    """
    Context provided to healing actions during execution.

    Contains the input shape, quality issues, and configuration.
    """

    shape: Any  # TopoDS_Shape or similar
    case_id: int
    config: Any
    quality_report: Any = None
    input_file_path: Optional[str] = None
    quality_issues: list[Any] | None = None
    geometry_stats: Optional[dict[str, Any]] = None
    workspace_path: Optional[str] = None


class HealingActionResult:
    """
    Result of a healing action execution.

    Simplified return type for actions.
    """

    def __init__(
        self,
        success: bool,
        message: str,
        affected_count: int = 0,
        before_metrics: Optional[dict] = None,
        after_metrics: Optional[dict] = None,
        error_details: Optional[str] = None,
        duration_ms: Optional[float] = None,
        output_shape: Any = None,  # Modified shape if applicable
    ):
        self.success = success
        self.message = message
        self.affected_count = affected_count
        self.before_metrics = before_metrics or {}
        self.after_metrics = after_metrics or {}
        self.error_details = error_details
        self.duration_ms = duration_ms
        self.output_shape = output_shape


class BaseHealingAction(ABC):
    """
    Abstract base class for all healing actions.

    All healing actions must inherit from this class and implement
    the execute method.
    """

    # Class-level metadata (to be overridden by subclasses)
    action_type: HealingActionType = None  # type: ignore
    name: str = "Base Healing Action"
    description: str = "Base class for healing actions"
    supported_issue_types: list[str] = []

    def __init__(self, config: dict):
        """
        Initialize the healing action.

        Args:
            config: Action-specific configuration
        """
        self.config = config
        self._start_time = None
        self._end_time = None

    @abstractmethod
    def execute(self, context: HealingActionContext) -> HealingActionResult:
        """
        Execute the healing action.

        Args:
            context: Healing context with shape and issues

        Returns:
            HealingActionResult with execution details
        """
        pass

    def can_handle_issue(self, issue: dict) -> bool:
        """
        Check if this action can handle a given quality issue.

        Args:
            issue: QualityIssue dictionary

        Returns:
            True if this action can handle the issue
        """
        return issue.get("issue_type") in self.supported_issue_types

    def _start_timer(self) -> None:
        """Start the action timer."""
        self._start_time = datetime.utcnow()

    def _stop_timer(self) -> None:
        """Stop the action timer and calculate duration."""
        self._end_time = datetime.utcnow()
        if self._start_time:
            duration = (
                self._end_time - self._start_time
            ).total_seconds() * 1000
            return duration
        return None

    def _get_config_value(self, key: str, default=None):
        """Get a configuration value."""
        return self.config.get(key, default)

    def create_error_result(
        self,
        message: str,
        error_details: Optional[str] = None,
    ) -> HealingActionResult:
        """Create a failed action result."""
        return HealingActionResult(
            success=False,
            message=message,
            error_details=error_details,
            duration_ms=self._stop_timer(),
        )

    def create_success_result(
        self,
        message: str,
        affected_count: int = 0,
        before_metrics: Optional[dict] = None,
        after_metrics: Optional[dict] = None,
        output_shape: Any = None,
    ) -> HealingActionResult:
        """Create a successful action result."""
        return HealingActionResult(
            success=True,
            message=message,
            affected_count=affected_count,
            before_metrics=before_metrics,
            after_metrics=after_metrics,
            duration_ms=self._stop_timer(),
            output_shape=output_shape,
        )


class ActionSelectionError(Exception):
    """Raised when action selection fails."""
    pass
