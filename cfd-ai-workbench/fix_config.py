with open('services/case_planner/config.py', 'r') as f:
    lines = f.readlines()
lines = [l for l in lines if 'from __future__ import annotations' not in l]
lines.insert(0, "from __future__ import annotations\n")
with open('services/case_planner/config.py', 'w') as f:
    f.writelines(lines)
