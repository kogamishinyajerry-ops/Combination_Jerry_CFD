"""
Canonical Compiler for the Teach Bench.

Compiles candidate ProcedureSpecs and ReportSpecs into ExecutableTemplates
that the Autopilot can run directly, after they have successfully passed
the Golden Benchmark replay.
"""

from __future__ import annotations

import logging
import uuid
from typing import Optional

from core.specs.procedure_spec import ProcedureSpec, ExecutableTemplate
from core.specs.report_spec import ReportSpec

logger = logging.getLogger(__name__)


class CanonicalCompiler:
    """
    Compiles validated specs into ExecutableTemplates for the Autopilot.
    
    This is the final step of the Teach Bench pipeline before a spec
    is promoted to L2 (Supervised Execution) readiness.
    """

    def __init__(self) -> None:
        pass

    def compile_procedure(self, spec: ProcedureSpec) -> ExecutableTemplate:
        """
        Compile a ProcedureSpec into an ExecutableTemplate.
        
        This entails resolving parameters, ordering execution steps,
        and structuring inputs/outputs for the Autopilot runner.
        """
        logger.info(f"Compiling ProcedureSpec {spec.spec_id} to ExecutableTemplate")

        template_id = f"tpl_exec_{uuid.uuid4().hex[:8]}"
        
        # Extract parameter schema across all steps
        required_inputs = {}
        default_values = {}
        
        compiled_steps = []
        for step in sorted(spec.steps, key=lambda s: s.step_order):
            compiled_step = {
                "step_id": step.step_id,
                "tool": step.tool,
                "category": step.category.value,
                "command_template": step.command_template,
                "pre_conditions": step.pre_conditions,
                "post_conditions": step.post_conditions,
                "parameters_schema": list(step.parameters.keys())
            }
            compiled_steps.append(compiled_step)
            
            # Merge parameters
            for k, v in step.parameters.items():
                required_inputs[f"{step.step_id}_{k}"] = type(v).__name__
                default_values[f"{step.step_id}_{k}"] = v

        return ExecutableTemplate(
            template_id=template_id,
            procedure_spec_ref=spec.spec_id,
            version=1,
            steps=compiled_steps,
            required_inputs=required_inputs,
            default_values=default_values,
        )

    def attach_to_procedure(self, spec: ProcedureSpec, template: ExecutableTemplate) -> ProcedureSpec:
        """Attach a compiled template back to its source ProcedureSpec."""
        spec.executable_template = template
        return spec
