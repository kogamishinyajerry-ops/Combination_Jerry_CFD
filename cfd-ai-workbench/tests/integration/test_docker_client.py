"""
Test OpenFOAM Docker Client

This script tests the Docker-based OpenFOAM adapter.
"""

import sys
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from adapters.openfoam import OpenFOAMDockerClient, get_default_client


def test_connection():
    """Test Docker connection"""
    print("\n" + "=" * 50)
    print("Test 1: Docker Connection")
    print("=" * 50)

    client = get_default_client()

    if client.is_running():
        print("✅ Container is running")
    else:
        print("❌ Container is not running")
        print("   Start with: docker start cfd-openfoam")
        return False

    return True


def test_execute_command():
    """Test command execution"""
    print("\n" + "=" * 50)
    print("Test 2: Command Execution")
    print("=" * 50)

    client = get_default_client()

    result = client.execute("pwd")
    print(f"Command: pwd")
    print(f"Success: {result.success}")
    print(f"Output: {result.stdout.strip()}")
    print(f"Duration: {result.duration_seconds:.2f}s")

    return result.success


def test_openfoam_version():
    """Test OpenFOAM version detection"""
    print("\n" + "=" * 50)
    print("Test 3: OpenFOAM Version")
    print("=" * 50)

    client = get_default_client()

    result = client.execute("echo $WM_PROJECT_VERSION")
    if result.success:
        version = result.stdout.strip()
        print(f"✅ OpenFOAM Version: {version}")
        return True
    else:
        print("❌ Failed to get OpenFOAM version")
        return False


def test_simple_case():
    """Test running pitzDaily case"""
    print("\n" + "=" * 50)
    print("Test 4: Run pitzDaily Case")
    print("=" * 50)

    client = get_default_client()

    # Check if case exists
    case_path = "pitzDaily"
    case_full = Path(client.workspace_host) / case_path

    if not case_full.exists():
        print(f"📁 Copying pitzDaily case to workspace...")
        result = client.execute(
            f"cp -r /opt/openfoam10/tutorials/incompressible/simpleFoam/pitzDaily {client.workspace_container}/"
        )
        if not result.success:
            print(f"❌ Failed to copy case: {result.stderr}")
            return False

    print(f"🚀 Running simpleFoam on {case_path}...")

    # Run full workflow
    workflow_result = client.run_full_workflow(case_path, solver="simpleFoam")

    print(f"\n📊 Workflow Results:")
    print(f"   Success: {workflow_result.get('success', False)}")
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
        print(f"      Completion Status: {solver_results.get('completion_status', 'N/A')}")
        print(f"      Final Residuals: {solver_results.get('final_residuals', {})}")

    return workflow_result.get("success", False)


def test_mesh_check():
    """Test mesh quality check"""
    print("\n" + "=" * 50)
    print("Test 5: Mesh Quality Check")
    print("=" * 50)

    client = get_default_client()
    case_path = "pitzDaily"

    print(f"🔍 Running checkMesh on {case_path}...")
    mesh_info = client.check_mesh(case_path)

    if "error" in mesh_info:
        print(f"❌ Mesh check failed: {mesh_info['error']}")
        return False

    print(f"✅ Mesh check completed")
    return True


def main():
    """Run all tests"""
    print("\n" + "🎯" * 20)
    print("OpenFOAM Docker Client - Integration Tests")
    print("🎯" * 20)

    tests = [
        ("Docker Connection", test_connection),
        ("Command Execution", test_execute_command),
        ("OpenFOAM Version", test_openfoam_version),
        ("Mesh Quality Check", test_mesh_check),
        ("Run Simple Case", test_simple_case),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Test '{name}' raised exception:")
            print(f"   {e}")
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
