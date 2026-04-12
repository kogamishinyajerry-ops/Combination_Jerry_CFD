"""
Copilot API Routes — REST endpoints for the Phase 1 Copilot.

Endpoints:
    POST /instruct          — NL instruction → parse + execute → charts/tables
    GET  /case/structure     — Parse OpenFOAM case → fields/patches/solver info
    POST /teach-cycle        — Assemble draft + run G2/G3 gates
    POST /corrections        — Submit engineer modifications → CorrectionSpec
    GET  /gates              — Get gate evaluation history
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from .schemas import (
    CaseStructureResponse,
    CorrectionItem,
    CorrectionResponse,
    CorrectionSubmitRequest,
    DraftSectionItem,
    GateResultItem,
    GateStatusResponse,
    InstructRequest,
    InstructResponse,
    PromotionItem,
    StepResultItem,
    TeachCycleRequest,
    TeachCycleResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/copilot", tags=["copilot"])

# ═══════════════════════════════════════════════════════════════
#  In-memory session store (single-process MVP)
# ═══════════════════════════════════════════════════════════════

_execution_store: dict = {}  # execution_id → ExecutionResult
_draft_store: dict = {}      # draft_id → ReportDraft
_case_structure_cache: dict = {}  # case_path → CaseStructure


# ═══════════════════════════════════════════════════════════════
#  Lazy service initialization (avoid import-time DB issues)
# ═══════════════════════════════════════════════════════════════

_services_initialized = False
_case_parser = None
_instruction_parser = None
_action_planner = None
_action_executor = None
_gate_engine = None
_teach_loop = None


def _init_services():
    """Lazily initialize services on first request."""
    global _services_initialized, _case_parser, _instruction_parser
    global _action_planner, _action_executor, _gate_engine, _teach_loop

    if _services_initialized:
        return

    from services.postprocessor.case_structure_parser import CaseStructureParser
    from services.nl_postprocess.llm_parser import LLMParser
    from services.nl_postprocess.action_planner import ActionPlanner
    from services.nl_postprocess.action_executor import ActionExecutor
    from services.visualization_engine.service import VisualizationEngine
    from core.governance.gate_engine import GateEngine

    _case_parser = CaseStructureParser()
    _instruction_parser = LLMParser()
    _action_planner = ActionPlanner()

    vis_engine = VisualizationEngine()
    _action_executor = ActionExecutor(vis_engine=vis_engine)
    _gate_engine = GateEngine()

    # TeachLoopService import may have heavier deps — try it
    try:
        from services.reporter.teach_loop import TeachLoopService
        _teach_loop = TeachLoopService(gate_engine=_gate_engine)
    except ImportError:
        logger.warning("TeachLoopService not available; teach-cycle endpoint disabled")
        _teach_loop = None

    _services_initialized = True
    logger.info("Copilot services initialized")


# ═══════════════════════════════════════════════════════════════
#  Endpoint 1: GET /case/structure
# ═══════════════════════════════════════════════════════════════

@router.get("/case/structure", response_model=CaseStructureResponse)
async def get_case_structure(case_path: str = Query(..., description="Path to OpenFOAM case")):
    """Parse an OpenFOAM case directory and return its structure."""
    _init_services()

    if case_path in _case_structure_cache:
        structure = _case_structure_cache[case_path]
    else:
        if not Path(case_path).exists():
            raise HTTPException(status_code=404, detail=f"Case path not found: {case_path}")

        structure = _case_parser.parse(case_path)
        _case_structure_cache[case_path] = structure

    return CaseStructureResponse(
        case_path=case_path,
        is_valid=structure.is_valid,
        fields=structure.get_field_names(),
        patches=structure.get_patch_names(),
        time_steps=structure.time_steps,
        latest_time=structure.latest_time,
        solver_name=structure.solver_info.solver_name if structure.solver_info else None,
        turbulence_model=structure.solver_info.turbulence_model if structure.solver_info else None,
        validation_errors=structure.validation_errors,
    )


# ═══════════════════════════════════════════════════════════════
#  Endpoint 2: POST /instruct
# ═══════════════════════════════════════════════════════════════

@router.post("/instruct", response_model=InstructResponse)
async def instruct(request: InstructRequest):
    """Process a natural language instruction against a case."""
    _init_services()

    case_path = request.case_path
    if not Path(case_path).exists():
        raise HTTPException(status_code=404, detail=f"Case path not found: {case_path}")

    # 1. Parse case structure
    if case_path not in _case_structure_cache:
        _case_structure_cache[case_path] = _case_parser.parse(case_path)
    structure = _case_structure_cache[case_path]

    if not structure.is_valid:
        return InstructResponse(
            success=False,
            execution_id="",
            warnings=[f"Invalid case: {', '.join(structure.validation_errors)}"],
        )

    # 2. Parse NL instruction
    instruction = _instruction_parser.parse(
        request.text,
        available_fields=structure.get_field_names(),
        available_patches=structure.get_patch_names(),
    )

    # 3. Plan actions
    plan = _action_planner.plan(instruction, structure, case_path=case_path)

    # 4. Execute plan
    output_dir = Path(case_path) / "copilot_output"
    output_dir.mkdir(exist_ok=True)

    result = _action_executor.execute(plan, output_dir=str(output_dir))

    # 5. Store result for teach-cycle reference
    execution_id = str(uuid.uuid4())[:8]
    _execution_store[execution_id] = result

    # 6. Build response
    step_items = []
    for sr in result.step_results:
        step_items.append(StepResultItem(
            step_id=sr.step_id,
            step_type=sr.artifact_type or "unknown",
            description=sr.step_id,
            success=sr.success,
            artifact_type=sr.artifact_type,
            artifact_path=sr.artifact_path,
            data=sr.data,
            explanation_draft=sr.explanation_draft,
        ))

    return InstructResponse(
        success=result.success,
        execution_id=execution_id,
        parsed_intent=instruction.intent,
        parsed_fields=instruction.target_fields,
        parsed_patches=instruction.target_patches,
        chart_type_hint=instruction.chart_type_hint,
        parse_confidence=instruction.parse_confidence,
        charts_generated=result.charts_generated,
        tables_generated=result.tables_generated,
        metrics_extracted=result.metrics_extracted,
        explanations_generated=result.explanations_generated,
        step_results=step_items,
        summary_explanation=result.summary_explanation or "",
        warnings=result.warnings,
    )


# ═══════════════════════════════════════════════════════════════
#  Endpoint 3: POST /teach-cycle
# ═══════════════════════════════════════════════════════════════

@router.post("/teach-cycle", response_model=TeachCycleResponse)
async def teach_cycle(request: TeachCycleRequest):
    """Assemble a report draft from execution results and run quality gates."""
    _init_services()

    if _teach_loop is None:
        raise HTTPException(status_code=503, detail="TeachLoopService not available")

    execution_result = _execution_store.get(request.execution_result_id)
    if execution_result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Execution result '{request.execution_result_id}' not found",
        )

    # Use default ReportSpec if none specified
    from core.specs.report_spec import ReportSpec, ReportSection, ReportSectionType
    report_spec = ReportSpec(
        report_name="Default CFD Report",
        sections=[
            ReportSection(
                section_id="convergence",
                section_type=ReportSectionType.CONVERGENCE,
                title="Convergence Analysis",
                order=1,
            ),
            ReportSection(
                section_id="key_results",
                section_type=ReportSectionType.KEY_RESULTS,
                title="Key Results",
                order=2,
            ),
            ReportSection(
                section_id="conclusions",
                section_type=ReportSectionType.CONCLUSIONS,
                title="Conclusions",
                order=3,
            ),
        ],
    )

    cycle_result = _teach_loop.run_teach_cycle(
        execution_result=execution_result,
        report_spec=report_spec,
        case_id=request.case_id,
    )

    draft = cycle_result.draft
    _draft_store[draft.draft_id] = draft

    # Build response
    gate_items = [
        GateResultItem(
            gate_id=gr.gate_id,
            gate_name=gr.gate_name,
            passed=gr.passed,
            checks_passed=gr.checks_passed,
            checks_failed=gr.checks_failed,
            blocking_reasons=gr.blocking_reasons,
        )
        for gr in cycle_result.gate_results
    ]

    section_items = [
        DraftSectionItem(
            section_id=s.section_id,
            title=s.title,
            section_type=s.section_type,
            order=s.order,
            explanation_text=s.explanation_text,
            charts_count=len(s.charts),
            tables_count=len(s.tables),
            complete=s.complete,
        )
        for s in draft.sections
    ]

    return TeachCycleResponse(
        draft_id=draft.draft_id,
        all_gates_passed=cycle_result.all_gates_passed,
        gate_results=gate_items,
        draft_sections=section_items,
        warnings=cycle_result.warnings,
        total_charts=draft.total_charts,
        total_tables=draft.total_tables,
        chart_completeness=draft.chart_completeness_ratio,
        table_completeness=draft.table_completeness_ratio,
    )


# ═══════════════════════════════════════════════════════════════
#  Endpoint 4: POST /corrections
# ═══════════════════════════════════════════════════════════════

@router.post("/corrections", response_model=CorrectionResponse)
async def submit_corrections(request: CorrectionSubmitRequest):
    """Submit engineer modifications and capture corrections."""
    _init_services()

    original_draft = _draft_store.get(request.draft_id)
    if original_draft is None:
        raise HTTPException(
            status_code=404,
            detail=f"Draft '{request.draft_id}' not found",
        )

    if _teach_loop is None:
        raise HTTPException(status_code=503, detail="TeachLoopService not available")

    # Apply modifications to create a modified draft
    import copy
    modified_draft = copy.deepcopy(original_draft)

    for mod in request.modifications:
        section = modified_draft.get_section(mod.section_id)
        if section and hasattr(section, mod.field):
            setattr(section, mod.field, mod.new_value)

    # Run correction capture
    capture_result = _teach_loop.submit_corrections(
        original_draft=original_draft,
        modified_draft=modified_draft,
        engineer_name=request.engineer_name,
        default_rationale=request.rationale,
    )

    # Store updated draft
    _draft_store[modified_draft.draft_id] = modified_draft

    correction_items = [
        CorrectionItem(
            correction_id=c.spec_id,
            correction_type=c.correction_type.value,
            error_description=c.error_description,
            scope=c.scope.value,
            impact=c.impact.value,
            has_rationale="pending_rationale" not in c.tags,
        )
        for c in capture_result.corrections
    ]

    promotion_items = [
        PromotionItem(
            correction_id=p.correction_id,
            correction_type=p.correction_type,
            scope=p.scope,
            description=p.description,
            rationale=p.promotion_rationale,
        )
        for p in capture_result.promotion_candidates
    ]

    return CorrectionResponse(
        total_corrections=capture_result.total_corrections,
        corrections=correction_items,
        pending_rationale_count=capture_result.pending_rationale_count,
        promotion_candidates=promotion_items,
        gate_passed=capture_result.gate_result.passed if capture_result.gate_result else False,
        warnings=capture_result.warnings,
    )


# ═══════════════════════════════════════════════════════════════
#  Endpoint 5: GET /gates
# ═══════════════════════════════════════════════════════════════

@router.get("/gates", response_model=GateStatusResponse)
async def get_gate_status(gate_id: Optional[str] = Query(default=None)):
    """Get gate evaluation history."""
    _init_services()

    history = _gate_engine.get_history(gate_id)

    gate_items = [
        GateResultItem(
            gate_id=r.gate_id,
            gate_name=r.gate_name,
            passed=r.passed,
            checks_passed=r.checks_passed,
            checks_failed=r.checks_failed,
            blocking_reasons=r.blocking_reasons,
        )
        for r in history
    ]

    return GateStatusResponse(
        gates=gate_items,
        total_evaluated=len(gate_items),
        total_passed=sum(1 for g in gate_items if g.passed),
        total_failed=sum(1 for g in gate_items if not g.passed),
    )
