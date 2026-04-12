"""
Natural Language Postprocess Service — Phase 1 Core.

Accepts natural language instructions from engineers, converts them
to structured action plans, and dispatches to the visualization engine.

Flow:
  1. Engineer says "给我 inlet/outlet 压力对比"
  2. InstructionParser → NLInstruction (structured)
  3. ActionPlanner → ActionPlan (steps, targets, params)
  4. ActionExecutor → dispatches to visualization_engine
  5. Returns ExecutionResult (chart paths + explanation drafts)
"""

from .service import NLPostprocessService
from .schemas import (
    NLInstruction,
    ActionPlan,
    ActionStep,
    ActionStepType,
    ExecutionResult,
    StepResult,
)

__all__ = [
    "NLPostprocessService",
    "NLInstruction",
    "ActionPlan",
    "ActionStep",
    "ActionStepType",
    "ExecutionResult",
    "StepResult",
]
