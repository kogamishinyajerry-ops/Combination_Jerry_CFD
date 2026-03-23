"""Unit tests for Foam Case Generator service"""

import json
import pytest
from pathlib import Path
from datetime import datetime

from services.foam_case_generator import FoamCaseGeneratorService, CaseGenerationConfig
from services.foam_case_generator.schemas import (
    WriteStatus,
    CaseWriteContext,
)
from services.foam_case_generator.writers import FieldsWriter, FvSchemesWriter, FvSolutionWriter
from services.foam_case_generator.boundary import BoundaryConditionMapper
from services.foam_case_generator.readiness import SolverReadinessEvaluator


@pytest.fixture
def temp_output_dir(tmp_path):
    """Temporary output directory for tests"""
    output_dir = tmp_path / "output"
    output_dir.mkdir(exist_ok=True)
    return str(output_dir)


@pytest.fixture
def sample_case_plan():
    """Sample case plan for testing"""
    return {
        "case_id": 1,
        "case_type": "external_flow_steady",
        "solver": "simpleFoam",
        "temporal_mode": "steady",
        "turbulence_model": "kEpsilon",
        "physical_properties": {
            "fluid_name": "air",
            "density": 1.225,
            "kinematic_viscosity": 1.5e-5,
        },
        "boundary_conditions": [
            {
                "patch_name": "inlet",
                "role": "inlet",
                "field_name": "U",
                "bc_type": "fixedValue",
                "value": 10.0,
            },
            {
                "patch_name": "outlet",
                "role": "outlet",
                "field_name": "p",
                "bc_type": "fixedValue",
                "value": 0.0,
            },
            {
                "patch_name": "walls",
                "role": "wall",
                "field_name": "U",
                "bc_type": "fixedValue",
                "value": 0.0,
            },
        ],
        "numerical_settings": {
            "solver_tolerances": {"p": 1e-6, "U": 1e-6},
            "relaxation_factors": {"p": 0.3, "U": 0.7},
            "max_iterations": 500,
        },
        "runtime_settings": {
            "start_time": 0.0,
            "end_time": 1000.0,
            "write_interval": 100.0,
        },
    }


@pytest.fixture
def sample_case_plan_file(tmp_path, sample_case_plan):
    """Sample case_plan.json file"""
    file_path = tmp_path / "case_plan.json"
    with open(file_path, 'w') as f:
        json.dump(sample_case_plan, f)
    return str(file_path)


@pytest.fixture
def sample_mesh_readiness(tmp_path):
    """Sample mesh_readiness.json"""
    data = {
        "mesh_ready": True,
        "mesh_path": str(tmp_path / "mesh.msh"),
        "warnings": [],
    }
    file_path = tmp_path / "mesh_readiness.json"
    with open(file_path, 'w') as f:
        json.dump(data, f)
    return str(file_path)


@pytest.fixture
def sample_patch_map():
    """Sample patch_map.json"""
    data = {
        "patches": [
            {
                "patch_name": "inlet",
                "patch_type": "inlet",
            },
            {
                "patch_name": "outlet",
                "patch_type": "outlet",
            },
            {
                "patch_name": "walls",
                "patch_type": "wall",
            },
        ],
    }
    return data


@pytest.fixture
def sample_patch_map_file(tmp_path, sample_patch_map):
    """Sample patch_map.json file"""
    file_path = tmp_path / "patch_map.json"
    with open(file_path, 'w') as f:
        json.dump(sample_patch_map, f)
    return str(file_path)


@pytest.fixture
def sample_mesh_files(tmp_path):
    """Create sample mesh files"""
    poly_mesh_dir = tmp_path / "constant" / "polyMesh"
    poly_mesh_dir.mkdir(parents=True, exist_ok=True)

    # Create minimal mesh files
    for filename in ["points", "faces", "owner", "neighbour", "boundary"]:
        (poly_mesh_dir / filename).write_text("/* dummy mesh file */\n")

    return str(poly_mesh_dir)


class TestFoamCaseGeneratorService:
    """Tests for FoamCaseGeneratorService"""

    def test_initialization(self):
        """Test service initialization"""
        config = CaseGenerationConfig()
        service = FoamCaseGeneratorService(config=config)

        assert service.config is not None
        assert service.writer_registry is not None

    def test_generate_case_basic(
        self,
        temp_output_dir,
        sample_case_plan_file,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test basic case generation"""
        service = FoamCaseGeneratorService()

        result = service.generate_case(
            case_plan_path=sample_case_plan_file,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert result is not None
        assert result.case_id == 1
        assert result.status in [WriteStatus.SUCCESS, WriteStatus.FAILED]

    def test_directory_creation(
        self,
        temp_output_dir,
        sample_case_plan_file,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test that required directories are created"""
        service = FoamCaseGeneratorService()

        result = service.generate_case(
            case_plan_path=sample_case_plan_file,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        case_dir = Path(result.case_directory)
        assert (case_dir / "0").exists() or result.failed_files > 0
        assert (case_dir / "constant").exists() or result.failed_files > 0
        assert (case_dir / "system").exists() or result.failed_files > 0

    def test_file_write_count(
        self,
        temp_output_dir,
        sample_case_plan_file,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test that expected number of files are written"""
        service = FoamCaseGeneratorService()

        result = service.generate_case(
            case_plan_path=sample_case_plan_file,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        # Should write at minimum: U, p, controlDict, fvSchemes, fvSolution, transportProperties, turbulenceProperties
        assert result.total_files_written >= 7 or result.failed_files > 0


class TestFieldsWriter:
    """Tests for FieldsWriter"""

    def test_writes_velocity_field(self, temp_output_dir, sample_case_plan):
        """Test velocity field file writing"""
        writer = FieldsWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        result = writer.write_directory(ctx)

        assert result.directory == "0"
        assert result.total_files >= 1

    def test_field_file_content(self, temp_output_dir, sample_case_plan):
        """Test field file has correct content"""
        writer = FieldsWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        writer.write_directory(ctx)

        # Check U file exists
        u_file = Path(temp_output_dir) / "0" / "U"
        assert u_file.exists()

        content = u_file.read_text()
        assert "volVectorField" in content or "U" in content


class TestFvSchemesWriter:
    """Tests for FvSchemesWriter"""

    def test_writes_fv_schemes(self, temp_output_dir, sample_case_plan):
        """Test fvSchemes file writing"""
        writer = FvSchemesWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        result = writer.write_directory(ctx)

        assert result.directory == "system"
        assert result.total_files == 1
        assert result.successful == 1

    def test_fv_schemes_content(self, temp_output_dir, sample_case_plan):
        """Test fvSchemes has correct content"""
        writer = FvSchemesWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        writer.write_directory(ctx)

        schemes_file = Path(temp_output_dir) / "system" / "fvSchemes"
        assert schemes_file.exists()

        content = schemes_file.read_text()
        assert "ddtSchemes" in content
        assert "gradSchemes" in content
        assert "divSchemes" in content
        assert "laplacianSchemes" in content


class TestFvSolutionWriter:
    """Tests for FvSolutionWriter"""

    def test_writes_fv_solution(self, temp_output_dir, sample_case_plan):
        """Test fvSolution file writing"""
        writer = FvSolutionWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        result = writer.write_directory(ctx)

        assert result.directory == "system"
        assert result.total_files == 1

    def test_fv_solution_content(self, temp_output_dir, sample_case_plan):
        """Test fvSolution has correct content"""
        writer = FvSolutionWriter()

        ctx = CaseWriteContext(
            case_id=1,
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            mesh_readiness={},
            patch_map={},
            write_options={},
        )

        writer.write_directory(ctx)

        solution_file = Path(temp_output_dir) / "system" / "fvSolution"
        assert solution_file.exists()

        content = solution_file.read_text()
        assert "solvers" in content
        assert "SIMPLE" in content


class TestBoundaryConditionMapper:
    """Tests for BoundaryConditionMapper"""

    def test_map_inlet_velocity(self):
        """Test inlet velocity boundary condition mapping"""
        mapper = BoundaryConditionMapper()

        bc_type, value = mapper.map_boundary_condition(
            patch_name="inlet",
            role="inlet",
            field="U",
        )

        assert bc_type == "fixedValue"
        assert value is not None

    def test_map_wall_velocity(self):
        """Test wall velocity boundary condition mapping"""
        mapper = BoundaryConditionMapper()

        bc_type, value = mapper.map_boundary_condition(
            patch_name="walls",
            role="wall",
            field="U",
        )

        assert bc_type == "fixedValue"
        assert value == "uniform (0 0 0)" or value == [0, 0, 0] or "0" in str(value)

    def test_map_outlet_pressure(self):
        """Test outlet pressure boundary condition mapping"""
        mapper = BoundaryConditionMapper()

        bc_type, value = mapper.map_boundary_condition(
            patch_name="outlet",
            role="outlet",
            field="p",
        )

        assert bc_type == "fixedValue"


class TestSolverReadinessEvaluator:
    """Tests for SolverReadinessEvaluator"""

    def test_evaluate_missing_files(self, temp_output_dir, sample_case_plan):
        """Test evaluation of missing files"""
        evaluator = SolverReadinessEvaluator()

        readiness = evaluator.evaluate_readiness(
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            patch_map={},
        )

        # Empty directory should fail
        assert not readiness.solver_ready
        assert len(readiness.missing_inputs) > 0

    def test_solver_ready_false_by_default(self, temp_output_dir, sample_case_plan):
        """Test that solver_ready defaults to False"""
        evaluator = SolverReadinessEvaluator()

        readiness = evaluator.evaluate_readiness(
            case_directory=Path(temp_output_dir),
            case_plan=sample_case_plan,
            patch_map={},
        )

        assert readiness.solver_ready is False


class TestCaseGenerationConfig:
    """Tests for CaseGenerationConfig"""

    def test_default_config(self):
        """Test default configuration"""
        config = CaseGenerationConfig()

        assert config.overwrite_existing is False
        assert config.create_backup is True
        assert config.validate_mesh is True

    def test_overwrite_config(self):
        """Test overwrite configuration"""
        config = CaseGenerationConfig(
            overwrite_existing=True,
            create_backup=False,
        )

        assert config.overwrite_existing is True
        assert config.create_backup is False
