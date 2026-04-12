"""
Action Planner — Converts NLInstruction into executable ActionPlan.

Takes a parsed NLInstruction and the case structure, and produces
an ordered list of ActionSteps that the executor can dispatch.

Logic:
  - Intent + fields + patches → determine step types
  - Case structure → validate field/patch availability
  - Smart defaults → fill in missing chart types based on data shape
"""

from __future__ import annotations

import logging
import uuid
from typing import Optional

from services.postprocessor.case_structure_parser import CaseStructure

from .schemas import (
    ActionPlan,
    ActionStep,
    ActionStepType,
    NLInstruction,
)

logger = logging.getLogger(__name__)


class ActionPlanner:
    """
    Plans executable action steps from a parsed NL instruction.

    Usage:
        planner = ActionPlanner()
        plan = planner.plan(instruction, case_structure)
    """

    def plan(
        self,
        instruction: NLInstruction,
        case_structure: CaseStructure,
        *,
        case_path: Optional[str] = None,
    ) -> ActionPlan:
        """
        Generate an action plan from a parsed instruction.

        Args:
            instruction: Parsed NL instruction
            case_structure: Parsed case structure
            case_path: Override case path

        Returns:
            ActionPlan with ordered steps
        """
        plan_id = str(uuid.uuid4())[:8]
        steps = []

        # Resolve fields and patches against case structure
        resolved_fields = self._resolve_fields(
            instruction.target_fields, case_structure
        )
        resolved_patches = self._resolve_patches(
            instruction.target_patches, case_structure
        )

        # Determine time step
        time_step = instruction.time_step or case_structure.latest_time

        # Generate steps based on intent
        if instruction.intent == "compare":
            steps = self._plan_comparison(
                instruction, resolved_fields, resolved_patches, case_structure
            )
        elif instruction.intent == "extract":
            steps = self._plan_extraction(
                instruction, resolved_fields, resolved_patches, case_structure
            )
        elif instruction.intent == "explain":
            steps = self._plan_explanation(
                instruction, resolved_fields, resolved_patches, case_structure
            )
        elif instruction.intent == "summarize":
            steps = self._plan_summary(
                instruction, resolved_fields, resolved_patches, case_structure
            )
        elif instruction.intent == "golden_run":
            steps = self._plan_golden_run(
                instruction, resolved_fields, resolved_patches, case_structure
            )
        else:  # "visualize" (default)
            steps = self._plan_visualization(
                instruction, resolved_fields, resolved_patches, case_structure
            )

        # Determine if ParaView is needed
        requires_paraview = any(
            s.step_type in (
                ActionStepType.CONTOUR_PLOT,
                ActionStepType.VECTOR_PLOT,
                ActionStepType.STREAMLINES,
                ActionStepType.SECTION_CUT,
            )
            for s in steps
        )

        return ActionPlan(
            plan_id=plan_id,
            source_instruction=instruction,
            steps=steps,
            case_path=case_path or case_structure.case_path,
            time_step=time_step,
            requires_paraview=requires_paraview,
        )

    def _resolve_fields(
        self, target_fields: list[str], case_structure: CaseStructure
    ) -> list[str]:
        """Validate and resolve field names against case structure."""
        available = case_structure.get_field_names()
        resolved = []
        for f in target_fields:
            if f in available:
                resolved.append(f)
            else:
                # Try case-insensitive match
                for avail in available:
                    if f.lower() == avail.lower():
                        resolved.append(avail)
                        break
        return resolved if resolved else available[:3]  # Default: first 3 fields

    def _resolve_patches(
        self, target_patches: list[str], case_structure: CaseStructure
    ) -> list[str]:
        """Validate and resolve patch names against case structure."""
        available = case_structure.get_patch_names()
        resolved = []
        for p in target_patches:
            if p in available:
                resolved.append(p)
            else:
                for avail in available:
                    if p.lower() in avail.lower():
                        resolved.append(avail)
                        break
        return resolved

    def _plan_comparison(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps for comparison-type instructions."""
        steps = []
        step_order = 1

        if len(patches) >= 2:
            # Patch-to-patch comparison
            for field in fields or ["p"]:
                steps.append(ActionStep(
                    step_id=f"cmp_{step_order}",
                    step_type=ActionStepType.BAR_CHART,
                    description=f"Compare {field} across {', '.join(patches)}",
                    order=step_order,
                    fields=[field],
                    patches=patches,
                    parameters={
                        "comparison_mode": instruction.comparison_mode or "overlay",
                        "stat": "average",
                    },
                ))
                step_order += 1

            # Also add a table with exact values
            steps.append(ActionStep(
                step_id=f"cmp_{step_order}",
                step_type=ActionStepType.TABLE,
                description=f"Data table: {', '.join(fields or ['p'])} at {', '.join(patches)}",
                order=step_order,
                fields=fields or ["p"],
                patches=patches,
                parameters={"include_min_max": True, "include_avg": True},
            ))
            step_order += 1

        elif len(fields) >= 2:
            # Multi-field comparison on same patches
            steps.append(ActionStep(
                step_id=f"cmp_{step_order}",
                step_type=ActionStepType.LINE_CHART,
                description=f"Compare fields: {', '.join(fields)}",
                order=step_order,
                fields=fields,
                patches=patches,
                parameters={"comparison_mode": "overlay"},
            ))
            step_order += 1

        return steps

    def _plan_visualization(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps for visualization-type instructions."""
        steps = []
        step_order = 1

        for field in fields:
            # Determine best chart type for this field
            step_type = self._infer_chart_type(
                instruction.chart_type_hint, field, case_structure
            )

            steps.append(ActionStep(
                step_id=f"viz_{step_order}",
                step_type=step_type,
                description=f"Visualize {field}" + (
                    f" at {', '.join(patches)}" if patches else ""
                ),
                order=step_order,
                fields=[field],
                patches=patches,
                parameters={
                    "time_step": instruction.time_step,
                    "axis": instruction.coordinate_axis,
                },
            ))
            step_order += 1

        # If no specific fields, show residuals
        if not fields:
            steps.append(ActionStep(
                step_id=f"viz_{step_order}",
                step_type=ActionStepType.RESIDUAL_PLOT,
                description="Residual convergence plot",
                order=step_order,
            ))

        return steps

    def _plan_extraction(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps for data extraction instructions."""
        steps = []
        step_order = 1

        # Field statistics
        for field in fields:
            steps.append(ActionStep(
                step_id=f"ext_{step_order}",
                step_type=ActionStepType.FIELD_STATS,
                description=f"Extract statistics for {field}",
                order=step_order,
                fields=[field],
                patches=patches,
                expected_output_type="metric",
            ))
            step_order += 1

        # Summary table
        if fields:
            steps.append(ActionStep(
                step_id=f"ext_{step_order}",
                step_type=ActionStepType.TABLE,
                description=f"Summary table for {', '.join(fields)}",
                order=step_order,
                fields=fields,
                patches=patches,
                expected_output_type="table",
            ))

        return steps

    def _plan_explanation(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps for explanation-type instructions."""
        steps = []
        step_order = 1

        # First visualize the relevant data
        viz_steps = self._plan_visualization(
            instruction, fields, patches, case_structure
        )
        steps.extend(viz_steps)
        step_order = len(viz_steps) + 1

        # Then add explanation step
        steps.append(ActionStep(
            step_id=f"exp_{step_order}",
            step_type=ActionStepType.EXPLANATION,
            description=f"Explain results for {', '.join(fields or ['all fields'])}",
            order=step_order,
            fields=fields,
            patches=patches,
            expected_output_type="text",
            explanation_required=True,
        ))

        return steps

    def _plan_summary(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps for summary-type instructions."""
        steps = []
        step_order = 1

        # Residual plot
        steps.append(ActionStep(
            step_id=f"sum_{step_order}",
            step_type=ActionStepType.RESIDUAL_PLOT,
            description="Convergence overview",
            order=step_order,
        ))
        step_order += 1

        # Field statistics for key fields
        key_fields = fields or case_structure.get_field_names()[:4]
        steps.append(ActionStep(
            step_id=f"sum_{step_order}",
            step_type=ActionStepType.TABLE,
            description=f"Key field statistics: {', '.join(key_fields)}",
            order=step_order,
            fields=key_fields,
            expected_output_type="table",
        ))
        step_order += 1

        # Overall explanation
        steps.append(ActionStep(
            step_id=f"sum_{step_order}",
            step_type=ActionStepType.EXPLANATION,
            description="Overall results summary and assessment",
            order=step_order,
            fields=key_fields,
            expected_output_type="text",
        ))

        return steps

    def _plan_golden_run(
        self,
        instruction: NLInstruction,
        fields: list[str],
        patches: list[str],
        case_structure: CaseStructure,
    ) -> list[ActionStep]:
        """Plan steps from a Golden Procedure RAG match."""
        steps = []
        step_order = 1
        
        for stype_str in instruction.golden_steps:
            try:
                stype = ActionStepType(stype_str)
            except ValueError:
                # Fallback to visualization if unknown string is retrieved
                stype = ActionStepType.LINE_CHART
                
            steps.append(ActionStep(
                step_id=f"gld_{step_order}",
                step_type=stype,
                description=f"Golden workflow step: {stype_str}",
                order=step_order,
                fields=fields,
                patches=patches,
                expected_output_type="chart" if "plot" in stype_str or "chart" in stype_str else "text",
                explanation_required=True
            ))
            step_order += 1
            
        if not steps:
            # Fallback if empty
            return self._plan_visualization(instruction, fields, patches, case_structure)

        return steps

    def _infer_chart_type(
        self,
        hint: Optional[str],
        field: str,
        case_structure: CaseStructure,
    ) -> ActionStepType:
        """Infer the best chart type based on hint, field, and case structure."""
        if hint:
            type_map = {
                "contour": ActionStepType.CONTOUR_PLOT,
                "line": ActionStepType.LINE_CHART,
                "bar": ActionStepType.BAR_CHART,
                "vector": ActionStepType.VECTOR_PLOT,
                "streamline": ActionStepType.STREAMLINES,
                "scatter": ActionStepType.SCATTER_PLOT,
                "histogram": ActionStepType.HISTOGRAM,
                "table": ActionStepType.TABLE,
                "residual": ActionStepType.RESIDUAL_PLOT,
            }
            if hint in type_map:
                return type_map[hint]

        # Smart defaults based on field type
        field_info = next(
            (f for f in case_structure.fields if f.name == field), None
        )
        if field_info:
            if field_info.field_type == "vector":
                return ActionStepType.VECTOR_PLOT
            elif field_info.field_type == "scalar":
                return ActionStepType.CONTOUR_PLOT

        return ActionStepType.LINE_CHART
