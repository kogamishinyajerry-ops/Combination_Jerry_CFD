"""
Regression tests for report schemas.

These tests verify that report JSON schemas remain stable across versions.
Changes to these schemas should be flagged as breaking changes.
"""

import json
import pytest
from pathlib import Path
from typing import Dict, Any, List, Set
from datetime import datetime
from pydantic import BaseModel, ValidationError

from tests.fixtures import (
    get_quality_report_template,
    get_healing_report_template,
    get_mesh_report_template,
    get_case_plan_template,
    get_sanity_report_template,
    get_high_risk_sanity_report_template,
)


# Expected schema structure for each report type
REPORT_SCHEMAS = {
    "quality_report": {
        "required": ["report_type", "generated_at", "case_id", "summary", "overall_status"],
        "summary_fields": ["total_issues", "blocking_issues", "warnings"],
        "nested_objects": {
            "issues": ["issue_id", "type", "severity", "description"],
        },
    },
    "healing_report": {
        "required": ["report_type", "generated_at", "case_id", "summary", "overall_status"],
        "summary_fields": ["issues_detected", "issues_healed", "healing_actions_applied"],
        "nested_objects": {
            "healing_actions": ["action_id", "action_type", "target_issue_id"],
        },
    },
    "mesh_report": {
        "required": ["report_type", "generated_at", "case_id", "summary", "overall_status"],
        "summary_fields": ["total_cells", "hex_cells", "poly_cells"],
        "nested_objects": {
            "boundaries": ["name", "cells", "faces"],
        },
    },
    "case_plan": {
        "required": ["case_id", "generated_at", "solver", "turbulence_model"],
        "nested_objects": {
            "boundary_conditions": ["patch_name", "field_name", "bc_type"],
            "initial_conditions": [],
        },
    },
    "sanity_report": {
        "required": ["report_type", "generated_at", "case_id", "overall_passed", "checks"],
        "nested_objects": {
            "checks": ["name", "passed"],
        },
    },
}


class TestReportSchemaStability:
    """Test that report schemas remain stable across versions."""

    def test_quality_report_required_fields(self):
        """Test quality report has all required fields."""
        template = get_quality_report_template()
        schema = REPORT_SCHEMAS["quality_report"]

        # Check required fields exist
        for field in schema["required"]:
            assert field in template, f"Missing required field: {field}"

        # Check summary fields
        summary = template.get("summary", {})
        for field in schema["summary_fields"]:
            assert field in summary, f"Missing summary field: {field}"

    def test_healing_report_required_fields(self):
        """Test healing report has all required fields."""
        template = get_healing_report_template()
        schema = REPORT_SCHEMAS["healing_report"]

        # Check required fields exist
        for field in schema["required"]:
            assert field in template, f"Missing required field: {field}"

        # Check summary fields
        summary = template.get("summary", {})
        for field in schema["summary_fields"]:
            assert field in summary, f"Missing summary field: {field}"

    def test_mesh_report_required_fields(self):
        """Test mesh report has all required fields."""
        template = get_mesh_report_template()
        schema = REPORT_SCHEMAS["mesh_report"]

        # Check required fields exist
        for field in schema["required"]:
            assert field in template, f"Missing required field: {field}"

        # Check summary fields
        summary = template.get("summary", {})
        for field in schema["summary_fields"]:
            assert field in summary, f"Missing summary field: {field}"

    def test_case_plan_required_fields(self):
        """Test case plan has all required fields."""
        template = get_case_plan_template()
        schema = REPORT_SCHEMAS["case_plan"]

        # Check required fields exist
        for field in schema["required"]:
            assert field in template, f"Missing required field: {field}"

    def test_sanity_report_required_fields(self):
        """Test sanity report has all required fields."""
        template = get_sanity_report_template()
        schema = REPORT_SCHEMAS["sanity_report"]

        # Check required fields exist
        for field in schema["required"]:
            assert field in template, f"Missing required field: {field}"

        # Check checks structure
        checks = template.get("checks", [])
        assert len(checks) > 0, "Sanity report should have at least one check"

        for check in checks:
            for field in schema["nested_objects"]["checks"]:
                assert field in check, f"Missing check field: {field}"

    def test_sanity_report_overall_passed_type(self):
        """Test sanity report overall_passed is boolean."""
        template = get_sanity_report_template()
        assert isinstance(template["overall_passed"], bool), "overall_passed must be boolean"

        # Test high risk version
        high_risk = get_high_risk_sanity_report_template()
        assert isinstance(high_risk["overall_passed"], bool), "overall_passed must be boolean"
        assert high_risk["overall_passed"] is False, "High risk report should have overall_passed=False"

    def test_report_timestamp_format(self):
        """Test that all reports have valid timestamp format."""
        templates = [
            ("quality_report", get_quality_report_template()),
            ("healing_report", get_healing_report_template()),
            ("mesh_report", get_mesh_report_template()),
            ("sanity_report", get_sanity_report_template()),
        ]

        for name, template in templates:
            assert "generated_at" in template, f"{name} missing generated_at"
            # Verify it's a valid ISO 8601 format
            timestamp = template["generated_at"]
            # This should not raise an exception
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

    def test_report_case_id_type(self):
        """Test that all reports have valid case_id type."""
        templates = [
            ("quality_report", get_quality_report_template()),
            ("healing_report", get_healing_report_template()),
            ("mesh_report", get_mesh_report_template()),
            ("case_plan", get_case_plan_template()),
            ("sanity_report", get_sanity_report_template()),
        ]

        for name, template in templates:
            assert "case_id" in template, f"{name} missing case_id"
            assert isinstance(template["case_id"], int), f"{name} case_id must be integer"


class TestReportFieldTypes:
    """Test that report field types are correct."""

    def test_mesh_report_cell_counts_are_integers(self):
        """Test mesh report cell counts are integers."""
        template = get_mesh_report_template()
        summary = template.get("summary", {})

        for field in ["total_cells", "hex_cells", "poly_cells"]:
            if field in summary:
                assert isinstance(summary[field], int), f"{field} must be integer"

    def test_mesh_report_aspect_ratios_are_floats(self):
        """Test mesh report aspect ratios are floats."""
        template = get_mesh_report_template()
        summary = template.get("summary", {})

        for field in ["max_aspect_ratio", "min_aspect_ratio"]:
            if field in summary:
                value = summary[field]
                assert isinstance(value, (int, float)), f"{field} must be numeric"

    def test_case_plan_solver_is_string(self):
        """Test case plan solver is string."""
        template = get_case_plan_template()
        assert "solver" in template
        assert isinstance(template["solver"], str), "solver must be string"

    def test_case_plan_turbulence_model_is_string(self):
        """Test case plan turbulence_model is string."""
        template = get_case_plan_template()
        assert "turbulence_model" in template
        assert isinstance(template["turbulence_model"], str), "turbulence_model must be string"


class TestReportEnumValues:
    """Test that enum values used in reports are valid."""

    def test_overall_status_values(self):
        """Test overall_status values are valid."""
        from core.domain.enums import CaseStatus

        # Valid status values
        valid_statuses = {"passed", "failed", "healed", "pending"}

        templates = [
            get_quality_report_template(),
            get_healing_report_template(),
            get_mesh_report_template(),
        ]

        for template in templates:
            if "overall_status" in template:
                assert template["overall_status"] in valid_statuses, f"Invalid overall_status: {template['overall_status']}"

    def test_severity_values(self):
        """Test severity values in reports are valid."""
        valid_severities = {"info", "warning", "error", "critical"}

        # Check healing report issue severities
        template = get_healing_report_template()
        for issue in template.get("issues", []):
            if "severity" in issue:
                assert issue["severity"] in valid_severities, f"Invalid severity: {issue['severity']}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
