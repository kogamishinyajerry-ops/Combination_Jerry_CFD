import re
with open('services/case_planner/config.py', 'r') as f:
    code = f.read()
code = re.sub(r'([a-zA-Z_0-9]+)\s*\|\s*None', r'Optional[\1]', code)
with open('services/case_planner/config.py', 'w') as f:
    f.write(code)
