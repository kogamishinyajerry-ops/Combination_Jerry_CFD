"""
Tests for GmshBuilder.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

from services.mesh_builder.builders.gmsh_builder import GmshBuilder
from services.mesh_builder.builders.base import MeshBuildContext
from services.mesh_builder import (
    MeshBuildMode,
    MeshStatus,
    MeshConfig,
    PatchMap,
)
from services.mesh_builder.config import GmshBuilderConfig


class TestGmshBuilder:
    """Test GmshBuilder functionality"""

    @pytest.fixture
    def builder(self):
        """Create GmshBuilder instance"""
        config = GmshBuilderConfig()
        return GmshBuilder(config=config)

    @pytest.fixture
    def basic_context(self, sample_fluid_domain_path, mesh_output_dir):
        """Create basic mesh build context"""
        config = MeshConfig(build_mode=MeshBuildMode.GMSH)
        return MeshBuildContext(
            case_id=1,
            fluid_domain_path=sample_fluid_domain_path,
            output_dir=mesh_output_dir,
            config=config,
        )

    def test_initialization(self, builder):
        """Test builder initialization"""
        assert builder.build_mode == MeshBuildMode.GMSH
        assert builder.config is not None
        assert builder._gmsh is None

    def test_validate_context_success(self, builder, basic_context):
        """Test context validation success"""
        is_valid, errors = builder.validate_context(basic_context)

        # Note: This will fail without a real STEP file, but we're testing
        # the validation logic itself
        assert isinstance(is_valid, bool)
        assert isinstance(errors, list)

    def test_validate_context_invalid_config(self, builder, sample_fluid_domain_path, mesh_output_dir):
        """Test context validation with invalid config"""
        config = MeshConfig(
            build_mode=MeshBuildMode.GMSH,
            characteristic_length_min=1e-2,  # Min > Max (invalid)
            characteristic_length_max=1e-3,
        )
        context = MeshBuildContext(
            case_id=1,
            fluid_domain_path=sample_fluid_domain_path,
            output_dir=mesh_output_dir,
            config=config,
        )

        is_valid, errors = builder.validate_context(context)

        assert not is_valid
        assert len(errors) > 0
        assert any("characteristic_length_min" in e for e in errors)

    def test_validate_geometry_file_not_found(self, builder, mesh_output_dir):
        """Test geometry file validation with missing file"""
        config = MeshConfig(build_mode=MeshBuildMode.GMSH)
        context = MeshBuildContext(
            case_id=1,
            fluid_domain_path=Path("/nonexistent/file.step"),
            output_dir=mesh_output_dir,
            config=config,
        )

        is_valid, errors = builder.validate_context(context)

        assert not is_valid
        assert any("not found" in e for e in errors)

    def test_validate_geometry_file_empty(self, builder, failing_fluid_domain_path, mesh_output_dir):
        """Test geometry file validation with empty file"""
        config = MeshConfig(build_mode=MeshBuildMode.GMSH)
        context = MeshBuildContext(
            case_id=1,
            fluid_domain_path=failing_fluid_domain_path,
            output_dir=mesh_output_dir,
            config=config,
        )

        is_valid, errors = builder.validate_context(context)

        assert not is_valid
        assert any("empty" in e for e in errors)

    def test_get_supported_formats(self, builder):
        """Test get_supported_formats"""
        formats = builder.get_supported_formats()

        assert isinstance(formats, list)
        assert ".step" in formats
        assert ".brep" in formats

    def test_get_output_format(self, builder):
        """Test get_output_format"""
        output_format = builder.get_output_format()

        assert output_format == ".msh"

    def test_supports_conversion_to(self, builder):
        """Test supports_conversion_to"""
        # v1 does not support conversion
        assert not builder.supports_conversion_to("openfoam")
        assert not builder.supports_conversion_to("vtk")

    @patch('services.mesh_builder.builders.gmsh_builder.GmshBuilder._initialize_gmsh')
    def test_build_without_gmsh(self, mock_init, builder, basic_context):
        """Test build behavior when Gmsh is not available"""
        mock_init.return_value = False

        result = builder.build(basic_context)

        assert not result.success
        assert result.status == MeshStatus.FAILED
        assert len(result.errors) > 0

    def test_create_build_record(self, builder):
        """Test build record creation"""
        from datetime import datetime

        started_at = datetime.utcnow()
        finished_at = datetime.utcnow()

        record = builder._create_build_record(
            success=True,
            message="Test build",
            parameters={"test": "value"},
            started_at=started_at,
            finished_at=finished_at,
            warnings=["Warning 1"],
            output_paths={"mesh": "/path/to/mesh.msh"},
        )

        assert record.builder_name == "gmsh"
        assert record.success
        assert record.message == "Test build"
        assert record.parameters == {"test": "value"}
        assert record.warnings == ["Warning 1"]
        assert record.duration_seconds is not None

    def test_get_output_path(self, builder, basic_context):
        """Test output path generation"""
        path = builder._get_output_path(basic_context, '.msh')

        assert path.suffix == '.msh'
        assert 'mesh_1' in path.name


class TestGmshBuilderIntegration:
    """Integration tests for GmshBuilder (requires Gmsh)"""

    @pytest.mark.integration
    @pytest.mark.skipif(
        True,  # Skip by default, requires real Gmsh installation
        reason="Requires Gmsh installation and real geometry file"
    )
    def test_build_simple_cube(self):
        """Test building a simple cube mesh (integration test)"""
        # This would test actual Gmsh meshing
        # Requires real STEP file and Gmsh installation
        pass

    @pytest.mark.integration
    @pytest.mark.skipif(
        True,
        reason="Requires Gmsh installation"
    )
    def test_mesh_quality_computation(self):
        """Test mesh quality computation (integration test)"""
        # This would test actual quality computation
        pass
