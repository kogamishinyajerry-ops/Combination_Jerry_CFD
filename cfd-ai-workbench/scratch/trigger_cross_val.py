import sys
import os
from pathlib import Path

PROJECT_ROOT = os.path.abspath("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench")
sys.path.append(PROJECT_ROOT)

from apps.web.pages.demo import RealSolverBridge, CASES

bridge = RealSolverBridge()

test_cases = ["BFS", "LDC"]

for cid in test_cases:
    case_data = CASES[cid]
    case_path = case_data["real_path"]
    solver = case_data["solver"]
    
    print(f"\n{'='*50}")
    print(f"Starting Cross-Validation for Case: {cid} ({solver})")
    print(f"Path: {case_path}")
    print(f"{'='*50}")
    
    streamer = bridge.stream_solver(case_path, solver)
    
    updates_received = 0
    final_p = 0
    final_U = 0
    iterations = 0
    
    for update in streamer:
        if update.get('done'):
            print(f"\n[✓] {cid} Solver fully completed.")
            break
        
        if update['iterations']:
            updates_received += 1
            iterations = update['iterations'][-1]
            final_p = update['residuals']['p'][-1]
            final_U = update['residuals']['U'][-1]
            
            if updates_received % 10 == 0:
                print(f" -> Iteration {iterations:4d} | res_P: {final_p:.4e} | res_U: {final_U:.4e}")
                
    print(f"\n[Summary {cid}] -> Reached Iteration {iterations}. Final Residuals: P={final_p:.4e}, U={final_U:.4e}")
