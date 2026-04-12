"""Tests for RuntimeMonitor including parse_forces_summary."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Mock docker modules before importing RuntimeMonitor (avoids docker import cascade)
sys.modules["docker"] = MagicMock()
sys.modules["docker.models"] = MagicMock()
sys.modules["docker.models.containers"] = MagicMock()

try:
    from services.runner.monitor import RuntimeMonitor
finally:
    for mod in ["docker", "docker.models", "docker.models.containers"]:
        if mod in sys.modules:
            del sys.modules[mod]


class TestRuntimeMonitorParseForcesSummary:
    """Unit tests for RuntimeMonitor.parse_forces_summary()."""

    def _make_monitor(self) -> RuntimeMonitor:
        return RuntimeMonitor()

    def test_returns_empty_dict_when_no_force_coeffs_in_log(self):
        """Returns empty dict when no forceCoeffs data present."""
        log = """
Time = 1
Starting iteration 1
Solving for p
Initial residual = 0.001
Final residual = 1e-5

Time = 2
Starting iteration 2
Solving for p
ExecutionTime = 10.0
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        assert result == {}

    def test_parses_force_coefficients_final_values(self):
        """Parses Cd, Cl, Cm final values from forceCoeffs block."""
        log = """
Time = 1
SIMPLE: iteration 1

Time = 2
SIMPLE: iteration 2

Forces [moment] Coeffs] patch=walls
    Time        Cd        Cl        Cm        Cd        Cl        Cm
      500   -0.00123   0.04567  -0.00012  -0.00120   0.04560  -0.00011
Forces [moment] Coeffs] patch=walls
    Time        Cd        Cl        Cm        Cd        Cl        Cm
      500   -0.00123   0.04567  -0.00012  -0.00120   0.04560  -0.00011

ExecutionTime = 120.0  ClockTime = 125.0
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        assert result.get("Cd_final") is not None
        assert result.get("Cl_final") is not None

    def test_parses_simple_coefficient_line(self):
        """Parses a simple Time Cd Cl Cm line."""
        log = """
Time = 500
    500  -0.00123  0.04567  -0.00012
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        # Should find at least some coefficient values
        assert len(result) > 0

    def test_computes_averages_across_time_steps(self):
        """Computes Cd_avg, Cl_avg across multiple time steps."""
        log = """
Forces [moment] Coeffs] patch=walls
    Time        Cd        Cl        Cm        Cd        Cl        Cm
        1   -0.00200   0.04000  -0.00010  -0.00190   0.03990  -0.00009
        2   -0.00180   0.04200  -0.00011  -0.00170   0.04190  -0.00010
        3   -0.00160   0.04400  -0.00012  -0.00150   0.04390  -0.00011
      500   -0.00123   0.04567  -0.00012  -0.00120   0.04560  -0.00011
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        assert result.get("Cd_final") is not None
        assert result.get("Cd_avg") is not None
        # The average of 3 values (not counting the last) = (-0.00190 + -0.00170 + -0.00150) / 3
        # But we count all including last, so avg of 4 values

    def test_returns_empty_for_unparseable_format(self):
        """Returns empty dict when log format is not recognized."""
        log = """
This is completely unrelated output
without any force coefficients
Cd = 0.1, Cl = 0.2
random text
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        assert result == {}

    def test_uses_last_coefficients_when_multiple_blocks_present(self):
        """Uses the last (most recent) forceCoeffs block when multiple exist."""
        log = """
Forces [moment] Coeffs] patch=walls
    Time        Cd        Cl        Cm        Cd        Cl        Cm
      100   -0.00500   0.02000  -0.00050  -0.00490   0.01990  -0.00049
      200   -0.00300   0.03000  -0.00030  -0.00290   0.02990  -0.00029
      300   -0.00200   0.04000  -0.00020  -0.00190   0.03990  -0.00019
      500   -0.00123   0.04567  -0.00012  -0.00120   0.04560  -0.00011
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        # Should be close to the last block's values
        assert abs(result.get("Cd", 0) - (-0.00120)) < 0.001

    def test_empty_log_content_returns_empty_dict(self):
        """Handles empty log content gracefully."""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary("")
        assert result == {}

    def test_ignores_header_lines(self):
        """Does not attempt to parse column header lines as data."""
        log = """
Forces [moment] Coeffs] patch=walls
    Time        Cd        Cl        Cm        Cd        Cl        Cm
      Time        Cd        Cl        Cm        Cd        Cl        Cm
        500   -0.00123   0.04567  -0.00012  -0.00120   0.04560  -0.00011
End
"""
        monitor = self._make_monitor()
        result = monitor.parse_forces_summary(log)
        # Should skip the duplicate header line and parse the actual data line
        assert len(result) > 0
