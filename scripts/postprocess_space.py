import os, sys
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import matplotlib.colors as colors
from tabulate import tabulate
from aux_fun_misc import parse_transformers_dss, parse_lines_dss, build_line_geometry, plot_grid_background2


# =========================
# 1. LOAD DATA
# =========================

case_name = "lv-medium-76buses"
events_dir = f"data/{case_name}/events"
static_dir = f"cases/{case_name}/"

coords_file = os.path.join(static_dir, "BusCoords.csv")
if not os.path.exists(coords_file):
    print(f"BusCoords.csv not found in {static_dir} — skipping spatial plots.")
    sys.exit(0)

bus_coords = pd.read_csv(coords_file)

df_v_viol = pd.read_parquet(os.path.join(events_dir, "voltage_violations.parquet"))
df_t_viol = pd.read_parquet(os.path.join(events_dir, "trafo_overloads.parquet"))
df_l_viol = pd.read_parquet(os.path.join(events_dir, "line_overloads.parquet"))

df_trafo_map = parse_transformers_dss(f"cases/{case_name}/Transformers.dss")
try:
    df_lines_mv = parse_lines_dss(f"cases/{case_name}/Lines_MV.dss")
    df_lines_lv = parse_lines_dss(f"cases/{case_name}/Lines_LV.dss")
except FileNotFoundError:
    df_lines_mv = parse_lines_dss(f"cases/{case_name}/Lines.dss")
    df_lines_lv = df_lines_mv.copy()
df_lines = pd.concat([df_lines_mv, df_lines_lv], ignore_index=True)

# =========================
# 2. PRE PROCESS
# =========================

# reduce the Bus column of bus_coords to lower case letter
bus_coords['Bus'] = bus_coords['Bus'].str.lower()

# Merge bus1 coordinates
df_lines_map = df_lines.merge(
    bus_coords,
    left_on='bus1',
    right_on='Bus',
    how='left'
).rename(columns={'X': 'x1', 'Y': 'y1'}).drop(columns=['Bus'])

# Merge bus2 coordinates
df_lines_map = df_lines_map.merge(
    bus_coords,
    left_on='bus2',
    right_on='Bus',
    how='left'
).rename(columns={'X': 'x2', 'Y': 'y2'}).drop(columns=['Bus'])

# do also for separeted MV/LV lines (useful later)
df_mv_map = build_line_geometry(df_lines_mv, bus_coords)
df_lv_map = build_line_geometry(df_lines_lv, bus_coords)

# =========================
# 3. CREATE PLOTS FOLDER
# =========================

plot_dir = f"results/{case_name}/plots/spatial"
os.makedirs(plot_dir, exist_ok=True)


# =========================
# 4. VOLTAGE VIOLATIONS
# =========================
# Count violations per bus
viol_per_bus = df_v_viol.groupby('bus').size().reset_index(name='n_viol')
# separate by type
viol_per_bus_severity = df_v_viol.groupby(['bus', 'type']).size().unstack(fill_value=0).reset_index()

# merge with coordinates
df_map = bus_coords.merge(viol_per_bus, left_on='Bus', right_on='bus', how='left')

df_map['n_viol'] = df_map['n_viol'].fillna(0)

plt.figure(figsize=(10, 8))

sc = plt.scatter(
    df_map['X'],
    df_map['Y'],
    c=df_map['n_viol'],
    cmap='inferno',
    s=20
)

plt.colorbar(sc, label="Number of Voltage Violations")

plt.title("Voltage Violations Density per Bus")
plt.xlabel("X")
plt.ylabel("Y")
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "voltage_violations_map.png"))
plt.close()


# CRITICAL MAP
critical = df_v_viol[df_v_viol['type'].str.contains('CRIT')]
crit_per_bus = critical.groupby('bus').size().reset_index(name='n_crit')
df_map_crit = bus_coords.merge(crit_per_bus, left_on='Bus', right_on='bus', how='left')
df_map_crit['n_crit'] = df_map_crit['n_crit'].fillna(0)

plt.figure(figsize=(10, 8))
mask = df_map_crit['n_crit'] > 0

plt.scatter(df_map_crit['X'], df_map_crit['Y'], color='lightgrey', s=10)
plt.scatter(df_map_crit.loc[mask, 'X'],
            df_map_crit.loc[mask, 'Y'],
            c=df_map_crit.loc[mask, 'n_crit'],
            cmap='Reds',
            s=30)

plt.colorbar(label="Critical Violations")
plt.title("Critical Voltage Violations (Spatial)")
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "critical_voltage_map.png"))
plt.close()


# =========================
# 5. TRAFOS VIOLATIONS
# =========================

# Total violations per transformer
trafo_counts = df_t_viol.groupby('transformer').size().reset_index(name='n_viol')

# Critical only
trafo_crit = df_t_viol[df_t_viol['type'] == 'CRIT']
trafo_crit_counts = trafo_crit.groupby('transformer').size().reset_index(name='n_crit')

# Merge transformer → bus
df_map = df_trafo_map.merge(trafo_counts, on='transformer', how='left')
df_map = df_map.merge(trafo_crit_counts, on='transformer', how='left')
df_map['n_viol'] = df_map['n_viol'].fillna(0)
df_map['n_crit'] = df_map['n_crit'].fillna(0)

# Merge with coordinates
df_map = df_map.merge(bus_coords, left_on='bus', right_on='Bus', how='left')


# HEATMAP ALL TRAFOS
fig, ax = plt.subplots(figsize=(10, 8))
plot_grid_background2(ax, df_mv_map, df_lv_map)
sc = ax.scatter(
    df_map['X'],
    df_map['Y'],
    c=df_map['n_viol'],
    cmap='plasma',
    s=40,
    zorder=3
)
plt.colorbar(sc, ax=ax, label="Transformer Violations")
ax.set_title("Transformer Overload Frequency (with Grid)")
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "trafo_violations_with_grid.png"))
plt.close()


# ONLY CRITICAL
fig, ax = plt.subplots(figsize=(10, 8))
# --- Plot grid ---
plot_grid_background2(ax, df_mv_map, df_lv_map)
# --- Plot all transformers (light) ---
ax.scatter(df_map['X'], df_map['Y'], color='grey', s=10, zorder=2)
# --- Highlight critical ones ---
mask = df_map['n_crit'] > 0
sc = ax.scatter(
    df_map.loc[mask, 'X'],
    df_map.loc[mask, 'Y'],
    c=df_map.loc[mask, 'n_crit'],
    cmap='plasma',
    s=60,
    zorder=3
)
plt.colorbar(sc, ax=ax, label="Critical Overloads")
ax.set_title("Critical Transformer Overloads (with Grid)")
ax.set_xlabel("X")
ax.set_ylabel("Y")
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "trafo_critical_with_grid.png"))
plt.close()


# Check missing mappings
missing = df_t_viol['transformer'].unique()
mapped = df_trafo_map['transformer'].unique()

print("Unmapped transformers:", set(missing) - set(mapped))


#%% =========================
# 5. LINES VIOLATIONS
# =========================

# total violations per line
line_counts = df_l_viol.groupby('line').size().reset_index(name='n_viol')

# critical only
line_crit = df_l_viol[df_l_viol['type'] == 'CRIT']
line_crit_counts = line_crit.groupby('line').size().reset_index(name='n_crit')

# normalize in case needed
n_steps = df_l_viol['time'].nunique()
line_counts['viol_rate'] = line_counts['n_viol'] / n_steps
line_crit_counts['crit_rate'] = line_crit_counts['n_crit'] / n_steps

# attach the location
# MV
df_mv_plot = df_mv_map.merge(line_counts, on='line', how='left')
df_mv_plot = df_mv_plot.merge(line_crit_counts, on='line', how='left')
# LV
df_lv_plot = df_lv_map.merge(line_counts, on='line', how='left')
df_lv_plot = df_lv_plot.merge(line_crit_counts, on='line', how='left')

# fill NaN
for df in [df_mv_plot, df_lv_plot]:
    df['viol_rate'] = df['viol_rate'].fillna(0)
    df['crit_rate'] = df['crit_rate'].fillna(0)

### LINE HEATMAP (ALL)
fig, ax = plt.subplots(figsize=(10, 8))

# BACKGROUND GRID (light)
for x1, y1, x2, y2 in zip(df_lv_map.x1, df_lv_map.y1,
                          df_lv_map.x2, df_lv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=0.5, alpha=0.9, zorder=1)
for x1, y1, x2, y2 in zip(df_mv_map.x1, df_mv_map.y1,
                          df_mv_map.x2, df_mv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=1, alpha=0.9, zorder=1)


# COLOR SCALE (shared)
cmap = cm.plasma
vmax = max(df_mv_plot['n_viol'].max(), df_lv_plot['n_viol'].max())
norm = colors.Normalize(vmin=0, vmax=vmax)

# LV HEATMAP (thin)
for x1, y1, x2, y2, val in zip(
    df_lv_plot.x1, df_lv_plot.y1,
    df_lv_plot.x2, df_lv_plot.y2,
    df_lv_plot.n_viol
):
    if val > 0:  # skip empty lines → cleaner
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=0.8,
                alpha=0.7,
                zorder=2)

# MV HEATMAP (thicker)
for x1, y1, x2, y2, val in zip(
    df_mv_plot.x1, df_mv_plot.y1,
    df_mv_plot.x2, df_mv_plot.y2,
    df_mv_plot.n_viol
):
    if val > 0:
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=2.0,
                zorder=3)

# COLORBAR (FIXED SIZE)
sm = cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])

cbar = plt.colorbar(sm, ax=ax, fraction=0.03, pad=0.02)
cbar.set_label("Overload Frequency")

# FINAL TOUCHES
ax.set_title("Line Overload Heatmap (MV + LV)")
ax.set_aspect('equal')

plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "line_heatmap.png"), dpi=300)
plt.close()

