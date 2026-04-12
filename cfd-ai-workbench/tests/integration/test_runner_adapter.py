"""
Test Runner Docker Adapter

Tests the integration between RunnerService and Docker-based OpenFOAM.
"""

import sys
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from services.runner.adapters import DockerRunnerAdapter, get_default_runner_adapter


def test_adapter_availability():
    """Test if Docker adapter is available"""
    print("\n" + "=" * 50)
    print("Test 1: Docker Adapter Availability")
    print("=" * 50)

    adapter = get_default_runner_adapter()

    if adapter._adapter.is_available():
        print("✅ Docker adapter is available")
        return True
    else:
        print("❌ Docker adapter is not available")
        print("   Please ensure the container is running")
        return False


def test_case_info():
    """Test getting case information"""
    print("\n" + "=" * 50)
    print("Test 2: Get Case Info")
    print("=" * 50)

    adapter = get_default_runner_adapter()

    # Test with existing case
    case_info = adapter.check_status("pitzDaily")
    print(f"Case: pitzDaily")
    print(f"  Exists: {case_info.get('exists', False)}")
    print(f"  Has Mesh: {case_info.get('has_mesh', False)}")
    print(f"  Has System: {case_info.get('has_system', False)}")

    if case_info.get("log_files"):
        print(f"  Log Files: {[f.name for f in case_info['log_files']]}")

    return case_info.get("exists", False)


def test_run_case():
    """Test running a case"""
    print("\n" + "=" * 50)
    print("Test 3: Run Case (pitzDaily)")
    print("=" * 50)

    adapter = get_default_runner_adapter()

    print("🚀 Starting case run...")
    result = adapter.run_case(
        case_name="pitzDaily",
        solver="simpleFoam",
        check_mesh_first=False,  # Skip mesh check for speed
    )

    print(f"\n📊 Results:")
    print(f"   Success: {result.get('success', False)}")

    if "error" in result:
        print(f"   Error: {result['error']}")
        return False

    if "solver_result" in result:
        solver_result = result["solver_result"]
        print(f"   Solver Success: {solver_result.get('success', False)}")
        print(f"   Duration: {solver_result.get('duration', 0):.2f}s")
        print(f"   Exit Code: {solver_result.get('exit_code', 'N/A')}")

    if "mesh_check" in result and result["mesh_check"]:
        mesh_check = result["mesh_check"]
        print(f"   Mesh Check: {mesh_check.get('success', 'N/A')}")

    return result.get("success", False)


def test_full_workflow():
    """Test the full workflow"""
    print("\n" + "=" * 50)
    print("Test 4: Full Workflow")
    print("=" * 50)

    adapter = get_default_runner_adapter()

    # For full workflow, we need to use the internal adapter
    docker_adapter = adapter._adapter

    print("🚀 Running full workflow (blockMesh + simpleFoam)...")

    # This will run blockMesh then simpleFoam
    workflow_result = docker_adapter.run_full_workflow(
        case_name="pitzDaily",
        solver="simpleFoam",
    )

    print(f"\n📊 Workflow Results:")
    print(f"   Overall Success: {workflow_result.get('success', False)}")
    print(f"   Started: {workflow_result.get('started_at', 'N/A')}")
    print(f"   Completed: {workflow_result.get('completed_at', 'N/A')}")

    if "steps" in workflow_result:
        for step, step_result in workflow_result["steps"].items():
            print(f"\n   {step}:")
            print(f"      Success: {step_result.get('success', False)}")
            print(f"      Duration: {step_result.get('duration', 0):.2f}s")

    if "solver_results" in workflow_result:
        solver_results = workflow_result["solver_results"]
        print(f"\n   Solver Analysis:")
        print(f"      Status: {solver_results.get('completion_status', 'N/A')}")

    return workflow_result.get("success", False)


def main():
    """Run all tests"""
    print("\n" + "🎯" * 20)
    print("Runner Docker Adapter - Integration Tests")
    print("🎯" * 20)

    tests = [
        ("Adapter Availability", test_adapter_availability),
        ("Case Info", test_case_info),
        ("Run Case", test_run_case),
        ("Full Workflow", test_full_workflow),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Test '{name}' raised exception:")
            print(f"   {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary")
    print("=" * 50)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} - {name}")

    print(f"\n   Total: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
