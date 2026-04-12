"""
OpenClaw Agent Roles

Available roles:
- ProjectManager: Tracks project progress, creates phase plans
- Architect: Designs system architecture and specifications
- Coder: Implements code based on specifications
- Evaluator: Tests code and validates quality
- DomainExpert: Aerospace CFD domain knowledge
- CADParser: CAD geometry semantic parsing
"""

from .base import Action, CoordinatedRole, Role
from .project_manager import ProjectManager
from .architect import Architect
from .coder import Coder
from .evaluator import Evaluator
from .domain_expert import DomainExpert
from .cad_parser import CADParser

__all__ = [
    "Role",
    "CoordinatedRole",
    "Action",
    "ProjectManager",
    "Architect",
    "Coder",
    "Evaluator",
    "DomainExpert",
    "CADParser",
]
