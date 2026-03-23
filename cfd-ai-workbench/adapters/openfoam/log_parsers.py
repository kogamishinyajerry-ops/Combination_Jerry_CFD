"""OpenFOAM Log Parsers - Parse OpenFOAM log files"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Any
from pathlib import Path


class OpenFOAMLogParser:
    """Parser for OpenFOAM log files"""

    # Patterns for parsing
    TIME_ITERATION_PATTERN = re.compile(
        r"Time\s*=\s*([\d.]+)\s+Iteration\s+(\d+)"
    )
    
    RESIDUAL_PATTERN = re.compile(
        r"solving\s+for\s+(\w+).*?Initial\s*residual\s*[=:]\s*([\d.eE+-]+)",
        re.IGNORECASE
    )
    
    FINAL_RESIDUAL_PATTERN = re.compile(
       r"(\w+)\s+Final\s*residual\s*[=:]\s*([\d.eE+-]+)",
        re.IGNORECASE
    )
    
    CONVERGENCE_PATTERN = re.compile(
        r"(\w+)\s+converged\s*in\s*([\d]+)\s+iterations"
    )
    
    # Error patterns
    FATAL_ERROR_PATTERN = re.compile(r"FOAM\s+FATAL\s+(.+?)(?:\n|$)", re.IGNORECASE)
    WARNING_PATTERN = re.compile(r"-->\s*WARNING\s*(.+?)(?:\n|$)", re.IGNORECASE)
    PYTHON_ERROR_PATTERN = re.compile(r"Python\s+traceback\s+(.+?)(?:\n|$)", re.IGNORECASE)

    def __init__(self):
        self.iterations: List[Dict[str, Any]] = []

    def parse_solver_log(self, log_path: Path) -> Dict[str, Any]:
        """Parse a solver log file and extract key information"""
        if not log_path.exists():
            return {"error": f"Log file not found: {log_path}"}
        
        content = log_path.read_text(encoding="utf-8", errors="ignore")
        
        return {
            "iterations": self._extract_iterations(content),
            "final_residuals": self._extract_final_residuals(content),
            "converged_fields": self._extract_converged_fields(content),
            "errors": self._extract_errors(content),
            "warnings": self._extract_warnings(content),
            "startup_success": self._check_startup_success(content),
            "completion_status": self._check_completion_status(content),
        }

    def _extract_iterations(self, content: str) -> List[Dict[str, Any]]:
        """Extract iteration information from log content"""
        iterations = []
        
        for match in self.TIME_ITERATION_PATTERN.finditer(content):
            time_value = float(match.group(1))
            iteration = int(match.group(2))
            
            # Extract residuals for this iteration
            iter_residuals = {}
            for residual_match in self.RESIDUAL_PATTERN.finditer(content[match.end():match.end()+200]):
                field_name = residual_match.group(1)
                residual = float(residual_match.group(2))
                iter_residuals[field_name] = residual
            
            iterations.append({
                "time": time_value,
                "iteration": iteration,
                "residuals": iter_residuals,
            })
        
        return iterations

    def _extract_final_residuals(self, content: str) -> Dict[str, float]:
        """Extract final residual values for each field"""
        final_residuals = {}
        
        for match in self.FINAL_RESIDUAL_PATTERN.finditer(content):
            field_name = match.group(1)
            residual = float(match.group(2))
            final_residuals[field_name] = residual
        
        return final_residuals

    def _extract_converged_fields(self, content: str) -> List[str]:
        """"Extract fields that converged"""
        converged = []
        
        for match in self.CONVERGENCE_PATTERN.finditer(content):
            field_name = match.group(1)
            iterations = int(match.group(2))
            converged.append(field_name)
        
        return converged

    def _extract_errors(self, content: str) -> List[str]:
        """Extract error messages from log content"""
        errors = []
        
        # FATAL errors
        for match in self.FATAL_ERROR_PATTERN.finditer(content):
            errors.append(match.group(1).strip())
        
        # Python errors
        for match in self.PYTHON_ERROR_PATTERN.finditer(content):
            errors.append(f"Python error: {match.group(1).strip()}")
        
        return list(set(errors))  # Remove duplicates

    def _extract_warnings(self, content: str) -> List[str]:
        """"Extract warning messages from log content"""
        warnings = []
        
        for match in self.WARNING_PATTERN.finditer(content):
            warnings.append(match.group(1).strip())
        
        return list(set(warnings))

    def _check_startup_success(self, content: str) -> bool:
        """Check if solver started successfully"""
        success_indicators = [
            "Starting",
            "Creating.*field",
            "Reading.*dictionary",
            "SIMPLE:",
            "PIMPLE:",
        ]
        
        for pattern in success_indicators:
            if re.search(pattern, content, re.IGNORECASE):
                return True
        
        return False

    def _check_completion_status(self, content: str) -> str:
        """"Determine if run completed successfully"""
        if "End" in content and "ExecutionTime" in content:
            return "completed"
        elif "diverged" in content.lower():
            return "diverged"
        elif "FATAL" in content:
            return "failed"
        else:
            return "unknown"
