"""Log Classifier - Rule-based OpenFOAM error classification"""

from __future__ import annotations

import re
from typing import List, Dict, Any, Optional, Tuple

from .schemas import ErrorType, PatchType, ReviewReport, RetryableStatus


class LogClassifier:
    """
    Rule-based classifier for OpenFOAM error logs.

    v1 uses pattern matching for classification. LLM assistance is reserved for v2.
    """

    # Error patterns by category
    MESH_PATTERNS = [
        (r"Mesh OK", False),  # Mesh is OK - not an error
        (r"highly non-orthogonal", True),
        (r"Max skewness.*exceeded", True),
        (r"negative volume cell", True),
        (r"wrong oriented face", True),
        (r"zero or negative face area", True),
        (r"checkMesh.*failed", True),
        (r"non-orthogonality.*exceeds", True),
        (r"aspect ratio.*exceeds", True),
    ]

    BOUNDARY_PATTERNS = [
        (r"unknown patch", True),
        (r"Cannot find patchEntry for", True),
        (r"patch.*not found", True),
        (r"boundaryField.*incomplete", True),
        (r"unknown patchField type", True),
        (r"incompatible dimensions", True),
        (r"expected.*field.*got", True),
        (r"Cannot find boundary", True),
    ]

    DICTIONARY_PATTERNS = [
        (r"FOAM FATAL IO ERROR", True),
        (r"parse error", True),
        (r"expected.*but found", True),
        (r"unknown keyword", True),
        (r"mandatory.*entry.*missing", True),
        (r"invalid token", True),
        (r"malformed dictionary", True),
        (r"expected a .*, found", True),
    ]

    SOLVER_SETUP_PATTERNS = [
        (r"Cannot find file", True),
        (r"missing.*file", True),
        (r"cannot open.*file", True),
        (r"transportProperties.*not found", True),
        (r"turbulenceProperties.*not found", True),
        (r"controlDict.*not found", True),
        (r"fvSchemes.*not found", True),
        (r"fvSolution.*not found", True),
        (r"Unsupported.*model", True),
        (r"Unknown.*solver", True),
    ]

    NUMERICAL_PATTERNS = [
        (r"Floating point exception", True),
        (r"SIGFPE", True),
        (r"NaN", True),
        (r"inf", True),
        (r"residual.*did not converge", True),
        (r"maximum number of iterations exceeded", True),
        (r"GAMG.*did not converge", True),
        (r"solution singularity", True),
        (r"divergence detected", True),
    ]

    FILE_PATH_PATTERNS = [
        (r"No such file or directory", True),
        (r"cannot chdir to", True),
        (r"Case directory does not exist", True),
        (r"polyMesh.*does not exist", True),
        (r"constant/polyMesh.*not found", True),
    ]

    SYSTEM_PATTERNS = [
        (r"command not found", True),
        (r"Permission denied", True),
        (r"OpenFOAM environment not set", True),
        (r"WM_PROJECT_DIR.*not set", True),
        (r"killed", True),
        (r"terminated", True),
        (r"timeout", True),
    ]

    def __init__(self):
        pass

    def classify(
        self,
        log_content: str,
        case_id: int,
        session_id: str,
    ) -> ReviewReport:
        """
        Classify errors in the log content.

        Args:
            log_content: Log content to classify
            case_id: Case identifier
            session_id: Session identifier

        Returns:
            ReviewReport with classification results
        """
        report = ReviewReport(
            report_id=f"review_{session_id}",
            case_id=case_id,
            session_id=session_id,
        )

        # Classify by pattern matching
        classifications: List[Tuple[ErrorType, str, float]] = []

        # Check mesh issues
        for pattern, is_error in self.MESH_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.MESH_QUALITY_ISSUE,
                    match.group(0),
                    0.9
                ))

        # Check boundary issues
        for pattern, is_error in self.BOUNDARY_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.BOUNDARY_CONDITION_ISSUE,
                    match.group(0),
                    0.85
                ))

        # Check dictionary issues
        for pattern, is_error in self.DICTIONARY_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.DICTIONARY_SYNTAX_ISSUE,
                    match.group(0),
                    0.95
                ))

        # Check solver setup issues
        for pattern, is_error in self.SOLVER_SETUP_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.SOLVER_SETUP_ISSUE,
                    match.group(0),
                    0.9
                ))

        # Check numerical issues
        for pattern, is_error in self.NUMERICAL_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.NUMERICAL_INSTABILITY,
                    match.group(0),
                    0.8
                ))

        # Check file path issues
        for pattern, is_error in self.FILE_PATH_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.FILE_PATH_ISSUE,
                    match.group(0),
                    0.95
                ))

        # Check system issues
        for pattern, is_error in self.SYSTEM_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match and is_error:
                classifications.append((
                    ErrorType.RUNTIME_SYSTEM_ISSUE,
                    match.group(0),
                    0.85
                ))

        # Determine primary error type (highest confidence)
        if classifications:
            # Sort by confidence
            classifications.sort(key=lambda x: x[2], reverse=True)
            primary = classifications[0]
            report.primary_error_type = primary[0]
            report.confidence = primary[2]
            report.evidence_lines.append(primary[1])

            # Collect secondary types
            seen_types = {primary[0]}
            for error_type, evidence, conf in classifications[1:]:
                if error_type not in seen_types:
                    report.secondary_error_types.append(error_type)
                    seen_types.add(error_type)
                report.evidence_lines.append(evidence)

        # Set retryable status
        report.retryable = self._determine_retryable(report.primary_error_type)

        # Set recommended patches
        report.recommended_patch_types = self._get_recommended_patches(
            report.primary_error_type,
            report.secondary_error_types
        )

        # Generate summary
        report.summary = self._generate_summary(report)

        return report

    def _determine_retryable(self, error_type: ErrorType) -> RetryableStatus:
        """Determine if an error type is retryable"""
        # Non-retryable errors
        non_retryable = {
            ErrorType.MESH_QUALITY_ISSUE,
            ErrorType.NUMERICAL_INSTABILITY,
            ErrorType.FILE_PATH_ISSUE,
        }

        # Always retryable
        retryable = {
            ErrorType.BOUNDARY_CONDITION_ISSUE,
            ErrorType.DICTIONARY_SYNTAX_ISSUE,
            ErrorType.SOLVER_SETUP_ISSUE,
        }

        if error_type in non_retryable:
            return RetryableStatus.NO
        elif error_type in retryable:
            return RetryableStatus.YES
        else:
            return RetryableStatus.MAYBE

    def _get_recommended_patches(
        self,
        primary: ErrorType,
        secondary: List[ErrorType]
    ) -> List[PatchType]:
        """Get recommended patch types for error types"""
        patches = []

        if primary == ErrorType.BOUNDARY_CONDITION_ISSUE:
            patches.append(PatchType.BOUNDARY_PATCH)

        if primary == ErrorType.DICTIONARY_SYNTAX_ISSUE:
            patches.append(PatchType.DICTIONARY_PATCH)

        if primary == ErrorType.SOLVER_SETUP_ISSUE:
            if ErrorType.BOUNDARY_CONDITION_ISSUE in secondary:
                patches.append(PatchType.BOUNDARY_PATCH)
            else:
                patches.append(PatchType.DICTIONARY_PATCH)
                patches.append(PatchType.TURBULENCE_PATCH)

        # Secondary patches
        if ErrorType.BOUNDARY_CONDITION_ISSUE in secondary:
            if PatchType.BOUNDARY_PATCH not in patches:
                patches.append(PatchType.BOUNDARY_PATCH)

        return patches

    def _generate_summary(self, report: ReviewReport) -> str:
        """Generate a summary of the review"""
        if report.primary_error_type == ErrorType.UNKNOWN:
            return "No significant errors detected"

        error_name = report.primary_error_type.value.replace("_", " ").title()

        if report.retryable == RetryableStatus.YES:
            retry_text = "Retryable with patching"
        elif report.retryable == RetryableStatus.NO:
            retry_text = "Not retryable automatically"
        else:
            retry_text = "May be retryable"

        return f"{error_name} detected. {retry_text}. Confidence: {report.confidence:.0%}"
