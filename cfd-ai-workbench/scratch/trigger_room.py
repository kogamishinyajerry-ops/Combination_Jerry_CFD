import sys
import os
from pathlib import Path
import time

PROJECT_ROOT = os.path.abspath("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench")
sys.path.append(PROJECT_ROOT)

from apps.web.pages.demo import RealSolverBridge

bridge = RealSolverBridge()
print("Starting bridge for ROOM case...")

case_path = "workspace/projects/project_007100/cases_new/case4_cd_nozzle/room_simple_cfd"
solver = "simpleFoam"

streamer = bridge.stream_solver(case_path, solver)

print("Receiving logs...")
updates_received = 0
for update in streamer:
    if update.get('done'):
        print("\n\nSolver completed.")
        break
    
    if update['iterations']:
        updates_received += 1
        if updates_received % 5 == 0:
            print(f"\nIteration: {update['iterations'][-1]}")
            print(f"Residual p: {update['residuals']['p'][-1]:.4e}")
            print(f"Residual U: {update['residuals']['U'][-1]:.4e}")
