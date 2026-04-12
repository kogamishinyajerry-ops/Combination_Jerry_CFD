"""
Autopilot Authorization Module.

Bridges the Autopilot runner with the Governance permission engine.
Ensures no automated execution happens without proper L2+ clearance.
"""

from __future__ import annotations

import logging
from typing import Optional

from core.governance.automation_levels import (
    AutomationPermissionEngine,
    PermissionRequest,
    AutomationLevel
)

logger = logging.getLogger(__name__)


class AutopilotAuthorizer:
    """
    Checks permissions before Autopilot can run a template.
    """

    def __init__(self, permission_engine: AutomationPermissionEngine):
        self.permission_engine = permission_engine

    def authorize_execution(self, template_id: str, case_id: str, action: str = "auto_run") -> bool:
        """
        Check if the Autopilot is authorized to execute the given template.
        
        Requires L2 (Supervised Execution) for learned templates,
        or L3 (Constrained Exploration) for trial runs.
        """
        logger.info(f"Checking execution authorization for Template {template_id} on {case_id}")

        req = PermissionRequest(
            requested_action=action,
            requested_level=AutomationLevel.L2_SUPERVISED,
            case_id=case_id,
            reason=f"Autopilot requesting {action} via {template_id}"
        )
        
        decision = self.permission_engine.check_permission(req)
        
        if not decision.granted:
            logger.warning(
                f"Execution DENIED: {decision.reason} "
                f"(Needs {req.requested_level.name}, has {decision.current_level.name})"
            )
            return False
            
        logger.info(f"Execution AUTHORIZED: {decision.reason}")
        return True
