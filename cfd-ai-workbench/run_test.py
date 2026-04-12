import asyncio
from services.autopilot.openfoam_manager import OpenFOAMExecutionManager

async def test_all():
    print("Test 1: Success Echo")
    manager = OpenFOAMExecutionManager(".")
    success, code, diag = await manager.execute_binary("echo", ["Creating block mesh..."])
    if success and code == 0:
        print("✅ Success test passed.")
    else:
        print("❌ Success test failed.", diag)
        
    print("\nTest 2: Mock Divergence Script")
    script = "#!/bin/bash\necho 'Starting simpleFoam...'\necho 'FOAM FATAL ERROR: Continuity error exceeded.'\n"
    with open("mock_simpleFoam.sh", "w") as f:
        f.write(script)
    import os
    os.chmod("mock_simpleFoam.sh", 0o755)
    
    success, code, diag = await manager.execute_binary("./mock_simpleFoam.sh", [])
    if not success and "Fatal Regex Match: FOAM FATAL ERROR" in diag:
        print("✅ Divergence detection passed.")
    else:
        print("❌ Divergence detection failed.", diag)

if __name__ == "__main__":
    asyncio.run(test_all())
