"""
OpenClaw Multi-Agent System for CFD Workbench

A multi-agent team architecture following MetaGPT patterns:
- ProjectManager: Tracks overall project progress, coordinates phases
- Architect: Designs system architecture for each phase
- Coder: Implements code based on specifications
- Evaluator: Tests and validates code quality
- DomainExpert: Aerospace CFD domain knowledge and physics inference
- CADParser: CAD geometry semantic parsing and feature recognition

Usage:
    # Standard development team
    from core.agents.team import Team
    from core.agents.roles import ProjectManager, Architect, Coder, Evaluator

    team = Team()
    team.hire([ProjectManager(), Architect(), Coder(), Evaluator()])
    team.invest(budget=10.0)
    await team.run("Phase 5: Implement testing framework")

    # CAD+Simulation deep analysis team
    from core.agents.roles import CADParser, DomainExpert, Architect, Coder

    team = Team()
    team.hire([CADParser(), DomainExpert(), Architect(), Coder()])
    team.invest(budget=10.0)
    await team.run("Parse wing CAD and configure simulation")
"""

from .team import Team
from .roles import (
    ProjectManager,
    Architect,
    Coder,
    Evaluator,
    DomainExpert,
    CADParser,
)
from .messages import Message, MessageQueue

__all__ = [
    "Team",
    "ProjectManager",
    "Architect",
    "Coder",
    "Evaluator",
    "DomainExpert",
    "CADParser",
    "Message",
    "MessageQueue",
]
