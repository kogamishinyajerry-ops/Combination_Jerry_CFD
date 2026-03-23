"""
Tests for the GeometryHealerService.
"""

import pytest
from pathlib import Path
from datetime import datetime

from services.geometry_healer.service import GeometryHealerService
from services.geometry_healer.config import GeometryHealerConfig
from services.geometry_healer.schemas import (
    HealingActionType,
    GeometryStability,
)
from services.cad_quality_gate.schemas import (
    IssueSeverity,
    IssueType,
    QualityIssue,
    QualityReport,
    QualitySummary,
)


@pytest.fixture
def healer_service():
    """Create a healer service instance."""
    config = GeometryHealerConfig()
    return GeometryHealerService(config=config)


@pytest.fixture
def sample_quality_report():
    """Create a sample quality report."""
    return QualityReport(
        case_id=1,
        input_file_name="cad.step",
        analyzed_at=datetime.now(),
        detectors_run=["fixture"],
        detector_results={},
        issues=[
            QualityIssue(
                issue_id="issue-1",
                issue_type="duplicate_shape",
                severity=IssueSeverity.WARNING,
                message="Duplicate solid detected",
                detector_name="fixture",
            ),
            QualityIssue(
                issue_id="issue-2",
                issue_type=IssueType.OPEN_EDGE,
                severity=IssueSeverity.INFO,
                message="Some faces not sewn",
                detector_name="fixture",
            ),
        ],
        summary=QualitySummary(total_issues=2, readiness=True),
        gate_passed=True,
        gate_decision_reason="fixture",
    )


class TestGeometryHealerService:
    """Tests for GeometryHealerService."""

    def test_create_action_plan_with_quality_report(self, healer_service, sample_quality_report):
        """Test action plan creation from quality report."""
        plan = healer_service._create_action_plan(sample_quality_report)

        # Should include remove_duplicates for duplicate_shape issue
        assert HealingActionType.REMOVE_DUPLICATES in plan

        # Should include sew_faces for loose_faces issue
        assert HealingActionType.SEW_FACES in plan

        # Should always end with residual recheck
        assert plan[-1] == HealingActionType.RESIDUAL_RECHECK

    def test_create_action_plan_without_quality_report(self, healer_service):
        """Test default action plan when no quality report provided."""
        plan = healer_service._create_action_plan(None)

        # Should have default conservative actions
        assert len(plan) >= 3
        assert HealingActionType.HEAL_SHAPES in plan
        assert HealingActionType.SEW_FACES in plan
        assert plan[-1] == HealingActionType.RESIDUAL_RECHECK

    def test_assess_readiness_with_successful_recheck(self, healer_service):
        """Test readiness assessment with successful recheck."""
        from services.geometry_healer.schemas import HealingActionRecord

        # Create mock action records with successful recheck
        action_records = [
            HealingActionRecord(
                action_type=HealingActionType.HEAL_SHAPES,
                success=True,
                message="Shapes healed",
                affected_entities_count=2,
            ),
            HealingActionRecord(
                action_type=HealingActionType.RESIDUAL_RECHECK,
                success=True,
                message="Geometry ready",
                after_metrics={"is_ready": True, "blocking_failures": []},
            ),
        ]

        is_ready, blocking = healer_service._assess_readiness(None, action_records)

        assert is_ready is True
        assert len(blocking) == 0

    def test_assess_readiness_with_failures(self, healer_service):
        """Test readiness assessment with failures."""
        from services.geometry_healer.schemas import HealingActionRecord

        # Create mock action records with failures
        action_records = [
            HealingActionRecord(
                action_type=HealingActionType.HEAL_SHAPES,
                success=False,
                message="Healing failed",
                error_details="Critical error",
            ),
        ]

        is_ready, blocking = healer_service._assess_readiness(None, action_records)

        assert is_ready is False
        assert len(blocking) > 0

    def test_create_summary_stable(self, healer_service):
        """Test summary creation for stable geometry."""
        from services.geometry_healer.schemas import HealingActionRecord

        action_records = [
            HealingActionRecord(
                action_type=HealingActionType.HEAL_SHAPES,
                success=True,
                message="No issues found",
                affected_entities_count=0,
            ),
        ]

        summary = healer_service._create_summary(
            action_records, readiness=True, blocking_failures=[]
        )

        assert summary.actions_run == 1
        assert summary.success_count == 1
        assert summary.failed_count == 0
        assert summary.geometry_stability == GeometryStability.STABLE
        assert summary.residual_readiness is True

    def test_create_summary_improved(self, healer_service):
        """Test summary creation for improved geometry."""
        from services.geometry_healer.schemas import HealingActionRecord

        action_records = [
            HealingActionRecord(
                action_type=HealingActionType.REMOVE_DUPLICATES,
                success=True,
                message="Removed 2 duplicates",
                affected_entities_count=2,
            ),
        ]

        summary = healer_service._create_summary(
            action_records, readiness=True, blocking_failures=[]
        )

        assert summary.geometry_stability == GeometryStability.IMPROVED
        assert summary.issues_resolved == 2

    def test_action_registry_has_all_actions(self, healer_service):
        """Test that all action types are registered."""
        from services.geometry_healer.schemas import HealingActionType

        for action_type in HealingActionType:
            action = healer_service.registry.get_action(action_type)
            # RESIDUAL_RECHECK is a meta-action and may not be in registry
            if action_type != HealingActionType.RESIDUAL_RECHECK:
                assert action is not None, f"Action {action_type.value} not registered"


@pytest.mark.integration
class TestGeometryHealerIntegration:
    """Integration tests for geometry healing (requires OpenCASCADE)."""

    @pytest.fixture
    def sample_step_file(self, tmp_path):
        """Create a minimal STEP file for testing."""
        # For now, skip if we can't create a real file
        # In real tests, you'd provide a fixture CAD file
        pytest.skip("Requires sample STEP file")

    def test_heal_geometry_workflow(self, healer_service, sample_step_file, sample_quality_report):
        """Test complete healing workflow."""
        report = healer_service.heal_geometry(
            case_id=1,
            cad_geometry_path=str(sample_step_file),
            quality_report=sample_quality_report,
            output_dir=str(sample_step_file.parent / "healed"),
        )

        assert report.case_id == 1
        assert len(report.actions) > 0
        assert report.summary is not None
        assert Path(report.output_geometry_path).exists()
