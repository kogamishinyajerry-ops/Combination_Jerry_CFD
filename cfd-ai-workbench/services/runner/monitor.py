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
        r"Starting time loop",
        r"Time\s*=\s*[\d.]+",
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
        r"Floating point exception(?! trapping)",
        r"\bSIGFPE\b",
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
                matched_text = match.group(0)[:200]
                line_start = log_content.rfind("\n", 0, match.start()) + 1
                line_end = log_content.find("\n", match.end())
                if line_end == -1:
                    line_end = len(log_content)
                matched_line = log_content[line_start:line_end]
                normalized_line = matched_line.lower()
                if "floating point exception trapping" in normalized_line:
                    continue
                if "sigfpe" in normalized_line and "enabling" in normalized_line:
                    continue

                status.diverged = True
                status.errors.append(f"Detected: {matched_text[:100]}")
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

        detailed_pattern = re.compile(
            r"solving\s+for\s+(\w+).*?"
            r"Initial\s+residual\s*[=:]\s*([\d.eE+-]+).*?"
            r"Final\s+residual\s*[=:]\s*([\d.eE+-]+)",
            re.IGNORECASE,
        )
        fallback_pattern = re.compile(
            r"solving\s+for\s+(\w+).*?"
            r"(?:Initial|initial)?\s*residual\s*[=:]\s*([\d.eE+-]+)",
            re.IGNORECASE,
        )

        for line in log_content.splitlines():
            match = detailed_pattern.search(line)
            field_name: str | None = None
            initial_residual: float | None = None
            latest_residual: float | None = None

            if match:
                field_name = match.group(1)
                initial_residual = float(match.group(2))
                latest_residual = float(match.group(3))
            else:
                fallback = fallback_pattern.search(line)
                if fallback:
                    field_name = fallback.group(1)
                    initial_residual = float(fallback.group(2))
                    latest_residual = initial_residual

            if field_name is None or initial_residual is None or latest_residual is None:
                continue

            if field_name not in self.field_records:
                self.field_records[field_name] = ResidualFieldRecord(
                    field_name=field_name,
                    initial_residual=initial_residual,
                )

            record = self.field_records[field_name]
            record.latest_residual = latest_residual
            record.iteration_count += 1

            if record.min_residual is None or latest_residual < record.min_residual:
                record.min_residual = latest_residual
            if record.max_residual is None or latest_residual > record.max_residual:
                record.max_residual = latest_residual

        # Set final residuals
        for record in self.field_records.values():
            record.final_residual = record.latest_residual
            record.converged = bool(
                record.final_residual is not None and record.final_residual <= 1e-4
            )

        summary.field_records = list(self.field_records.values())

        # Calculate total iterations
        if summary.field_records:
            summary.total_iterations = max(r.iteration_count for r in summary.field_records)
            summary.all_fields_converged = all(r.converged for r in summary.field_records)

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
        numeric_pattern = r"([\d.eE+-]+)"
        stats_patterns = {
            "n_cells": r"cells:\s*(\d+)",
            "n_points": r"points:\s*(\d+)",
            "n_faces": r"faces:\s*(\d+)",
            "max_non_orthogonality": rf"Mesh non-orthogonality Max:\s*{numeric_pattern}",
            "max_aspect_ratio": rf"Max aspect ratio\s*=\s*{numeric_pattern}",
            "max_skewness": rf"Max skewness\s*=\s*{numeric_pattern}",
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

    def parse_forces_summary(
        self,
        log_content: str,
    ) -> Dict[str, Any]:
        """
        Parse force and forceCoeffs data from solver log output.

        The forceCoeffs function object in OpenFOAM prints a header block
        and then tab-separated coefficient lines:
            Forces [moment] Coeffs] patch=walls
                Time  Cd        Cl        Cm        Cd        Cl        Cm
                  1  -0.00200  0.04000 -0.00010 -0.00190  0.03990 -0.00009
                ...
                500  -0.00123  0.04567 -0.00012 -0.00120  0.04560 -0.00011

        This method finds the last forceCoeffs data line and extracts
        both the final values and computes averages across all time steps.

        Args:
            log_content: The solver log content (stdout + stderr)

        Returns:
            Dictionary with force coefficient data suitable for PhysicsValidationService.
            Returns empty dict if no forceCoeffs data is found.
        """
        result: Dict[str, Any] = {}

        # Find all lines that start with a numeric time value and contain only
        # floats — these are the data lines from the forceCoeffs block
        lines = log_content.split("\n")
        data_lines: list[list[float]] = []

        for line in lines:
            line = line.strip()
            if not line:
                continue
            # A forceCoeffs data line starts with a time value (numeric)
            # and contains only numeric tokens separated by whitespace
            tokens = line.split()
            if len(tokens) < 4:
                continue
            # First token must be a pure number (time step or iteration)
            try:
                time_val = float(tokens[0])
            except (ValueError, TypeError):
                continue
            # Remaining tokens must all be parseable as floats
            try:
                vals = [time_val] + [float(t) for t in tokens[1:]]
                data_lines.append(vals)
            except (ValueError, TypeError):
                continue

        if not data_lines:
            return result

        # The last data line is the final (converged) state
        last = data_lines[-1]
        n = len(last) - 1  # number of coefficient values

        # Determine which columns are Cd, Cl, Cm based on count:
        # n=3:  [time, Cd, Cl, Cm] — simple format
        # n=6:  [time, Cd_p, Cl_p, Cm_p, Cd_v, Cl_v, Cm_v] — pressure + viscous, no moments
        # n=7:  [time, Cd, Cl, Cm, Cd, Cl, Cm] — pressure forces + pressure coeffs (OpenFOAM default)
        # n=9:  [time, Cd_p, Cl_p, Cm_p, Cd_v, Cl_v, Cm_v, Cd_c, Cl_c, Cm_c] — full format
        # n=10: [time, Fx, Fy, Fz, Mx, My, Mz, Cd, Cl, Cm] — forces + moments + coeffs
        if n >= 9:
            # Full format: 3 (forces pressure) + 3 (forces viscous) + 3 (coefficients)
            cd_final = last[7]
            cl_final = last[8]
            cm_final = last[9] if n > 9 else None
        elif n >= 7:
            # 3 forces + 3 coefficients (OpenFOAM default forceCoeffs)
            # The LAST 3 values are the non-dimensional coefficients
            cd_final = last[4]
            cl_final = last[5]
            cm_final = last[6] if n > 6 else None
        elif n >= 3:
            # Simple format: time + 3 coefficients (n=3: Cd, Cl, Cm)
            cd_final = last[1]
            cl_final = last[2]
            cm_final = last[3] if n >= 3 else None
        else:
            return result

        # Collect all Cd, Cl, Cm values for averaging
        cd_vals, cl_vals, cm_vals = [], [], []
        for vals in data_lines:
            n = len(vals) - 1
            if n >= 9:
                cd_vals.append(vals[7])
                cl_vals.append(vals[8])
                cm_vals.append(vals[9] if n > 9 else 0)
            elif n >= 7:
                cd_vals.append(vals[4])
                cl_vals.append(vals[5])
                cm_vals.append(vals[6] if n > 6 else 0)
            elif n >= 3:
                cd_vals.append(vals[1])
                cl_vals.append(vals[2])
                cm_vals.append(vals[3] if n >= 3 else 0)

        def safe_avg(lst):
            return sum(lst) / len(lst) if lst else None

        result = {
            "Cd": cd_final,
            "Cl": cl_final,
            "Cm": cm_final,
            "Cd_final": cd_final,
            "Cl_final": cl_final,
            "Cm_final": cm_final,
            "Cd_avg": safe_avg(cd_vals),
            "Cl_avg": safe_avg(cl_vals),
            "Cm_avg": safe_avg(cm_vals),
            "max_Cd": max(cd_vals) if cd_vals else None,
            "max_Cl": max(cl_vals) if cl_vals else None,
            "min_Cl": min(cl_vals) if cl_vals else None,
            "drag_force": last[1] if len(last) > 4 else None,
            "lift_force": last[2] if len(last) > 5 else None,
            "moment": last[3] if len(last) > 6 else None,
        }

        return result
