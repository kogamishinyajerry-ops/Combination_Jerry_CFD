"""
Integration Tests Module

Provides comprehensive end-to-end testing for CFD-AI Workbench including:
- End-to-end workflow tests (CAD → Mesh → Simulation → Results)
- OpenFOAM version compatibility tests
- Concurrent scenario tests
- Performance benchmark tests
"""

from .test_runner import IntegrationTestRunner

__all__ = ["IntegrationTestRunner"]
