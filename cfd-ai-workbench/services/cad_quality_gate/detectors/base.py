"""
Base detector abstraction for CAD Quality Gate.

This module defines the abstract interface that all detectors must implement.
The design ensures:
- Detectors are independently testable
- New detectors can be added without modifying core framework
- Detector execution can be tracked and monitored
- Configuration is standardized across all detectors
"""

from abc import ABC, abstractmethod
from typing import Any, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..schemas import QualityIssue, DetectorResult, DetectorConfig


@dataclass
class DetectorContext:
    """
    Context provided to detectors during execution.

    Contains the input shape and configuration for the detector.
    """

    shape: Any  # TopoDS_Shape or similar OCCT object
    case_id: int
    input_file_path: str
    config: DetectorConfig
    geometry_stats: Optional[dict[str, Any]] = None


@dataclass
class DetectorMetadata:
    """
    Metadata about a detector.

    Used for registration and discovery.
    """

    name: str
    version: str
    description: str
    supported_input_types: list[str]
    output_schema_version: str = "1.0.0"
    author: str = "CFD-AI Team"


class BaseDetector(ABC):
    """
    Abstract base class for all CAD quality detectors.

    All detectors must inherit from this class and implement the
    required methods. This ensures consistent interface and
    behavior across all detectors.
    """

    # Class-level metadata (to be overridden by subclasses)
    metadata: DetectorMetadata = None  # type: ignore

    def __init__(self, config: DetectorConfig):
        """
        Initialize the detector with configuration.

        Args:
            config: Detector configuration including thresholds and options
        """
        if not self.metadata:
            raise NotImplementedError(
                f"{self.__class__.__name__} must define metadata class attribute"
            )
        self.config = config
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None
        self._raw_output: dict[str, Any] = {}

    @abstractmethod
    def detect(self, context: DetectorContext) -> list[QualityIssue]:
        """
        Run the detector and return found issues.

        This is the main detection logic that must be implemented
        by each concrete detector.

        Args:
            context: Detection context with shape and configuration

        Returns:
            List of quality issues found

        Raises:
            DetectionError: If detection fails catastrophically
        """
        pass

    def pre_detect(self, context: DetectorContext) -> None:
        """
        Hook called before detection runs.

        Can be overridden for setup logic, validation, etc.

        Args:
            context: Detection context
        """
        self._start_time = datetime.utcnow()
        self._raw_output = {}

    def post_detect(self, context: DetectorContext) -> None:
        """
        Hook called after detection completes.

        Can be overridden for cleanup, logging, etc.

        Args:
            context: Detection context
        """
        self._end_time = datetime.utcnow()

    def execute(self, context: DetectorContext) -> DetectorResult:
        """
        Execute the complete detector workflow.

        This template method wraps the detect() method with timing,
        error handling, and result packaging.

        Args:
            context: Detection context

        Returns:
            Complete detector result with issues and metadata
        """
        issues: list[QualityIssue] = []
        error_message: Optional[str] = None
        success = False

        try:
            self.pre_detect(context)

            # Check if enabled
            if not self.config.enabled:
                return DetectorResult(
                    detector_name=self.metadata.name,
                    detector_version=self.metadata.version,
                    success=True,
                    issues_found=[],
                    metrics={"skipped": True, "reason": "Detector disabled"},
                )

            # Run detection
            issues = self.detect(context)

            # Limit issues if configured
            max_issues = self.config.options.get("max_issues", 1000)
            if len(issues) > max_issues:
                issues = issues[:max_issues]
                self._raw_output["issues_truncated"] = True

            success = True

        except Exception as e:
            error_message = f"{type(e).__name__}: {str(e)}"
            success = False

        finally:
            self.post_detect(context)

        # Build metrics
        metrics = self._build_metrics(len(issues))

        # Add raw output for debugging
        if self._raw_output:
            metrics["raw_output"] = self._raw_output

        return DetectorResult(
            detector_name=self.metadata.name,
            detector_version=self.metadata.version,
            success=success,
            error_message=error_message,
            issues_found=issues,
            metrics=metrics,
        )

    def _build_metrics(self, issue_count: int) -> dict[str, Any]:
        """Build standard metrics for the detector result."""
        metrics = {
            "issue_count": issue_count,
            "severity_breakdown": {},
        }

        # Count by severity
        for issue in getattr(self, "_last_issues", []):
            severity = issue.severity.value
            metrics["severity_breakdown"][severity] = (
                metrics["severity_breakdown"].get(severity, 0) + 1
            )

        # Add timing if available
        if self._start_time and self._end_time:
            duration_ms = (
                self._end_time - self._start_time
            ) / timedelta(milliseconds=1)
            metrics["duration_ms"] = round(duration_ms, 2)

        return metrics

    def get_threshold(self, key: str, default: Any = None) -> Any:
        """
        Get a threshold value from configuration.

        Args:
            key: Threshold key
            default: Default value if not found

        Returns:
            Threshold value
        """
        return self.config.thresholds.get(key, default)

    def get_option(self, key: str, default: Any = None) -> Any:
        """
        Get an option value from configuration.

        Args:
            key: Option key
            default: Default value if not found

        Returns:
            Option value
        """
        return self.config.options.get(key, default)

    def create_issue(
        self,
        issue_type: str,
        severity: str,
        message: str,
        recommendation: str | None = None,
        **kwargs,
    ) -> QualityIssue:
        """
        Helper method to create a QualityIssue with detector info pre-filled.

        Args:
            issue_type: Type of issue
            severity: Severity level
            message: Human-readable message
            recommendation: Optional suggested fix
            **kwargs: Additional issue fields

        Returns:
            QualityIssue with detector metadata pre-populated
        """
        from ..schemas import IssueType, IssueSeverity

        # Generate issue ID
        import uuid
        issue_id = f"{self.metadata.name}_{uuid.uuid4().hex[:8]}"

        return QualityIssue(
            issue_id=issue_id,
            issue_type=IssueType(issue_type),
            severity=IssueSeverity(severity),
            message=message,
            recommendation=recommendation,
            detector_name=self.metadata.name,
            detector_version=self.metadata.version,
            **kwargs,
        )


class DetectionError(Exception):
    """Base exception for detection errors."""

    def __init__(self, message: str, detector_name: str, details: dict[str, Any] | None = None):
        self.detector_name = detector_name
        self.details = details or {}
        super().__init__(f"[{detector_name}] {message}")


class ShapeLoadError(DetectionError):
    """Raised when the input shape cannot be loaded."""


class GeometryTooComplexError(DetectionError):
    """Raised when geometry is too complex to analyze within limits."""
