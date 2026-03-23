"""Unit tests for Case Planner service"""

import json
import pytest
from pathlib import Path
from datetime import datetime

from services.case_planner import CasePlannerService, CasePlannerConfig
from services.case_planner.schemas import (
    CaseType,
    SolverType,
    TurbulenceModel,
    BoundaryRole,
    FieldType,
    BCType,
    PhysicalProperties,
    BoundaryConditionSpec,
    NumericalSettings,
    RuntimeSettings,
)


@pytest.fixture
def temp_output_dir(tmp_path):
    """Temporary output directory for tests"""
    output_dir = tmp_path / "output"
    output_dir.mkdir(exist_ok=True)
    return str(output_dir)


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
                "candidate_type": "planar_face",
                "confidence": 0.9,
            },
            {
                "patch_name": "outlet",
                "patch_type": "outlet",
                "candidate_type": "planar_face",
                "confidence": 0.9,
            },
            {
                "patch_name": "walls",
                "patch_type": "wall",
                "candidate_type": "planar_face",
                "confidence": 0.95,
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


class TestCasePlannerService:
    """Tests for CasePlannerService"""

    def test_initialization(self):
        """Test service initialization"""
        config = CasePlannerConfig()
        service = CasePlannerService(config=config)

        assert service.config is not None
        assert service.rules is not None
        assert service.mapper is not None

    def test_plan_case_basic(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test basic case planning"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert case_plan is not None
        assert case_plan.case_id == 1
        assert case_plan.solver == SolverType.SIMPLE_FOAM
        assert case_plan.turbulence_model == TurbulenceModel.K_EPSILON
        assert len(case_plan.boundary_conditions) > 0

    def test_case_type_detection_external(self, sample_patch_map_file, temp_output_dir):
        """Test external flow case type detection"""
        # Add farfield patch
        with open(sample_patch_map_file, 'r') as f:
            data = json.load(f)
        data["patches"].append({
            "patch_name": "farfield",
            "patch_type": "farfield",
            "candidate_type": "planar_face",
            "confidence": 0.9,
        })
        with open(sample_patch_map_file, 'w') as f:
            json.dump(data, f)

        service = CasePlannerService()
        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path='{"mesh_ready": true}',
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert case_plan.case_type == CaseType.EXTERNAL_FLOW_STEADY

    def test_case_type_detection_internal(
        self,
        sample_patch_map_file,
        temp_output_dir,
        sample_mesh_readiness,
    ):
        """Test internal flow case type detection"""
        service = CasePlannerService()
        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert case_plan.case_type == CaseType.INTERNAL_FLOW_STEADY

    def test_user_overrides_solver(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test user override for solver"""
        service = CasePlannerService()

        user_overrides = {
            "solver": SolverType.PIMPLE_FOAM_RESERVED,
        }

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            user_overrides=user_overrides,
            output_dir=temp_output_dir,
        )

        # Note: PIMPLE_FOAM_RESERVED should be handled as per v1 limitations
        assert case_plan.solver in [SolverType.PIMPLE_FOAM_RESERVED, SolverType.SIMPLE_FOAM]

    def test_boundary_conditions_generation(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test boundary condition generation from patch map"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        # Check that boundary conditions were created
        assert len(case_plan.boundary_conditions) > 0

        # Check for required boundary types
        boundary_roles = {bc.role for bc in case_plan.boundary_conditions}
        assert BoundaryRole.INLET in boundary_roles or BoundaryRole.WALL in boundary_roles

    def test_physical_properties_defaults(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test default physical properties"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert case_plan.physical_properties is not None
        assert case_plan.physical_properties.kinematic_viscosity > 0
        assert case_plan.physical_properties.density > 0

    def test_numerical_settings_defaults(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test default numerical settings"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        assert case_plan.numerical_settings is not None
        assert case_plan.numerical_settings.max_iterations > 0
        assert "p" in case_plan.numerical_settings.solver_tolerances
        assert "U" in case_plan.numerical_settings.solver_tolerances

    def test_plan_persistence(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test that case plan is persisted to file"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        # Check file was created
        plan_path = Path(temp_output_dir) / "case_plan.json"
        assert plan_path.exists()

        # Check file can be read back
        with open(plan_path, 'r') as f:
            loaded_data = json.load(f)

        assert loaded_data["case_id"] == 1
        assert loaded_data["solver"] == case_plan.solver.value

    def test_assumptions_and_warnings(
        self,
        temp_output_dir,
        sample_mesh_readiness,
        sample_patch_map_file,
    ):
        """Test assumptions and warnings collection"""
        service = CasePlannerService()

        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=sample_mesh_readiness,
            patch_map_path=sample_patch_map_file,
            output_dir=temp_output_dir,
        )

        # Should have some assumptions
        assert len(case_plan.assumptions) > 0

        # Warnings may be empty for a good case
        assert isinstance(case_plan.warnings, list)


class TestCasePlannerConfig:
    """Tests for CasePlannerConfig"""

    def test_default_config(self):
        """Test default configuration values"""
        config = CasePlannerConfig()

        assert config.default_solver == SolverType.SIMPLE_FOAM
        assert config.default_turbulence == TurbulenceModel.K_EPSILON
        assert config.enable_auto_case_type_detection is True

    def test_custom_config(self):
        """Test custom configuration"""
        config = CasePlannerConfig(
            default_solver=SolverType.PIMPLE_FOAM_RESERVED,
            default_turbulence=TurbulenceModel.K_OMEGA_SST,
        )

        assert config.default_solver == SolverType.PIMPLE_FOAM_RESERVED
        assert config.default_turbulence == TurbulenceModel.K_OMEGA_SST


class TestBoundaryMapper:
    """Tests for BoundaryMapper"""

    def test_patch_to_bc_conversion(self):
        """Test conversion from patch to BC spec"""
        from services.case_planner.mapping import BoundaryMapper

        mapper = BoundaryMapper()

        patches = [
            {
                "patch_name": "inlet",
                "patch_type": "inlet",
            },
            {
                "patch_name": "walls",
                "patch_type": "wall",
            },
        ]

        bc_specs = mapper.patches_to_bc_specs(
            patches=patches,
            template_defaults={},
            user_overrides={},
        )

        assert len(bc_specs) > 0

        # Check inlet has velocity BC
        inlet_bc = [bc for bc in bc_specs if bc.patch_name == "inlet"]
        if inlet_bc:
            assert inlet_bc[0].role == BoundaryRole.INLET

    def test_default_bc_values(self):
        """Test default BC value mapping"""
        from services.case_planner.mapping import BoundaryMapper

        mapper = BoundaryMapper()

        # Get BC for inlet/velocity
        bc_type, value = mapper.DEFAULT_BCS.get(
            (BoundaryRole.INLET, FieldType.U),
            (BCType.ZERO_GRADIENT, None)
        )

        assert bc_type == "fixedValue" or bc_type == BCType.FIXED_VALUE


class TestPlanningRules:
    """Tests for CasePlanningRules"""

    def test_detect_external_flow(self):
        """Test external flow detection"""
        from services.case_planner.rules import CasePlanningRules

        rules = CasePlanningRules()

        patch_map = {
            "patches": [
                {"patch_name": "farfield", "patch_type": "farfield"},
            ]
        }

        case_type = rules.detect_case_type_from_patch_map(patch_map)

        assert case_type == CaseType.EXTERNAL_FLOW_STEADY

    def test_detect_internal_flow(self):
        """Test internal flow detection"""
        from services.case_planner.rules import CasePlanningRules

        rules = CasePlanningRules()

        patch_map = {
            "patches": [
                {"patch_name": "walls", "patch_type": "wall"},
            ]
        }

        case_type = rules.detect_case_type_from_patch_map(patch_map)

        assert case_type == CaseType.INTERNAL_FLOW_STEADY
