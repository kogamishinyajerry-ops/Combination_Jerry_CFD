"""Runtime Monitor - OpenFOAM runtime status detection and residual extraction"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from .schemas import (
    RuntimeStatus,
    ResidualFieldRecord,
    ResidualSummary,
    SolverStartupStatus,
)


class RuntimeMonitor:
    """
    Monitor OpenFOAM solver runtime status and extract residuals.

    v1 uses text-based log parsing. Real-time streaming is reserved for v2.
    """

    # Patterns for solver status detection
    STARTUP_PATTERNS = [
        r"Starting.+at",
        r"Creating.*field",
        r"Reading.*dictionary",
        r"SIMPLE:\s+iteration",
        r"PIMPLE:\s+iteration",
    ]

    COMPLETION_PATTERNS = [
        r"^End\s*$",
        r"ExecutionTime",
        r"ClockTime",
        r"Solver.+converged",
    ]

    DIVERGENCE_PATTERNS = [
        r"FOAM FATAL",
        r"Floating point exception",
        r"SIGFPE",
        r"maximum number of iterations exceeded",
        r"residual.*nan",
        r"residual.*inf",
        r"GAMG.*did not converge",
    ]

    def __init__(self):
        self.field_records: Dict[str, ResidualFieldRecord] = {}

    def analyze_log(
        self,
        log_content: str,
        session_id: str,
        case_id: int
    ) -> tuple[RuntimeStatus, ResidualSummary]:
        """
        Analyze OpenFOAM log content.

        Returns:
            Tuple of (RuntimeStatus, ResidualSummary)
        """
        # Extract runtime status
        runtime_status = self._detect_runtime_status(log_content, session_id, case_id)

        # Extract residuals
        residual_summary = self._extract_residuals(log_content, session_id, case_id)

        return runtime_status, residual_summary

    def _detect_runtime_status(
        self,
        log_content: str,
        session_id: str,
        case_id: int
    ) -> RuntimeStatus:
        """Detect runtime status from log content"""
        status = RuntimeStatus(
            case_id=case_id,
            session_id=session_id,
        )

        # Check for startup success
        for pattern in self.STARTUP_PATTERNS:
            if re.search(pattern, log_content, re.IGNORECASE):
                status.solver_started = True
                status.startup_status = SolverStartupStatus.STARTUP_SUCCESS
                break

        # Check for divergence
        for pattern in self.DIVERGENCE_PATTERNS:
            match = re.search(pattern, log_content, re.IGNORECASE)
            if match:
                status.diverged = True
                status.errors.append(f"Detected: {match.group(0)[:100]}")
                if status.startup_status == SolverStartupStatus.STARTUP_SUCCESS:
                    status.startup_status = SolverStartupStatus.RUNNING

        # Check for completion
        for pattern in self.COMPLETION_PATTERNS:
            if re.search(pattern, log_content, re.IGNORECASE | re.MULTILINE):
                if not status.diverged:
                    status.solver_completed = True
                    status.startup_status = SolverStartupStatus.COMPLETED

        # Extract last iteration
        iteration_match = re.search(r"SIMPLE\s+iteration\s+(\d+)", log_content)
        if iteration_match:
            status.last_observed_iteration = int(iteration_match.group(1))

        # Extract warnings
        warning_matches = re.findall(r"--\s*WARNING\s*:\s*(.+)", log_content, re.IGNORECASE)
        for warning in warning_matches[:10]:  # Limit to first 10
            status.warnings.append(warning.strip())

        return status

    def _extract_residuals(
        self,
        log_content: str,
        session_id: str,
        case_id: int
    ) -> ResidualSummary:
        """Extract residual data from log content"""
        summary = ResidualSummary(
            case_id=case_id,
            session_id=session_id,
        )

        # Reset field records
        self.field_records = {}

        # Find all residual entries
        # Pattern: "solving for Ux, residual = 0.001"
        residual_pattern = re.compile(
            r"solving\s+for\s+(\w+).*?"
            r"(?:Initial|initial)?\s*residual\s*[=:]\s*([\d.eE+-]+)",
            re.IGNORECASE | re.DOTALL,
        )

        for match in residual_pattern.finditer(log_content):
            field_name = match.group(1)
            residual_value = float(match.group(2))

            if field_name not in self.field_records:
                self.field_records[field_name] = ResidualFieldRecord(
                    field_name=field_name,
                    initial_residual=residual_value,
                )

            record = self.field_records[field_name]
            record.latest_residual = residual_value
            record.iteration_count += 1

            # Track min/max
            if record.min_residual is None or residual_value < record.min_residual:
                record.min_residual = residual_value
            if record.max_residual is None or residual_value > record.max_residual:
                record.max_residual = residual_value

        # Set final residuals
        for record in self.field_records.values():
            record.final_residual = record.latest_residual

        summary.field_records = list(self.field_records.values())

        # Calculate total iterations
        if summary.field_records:
            summary.total_iterations = max(r.iteration_count for r in summary.field_records)

        # Assess convergence hint
        summary.convergence_hint = self._assess_convergence(summary.field_records)

        return summary

    def _assess_convergence(self, records: List[ResidualFieldRecord]) -> str:
        """Assess convergence status from residual records"""
        if not records:
            return "unknown"

        all_decreasing = True
        all_converged = True

        for record in records:
            if record.initial_residual and record.latest_residual:
                if record.latest_residual >= record.initial_residual:
                    all_decreasing = False
                if record.latest_residual > 1e-4:
                    all_converged = False

        if all_converged:
            return "converged"
        elif all_decreasing:
            return "converging"
        else:
            return "diverging"

    def check_mesh_quality(self, checkmesh_log: str) -> Dict[str, Any]:
        """Extract mesh quality metrics from checkMesh log"""
        result = {
            "mesh_ok": False,
            "n_cells": None,
            "n_points": None,
            "n_faces": None,
            "max_non_orthogonality": None,
            "max_aspect_ratio": None,
            "max_skewness": None,
            "errors": [],
            "warnings": [],
        }

        # Check for "Mesh OK" message
        if "Mesh OK" in checkmesh_log:
            result["mesh_ok"] = True

        # Extract mesh stats
        stats_patterns = {
            "n_cells": r"cells:\s*(\d+)",
            "n_points": r"points:\s*(\d+)",
            "n_faces": r"faces:\s*(\d+)",
            "max_non_orthogonality": r"Mesh non-orthogonality Max:\s*([\d.]+)",
            "max_aspect_ratio": r"Max aspect ratio\s*=\s*([\d.]+)",
            "max_skewness": r"Max skewness\s*=\s*([\d.]+)",
        }

        for key, pattern in stats_patterns.items():
            match = re.search(pattern, checkmesh_log, re.IGNORECASE)
            if match:
                value = match.group(1)
                result[key] = float(value) if "." in value else int(value)

        # Extract errors
        error_matches = re.findall(
            r"FOAM (?:FATAL )?ERROR\s*(.+?)(?:\n|$)",
            checkmesh_log,
            re.IGNORECASE
        )
        result["errors"] = [e.strip() for e in error_matches[:5]]

        # Extract warnings
        warning_matches = re.findall(
            r"\*\*Warning\*\*\s*(.+?)(?:\n|$)",
            checkmesh_log,
            re.IGNORECASE
        )
        result["warnings"] = [w.strip() for w in warning_matches[:5]]

        return result

    def analyze_log(
        self,
        log_content: str,
        session_id: str,
        case_id: int,
    ) -> tuple[RuntimeStatus, ResidualSummary]:
        """
        Analyze OpenFOAM log content for runtime status and residuals.

        Args:
            log_content: The log file content to analyze
            session_id: Session identifier
            case_id: Case identifier

        Returns:
            Tuple of (RuntimeStatus, ResidualSummary)
        """
        runtime_status = self._detect_runtime_status(log_content, session_id, case_id)
        residual_summary = self._extract_residuals(log_content, session_id, case_id)
        return runtime_status, residual_summary
