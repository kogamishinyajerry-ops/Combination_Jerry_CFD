import sys
import os
from pathlib import Path

PROJECT_ROOT = os.path.abspath("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench")
sys.path.append(PROJECT_ROOT)

from adapters.openfoam.docker_client import OpenFOAMDockerClient
client = OpenFOAMDockerClient()

res = client.execute(
    command="simpleFoam", 
    working_dir="/workspace/cfd-ai-workbench/workspace/projects/project_007100/cases/case2_backward_step",
    timeout=10
)

print(f"Success: {res.success}")
print(f"Exit Code: {res.exit_code}")
print(f"Stdout length: {len(res.stdout)}")
print(f"Stderr: {res.stderr}")
print("Stdout prefix:", res.stdout[:500])
