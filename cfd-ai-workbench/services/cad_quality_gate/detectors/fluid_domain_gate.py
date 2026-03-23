"""
Fluid domain readiness gate detector.

This is an aggregate detector that evaluates whether the geometry
is ready for fluid domain extraction.

It considers results from other detectors and makes a holistic
determination about readiness.
"""

from typing import Optional, Any, List

from .base import (
    BaseDetector,
    DetectorContext,
    DetectorMetadata,
    DetectionError,
)
from .registry import register_detector
from ..schemas import IssueType, IssueSeverity, ElementType


class FluidDomainGate(BaseDetector):
    """
    Aggregate detector for fluid domain readiness.

    This detector evaluates the overall readiness of the geometry
    for fluid domain extraction by considering:
    - Presence of blocking issues (fatal errors)
    - Count of error-level issues
    - Topology integrity (no large open boundaries)
    - Geometry completeness
    """

    metadata = DetectorMetadata(
        name="fluid_domain_gate",
        version="1.0.0",
        description="Evaluates fluid domain extraction readiness",
        supported_input_types=["STEP", "IGES", "BREP"],
        author="CFD-AI Team",
    )

    def detect(self, context: DetectorContext) -> List:
        """
        Evaluate fluid domain readiness.

        This detector needs access to results from other detectors.
        The context should include detector_results if available.
        """
        issues = []

        try:
            # Get detector results from context if available
            detector_results = context.geometry_stats.get("detector_results", {})

            # Analyze issues from other detectors
            analysis = self._analyze_detector_results(detector_results)

            # Determine readiness
            readiness, blocking_reasons = self._evaluate_readiness(analysis)

            # Create readiness issue
            issues.append(self._create_readiness_issue(
                readiness, blocking_reasons, analysis
            ))

            # Create specific blocking issues if not ready
            if not readiness:
                for reason in blocking_reasons:
                    issues.append(self._create_blocking_issue(reason, analysis))

            self._raw_output = {
                "readiness": readiness,
                "blocking_reasons": blocking_reasons,
                "analysis": analysis,
            }

        except Exception as e:
            raise DetectionError(
                f"Failed to evaluate fluid domain readiness: {str(e)}",
                self.metadata.name,
            ) from e

        return issues

    def _analyze_detector_results(self, detector_results: dict) -> dict:
        """
        Analyze results from other detectors.

        Args:
            detector_results: Results from other detectors

        Returns:
            Analysis dictionary with issue counts and types
        """
        analysis = {
            "fatal_count": 0,
            "error_count": 0,
            "warning_count": 0,
            "issue_types": {},
            "specific_issues": {
                "non_manifold_edges": 0,
                "open_edges": 0,
                "tiny_faces": 0,
                "small_faces": 0,
                "duplicate_solids": 0,
                "overlapping_solids": 0,
            },
        }

        for detector_name, result in detector_results.items():
            if not result.success:
                # Detector failed - count as potential issue
                analysis["error_count"] += 1
                continue

            for issue in result.issues_found:
                severity = issue.severity.value
                issue_type = issue.issue_type.value

                # Count by severity
                if severity == "fatal":
                    analysis["fatal_count"] += 1
                elif severity == "error":
                    analysis["error_count"] += 1
                elif severity == "warning":
                    analysis["warning_count"] += 1

                # Count by type
                analysis["issue_types"][issue_type] = (
                    analysis["issue_types"].get(issue_type, 0) + 1
                )

                # Count specific issues
                if issue_type == "non_manifold_topology":
                    analysis["specific_issues"]["non_manifold_edges"] += 1
                elif issue_type in ("open_edge", "free_boundary"):
                    analysis["specific_issues"]["open_edges"] += 1
                elif issue_type == "tiny_face":
                    analysis["specific_issues"]["tiny_faces"] += 1
                elif issue_type == "small_face":
                    analysis["specific_issues"]["small_faces"] += 1
                elif issue_type == "duplicate_shape":
                    analysis["specific_issues"]["duplicate_solids"] += 1
                elif issue_type == "overlapping_solid":
                    analysis["specific_issues"]["overlapping_solids"] += 1

        return analysis

    def _evaluate_readiness(self, analysis: dict) -> tuple[bool, List[str]]:
        """
        Determine if geometry is ready for fluid domain extraction.

        Args:
            analysis: Detector analysis results

        Returns:
            Tuple of (is_ready, blocking_reasons)
        """
        blocking_reasons = []

        # Get thresholds
        max_fatal = self.get_threshold("max_fatal_issues", 0)
        max_error = self.get_threshold("max_error_issues", 5)
        max_open_edges = self.get_threshold("max_open_edges", 10)
        max_tiny_faces = self.get_threshold("max_tiny_faces", 0)
        max_non_manifold = self.get_threshold("max_non_manifold", 0)

        # Check fatal issues
        if analysis["fatal_count"] > max_fatal:
            blocking_reasons.append(
                f"Too many fatal issues ({analysis['fatal_count']} > {max_fatal})"
            )

        # Check error issues
        if analysis["error_count"] > max_error:
            blocking_reasons.append(
                f"Too many error-level issues ({analysis['error_count']} > {max_error})"
            )

        # Check open edges
        if analysis["specific_issues"]["open_edges"] > max_open_edges:
            blocking_reasons.append(
                f"Too many open edges ({analysis['specific_issues']['open_edges']} > {max_open_edges})"
            )

        # Check tiny faces
        if analysis["specific_issues"]["tiny_faces"] > max_tiny_faces:
            blocking_reasons.append(
                f"Too many tiny faces ({analysis['specific_issues']['tiny_faces']} > {max_tiny_faces})"
            )

        # Check non-manifold topology
        if analysis["specific_issues"]["non_manifold_edges"] > max_non_manifold:
            blocking_reasons.append(
                f"Non-manifold topology detected ({analysis['specific_issues']['non_manifold_edges']} issues)"
            )

        is_ready = len(blocking_reasons) == 0
        return is_ready, blocking_reasons

    def _create_readiness_issue(
        self, readiness: bool, blocking_reasons: List[str], analysis: dict
    ) -> Any:
        """Create the primary readiness issue."""
        from ..schemas import TopologicalRef

        if readiness:
            severity = IssueSeverity.INFO
            message = "Geometry is ready for fluid domain extraction"
            recommendation = "Proceed to Step 3: Geometry Healing and Domain Building"
        else:
            severity = IssueSeverity.ERROR
            message = f"Geometry not ready for fluid domain extraction: {', '.join(blocking_reasons)}"
            recommendation = "Address blocking issues before proceeding"

        return self.create_issue(
            issue_type=IssueType.FLUID_DOMAIN_NOT_READY.value if not readiness else "info",
            severity=severity.value,
            message=message,
            recommendation=recommendation,
            metrics={
                "readiness": readiness,
                "blocking_reasons": blocking_reasons,
                "analysis": analysis,
            },
        )

    def _create_blocking_issue(self, reason: str, analysis: dict) -> Any:
        """Create a specific blocking issue."""
        # Map common reasons to specific issue types
        if "open edges" in reason.lower():
            issue_type = IssueType.OPEN_EDGE
            rec = "Seal open edges or mark as intentional boundaries"
        elif "non-manifold" in reason.lower():
            issue_type = IssueType.NON_MANIFOLD_TOPOLOGY
            rec = "Repair non-manifold topology"
        elif "tiny faces" in reason.lower():
            issue_type = IssueType.TINY_FACE
            rec = "Remove or merge tiny faces"
        elif "fatal" in reason.lower() or "error" in reason.lower():
            issue_type = IssueType.INCOMPLETE_GEOMETRY
            rec = "Review and fix all error-level issues"
        else:
            issue_type = IssueType.FLUID_DOMAIN_NOT_READY
            rec = "Review geometry quality"

        return self.create_issue(
            issue_type=issue_type.value,
            severity=IssueSeverity.ERROR.value,
            message=f"Blocking condition: {reason}",
            recommendation=rec,
        )


# Register the detector
register_detector(FluidDomainGate)
