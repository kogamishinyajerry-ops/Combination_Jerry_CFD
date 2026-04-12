"""
Autopilot Execution Planner.

Instantiates ExecutableTemplates into specific Runs by resolving
parameters against the target case structure and engineer overrides.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from core.specs.procedure_spec import ExecutableTemplate
from services.postprocessor.case_structure_parser import CaseStructure

logger = logging.getLogger(__name__)


class ExecutionRun:
    """A specific instance of a template bound to a case and parameters."""
    def __init__(self, run_id: str, template_id: str, case_path: str, resolved_steps: list[dict]):
        self.run_id = run_id
        self.template_id = template_id
        self.case_path = case_path
        self.resolved_steps = resolved_steps
        self.status = "pending"


class AutopilotPlanner:
    """
    Plans an execution run.
    """

    def __init__(self):
        pass

    def plan_run(
        self, 
        template: ExecutableTemplate, 
        case_structure: CaseStructure,
        overrides: Dict[str, Any] = None
    ) -> ExecutionRun:
        """
        Instantiate a template for a specific case.
        """
        params = overrides or {}
        
        # Resolve all parameters using default_values and overrides
        resolved_params = {}
        for key, default_val in template.default_values.items():
            if key in params:
                resolved_params[key] = params[key]
            else:
                resolved_params[key] = default_val

        # Bind parameters to steps
        resolved_steps = []
        for step in template.steps:
            bound_step = dict(step)
            bound_step["resolved_parameters"] = {
                k: resolved_params.get(f"{step['step_id']}_{k}")
                for k in step["parameters_schema"]
            }
            resolved_steps.append(bound_step)

        run_id = f"run_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"Planned run {run_id} for template {template.template_id} on {case_structure.case_path}")
        
        return ExecutionRun(
            run_id=run_id,
            template_id=template.template_id,
            case_path=case_structure.case_path,
            resolved_steps=resolved_steps
        )
