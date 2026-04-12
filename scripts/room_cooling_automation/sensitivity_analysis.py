import os
import subprocess
import time

BASE_CASE_DIR = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007100/cases_new/case4_cd_nozzle"
DOCKER_CMD = "/usr/local/bin/docker exec gifted_fermi"
OF_SOURCE = "source /opt/openfoam10/etc/bashrc"

cases = [
    {"name": "baseline", "Ct": 1.0, "dw": 1.1},
    {"name": "high_speed", "Ct": 1.5, "dw": 1.1},
    {"name": "restricted_door", "Ct": 1.0, "dw": 0.8},
    {"name": "open_flow", "Ct": 1.0, "dw": 1.5},
]

def run_case(case):
    name = case['name']
    target = f"{BASE_CASE_DIR}/study_{name}"
    
    print(f"--- Running Case: {name} (Ct={case['Ct']}, dw={case['dw']}) ---")
    
    # 1. Setup on host
    subprocess.run(["python3", "setup_high_fidelity.py", target, str(case['Ct']), str(case['dw'])])
    
    # 2. Run in Docker
    # Note: Case dir inside docker matches the host volume mount path /case/
    # Actually, the container mounts BASE_CASE_DIR to /case/ (assuming based on previous paths)
    docker_path = f"/case/study_{name}"
    
    cmd = f"{OF_SOURCE} && cd {docker_path} && blockMesh && topoSet && createPatch -overwrite && buoyantFoam > log.buoyantFoam 2>&1"
    subprocess.run(f"{DOCKER_CMD} /bin/bash -c \"{cmd}\"", shell=True)
    
    # 3. Postprocess
    print(f"Postprocessing {name}...")
    post_cmd = f"{OF_SOURCE} && cd {docker_path} && postProcess -func 'patchAverage(T, patch=door)'"
    subprocess.run(f"{DOCKER_CMD} /bin/bash -c \"{post_cmd}\"", shell=True)
    
    # 4. Extract Result
    res_file = f"{target}/postProcessing/patchAverage(T,patch=door)/0/surfaceFieldValue.dat"
    try:
        with open(res_file, "r") as f:
            lines = f.readlines()
            # Last line has the 400 step value
            last_line = lines[-1].strip().split()
            t_avg = float(last_line[1]) - 273.15 # Convert to Celsius
            return t_avg
    except Exception as e:
        print(f"Error extracting data for {name}: {e}")
        return None

if __name__ == "__main__":
    results = {}
    for case in cases:
        t_avg = run_case(case)
        results[case['name']] = t_avg
        print(f"Result for {case['name']}: T_door_avg = {t_avg:.2f} C")

    print("\n--- Sensitivity Study Summary ---")
    for name, t in results.items():
        print(f"{name}: {t:.2f} C")
