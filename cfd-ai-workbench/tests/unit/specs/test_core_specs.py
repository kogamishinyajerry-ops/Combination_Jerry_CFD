"""
Unit tests for core/specs — the 7 canonical spec objects.

Tests cover:
- Instantiation with defaults
- Serialization round-trip (model_dump_json → model_validate_json)
- Version bumping and traceability
- Key business methods
"""

import json
from datetime import datetime, timezone

import pytest

from core.specs import (
    # Base
    SpecBase, SpecStatus, SpecScope,
    # TaskSpec
    TaskSpec, TaskType, TaskPriority, TaskDecomposition,
    # ComponentSpec
    ComponentSpec, ComponentType, BoundaryConditionDef,
    MeshStrategyDef, SolverSettingDef,
    # ProcedureSpec
    ProcedureSpec, ProcedureStep, ProcedureCategory, ExecutableTemplate,
    # ReportSpec
    ReportSpec, ReportSection, ReportSectionType,
    ChartRequirement, TableRequirement,
    # EvidenceBundle
    EvidenceBundle, EvidenceItem, EvidenceType, EvidenceSource,
    # CorrectionSpec
    CorrectionSpec, CorrectionType, CorrectionScope,
    CorrectionImpact, RootCause,
    # AnalogySpec
    AnalogySpec, SimilarityDimension, SimilarityScore,
    CandidatePlan, TrialConstraint, AnalogyOutcome,
)


# =========================================================================
# SpecBase
# =========================================================================

class TestSpecBase:
    def test_defaults(self):
        spec = SpecBase()
        assert spec.version == 1
        assert spec.status == SpecStatus.DRAFT
        assert spec.scope == SpecScope.LOCAL
        assert isinstance(spec.spec_id, str)
        assert len(spec.spec_id) > 0
        assert spec.evidence_refs == []
        assert spec.correction_refs == []

    def test_bump_version(self):
        spec = SpecBase()
        assert spec.version == 1
        spec.bump_version(correction_ref="corr_001")
        assert spec.version == 2
        assert "corr_001" in spec.correction_refs

    def test_bind_evidence(self):
        spec = SpecBase()
        spec.bind_evidence("ev_001")
        spec.bind_evidence("ev_001")  # Duplicate
        assert spec.evidence_refs == ["ev_001"]

    def test_bind_benchmark(self):
        spec = SpecBase()
        spec.bind_benchmark("golden_bfs")
        assert "golden_bfs" in spec.benchmark_refs

    def test_serialization_roundtrip(self):
        spec = SpecBase(tags=["test", "unit"], notes="Test note")
        json_str = spec.model_dump_json()
        restored = SpecBase.model_validate_json(json_str)
        assert restored.spec_id == spec.spec_id
        assert restored.tags == ["test", "unit"]
        assert restored.notes == "Test note"


# =========================================================================
# TaskSpec
# =========================================================================

class TestTaskSpec:
    def test_creation(self):
        task = TaskSpec(
            task_name="Pressure comparison",
            task_type=TaskType.POSTPROCESS,
        )
        assert task.task_name == "Pressure comparison"
        assert task.task_type == TaskType.POSTPROCESS
        assert task.automation_level_required == "L0"
        assert not task.authorized

    def test_decomposition(self):
        task = TaskSpec(task_name="Full analysis")
        step = TaskDecomposition(
            step_id="s1",
            step_name="Parse results",
            step_type="postprocess",
            description="Parse OpenFOAM results",
        )
        task.add_step(step)
        assert task.is_fully_decomposed
        assert task.completion_ratio == 0.0
        task.mark_step_complete("s1")
        assert task.completion_ratio == 1.0

    def test_serialization(self):
        task = TaskSpec(task_name="Test task", task_type=TaskType.FULL_PIPELINE)
        json_str = task.model_dump_json()
        restored = TaskSpec.model_validate_json(json_str)
        assert restored.task_name == "Test task"
        assert restored.task_type == TaskType.FULL_PIPELINE


# =========================================================================
# ComponentSpec
# =========================================================================

class TestComponentSpec:
    def test_creation(self):
        comp = ComponentSpec(
            component_name="velocity_inlet",
            component_type=ComponentType.INLET,
            description="Standard velocity inlet",
        )
        assert comp.component_name == "velocity_inlet"
        assert comp.component_type == ComponentType.INLET

    def test_boundary_conditions(self):
        bc = BoundaryConditionDef(
            bc_name="fixedValue_U",
            field="U",
            bc_type="fixedValue",
            value="uniform (10 0 0)",
        )
        comp = ComponentSpec(
            component_name="inlet",
            component_type=ComponentType.INLET,
            boundary_conditions=[bc],
        )
        found = comp.get_bc_for_field("U")
        assert found is not None
        assert found.bc_type == "fixedValue"
        assert comp.get_bc_for_field("T") is None

    def test_serialization(self):
        comp = ComponentSpec(
            component_name="wall",
            component_type=ComponentType.WALL,
            mesh_strategy=MeshStrategyDef(refinement_level=3, y_plus_target=30.0),
        )
        json_str = comp.model_dump_json()
        restored = ComponentSpec.model_validate_json(json_str)
        assert restored.mesh_strategy.y_plus_target == 30.0


# =========================================================================
# ProcedureSpec
# =========================================================================

class TestProcedureSpec:
    def test_creation(self):
        proc = ProcedureSpec(
            procedure_name="Standard external flow",
            category=ProcedureCategory.FULL_WORKFLOW,
        )
        assert proc.procedure_name == "Standard external flow"

    def test_steps(self):
        step1 = ProcedureStep(
            step_id="mesh", step_name="Generate Mesh",
            step_order=1, category=ProcedureCategory.MESHING,
            description="Generate mesh", estimated_duration_minutes=5.0,
        )
        step2 = ProcedureStep(
            step_id="solve", step_name="Run Solver",
            step_order=2, category=ProcedureCategory.SOLVING,
            description="Run solver", estimated_duration_minutes=30.0,
            depends_on_steps=["mesh"],
        )
        proc = ProcedureSpec(
            procedure_name="Test", steps=[step1, step2],
        )
        assert proc.total_estimated_duration == 35.0
        assert proc.get_step_by_id("mesh") is not None
        assert len(proc.get_steps_by_category(ProcedureCategory.MESHING)) == 1


# =========================================================================
# ReportSpec
# =========================================================================

class TestReportSpec:
    def test_creation(self):
        report = ReportSpec(
            report_name="Standard external flow report",
        )
        assert report.report_name == "Standard external flow report"
        assert report.include_executive_summary is True

    def test_sections_and_charts(self):
        chart = ChartRequirement(
            chart_id="c1", chart_type="contour",
            title="Pressure Contour", required=True,
        )
        section = ReportSection(
            section_id="s1",
            section_type=ReportSectionType.KEY_RESULTS,
            title="Key Results", order=1, charts=[chart],
        )
        report = ReportSpec(
            report_name="Test", sections=[section],
        )
        assert report.total_required_charts == 1
        assert len(report.get_all_chart_requirements()) == 1
        assert report.get_section_by_type(ReportSectionType.KEY_RESULTS) is not None


# =========================================================================
# EvidenceBundle
# =========================================================================

class TestEvidenceBundle:
    def test_creation(self):
        bundle = EvidenceBundle(bundle_name="Test evidence")
        assert bundle.bundle_name == "Test evidence"
        assert len(bundle.items) == 0

    def test_add_items(self):
        bundle = EvidenceBundle(bundle_name="Metrics")
        item = EvidenceItem(
            item_id="m1", evidence_type=EvidenceType.METRIC,
            description="Pressure drop", value=150.3,
            confidence=0.95, verified=True,
        )
        bundle.add_item(item)
        assert len(bundle.items) == 1
        assert bundle.min_confidence == 0.95
        assert bundle.all_verified is True

    def test_filters(self):
        bundle = EvidenceBundle(bundle_name="Mixed")
        bundle.add_item(EvidenceItem(
            item_id="m1", evidence_type=EvidenceType.METRIC,
            description="Metric 1",
        ))
        bundle.add_item(EvidenceItem(
            item_id="c1", evidence_type=EvidenceType.CHART,
            description="Chart 1",
        ))
        assert len(bundle.get_items_by_type(EvidenceType.METRIC)) == 1
        assert len(bundle.get_items_by_type(EvidenceType.CHART)) == 1


# =========================================================================
# CorrectionSpec
# =========================================================================

class TestCorrectionSpec:
    def test_creation(self):
        corr = CorrectionSpec(
            correction_type=CorrectionType.BOUNDARY_CONDITION,
            error_description="Wrong inlet BC type",
            human_rationale="Should use fixedValue not zeroGradient for inlet U",
            scope=CorrectionScope.FAMILY,
            impact=CorrectionImpact.SIGNIFICANT,
        )
        assert corr.correction_type == CorrectionType.BOUNDARY_CONDITION
        assert corr.scope == CorrectionScope.FAMILY
        assert not corr.is_resolved

    def test_remediation_flow(self):
        from core.specs.correction_spec import RemediationAction

        corr = CorrectionSpec(
            correction_type=CorrectionType.PARAMETER_VALUE,
            error_description="Wrong relaxation factor",
            human_rationale="Relaxation factor too aggressive",
            scope=CorrectionScope.GLOBAL,
        )
        action = RemediationAction(
            action_type="update_spec",
            target_spec_type="ComponentSpec",
            description="Update relaxation factor to 0.3",
            requires_replay=True,
        )
        corr.add_remediation(action)
        assert corr.requires_replay is True
        assert corr.needs_replay is True
        assert not corr.is_resolved

        # Mark applied
        corr.remediation_actions[0].applied = True
        assert corr.is_resolved

        # Not yet promotable (needs replay)
        assert not corr.should_promote

        # After replay
        corr.replay_passed = True
        assert corr.should_promote


# =========================================================================
# AnalogySpec
# =========================================================================

class TestAnalogySpec:
    def test_creation(self):
        analogy = AnalogySpec(
            unknown_case_description="New pipe elbow case",
        )
        assert analogy.outcome == AnalogyOutcome.PENDING
        assert not analogy.is_high_confidence

    def test_similar_cases(self):
        from core.specs.analogy_spec import SimilarCaseRef

        case_ref = SimilarCaseRef(
            case_id="golden_bfs",
            case_name="Backward-Facing Step",
            overall_similarity=0.75,
            dimension_scores=[
                SimilarityScore(
                    dimension=SimilarityDimension.GEOMETRY,
                    score=0.6, explanation="Similar separation geometry",
                    known_parts=["step height"], unknown_parts=["curvature"],
                ),
                SimilarityScore(
                    dimension=SimilarityDimension.PHYSICS,
                    score=0.9, explanation="Same incompressible flow",
                    known_parts=["Re regime", "separation"],
                ),
            ],
        )
        analogy = AnalogySpec(
            unknown_case_description="Pipe elbow",
            similar_cases=[case_ref],
        )
        assert analogy.is_high_confidence
        best = analogy.get_best_similar_case()
        assert best is not None
        assert best.case_id == "golden_bfs"

    def test_candidate_plans(self):
        plan = CandidatePlan(
            plan_id="plan_a",
            plan_name="Conservative approach",
            description="Use BFS settings with reduced mesh",
            confidence=0.6,
            trial_constraints=TrialConstraint(max_cells=30000, max_iterations=100),
        )
        analogy = AnalogySpec(
            unknown_case_description="Test",
            candidate_plans=[plan],
            selected_plan_id="plan_a",
        )
        selected = analogy.get_selected_plan()
        assert selected is not None
        assert selected.trial_constraints.max_cells == 30000
