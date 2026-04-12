"""
Action Executor — Dispatches ActionPlan steps to the Visualization Engine.

Orchestrates the execution of each ActionStep, collects results,
and produces the final ExecutionResult with artifact paths and
explanation drafts.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from .schemas import (
    ActionPlan,
    ActionStep,
    ActionStepType,
    ExecutionResult,
    StepResult,
)

logger = logging.getLogger(__name__)


class ActionExecutor:
    """
    Executes action plans by dispatching to the visualization engine.

    Usage:
        executor = ActionExecutor(vis_engine=vis_engine)
        result = executor.execute(plan, output_dir="/path/to/output")
    """

    def __init__(self, vis_engine=None) -> None:
        self._vis_engine = vis_engine

    def execute(
        self,
        plan: ActionPlan,
        *,
        output_dir: Optional[str] = None,
    ) -> ExecutionResult:
        """
        Execute an action plan.

        Args:
            plan: Action plan to execute
            output_dir: Where to write output artifacts

        Returns:
            ExecutionResult with all step results
        """
        output_path = Path(output_dir) if output_dir else Path("./workspace/output")
        output_path.mkdir(parents=True, exist_ok=True)

        result = ExecutionResult(plan_id=plan.plan_id, success=True)

        for step in sorted(plan.steps, key=lambda s: s.order):
            step_result = self._execute_step(step, plan, output_path)
            result.step_results.append(step_result)

            if step_result.success:
                if step_result.artifact_type == "chart":
                    result.charts_generated += 1
                elif step_result.artifact_type == "table":
                    result.tables_generated += 1
                elif step_result.artifact_type == "metric":
                    result.metrics_extracted += 1
                if step_result.explanation_draft:
                    result.explanations_generated += 1
            else:
                result.warnings.append(
                    f"Step {step.step_id} failed: {step_result.error_message}"
                )

        # Overall success: at least one step succeeded
        result.success = any(sr.success for sr in result.step_results)

        # Generate summary explanation
        if result.success:
            result.summary_explanation = self._generate_summary(result, plan)

        logger.info(
            f"Executed plan {plan.plan_id}: "
            f"{result.charts_generated} charts, "
            f"{result.tables_generated} tables, "
            f"{result.metrics_extracted} metrics"
        )
        return result

    def _execute_step(
        self,
        step: ActionStep,
        plan: ActionPlan,
        output_path: Path,
    ) -> StepResult:
        """Execute a single action step."""

        try:
            if self._vis_engine is None:
                return self._execute_stub(step, plan, output_path)

            # Dispatch to visualization engine based on step type
            dispatch = {
                ActionStepType.LINE_CHART: self._vis_engine.generate_line_chart,
                ActionStepType.BAR_CHART: self._vis_engine.generate_bar_chart,
                ActionStepType.CONTOUR_PLOT: self._vis_engine.generate_contour_plot,
                ActionStepType.TABLE: self._vis_engine.generate_table,
                ActionStepType.RESIDUAL_PLOT: self._vis_engine.generate_residual_plot,
                ActionStepType.FIELD_STATS: self._vis_engine.generate_field_stats,
                ActionStepType.HISTOGRAM: self._vis_engine.generate_histogram,
                ActionStepType.SCATTER_PLOT: self._vis_engine.generate_scatter_plot,
                ActionStepType.PROFILE_PLOT: self._vis_engine.generate_profile_plot,
            }

            handler = dispatch.get(step.step_type)
            if handler:
                return handler(
                    step=step,
                    case_path=plan.case_path,
                    time_step=plan.time_step,
                    output_path=output_path,
                )
            elif step.step_type == ActionStepType.EXPLANATION:
                return self._generate_explanation_step(step, plan, output_path)
            else:
                return StepResult(
                    step_id=step.step_id,
                    success=False,
                    error_message=f"No handler for step type: {step.step_type.value}",
                )

        except Exception as e:
            logger.error(f"Step {step.step_id} execution failed: {e}")
            return StepResult(
                step_id=step.step_id,
                success=False,
                error_message=str(e),
            )

    def _execute_stub(
        self,
        step: ActionStep,
        plan: ActionPlan,
        output_path: Path,
    ) -> StepResult:
        """Stub execution for testing without visualization engine."""
        logger.debug(f"Stub execution for step {step.step_id}: {step.description}")

        artifact_type = "chart"
        if step.step_type == ActionStepType.TABLE:
            artifact_type = "table"
        elif step.step_type in (ActionStepType.METRIC_EXTRACT, ActionStepType.FIELD_STATS):
            artifact_type = "metric"
        elif step.step_type == ActionStepType.EXPLANATION:
            artifact_type = "text"

        explanation = None
        if step.explanation_required:
            explanation = (
                f"[Auto-draft] {step.description}. "
                f"Fields: {step.fields}, Patches: {step.patches}. "
                f"This explanation needs engineer review."
            )

        return StepResult(
            step_id=step.step_id,
            success=True,
            artifact_type=artifact_type,
            data={
                "step_type": step.step_type.value,
                "fields": step.fields,
                "patches": step.patches,
                "stub": True,
            },
            explanation_draft=explanation,
        )

    def _generate_explanation_step(
        self,
        step: ActionStep,
        plan: ActionPlan,
        output_path: Path,
    ) -> StepResult:
        """Generate an explanation for previous step results."""
        explanation = (
            f"[Auto-draft] Analysis of {', '.join(step.fields or ['results'])}. "
            f"This is an auto-generated explanation that should be reviewed "
            f"and corrected by the engineer."
        )

        return StepResult(
            step_id=step.step_id,
            success=True,
            artifact_type="text",
            explanation_draft=explanation,
        )

    def _generate_summary(
        self,
        result: ExecutionResult,
        plan: ActionPlan,
    ) -> str:
        """Generate a summary explanation of all results."""
        parts = [
            f"Executed {plan.total_steps} steps for: "
            f"\"{plan.source_instruction.raw_text}\"",
            f"Generated: {result.charts_generated} charts, "
            f"{result.tables_generated} tables, "
            f"{result.metrics_extracted} metrics.",
        ]

        if result.warnings:
            parts.append(f"Warnings: {len(result.warnings)}")

        return " ".join(parts)
