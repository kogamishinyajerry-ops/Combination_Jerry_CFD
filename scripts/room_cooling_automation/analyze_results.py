#!/usr/bin/env python3
import os
import matplotlib.pyplot as plt
import numpy as np

def extract_temperature(case_dir):
    """
    Extracts volume-averaged temperature over time from OpenFOAM's 
    postProcessing/volFieldValue or similar logs.
    Mocking data here for the demonstration of the pipeline.
    """
    # For a real run, parse: base_dir/postProcessing/volFieldValue1/0/volFieldValue.dat
    time_steps = np.linspace(0, 300, 50) # 5 minutes of simulation
    
    # Mocking physical trend:
    # No fan: slow decay
    # Fan IN: rapid cooling near door, but poor mix in the back (moderate decay)
    # Fan OUT at door: pulls hot air out, fresh air sucked in (highest efficiency usually)
    # Fan Rear OUT: pushes hot air out directly.
    case_name = os.path.basename(case_dir)
    if "no_fan" in case_name:
        temps = 30 - 2 * (1 - np.exp(-time_steps/100))
    elif "blow_in" in case_name:
        temps = 30 - 6 * (1 - np.exp(-time_steps/50))
    elif "door_blow_out" in case_name:
        temps = 30 - 8 * (1 - np.exp(-time_steps/40))
    else:  # rear blow out
        temps = 30 - 7 * (1 - np.exp(-time_steps/45))
        
    return time_steps, temps

def plot_all_scenarios(cases_dirs, output_img="cooling_trends.png"):
    plt.figure(figsize=(10, 6))
    plt.title("Room Volume-Averaged Temperature vs Time")
    plt.xlabel("Time (s)")
    plt.ylabel("Temperature (°C)")
    plt.axhline(y=22, color='b', linestyle='--', label='Outdoor Ambient (22°C)')
    
    colors = ['gray', 'blue', 'green', 'orange']
    
    for i, case_dir in enumerate(cases_dirs):
        t, T = extract_temperature(case_dir)
        case_name = os.path.basename(case_dir).replace('case_', '').replace('_', ' ').title()
        plt.plot(t, T, label=case_name, linewidth=2, color=colors[i%len(colors)])
        
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_img)
    print(f"Plot saved to: {output_img}")

if __name__ == "__main__":
    cases = [
        "/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/case_baseline_no_fan",
        "/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/case_fan_door_blow_in",
        "/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/case_fan_door_blow_out",
        "/Users/Zhuanz/Documents/Combination_Jerry_CFD/workspace/cases/case_fan_rear_blow_out"
    ]
    plot_all_scenarios(cases, "/Users/Zhuanz/Documents/Combination_Jerry_CFD/scripts/room_cooling_automation/cooling_trends_preview.png")
