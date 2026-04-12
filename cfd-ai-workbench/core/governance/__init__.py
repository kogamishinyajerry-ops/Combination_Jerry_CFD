"""
Governance Core for AI-CFD Phase 1–3.

Provides the enforcement layer across all phases:
  - Gate Engine: Declarative gate conditions that block state advancement
  - Evidence Logger: Structured evidence recording
  - Correction Recorder: Mandatory correction capture
  - Version Tracker: Knowledge object version control
  - Automation Levels: L0–L3 permission engine
"""

from .gate_engine import GateEngine, GateRule, GateResult, GatePhase
from .evidence_logger import EvidenceLogger
from .correction_recorder import CorrectionRecorder
from .version_tracker import VersionTracker
from .automation_levels import (
    AutomationLevel,
    AutomationPermissionEngine,
    PermissionRequest,
    PermissionDecision,
)

__all__ = [
    "GateEngine", "GateRule", "GateResult", "GatePhase",
    "EvidenceLogger",
    "CorrectionRecorder",
    "VersionTracker",
    "AutomationLevel", "AutomationPermissionEngine",
    "PermissionRequest", "PermissionDecision",
]
