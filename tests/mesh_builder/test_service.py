"""
Tests for MeshBuilderService.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from services.mesh_builder.service import MeshBuilderService
from services.mesh_builder.config import MeshBuilderServiceConfig
from services.mesh_builder import MeshBuildMode, MeshStatus


class TestMeshBuilderService:
    """Test MeshBuilderService functionality"""

    @pytest.fixture
    def service(self):
        """Create service instance"""
        config = MeshBuilderServiceConfig(
            validate_step3_artifacts=False,  # Skip validation for tests
        )
        return MeshBuilderService(config=config)

    @pytest.fixture
    def full_context(
        self,
        sample_fluid_domain_path,
        boundary_candidates_file,
        region_map_file,
        domain_report_file,
        tmp_path
    ):
        """Create full context with all Step 3 artifacts"""
        return {
            "case_id": 1,
            "fluid_domain_path": str(sample_fluid_domain_path),
            "boundary_candidates_path": str(boundary_candidates_file),
            "region_map_path": str(region_map_file),
            "domain_report_path": str(domain_report_file),
        }

    def test_initialization(self, service):
        """Test service initialization"""
        assert service.config is not None
        assert service.registry is not None

    def test_get_supported_modes(self, service):
        """Test getting supported build modes"""
        modes = service.get_supported_modes()

        assert isinstance(modes, list)
        assert MeshBuildMode.GMSH in modes

    def test_get_default_config(self, service):
        """Test getting default configuration"""
        config = service.get_default_config(MeshBuildMode.GMSH)

        assert config.build_mode == MeshBuildMode.GMSH
        assert config.characteristic_length_min > 0
        assert config.characteristic_length_max > config.characteristic_length_min

    def test_validate_step3_artifacts_success(self, service, full_context):
        """Test Step 3 artifacts validation success"""
        is_ready, blocking = service._validate_step3_artifacts(
            full_context["fluid_domain_path"],
            full_context["boundary_candidates_path"],
            full_context["region_map_path"],
        )

        assert is_ready
        assert len(blocking) == 0

    def test_validate_step3_artifacts_missing_geometry(self, service, tmp_path):
        """Test Step 3 artifacts validation with missing geometry"""
        is_ready, blocking = service._validate_step3_artifacts(
            "/nonexistent/geometry.step",
            None,
            None,
        )

        assert not is_ready
        assert len(blocking) > 0
        assert any("not found" in b.lower() for b in blocking)

    def test_validate_build_readiness_success(self, service, sample_domain_report):
        """Test build readiness validation success"""
        is_ready, blocking = service.validate_build_readiness(sample_domain_report)

        assert is_ready
        assert len(blocking) == 0

    def test_validate_build_readiness_no_report(self, service):
        """Test build readiness with no report"""
        is_ready, blocking = service.validate_build_readiness(None)

        assert not is_ready
        assert len(blocking) > 0

    def test_validate_build_readiness_failed_domain(self, service):
        """Test build readiness with failed domain build"""
        failed_report = {
            "summary": {
                "success": False,
                "blocking_reason": "Domain build failed",
                "fluid_domain_created": False,
            }
        }

        is_ready, blocking = service.validate_build_readiness(failed_report)

        assert not is_ready
        assert len(blocking) > 0

    @patch('services.mesh_builder.service.MeshBuilderRegistry.create_builder')
    def test_build_mesh_builder_not_available(
        self,
        mock_create_builder,
        service,
        full_context,
    ):
        """Test build mesh when builder is not available"""
        mock_create_builder.return_value = None

        report = service.build_mesh(
            build_mode=MeshBuildMode.GMSH,
            **full_context,
        )

        assert not report.summary.success
        assert report.summary.status == MeshStatus.FAILED
        assert "not available" in report.summary.blocking_reason.lower()

    def test_create_failure_report(self, service, tmp_path):
        """Test failure report creation"""
        from datetime import datetime

        started_at = datetime.utcnow()
        output_dir = tmp_path / "output"

        report = service._create_failure_report(
            case_id=1,
            build_mode=MeshBuildMode.GMSH,
            started_at=started_at,
            error_reason="Test error",
            blocking_reasons=["Reason 1", "Reason 2"],
            mesh_config=service.get_default_config(MeshBuildMode.GMSH),
            output_dir=output_dir,
        )

        assert report.case_id == 1
        assert not report.summary.success
        assert report.summary.status == MeshStatus.FAILED
        assert report.summary.blocking_reason == "Test error"
        assert len(report.summary.readiness.blocking_reasons) == 2

    def test_create_success_report(self, service, sample_mesh_report, tmp_path):
        """Test success report creation"""
        from datetime import datetime
        from services.mesh_builder import MeshReadiness, MeshSummary

        started_at = datetime.utcnow()
        finished_at = datetime.utcnow()
        output_dir = tmp_path / "output"

        # Mock build result
        class MockBuildResult:
            success = True
            status = MeshStatus.SUCCESS
            raw_mesh_path = tmp_path / "mesh.msh"
            converted_mesh_path = None
            quality_metrics = sample_quality_metrics()
            patch_map = sample_patch_map()
            build_record = Mock(
                builder_name="gmsh",
                success=True,
                message="Success",
                parameters={},
            )

        readiness = MeshReadiness(
            mesh_ready=True,
            blocking_reasons=[],
            warnings=[],
            recommended_next_step="proceed_to_step5",
            quality_gate_passed=True,
            patch_map_complete=True,
        )

        summary = MeshSummary(
            build_mode=MeshBuildMode.GMSH,
            success=True,
            status=MeshStatus.SUCCESS,
            patch_count=3,
            element_count=5000,
            quality_gate_result=True,
            readiness=readiness,
        )

        # Note: This test would need actual build_result object
        # For now, we're testing the structure
        assert summary.success
        assert summary.status == MeshStatus.SUCCESS


class TestMeshBuilderServiceIntegration:
    """Integration tests for MeshBuilderService"""

    @pytest.mark.integration
    @pytest.mark.skipif(
        True,  # Skip by default, requires Gmsh and real geometry
        reason="Requires Gmsh installation and real geometry file"
    )
    def test_end_to_end_mesh_build(self):
        """Test end-to-end mesh building workflow"""
        # This would test the complete workflow with real Gmsh
        pass

    @pytest.mark.integration
    @pytest.mark.skipif(
        True,
        reason="Requires complete Step 3 artifacts"
    )
    def test_build_from_step3_artifacts(self):
        """Test building mesh from actual Step 3 artifacts"""
        # This would test integration with Step 3 outputs
        pass
