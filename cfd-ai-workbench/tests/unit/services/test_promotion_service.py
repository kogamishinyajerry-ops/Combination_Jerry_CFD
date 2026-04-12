"""
Tests for ReportSpec Promotion Service.
"""

from __future__ import annotations

import pytest

from core.specs.correction_spec import CorrectionScope, CorrectionSpec, CorrectionType
from core.specs.report_spec import ReportSpec, ReportSection, ReportSectionType
from services.reporter.promotion_service import PromotionService


def test_promote_corrections_no_corrections():
    base_spec = ReportSpec(report_name="Test Base")
    service = PromotionService()
    
    new_spec = service.promote_corrections(base_spec, [])
    assert new_spec.version == base_spec.version
    assert new_spec.report_name == "Test Base"


def test_promote_corrections_ignores_case_scope():
    base_spec = ReportSpec(report_name="Test Base")
    service = PromotionService()
    
    corrections = [
        CorrectionSpec(
            correction_type=CorrectionType.EXPLANATION,
            error_description="Bad logic",
            human_rationale="Fix bad logic",
            scope=CorrectionScope.CASE
        )
    ]
    
    new_spec = service.promote_corrections(base_spec, corrections)
    assert new_spec.version == base_spec.version


def test_promote_corrections_applies_family_scope():
    base_spec = ReportSpec(
        report_name="Test Base",
        description="Base Description.",
        version=1
    )
    service = PromotionService()
    
    corrections = [
        CorrectionSpec(
            correction_type=CorrectionType.EXPLANATION,
            error_description="Bad logic",
            human_rationale="Use better terminology",
            scope=CorrectionScope.FAMILY
        )
    ]
    
    new_spec = service.promote_corrections(base_spec, corrections, "Jerry")
    assert new_spec.version == 2
    assert new_spec.created_by == "Jerry"
    assert "Use better terminology" in new_spec.description
