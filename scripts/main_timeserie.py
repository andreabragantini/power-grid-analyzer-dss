"""
IMPORTANT: script to be run with python interpreter "opendss_py3" (python3 is required)
NB: the script calls for the DSS file in the current directory.
"""
#%% 
import os, sys
import subprocess
import dss
import time
import pandas as pd
import numpy as np
from tqdm import tqdm
from tabulate import tabulate
from aux_fun_timeseries import bus_voltage_monitor, transformer_monitor, voltage_violation_monitor, line_monitor

# Check current directory
proj_dir = os.getcwd()
print(f"cwd = {proj_dir}")

# --- CONFIG: change this to switch between cases ---
case_name = "lv-medium-76buses"
#case_name = "mv-lv-large-3200buses"
# ---------------------------------------------------

# Add scripts/ to sys.path so local imports work
sys.path.insert(0, os.path.join(proj_dir, "scripts"))

# Set up DSS engine
dss_engine = dss.DSS
DSSText = dss_engine.Text
DSSCircuit = dss_engine.ActiveCircuit
DSSSolution = dss_engine.ActiveCircuit.Solution
ControlQueue = dss_engine.ActiveCircuit.CtrlQueue
dss_engine.AllowForms = 0

# Compile the OpenDSS model file
dss_file = f"cases/{case_name}/Master_Timeseries.dss"
DSSText.Command = f'Compile "{dss_file}"'
print(f"Compiled DSS file: {dss_file}")

### Timeseries Simulation Settings
# Set control mode and voltage base
DSSText.Command = 'set controlmode=static'

# take the number of steps from the Loadshapes in the DSS files
n_steps = DSSCircuit.LoadShapes.Npts


#%% Circuit summary

# Circuit elements
bus_names = DSSCircuit.AllBusNames
n_buses = len(bus_names)
transformers = DSSCircuit.Transformers.AllNames
n_trafos = len(transformers)
lines = DSSCircuit.Lines.AllNames
n_lines = len(lines)
pvs = DSSCircuit.Generators.AllNames
n_pvs = 0 if 'NONE' in pvs else len(pvs)
loads = DSSCircuit.Loads.AllNames
n_loads = len(loads)

# Organize your data into a list of lists
summary_data = [
    ["Buses", n_buses],
    ["Transformers", n_trafos],
    ["Lines", n_lines],
    ["PV Systems", n_pvs],
    ["Loads", n_loads]
]

# Print grid data
print(tabulate(summary_data, headers=["Element Type", "Count"], tablefmt="grid"))

# Print DSS simulation mode settings
print(f"\nDSS Simulation Mode: {DSSSolution.Mode}")
print(f"DSS Step Size: {DSSSolution.StepSize} seconds")
print(f"DSS Number of Steps: {n_steps}")

#%% Pre allocate python structure to store results
voltage_summary = []
voltage_violations = []

trafo_summary = []
trafo_violations = []

line_summary = []
line_violations = []

#%% RUN
print("Starting time-series simulation...")
start_time = time.time()
for t in tqdm(range(n_steps)):
    #print(f"Time step: {t}")

    DSSSolution.Solve()
    # Check convergence
    if not DSSSolution.Converged:
        print("Message: The Solution Did Not Converge\n")

    # Extract the results
    # VOLTAGES
    summary, viol = voltage_violation_monitor(bus_names, DSSCircuit, t)
    voltage_summary.append(summary)
    if len(viol) > 0:
        voltage_violations.extend(viol)
    #    print(f"Time step {t}: Voltage violations found!")

    # TRANSFORMERS
    summary, viol = transformer_monitor(DSSCircuit, t)
    trafo_summary.append(summary)
    if len(viol) > 0:
        trafo_violations.extend(viol)
    #    print(f"Time step {t}: Trafo violations found!")

    # LINES
    summary, viol = line_monitor(DSSCircuit, t)
    line_summary.append(summary)
    if viol:
        line_violations.extend(viol)
    #    print(f"Time step {t}: Line violations found!")


end_time = time.time()
print(f"Simulation time: {end_time - start_time} sec")

# Reset to default values after simulation
#dss.Basic.ClearAll()

print("Simulation completed and results exported.")


#%% SAVE RESULTS
results_dir = os.path.join(proj_dir, "results", case_name, "plots")
os.makedirs(results_dir, exist_ok=True)

data_dir = os.path.join(proj_dir, "data", case_name)
folders = ["time_series", "events"]
for f in folders:
    os.makedirs(os.path.join(data_dir, f), exist_ok=True)

# Save summary to a text file
with open(os.path.join(proj_dir, "results", case_name, "circuit_summary.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(summary_data, headers=["Element Type", "Count"], tablefmt="fancy_grid"))

print("\nSaving results to excell...")
start_save = time.time()

### Save time series KPIs
df_v = pd.DataFrame(voltage_summary)
df_t = pd.DataFrame(trafo_summary)
df_l = pd.DataFrame(line_summary)

df_v.to_parquet(os.path.join(data_dir, "time_series", "voltage_summary.parquet"), index=False, engine='pyarrow')
df_t.to_parquet(os.path.join(data_dir, "time_series", "trafo_summary.parquet"), index=False, engine='pyarrow')
df_l.to_parquet(os.path.join(data_dir, "time_series", "line_summary.parquet"), index=False, engine='pyarrow')

### Save events
# --- Voltage violations ---
if len(voltage_violations) > 0:
    df_v_viol = pd.DataFrame(
        voltage_violations,
        columns=['time', 'bus', 'phase', 'v_pu', 'type']
    )
else:
    df_v_viol = pd.DataFrame(columns=['time', 'bus', 'phase', 'v_pu', 'type'])

df_v_viol.to_parquet(os.path.join(data_dir, "events", "voltage_violations.parquet"), index=False)

# --- Transformer overloads ---
if len(trafo_violations) > 0:
    df_t_viol = pd.DataFrame(
        trafo_violations,
        columns=['time', 'transformer', 'loading', 'type']
    )
else:
    df_t_viol = pd.DataFrame(columns=['time', 'transformer', 'loading', 'type'])

df_t_viol.to_parquet(os.path.join(data_dir, "events", "trafo_overloads.parquet"), index=False)

# --- Line overloads ---
if len(line_violations) > 0:
    df_l_viol = pd.DataFrame(
        line_violations,
        columns=['time', 'line', 'loading', 'type']
    )
else:
    df_l_viol = pd.DataFrame(columns=['time', 'line', 'loading', 'type'])

df_l_viol.to_parquet(os.path.join(data_dir, "events", "line_overloads.parquet"), index=False)

end_save = time.time()
print("Saving completed.")
print(f"Time elapsed: {end_save - start_save:.2f} seconds.")
print(f"Files saved in: {os.path.abspath(data_dir)}")

#%% POST-PROCESSING
# Use sys.executable to ensure it uses the same python environment
python_exe = sys.executable

print("\nStarting post-processing...")
start_post = time.time()

script_dir = os.path.join(proj_dir, "scripts")
scripts = [
    "postprocess_time.py",
    "postprocess_space.py",
    "postprocess_losses.py",
    "postprocess_ranking.py"
]

for script in scripts:
    script_path = os.path.join(script_dir, script)
    print(f"\nRunning {script}...")
    # This safely handles spaces in the path
    subprocess.run([python_exe, script_path], cwd=proj_dir, check=True)

end_post = time.time()
print(f"Post-processing completed. Time elapsed: {end_post - start_post:.2f} seconds.")


