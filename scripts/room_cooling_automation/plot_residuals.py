import matplotlib.pyplot as plt
import re

log_file = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/scripts/room_cooling_automation/simpleFoam.log"
# Let's extract from the container first
# Actually we can just run this inside Python
import subprocess
out = subprocess.run(
    ["/usr/local/bin/docker", "exec", "gifted_fermi", "cat", "/case/room_simple_cfd/log.simpleFoam"],
    capture_output=True, text=True
)
log_data = out.stdout

if not log_data:
    # Just in case we didn't redirect simpleFoam to log.simpleFoam
    # Wait, the previous run didn't output to log.simpleFoam! It outputted to stdout!
    pass
