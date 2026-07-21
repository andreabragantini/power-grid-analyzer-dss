import os
import pandas as pd
from tabulate import tabulate
from tabulate import tabulate


# =========================
# 1. LOAD DATA
# =========================

base_ts = "data/time_series"
base_ev = "data/events"

df_v = pd.read_parquet(os.path.join(base_ts, "voltage_summary.parquet"))
df_t = pd.read_parquet(os.path.join(base_ts, "trafo_summary.parquet"))
df_l = pd.read_parquet(os.path.join(base_ts, "line_summary.parquet"))

df_v_viol = pd.read_parquet(os.path.join(base_ev, "voltage_violations.parquet"))
df_t_viol = pd.read_parquet(os.path.join(base_ev, "trafo_overloads.parquet"))
df_l_viol = pd.read_parquet(os.path.join(base_ev, "line_overloads.parquet"))


# =========================
# 2. GLOBAL PARAMS
# =========================
n_steps = df_v['time'].nunique()
TOP_N = 10


# =========================
# 3. TRANSFORMER RANKING
# =========================
trafo_rank = df_t_viol.groupby('transformer').agg(
    n_viol=('loading', 'count'),
    n_crit=('type', lambda x: (x == 'CRIT').sum()),
    max_loading=('loading', 'max'),
    avg_loading=('loading', 'mean')
).reset_index()

trafo_rank['viol_rate'] = trafo_rank['n_viol'] / n_steps
trafo_rank['crit_rate'] = trafo_rank['n_crit'] / n_steps

trafo_rank = trafo_rank.sort_values(by='crit_rate', ascending=False)

# PRINT TOP N
top_trafo = trafo_rank.head(TOP_N)
print("\nTop Transformers (by critical overload frequency):")
print(top_trafo)


# =========================
# 4. LINE RANKING
# =========================
line_rank = df_l_viol.groupby('line').agg(
    n_viol=('loading', 'count'),
    n_crit=('type', lambda x: (x == 'CRIT').sum()),
    max_loading=('loading', 'max'),
    avg_loading=('loading', 'mean')
).reset_index()

line_rank['viol_rate'] = line_rank['n_viol'] / n_steps
line_rank['crit_rate'] = line_rank['n_crit'] / n_steps

line_rank = line_rank.sort_values(by='n_viol', ascending=False)
top_lines = line_rank.head(TOP_N)

print("\nTop Lines (by number of violation):")
print(top_lines)


# =========================
# 5. VOLTAGE BUS RANKING
# =========================
bus_rank = df_v_viol.groupby('bus').agg(
    n_viol=('v_pu', 'count'),
    n_crit=('type', lambda x: x.str.contains('CRIT').sum()),
    v_min=('v_pu', 'min'),
    v_max=('v_pu', 'max')
).reset_index()

bus_rank['viol_rate'] = bus_rank['n_viol'] / n_steps
bus_rank['crit_rate'] = bus_rank['n_crit'] / n_steps

bus_rank = bus_rank.sort_values(by='crit_rate', ascending=False)

top_buses = bus_rank.head(TOP_N)

print("\nTop Buses (by critical rate):")
print(top_buses)

print("\nNOTE: in this balanced version of the grid, there is no analysis of the different"
      "phases. The value is the same in every phase since the system is balanced. Therefore"
      "a voltage violation results in 3 violations (one per phase) and the same for the critical ones."
      "This is why you have more violations that time steps.")


# =========================
# 6. SAVE RESULTS
# =========================

out_dir = "results"

with open(os.path.join(out_dir, "top_violations_transformers.txt"), "w") as f:
    f.write(tabulate(top_trafo, headers="keys", tablefmt="pretty"))
with open(os.path.join(out_dir, "top_violations_lines.txt"), "w") as f:
    f.write(tabulate(top_lines, headers="keys", tablefmt="pretty"))
with open(os.path.join(out_dir, "top_violations_buses.txt"), "w") as f:
    f.write(tabulate(top_buses, headers="keys", tablefmt="pretty"))