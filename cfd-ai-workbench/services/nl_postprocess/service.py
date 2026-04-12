"""
NL Postprocess Service — Main entry point.

Ties together InstructionParser, ActionPlanner, and ActionExecutor
into a single high-level API for the Phase 1 Copilot.

Usage:
    service = NLPostprocessService()
    result = service.process_instruction(
        "给我 inlet/outlet 压力对比",
        case_path="/path/to/openfoam/case",
    )
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from services.postprocessor.case_structure_parser import (
    CaseStructure,
    CaseStructureParser,
)

from .action_executor import ActionExecutor
from .action_planner import ActionPlanner
from .instruction_parser import InstructionParser
from .schemas import ActionPlan, ExecutionResult, NLInstruction

logger = logging.getLogger(__name__)


class NLPostprocessService:
    """
    Top-level service for natural language postprocessing.

    Orchestrates the full pipeline:
    1. Parse NL instruction → NLInstruction
    2. Parse case structure → CaseStructure
    3. Plan actions → ActionPlan
    4. Execute plan → ExecutionResult

    Usage:
        service = NLPostprocessService()
        result = service.process_instruction(
            "给我 inlet/outlet 压力对比",
            case_path="/path/to/openfoam/case",
        )
    """

    def __init__(
        self,
        *,
        use_llm: bool = False,
        llm_client: object = None,
        vis_engine: object = None,
    ) -> None:
        self._parser = InstructionParser(use_llm=use_llm, llm_client=llm_client)
        self._planner = ActionPlanner()
        self._executor = ActionExecutor(vis_engine=vis_engine)
        self._case_parser = CaseStructureParser()

    def process_instruction(
        self,
        text: str,
        case_path: str,
        *,
        output_dir: Optional[str] = None,
        case_structure: Optional[CaseStructure] = None,
    ) -> ExecutionResult:
        """
        Full pipeline: NL text → parsed instruction → action plan → execution.

        Args:
            text: Natural language instruction from engineer
            case_path: Path to OpenFOAM case directory
            output_dir: Where to write output artifacts
            case_structure: Pre-parsed case structure (optional, will parse if None)

        Returns:
            ExecutionResult with generated artifacts and explanations
        """
        logger.info(f"Processing instruction: \"{text}\" on {case_path}")

        # Step 1: Parse case structure
        if case_structure is None:
            case_structure = self._case_parser.parse(case_path)
            if not case_structure.is_valid:
                logger.error(f"Invalid case: {case_structure.validation_errors}")
                return ExecutionResult(
                    plan_id="invalid",
                    success=False,
                    warnings=[
                        f"Invalid case directory: {', '.join(case_structure.validation_errors)}"
                    ],
                )

        # Step 2: Parse NL instruction
        instruction = self.parse_instruction(text, case_structure)
        logger.info(
            f"Parsed: intent={instruction.intent}, "
            f"fields={instruction.target_fields}, "
            f"patches={instruction.target_patches}, "
            f"confidence={instruction.parse_confidence:.2f}"
        )

        # Step 3: Plan actions
        plan = self.plan_actions(instruction, case_structure, case_path=case_path)
        logger.info(f"Planned {plan.total_steps} steps")

        # Step 4: Execute
        result = self.execute_plan(plan, output_dir=output_dir)
        logger.info(
            f"Execution complete: {result.charts_generated} charts, "
            f"{result.tables_generated} tables"
        )

        return result

    def parse_instruction(
        self,
        text: str,
        case_structure: CaseStructure,
    ) -> NLInstruction:
        """Parse NL text using case context."""
        return self._parser.parse(
            text,
            available_fields=case_structure.get_field_names(),
            available_patches=case_structure.get_patch_names(),
            available_sections=[s.name for s in case_structure.sections],
        )

    def plan_actions(
        self,
        instruction: NLInstruction,
        case_structure: CaseStructure,
        *,
        case_path: Optional[str] = None,
    ) -> ActionPlan:
        """Plan actions from instruction and case structure."""
        return self._planner.plan(
            instruction, case_structure, case_path=case_path
        )

    def execute_plan(
        self,
        plan: ActionPlan,
        *,
        output_dir: Optional[str] = None,
    ) -> ExecutionResult:
        """Execute an action plan."""
        return self._executor.execute(plan, output_dir=output_dir)
