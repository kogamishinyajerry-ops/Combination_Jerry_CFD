"""
Smoke Test for Step 5: OpenFOAM Case Generator

This script performs a basic smoke test of the Step 5 components:
1. Case Planner service
2. Foam Case Generator service
3. Boundary mapping
4. Solver readiness evaluation

Usage:
    python tests/smoke_test_step5.py
"""

import json
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_section(title: str):
    """Print a section header"""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print('=' * 60)


def test_case_planner():
    """Test Case Planner service"""
    print_section("1. Testing Case Planner Service")

    from services.case_planner import CasePlannerService, CasePlannerConfig

    # Create sample data
    temp_dir = Path("tests/tmp")
    temp_dir.mkdir(exist_ok=True)

    # Create sample mesh_readiness.json
    mesh_readiness = {
        "mesh_ready": True,
        "mesh_path": "/tmp/mesh.msh",
        "warnings": [],
    }
    mesh_readiness_path = temp_dir / "mesh_readiness.json"
    with open(mesh_readiness_path, 'w') as f:
        json.dump(mesh_readiness, f)

    # Create sample patch_map.json
    patch_map = {
        "patches": [
            {"patch_name": "inlet", "patch_type": "inlet"},
            {"patch_name": "outlet", "patch_type": "outlet"},
            {"patch_name": "walls", "patch_type": "wall"},
        ],
    }
    patch_map_path = temp_dir / "patch_map.json"
    with open(patch_map_path, 'w') as f:
        json.dump(patch_map, f)

    # Create service
    service = CasePlannerService(config=CasePlannerConfig())

    # Generate case plan
    output_dir = temp_dir / "output"
    output_dir.mkdir(exist_ok=True)

    try:
        case_plan = service.plan_case(
            case_id=1,
            mesh_readiness_path=str(mesh_readiness_path),
            patch_map_path=str(patch_map_path),
            output_dir=str(output_dir),
        )

        print(f"✓ Case plan generated")
        print(f"  - Case type: {case_plan.case_type.value}")
        print(f"  - Solver: {case_plan.solver.value}")
        print(f"  - Turbulence: {case_plan.turbulence_model.value}")
        print(f"  - Boundary conditions: {len(case_plan.boundary_conditions)}")
        print(f"  - Output: {output_dir / 'case_plan.json'}")

        return True
    except Exception as e:
        print(f"✗ Case planning failed: {e}")
        return False


def test_foam_generator():
    """Test Foam Case Generator service"""
    print_section("2. Testing Foam Case Generator Service")

    from services.foam_case_generator import FoamCaseGeneratorService, CaseGenerationConfig

    temp_dir = Path("tests/tmp")
    temp_dir.mkdir(exist_ok=True)

    # Create sample case_plan.json
    case_plan = {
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
            {"patch_name": "inlet", "role": "inlet", "field_name": "U", "bc_type": "fixedValue", "value": 10.0},
            {"patch_name": "outlet", "role": "outlet", "field_name": "p", "bc_type": "fixedValue", "value": 0.0},
            {"patch_name": "walls", "role": "wall", "field_name": "U", "bc_type": "fixedValue", "value": 0.0},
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

    case_plan_path = temp_dir / "case_plan.json"
    with open(case_plan_path, 'w') as f:
        json.dump(case_plan, f)

    # Create sample mesh_readiness.json
    mesh_readiness = {
        "mesh_ready": True,
        "mesh_path": "/tmp/mesh.msh",
        "warnings": [],
    }
    mesh_readiness_path = temp_dir / "mesh_readiness.json"
    with open(mesh_readiness_path, 'w') as f:
        json.dump(mesh_readiness, f)

    # Create sample patch_map.json
    patch_map = {
        "patches": [
            {"patch_name": "inlet", "patch_type": "inlet"},
            {"patch_name": "outlet", "patch_type": "outlet"},
            {"patch_name": "walls", "patch_type": "wall"},
        ],
    }
    patch_map_path = temp_dir / "patch_map.json"
    with open(patch_map_path, 'w') as f:
        json.dump(patch_map, f)

    # Create service
    service = FoamCaseGeneratorService(config=CaseGenerationConfig())

    output_dir = temp_dir / "case_output"

    try:
        result = service.generate_case(
            case_plan_path=str(case_plan_path),
            mesh_readiness_path=str(mesh_readiness_path),
            patch_map_path=str(patch_map_path),
            output_dir=str(output_dir),
        )

        print(f"✓ Case generation completed")
        print(f"  - Status: {result.status.value}")
        print(f"  - Files written: {result.total_files_written}")
        print(f"  - Successful: {result.successful_files}")
        print(f"  - Failed: {result.failed_files}")
        print(f"  - Case directory: {result.case_directory}")

        return True
    except Exception as e:
        print(f"✗ Case generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_boundary_mapper():
    """Test Boundary Condition Mapper"""
    print_section("3. Testing Boundary Condition Mapper")

    from services.foam_case_generator.boundary import BoundaryConditionMapper

    mapper = BoundaryConditionMapper()

    try:
        # Test inlet velocity mapping
        bc_type, value = mapper.map_boundary_condition(
            patch_name="inlet",
            role="inlet",
            field="U",
        )
        print(f"✓ Inlet velocity mapping")
        print(f"  - BC type: {bc_type}")
        print(f"  - Value: {value}")

        # Test wall velocity mapping
        bc_type, value = mapper.map_boundary_condition(
            patch_name="walls",
            role="wall",
            field="U",
        )
        print(f"✓ Wall velocity mapping")
        print(f"  - BC type: {bc_type}")
        print(f"  - Value: {value}")

        return True
    except Exception as e:
        print(f"✗ Boundary mapping failed: {e}")
        return False


def test_readiness_evaluator():
    """Test Solver Readiness Evaluator"""
    print_section("4. Testing Solver Readiness Evaluator")

    from services.foam_case_generator.readiness import SolverReadinessEvaluator

    temp_dir = Path("tests/tmp")
    temp_dir.mkdir(exist_ok=True)

    evaluator = SolverReadinessEvaluator()

    # Create a simple case directory
    case_dir = temp_dir / "test_case"
    case_dir.mkdir(exist_ok=True)

    # Create required directories
    (case_dir / "0").mkdir(exist_ok=True)
    (case_dir / "constant").mkdir(exist_ok=True)
    (case_dir / "system").mkdir(exist_ok=True)

    # Create sample case plan
    case_plan = {
        "case_id": 1,
        "solver": "simpleFoam",
        "turbulence_model": "kEpsilon",
    }

    try:
        readiness = evaluator.evaluate_readiness(
            case_directory=case_dir,
            case_plan=case_plan,
            patch_map={},
        )

        print(f"✓ Readiness evaluation completed")
        print(f"  - Solver ready: {readiness.solver_ready}")
        print(f"  - Can run with warnings: {readiness.can_run_with_warnings}")
        print(f"  - Missing inputs: {len(readiness.missing_inputs)}")
        print(f"  - Recommendation: {readiness.recommended_next_step}")

        return True
    except Exception as e:
        print(f"✗ Readiness evaluation failed: {e}")
        return False


def test_adapter_dictionary_io():
    """Test OpenFOAM Dictionary I/O Adapter"""
    print_section("5. Testing OpenFOAM Dictionary I/O Adapter")

    from adapters.openfoam import FoamDictionaryIO

    temp_dir = Path("tests/tmp")
    temp_dir.mkdir(exist_ok=True)

    io = FoamDictionaryIO()

    try:
        # Test dictionary formatting
        data = {
            "application": "simpleFoam",
            "startFrom": "latestTime",
            "endTime": 1000.0,
        }

        file_path = temp_dir / "test_dict"
        io.write_dictionary(
            file_path=file_path,
            data=data,
            file_class="dictionary",
            object_name="testDict",
            location="system",
        )

        print(f"✓ Dictionary write successful")
        print(f"  - File: {file_path}")

        # Test reading back
        read_data = io.read_dictionary(file_path)
        print(f"  - Read back: {list(read_data.keys())}")

        return True
    except Exception as e:
        print(f"✗ Dictionary I/O failed: {e}")
        return False


def test_adapter_case_layout():
    """Test OpenFOAM Case Layout Adapter"""
    print_section("6. Testing OpenFOAM Case Layout Adapter")

    from adapters.openfoam import CaseLayoutManager, CaseFile

    temp_dir = Path("tests/tmp")
    temp_dir.mkdir(exist_ok=True)

    manager = CaseLayoutManager(base_path=temp_dir)

    try:
        # Create case structure
        structure = manager.create_case_structure(case_id=1, project_id=1)

        print(f"✓ Case structure created")
        print(f"  - Case directory: {structure.get_case_directory()}")

        # Get file paths
        u_file = structure.get_file_path(CaseFile.U)
        print(f"  - U file path: {u_file}")

        return True
    except Exception as e:
        print(f"✗ Case layout failed: {e}")
        return False


def run_all_smoke_tests():
    """Run all smoke tests"""
    print_section("Step 5 Smoke Test Suite")
    print("Testing OpenFOAM Case Generator components")

    results = []

    results.append(("Case Planner", test_case_planner()))
    results.append(("Foam Generator", test_foam_generator()))
    results.append(("Boundary Mapper", test_boundary_mapper()))
    results.append(("Readiness Evaluator", test_readiness_evaluator()))
    results.append(("Dictionary I/O", test_adapter_dictionary_io()))
    results.append(("Case Layout", test_adapter_case_layout()))

    # Summary
    print_section("Smoke Test Summary")
    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n✓ All smoke tests passed!")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit_code = run_all_smoke_tests()
    sys.exit(exit_code)
