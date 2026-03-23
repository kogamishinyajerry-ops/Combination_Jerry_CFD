"""
Regression tests - Artifact schema validation.

These tests verify that artifact JSON schemas remain stable across versions.
Changes to these schemas should be flagged as breaking changes.
"""

import json
import pytest
from pathlib import Path
from typing import Dict, List, Set

# Expected schema fields for each artifact type
ARTIFACT_SCHEMAS = {
    "quality_report": {
        "required": ["report_type", "generated_at", "case_id", "summary", "issues"],
        "summary_fields": ["total_issues", "blocking_issues", "warnings"],
        "issue_fields": ["issue_id", "type", "severity", "description"],
    },
    "healing_report": {
        "required": ["report_type", "generated_at", "case_id", "summary"],
        "summary_fields": ["actions_applied", "actions_successful"],
        "optional": ["remaining_issues"],
    },
    "domain_report": {
        "required": ["report_type", "generated_at", "case_id"],
        "optional": ["boundary_map", "region_map"],
    },
    "mesh_report": {
        "required": ["report_type", "generated_at", "case_id", "cell_count"],
        "optional": ["quality_metrics"],
    },
    "case_plan": {
        "required": ["case_id", "generated_at", "solver", "turbulence_model"],
        "optional": ["boundary_conditions", "initial_conditions"],
    },
    "sanity_report": {
        "required": ["report_type", "generated_at", "case_id", "overall_passed"],
        "optional": ["checks", "risk_flags", "recommendations"],
    },
    "report_manifest": {
        "required": ["generated_at", "case_id", "report_type"],
        "optional": ["sections", "artifacts"],
    },
}


class TestArtifactSchemaStability:
    """Test that artifact schemas remain stable."""

    @pytest.fixture
    def fixtures_dir(self) -> Path:
        """Get fixtures directory."""
        return Path(__file__).parent.parent / "fixtures"

    def test_quality_report_schema(self, fixtures_dir):
        """Test quality report schema stability."""
        report_path = fixtures_dir / "reports" / "quality_report.json"
        if not report_path.exists():
            pytest.skip("quality_report.json fixture not found")

        with open(report_path) as f:
            data = json.load(f)

        schema = ARTIFACT_SCHEMAS["quality_report"]

        # Check required fields
        for field in schema["required"]:
            assert field in data, f"Missing required field: {field}"

        # Check summary fields
        if "summary" in schema:
            for field in schema["summary_fields"]:
                assert field in data.get("summary", {}), f"Missing summary field: {field}"

        # Check issue structure if issues exist
        if "issues" in data:
            issue_schema = schema.get("issue_fields", [])
            for issue in data["issues"]:
                for field in issue_schema:
                    assert field in issue, f"Missing issue field: {field}"

    def test_healing_report_schema(self, fixtures_dir):
        """Test healing report schema stability."""
        report_path = fixtures_dir / "reports" / "healing_report.json"
        if not report_path.exists():
            pytest.skip("healing_report.json fixture not found")

        with open(report_path) as f:
            data = json.load(f)

        schema = ARTIFACT_SCHEMAS["healing_report"]

        for field in schema["required"]:
            assert field in data, f"Missing required field: {field}"

    def test_sanity_report_schema(self, fixtures_dir):
        """Test sanity report schema stability."""
        report_path = fixtures_dir / "reports" / "sanity_report.json"
        if not report_path.exists():
            pytest.skip("sanity_report.json fixture not found")

        with open(report_path) as f:
            data = json.load(f)

        schema = ARTIFACT_SCHEMAS["sanity_report"]

        for field in schema["required"]:
            assert field in data, f"Missing required field: {field}"


class TestEnumStability:
    """Test that core enums remain stable."""

    def test_case_status_values(self):
        """Test that CaseStatus enum values are stable."""
        from core.domain.enums import CaseStatus

        expected_statuses = [
            "uploaded",
            "cad_checked",
            "healed",
            "healed_with_issues",
            "domain_ready",
            "meshed",
            "planned",
            "case_generated",
            "generated_with_warnings",
            "ready_to_run",
            "running",
            "reviewed",
            "completed",
            "failed",
        ]

        actual_values = [s.value for s in CaseStatus]

        for status in expected_statuses:
            assert status in actual_values, f"Missing CaseStatus value: {status}"

    def test_artifact_type_values(self):
        """Test that ArtifactType enum has key values."""
        from core.domain.enums import ArtifactType

        required_types = [
            "input_file",
            "quality_report",
            "healing_report",
            "mesh_file",
            "mesh_report",
            "case_plan",
            "openfoam_case",
            "solver_log",
            "review_report",
            "results_summary",
            "sanity_report",
            "case_report_md",
        ]

        actual_values = [t.value for t in ArtifactType]

        for artifact_type in required_types:
            assert artifact_type in actual_values, f"Missing ArtifactType value: {artifact_type}"

    def test_event_type_values(self):
        """Test that EventType enum has key values."""
        from core.domain.enums import EventType

        required_events = [
            "state_transition",
            "cad_check_started",
            "cad_check_completed",
            "healing_started",
            "healing_completed",
            "domain_build_started",
            "domain_build_completed",
            "meshing_started",
            "meshing_completed",
            "run_started",
            "run_completed",
            "review_started",
            "review_completed",
        ]

        actual_values = [e.value for e in EventType]

        for event_type in required_events:
            assert event_type in actual_values, f"Missing EventType value: {event_type}"


class TestStateTransitionStability:
    """Test that state transitions remain stable."""

    def test_valid_transitions_exist(self):
        """Test that valid transitions are defined."""
        from core.domain.enums import CaseStatus

        transitions = CaseStatus.valid_transitions()

        # Check that key transitions exist
        assert "uploaded" in transitions
        assert "cad_checked" in transitions["uploaded"]

        # Check that failed can be reached from any active state
        assert "failed" in transitions["uploaded"]
        assert "failed" in transitions["cad_checked"]

        # Check that completed is terminal
        assert len(transitions["completed"]) == 0

    def test_can_transition_to_method(self):
        """Test the can_transition_to method."""
        from core.domain.enums import CaseStatus

        # Valid transition
        assert CaseStatus.UPLOADED.can_transition_to(CaseStatus.CAD_CHECKED)

        # Invalid transition
        assert not CaseStatus.UPLOADED.can_transition_to(CaseStatus.COMPLETED)

        # Terminal state
        assert not CaseStatus.COMPLETED.can_transition_to(CaseStatus.UPLOADED)
