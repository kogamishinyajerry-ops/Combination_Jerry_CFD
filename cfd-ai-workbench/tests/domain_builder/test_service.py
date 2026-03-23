"""
Tests for the DomainBuilderService.
"""

import pytest
from pathlib import Path
from datetime import datetime

from services.domain_builder.service import DomainBuilderService
from services.domain_builder.config import DomainBuilderConfig
from services.domain_builder.schemas import (
    DomainBuildMode,
    BoundaryCandidateType,
    RegionType,
)
from services.geometry_healer.schemas import HealingReport, HealingSummary, GeometryStability


@pytest.fixture
def domain_builder_service():
    """Create a domain builder service instance."""
    config = DomainBuilderConfig()
    return DomainBuilderService(config=config)


@pytest.fixture
def sample_healing_report():
    """Create a sample healing report."""
    return HealingReport(
        case_id=1,
        source_geometry="/path/to/cad.step",
        started_at=datetime.now(),
        finished_at=datetime.now(),
        actions=[],
        summary=HealingSummary(
            actions_run=3,
            success_count=3,
            failed_count=0,
            geometry_stability=GeometryStability.STABLE,
            residual_readiness=True,
            blocking_failures=[],
            issues_resolved=5,
            issues_remaining=0,
        ),
        output_geometry_path="/path/to/healed.step",
        output_geometry_format="STEP",
    )


@pytest.fixture
def failed_healing_report():
    """Create a healing report with failures."""
    return HealingReport(
        case_id=1,
        source_geometry="/path/to/cad.step",
        started_at=datetime.now(),
        finished_at=datetime.now(),
        actions=[],
        summary=HealingSummary(
            actions_run=3,
            success_count=1,
            failed_count=2,
            geometry_stability=GeometryStability.DEGRADED,
            residual_readiness=False,
            blocking_failures=["Geometry is not valid", "No solids found"],
            issues_resolved=1,
            issues_remaining=2,
        ),
        output_geometry_path="/path/to/healed.step",
        output_geometry_format="STEP",
    )


class TestDomainBuilderService:
    """Tests for DomainBuilderService."""

    def test_validate_build_readiness_with_good_report(self, domain_builder_service, sample_healing_report):
        """Test readiness validation with good healing report."""
        is_ready, blocking = domain_builder_service.validate_build_readiness(sample_healing_report)

        assert is_ready is True
        assert len(blocking) == 0

    def test_validate_build_readiness_with_bad_report(self, domain_builder_service, failed_healing_report):
        """Test readiness validation with failed healing report."""
        is_ready, blocking = domain_builder_service.validate_build_readiness(failed_healing_report)

        assert is_ready is False
        assert len(blocking) > 0
        assert "Geometry is not valid" in blocking

    def test_validate_build_readiness_without_report(self, domain_builder_service):
        """Test readiness validation without healing report."""
        is_ready, blocking = domain_builder_service.validate_build_readiness(None)

        assert is_ready is False
        assert len(blocking) > 0
        assert "No healing report" in blocking[0]

    def test_get_builder_capabilities_external(self, domain_builder_service):
        """Test getting capabilities for external flow builder."""
        capabilities = domain_builder_service.get_builder_capabilities(DomainBuildMode.EXTERNAL_FLOW)

        assert capabilities["available"] is True
        assert "name" in capabilities
        assert "supported_geometries" in capabilities

    def test_get_builder_capabilities_internal(self, domain_builder_service):
        """Test getting capabilities for internal flow builder."""
        capabilities = domain_builder_service.get_builder_capabilities(DomainBuildMode.INTERNAL_FLOW)

        assert capabilities["available"] is True
        assert "name" in capabilities

    def test_builder_registry_has_both_modes(self, domain_builder_service):
        """Test that both build modes are registered."""
        from services.domain_builder.builders.registry import DomainBuilderRegistry

        modes = DomainBuilderRegistry.list_builders()

        assert DomainBuildMode.EXTERNAL_FLOW in modes
        assert DomainBuildMode.INTERNAL_FLOW in modes


class TestDomainBuilders:
    """Tests for individual domain builders."""

    def test_external_flow_builder_registration(self):
        """Test that external flow builder is registered."""
        from services.domain_builder.builders.registry import DomainBuilderRegistry

        builder = DomainBuilderRegistry.get_builder(DomainBuildMode.EXTERNAL_FLOW)
        assert builder is not None
        assert builder.build_mode == DomainBuildMode.EXTERNAL_FLOW

    def test_internal_flow_builder_registration(self):
        """Test that internal flow builder is registered."""
        from services.domain_builder.builders.registry import DomainBuilderRegistry

        builder = DomainBuilderRegistry.get_builder(DomainBuildMode.INTERNAL_FLOW)
        assert builder is not None
        assert builder.build_mode == DomainBuildMode.INTERNAL_FLOW


@pytest.mark.integration
class TestDomainBuilderIntegration:
    """Integration tests for domain building (requires OpenCASCADE)."""

    @pytest.fixture
    def sample_healed_geometry(self, tmp_path):
        """Create a healed geometry file for testing."""
        # For now, skip if we can't create a real file
        pytest.skip("Requires sample healed geometry file")

    def test_build_external_domain_workflow(
        self, domain_builder_service, sample_healed_geometry, sample_healing_report
    ):
        """Test complete external domain building workflow."""
        report = domain_builder_service.build_domain(
            case_id=1,
            healed_geometry_path=str(sample_healed_geometry),
            build_mode=DomainBuildMode.EXTERNAL_FLOW,
            healing_report=sample_healing_report,
            output_dir=str(sample_healed_geometry.parent / "domain"),
        )

        assert report.case_id == 1
        assert report.build_mode == DomainBuildMode.EXTERNAL_FLOW
        assert report.summary.success is True
        assert len(report.boundary_candidates) > 0
        assert report.region_map is not None

    def test_build_internal_domain_workflow(
        self, domain_builder_service, sample_healed_geometry, sample_healing_report
    ):
        """Test complete internal domain building workflow."""
        report = domain_builder_service.build_domain(
            case_id=1,
            healed_geometry_path=str(sample_healed_geometry),
            build_mode=DomainBuildMode.INTERNAL_FLOW,
            healing_report=sample_healing_report,
            output_dir=str(sample_healed_geometry.parent / "domain"),
        )

        assert report.case_id == 1
        assert report.build_mode == DomainBuildMode.INTERNAL_FLOW
        assert report.summary is not None
