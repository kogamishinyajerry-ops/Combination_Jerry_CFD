import asyncio
import pytest
from services.autopilot.openfoam_manager import OpenFOAMExecutionManager

@pytest.mark.asyncio
async def test_openfoam_execution_success(tmp_path):
    manager = OpenFOAMExecutionManager(str(tmp_path))
    # Test a simple echo that simulates blockMesh
    success, code, diag = await manager.execute_binary("echo", ["Creating block mesh..."])
    assert success is True
    assert code == 0

@pytest.mark.asyncio
async def test_openfoam_execution_divergence(tmp_path):
    manager = OpenFOAMExecutionManager(str(tmp_path))
    # Simulate a crashing script
    # We create a temporary script that outputs "FOAM FATAL ERROR" and exits
    script_content = "#!/bin/bash\n\necho 'Starting simpleFoam...'\necho 'FOAM FATAL ERROR: Continuity error exceeded.'\n"
    script_path = tmp_path / "mock_simpleFoam.sh"
    script_path.write_text(script_content)
    script_path.chmod(0o755)
    
    success, code, diag = await manager.execute_binary(str(script_path), [])
    assert success is False
    assert "Fatal Regex Match: FOAM FATAL ERROR" in diag

