"""
Visualization Engine — Phase 1 Chart/Table/Explanation Generation.

Responsible for actual data extraction and visualization from
OpenFOAM case directories. Generates:
  - Line charts (profiles, convergence)
  - Bar charts (comparisons)
  - Contour plots (field distributions)
  - Data tables
  - Explanation drafts
"""

from .service import VisualizationEngine

__all__ = ["VisualizationEngine"]
