import os
import pandas as pd
import matplotlib.pyplot as plt
from tabulate import tabulate

# =========================
# 1. LOAD DATA
# =========================

case_name = "lv-medium-76buses"
base_dir = f"data/{case_name}/time_series"

df_v = pd.read_parquet(os.path.join(base_dir, "voltage_summary.parquet"))
df_t = pd.read_parquet(os.path.join(base_dir, "trafo_summary.parquet"))
df_l = pd.read_parquet(os.path.join(base_dir, "line_summary.parquet"))

# =========================
# 2. BUILD TIME AXIS
# =========================

start = pd.Timestamp("2025-12-01 00:00:00")

df_v['datetime'] = start + pd.to_timedelta(df_v['time'] * 30, unit='min')
df_t['datetime'] = start + pd.to_timedelta(df_t['time'] * 30, unit='min')
df_l['datetime'] = start + pd.to_timedelta(df_l['time'] * 30, unit='min')

# =========================
# 3. CREATE PLOTS FOLDER
# =========================

plot_dir = f"results/{case_name}/plots/time"
os.makedirs(plot_dir, exist_ok=True)

# =========================
# 4. VOLTAGE ANALYSIS
# =========================

# Helper for formatting x-axis
def format_time_axis(ax):
    ax.tick_params(axis='x', rotation=45)
    ax.grid(True)

plt.figure(figsize=(12, 5))

plt.plot(df_v['datetime'], df_v['v_min'], label='Vmin')
plt.plot(df_v['datetime'], df_v['v_max'], label='Vmax')

# thresholds
plt.axhline(0.95, color='orange', linestyle='--', label='Warning')
plt.axhline(0.92, color='red', linestyle='--', label='Critical')
plt.axhline(1.05, color='orange', linestyle='--')
plt.axhline(1.08, color='red', linestyle='--')

plt.title("Voltage Envelope - December 2025")
plt.legend()
format_time_axis(plt.gca())

plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "voltage_envelope.png"))
plt.close()

# Voltage violations count
plt.figure(figsize=(12, 5))

plt.plot(df_v['datetime'], df_v['n_warn_low'] + df_v['n_warn_high'],
         color='orange', label='Warning')

plt.plot(df_v['datetime'], df_v['n_crit_low'] + df_v['n_crit_high'],
         color='red', label='Critical')

plt.title("Voltage Violations Count")
plt.legend()
format_time_axis(plt.gca())

plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "voltage_violations.png"))
plt.close()

# =========================
# 5. TRANSFORMER ANALYSIS
# =========================

plt.figure()
plt.plot(df_t['datetime'], df_t['max_loading'])
plt.axhline(0.7, color='orange', linestyle='--', label='Warning')
plt.axhline(0.9, color='red', linestyle='--', label='Critical')
plt.title("Max Transformer Loading")
format_time_axis(plt.gca())
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "trafo_loading.png"))
plt.close()

plt.figure()
plt.plot(df_t['datetime'], df_t['total_losses_kw'])
plt.title("Total Transformer Losses")
plt.ylabel("Losses (kW)")
format_time_axis(plt.gca())
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "trafo_losses.png"))
plt.close()

plt.figure(figsize=(12, 5))
plt.plot(df_t['datetime'], df_t['n_warn'], color='orange', label='Warning')
plt.plot(df_t['datetime'], df_t['n_crit'], color='red', label='Critical')
plt.title("Transformer Overloads Count")
plt.legend()
format_time_axis(plt.gca())
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "trafo_violations.png"))
plt.close()

# =========================
# 6. LINE ANALYSIS
# =========================

plt.figure()
plt.plot(df_l['datetime'], df_l['max_loading'])
plt.axhline(0.7, color='orange', linestyle='--', label='Warning')
plt.axhline(0.9, color='red', linestyle='--', label='Critical')
plt.title("Max Line Loading")
format_time_axis(plt.gca())
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "line_loading.png"))
plt.close()

plt.figure()
plt.plot(df_l['datetime'], df_l['total_losses_kw'])
plt.title("Total Line Losses")
format_time_axis(plt.gca())
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "line_losses.png"))
plt.close()

plt.figure(figsize=(12, 5))
plt.plot(df_l['datetime'], df_l['n_warn'], color='orange', label='Warning')
plt.plot(df_l['datetime'], df_l['n_crit'], color='red', label='Critical')
plt.title("Line Overloads Count")
plt.legend()
format_time_axis(plt.gca())
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "line_violations.png"))
plt.close()

# =========================
# 7. LOSSES TRAFOS VS LINES
# =========================

plt.figure(figsize=(12, 5))
plt.plot(df_t['datetime'], df_t['total_losses_kw'], label='Transformers')
plt.plot(df_l['datetime'], df_l['total_losses_kw'], label='Lines')
plt.title("Network Losses Over Time")
plt.legend()
format_time_axis(plt.gca())
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "losses.png"))
plt.close()



print("Time analysis completed. Plots saved.")