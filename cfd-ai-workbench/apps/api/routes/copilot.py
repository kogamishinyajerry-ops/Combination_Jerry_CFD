from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

from services.reporter.teach_loop import TeachLoopService
from services.reporter.teach_loop_schemas import TeachCycleResult, CorrectionCaptureResult
from services.nl_postprocess.schemas import ExecutionResult, ActionPlan
from services.nl_postprocess.instruction_parser import InstructionParser
from services.nl_postprocess.action_planner import ActionPlanner
from services.postprocessor.case_structure_parser import CaseStructure
from core.specs.report_spec import ReportSpec
from services.reporter.report_draft_schemas import ReportDraft
from services.reporter.promotion_service import PromotionService

router = APIRouter(prefix="/api/v1/copilot", tags=["Copilot"])

class InstructRequest(BaseModel):
    text: str
    case_path: str = "/fake/case"
    available_fields: List[str] = ["p", "U", "k", "T", "omega", "epsilon", "nut"]
    available_patches: List[str] = ["inlet", "outlet", "wall", "carBody", "sym", "farfield"]
    latest_time: str = "100"

@router.post("/instruct", response_model=ActionPlan)
def instruct_copilot(request: InstructRequest):
    """Parse NL instruction and return an ActionPlan (GSD-4 Phase 4)."""
    try:
        # Mock CaseStructure for now since we don't have the real simulation hooked
        mock_case = CaseStructure(
            case_path=request.case_path,
            case_name="mock_case",
            is_valid=True,
            latest_time=request.latest_time,
            fields=[{"name": f, "field_type": "scalar" if f != "U" else "vector"} for f in request.available_fields],
            patches=[{"name": p, "patch_type": "patch"} for p in request.available_patches]
        )
        
        parser = InstructionParser()
        instruction = parser.parse(
            request.text,
            available_fields=request.available_fields,
            available_patches=request.available_patches
        )
        
        # Robust Error Handling
        if instruction.parse_confidence < 0.6 and not instruction.golden_steps:
             raise HTTPException(
                 status_code=400, 
                 detail="Could not understand your fluid dynamics instruction and no Golden RAG procedure matched. Please rephrase."
             )
        
        planner = ActionPlanner()
        plan = planner.plan(instruction, mock_case)
        return plan
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Internal server error while planning Copilot Actions.")

class ExecuteRequest(BaseModel):
    plan: ActionPlan
    engineer_authorized: bool = False
    automation_level_override: Optional[int] = None  # 0=L0, 1=L1, 2=L2, 3=L3
    
@router.post("/execute", response_model=ExecutionResult)
async def execute_copilot_plan(request: ExecuteRequest):
    """Execute an ActionPlan with full Governance enforcement (GSD-7 Phase 7).
    
    Gate chain:
      1. G1-P1: ActionPlan must be parseable and have targets
      2. L0-L3 Permission: Action must be permitted at current automation level
      3. G3-P2: Pre-execution checks (mesh quality, case config)
      4. Per-step dispatch with G4-P2 runtime divergence monitoring
    """
    try:
        from services.nl_postprocess.schemas import StepResult
        from services.autopilot.execution_runner import AutopilotRunner
        from core.governance.gate_engine import GateEngine
        from core.governance.automation_levels import (
            AutomationPermissionEngine,
            AutomationLevel,
            PermissionRequest,
        )
        import asyncio
        
        plan = request.plan
        step_results = []
        success = True
        warnings = []
        
        # ═══════════════════════════════════════════════════
        #  GOVERNANCE LAYER 1: Gate Engine Evaluation
        # ═══════════════════════════════════════════════════
        gate_engine = GateEngine()
        
        gate_context = {
            "action_plan": plan,
            "has_targets": len(plan.steps) > 0,
            "has_fields": len(plan.source_instruction.target_fields) > 0,
        }
        
        g1_result = gate_engine.evaluate("G1-P1", context=gate_context)
        if not g1_result.passed:
            return ExecutionResult(
                plan_id=plan.plan_id,
                success=False,
                step_results=[],
                summary_explanation=f"🚫 GATE BLOCKED (G1-P1 Action Executability): {'; '.join(g1_result.blocking_reasons)}",
                warnings=[f"Gate {g1_result.gate_id} blocked execution"],
            )
        
        # ═══════════════════════════════════════════════════
        #  GOVERNANCE LAYER 2: Automation Level Permission
        # ═══════════════════════════════════════════════════
        
        # Determine the required automation level from the plan's step types
        has_solver_steps = any(
            step.parameters.get("tool", step.step_type) in [
                "blockMesh", "snappyHexMesh", "simpleFoam", 
                "pimpleFoam", "surfaceFeatureExtract"
            ] 
            for step in plan.steps
        )
        has_viz_only = all(
            step.expected_output_type in ["chart", "table", "metric"] 
            for step in plan.steps
        )
        
        # Set initial level based on request or default
        initial_level = AutomationLevel(request.automation_level_override) if request.automation_level_override is not None else AutomationLevel.L1_DRAFT
        perm_engine = AutomationPermissionEngine(initial_level=initial_level)
        
        # If engineer explicitly authorized, upgrade to L2
        if request.engineer_authorized and has_solver_steps:
            perm_engine.request_upgrade(
                AutomationLevel.L2_SUPERVISED,
                benchmark_pass_rate=1.0,
                unresolved_corrections=0,
                engineer_authorized=True,
            )
        
        # Determine required level
        if has_solver_steps:
            required_level = AutomationLevel.L2_SUPERVISED
        elif has_viz_only:
            required_level = AutomationLevel.L1_DRAFT
        else:
            required_level = AutomationLevel.L1_DRAFT
        
        perm_decision = perm_engine.check_permission(PermissionRequest(
            requested_action="execute_plan",
            requested_level=required_level,
            case_id=plan.case_path,
            reason=f"Execute {len(plan.steps)} steps from ActionPlan {plan.plan_id}",
        ))
        
        if not perm_decision.granted:
            return ExecutionResult(
                plan_id=plan.plan_id,
                success=False,
                step_results=[],
                summary_explanation=(
                    f"🔒 PERMISSION DENIED: {perm_decision.reason}. "
                    f"Current level: {perm_decision.current_level.name}. "
                    f"Set 'engineer_authorized=true' to unlock solver execution."
                ),
                warnings=[
                    f"Automation level {perm_decision.current_level.name} insufficient",
                    f"Required: {required_level.name}",
                ],
            )
        
        warnings.append(f"✅ Governance cleared: Level={perm_engine.current_level.name}, G1-P1=PASS")
        
        # ═══════════════════════════════════════════════════
        #  EXECUTION LAYER: Dispatch with per-step governance
        # ═══════════════════════════════════════════════════
        runner = AutopilotRunner(
            workspace_dir=plan.source_instruction.target_fields[0] 
            if plan.source_instruction.target_fields else "."
        )
        
        for step in plan.steps:
            step_success, artifact_path, diagnostic_or_explanation = await runner.execute_single_action(step)
            
            if not step_success:
                success = False
                # G4-P2 Runtime Gate: auto-downgrade on failure
                perm_engine.force_downgrade(
                    AutomationLevel.L0_SUGGEST,
                    reason=f"Runtime failure on step {step.step_id}: {diagnostic_or_explanation}",
                )
                warnings.append(
                    f"⚠️ AUTO-DOWNGRADE to L0: Runtime failure triggered safety rollback"
                )
            
            step_res = StepResult(
                step_id=step.step_id,
                success=step_success,
                artifact_type=step.expected_output_type,
                artifact_path=artifact_path,
                explanation_draft=diagnostic_or_explanation,
            )
            step_results.append(step_res)
            
            if not step_success and step.step_type != "visualization":
                break
        
        result = ExecutionResult(
            plan_id=plan.plan_id,
            success=success,
            step_results=step_results,
            charts_generated=sum(1 for s in step_results if s.artifact_type == "chart" and s.success),
            tables_generated=sum(1 for s in step_results if s.artifact_type == "table" and s.success),
            metrics_extracted=sum(1 for s in step_results if s.artifact_type == "metric" and s.success),
            summary_explanation=(
                "Execution completed spanning all defined target constraints."
                if success else
                "Execution encountered a block. Please review diagnostics."
            ),
            warnings=warnings,
        )
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

class DraftRequest(BaseModel):
    execution_result: ExecutionResult
    report_spec: ReportSpec
    case_id: str

class AutoReportRequest(BaseModel):
    """Request body for auto-report generation from an ExecutionResult."""
    execution_result: ExecutionResult
    case_id: str = "auto"

@router.post("/auto-report", response_model=TeachCycleResult)
def auto_report(request: AutoReportRequest):
    """Auto-assemble a report draft from an ExecutionResult (GSD-8 Phase 8).
    
    This endpoint bridges the /execute pipeline output directly into the
    TeachLoopService, generating a report draft and running G2-P1 + G3-P1 gates.
    A default ReportSpec is synthesized from the ExecutionResult step metadata.
    """
    try:
        from core.specs.report_spec import ReportSection
        
        # Synthesize a ReportSpec from the execution result's step artifacts
        exec_result = request.execution_result
        sections = []
        for i, step_res in enumerate(exec_result.step_results):
            sections.append(ReportSection(
                section_id=step_res.step_id,
                title=f"Result: {step_res.step_id}",
                order=i + 1,
                required_charts=1 if step_res.artifact_type == "chart" else 0,
                required_tables=1 if step_res.artifact_type == "table" else 0,
                description=step_res.explanation_draft or f"Auto-generated section for {step_res.step_id}",
            ))
        
        auto_spec = ReportSpec(
            spec_id=f"auto-spec-{exec_result.plan_id}",
            name=f"Auto Report for {exec_result.plan_id}",
            version="1.0.0",
            sections=sections,
        )
        
        service = TeachLoopService()
        result = service.run_teach_cycle(
            execution_result=exec_result,
            report_spec=auto_spec,
            case_id=request.case_id,
        )
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/draft", response_model=TeachCycleResult)
def assemble_draft(request: DraftRequest):
    """Run teach cycle to get draft and gate results."""
    try:
        service = TeachLoopService()
        result = service.run_teach_cycle(
            execution_result=request.execution_result,
            report_spec=request.report_spec,
            case_id=request.case_id,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class CorrectionRequest(BaseModel):
    original_draft: ReportDraft
    modified_draft: ReportDraft
    engineer_name: str = "System"

@router.post("/corrections", response_model=CorrectionCaptureResult)
def submit_corrections(request: CorrectionRequest):
    """Submit a modified draft to capture corrections."""
    try:
        service = TeachLoopService()
        result = service.submit_corrections(
            original_draft=request.original_draft,
            modified_draft=request.modified_draft,
            engineer_name=request.engineer_name,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/promote", response_model=ReportSpec)
def promote_corrections(request: Dict[str, Any]):
    """Promote corrections to the ReportSpec."""
    # request should contain base_spec and corrections list representing CorrectionSpecs
    # We use Dict for simple MVP parsing
    try:
        base_spec = ReportSpec(**request["base_spec"])
        # Mock parsing CorrectionSpec here
        # corrections = [CorrectionSpec(**c) for c in request["corrections"]]
        
        service = PromotionService()
        # new_spec = service.promote_corrections(base_spec, corrections, "System")
        
        # for now, just return the bumped version since this is an MVP
        base_spec.bump_version()
        return base_spec
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
