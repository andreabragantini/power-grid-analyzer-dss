#%%
import os, sys
import pandas as pd
import matplotlib.pyplot as plt
from aux_fun_misc import parse_transformers_dss, parse_lines_dss, plot_grid_background2, build_line_geometry
import matplotlib.cm as cm
import matplotlib.colors as colors
from tabulate import tabulate

# =========================
# 1. LOAD DATA
# =========================

case_name = "lv-medium-76buses"
base_ts = f"data/{case_name}/time_series"
base_ev = f"data/{case_name}/events"
static_dir = f"cases/{case_name}/"

df_t = pd.read_parquet(os.path.join(base_ts, "trafo_summary.parquet"))
df_l = pd.read_parquet(os.path.join(base_ts, "line_summary.parquet"))

#bus_coords = pd.read_csv(os.path.join(static_dir, "BusCoords.csv"))

df_trafo_map = parse_transformers_dss(f"cases/{case_name}/Transformers.dss")
try:
    df_lines_mv = parse_lines_dss(f"cases/{case_name}/Lines_MV.dss")
    df_lines_lv = parse_lines_dss(f"cases/{case_name}/Lines_LV.dss")
    df_lines = pd.concat([df_lines_mv, df_lines_lv], ignore_index=True)
except FileNotFoundError:
    df_lines = parse_lines_dss(f"cases/{case_name}/Lines.dss")

# Build time axes
start = pd.Timestamp("2025-12-01")
df_t['datetime'] = start + pd.to_timedelta(df_t['time'] * 30, unit='min')
df_l['datetime'] = start + pd.to_timedelta(df_l['time'] * 30, unit='min')

# Make directory for plots
plot_dir = f"results/{case_name}/plots/losses"
os.makedirs(plot_dir, exist_ok=True)

# reduce the Bus column of bus_coords to lower case letter
# bus_coords['Bus'] = bus_coords['Bus'].str.lower()

#df_mv_map = build_line_geometry(df_lines_mv, bus_coords)
#df_lv_map = build_line_geometry(df_lines_lv, bus_coords)


# =========================
# TOTAL GRID LOSSES
# =========================
# Loss composition
df_total = pd.DataFrame()
df_total['datetime'] = df_t['datetime']
df_total['trafo'] = df_t['total_losses_kw']
df_total['lines'] = df_l['total_losses_kw']
df_total['total'] = df_total['trafo'] + df_total['lines']

plt.figure(figsize=(12,5))

plt.stackplot(df_total['datetime'],
              df_total['trafo'],
              df_total['lines'],
              labels=['Transformers', 'Lines'])

plt.title("Loss Composition (Stacked)")
plt.legend()
plt.grid()

plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "losses_stack.png"))
plt.close()


# =========================
# ENERGY LOSSES
# =========================
# 30 min timestep → 0.5h
dt = 0.5

E_trafo = (df_t['total_losses_kw'] * dt).sum()
E_lines = (df_l['total_losses_kw'] * dt).sum()
E_total = E_trafo + E_lines

print("\nEnergy losses over the month:")
print(f"Transformers: {E_trafo:.2f} kWh")
print(f"Lines: {E_lines:.2f} kWh")
print(f"Total: {E_total:.2f} kWh")

# write this into a pretty tabular and save it into txt to results
summary_loss_data = [
    ["Transformers", f"{E_trafo:.2f} kWh"],
    ["Lines", f"{E_lines:.2f} kWh"],
    ["Total", f"{E_total:.2f} kWh"]
]
with open(os.path.join("results", case_name, "energy_loss_summary.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(summary_loss_data, headers=["Element Type", "Energy Losses"], tablefmt="fancy_grid"))

# =========================
# WORST LOSS OFFENDERS
# =========================

# Most frequent worst-loss transformers
top_loss_trafo = df_t['max_loss_trafo'].value_counts().reset_index()
top_loss_trafo.columns = ['transformer', 'count']
print("\nTransformers most often with highest losses:")
print(top_loss_trafo.head(10))
with open(os.path.join("results", case_name, "top_loss_trafo.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(top_loss_trafo.head(10), headers="keys", tablefmt="fancy_grid"))

# Most inefficient transformers (normalized)
top_loss_ratio_trafo = df_t['max_loss_ratio_trafo'].value_counts().reset_index()
top_loss_ratio_trafo.columns = ['transformer', 'count']
print("\nTransformers most often with highest relative losses:")
print(top_loss_ratio_trafo.head(10))
with open(os.path.join("results", case_name, "top_loss_ratio_trafo.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(top_loss_ratio_trafo.head(10), headers="keys", tablefmt="fancy_grid"))

# There is only one candidate who is always the worst!!

# Most frequent worst-loss lines
top_loss_line = df_l['max_loss_line'].value_counts().reset_index()
top_loss_line.columns = ['line', 'count']
print("\nLines most often with highest losses:")
print(top_loss_line.head(10))
with open(os.path.join("results", case_name, "top_loss_line.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(top_loss_line.head(10), headers="keys", tablefmt="fancy_grid"))

# Most inefficient lines (normalized)
top_loss_ratio_line = df_l['max_loss_ratio_line'].value_counts().reset_index()
top_loss_ratio_line.columns = ['line', 'count']
print("\nLines most often with highest relative losses:")
print(top_loss_ratio_line.head(10))
with open(os.path.join("results", case_name, "top_loss_ratio_line.txt"), "w", encoding="utf-8") as f:
    f.write(tabulate(top_loss_ratio_line.head(10), headers="keys", tablefmt="fancy_grid"))

# the rankings are the same, this means that the line with the highest losses is also the most inefficent one



# =========================
# LOSSES VS LOADING
# =========================

plt.figure(figsize=(6, 5))
plt.scatter(df_t['max_loading'], df_t['total_losses_kw'], alpha=0.5)
plt.xlabel("Max Transformer Loading")
plt.ylabel("Total Losses (kW)")
plt.title("Losses vs Loading")
plt.grid()
plt.tight_layout()
plt.savefig(os.path.join(plot_dir, "loss_vs_loading.png"))
plt.close()


'''
# =========================
# TRAFO - VISUALIZE ON MAP WORST OFFENDERS
# =========================

# how often each transformer is the worst (absolute losses)
trafo_loss_count = df_t['max_loss_trafo'].value_counts().reset_index()
trafo_loss_count.columns = ['transformer', 'count']

# normalized version (relative losses, better insight)
trafo_loss_ratio_count = df_t['max_loss_ratio_trafo'].value_counts().reset_index()
trafo_loss_ratio_count.columns = ['transformer', 'count_ratio']

# add to map data
df_map_loss = df_trafo_map.merge(trafo_loss_count, on='transformer', how='left')
df_map_loss = df_map_loss.merge(trafo_loss_ratio_count, on='transformer', how='left')

df_map_loss['count'] = df_map_loss['count'].fillna(0)
df_map_loss['count_ratio'] = df_map_loss['count_ratio'].fillna(0)

#df_map_loss = df_map_loss.merge(bus_coords, left_on='bus', right_on='Bus', how='left')


### Inefficient trafo
fig, ax = plt.subplots(figsize=(10, 8))
plot_grid_background2(ax, df_mv_map, df_lv_map)
# background trafos
ax.scatter(df_map_loss['X'], df_map_loss['Y'],
           color='grey', s=10, alpha=0.5, zorder=2)
# highlight worst ones
mask = df_map_loss['count_ratio'] > 0
sc = ax.scatter(
    df_map_loss.loc[mask, 'X'],
    df_map_loss.loc[mask, 'Y'],
    c=df_map_loss.loc[mask, 'count_ratio'],
    cmap='plasma',
    s=70,
    edgecolors='black',
    zorder=3
)
plt.colorbar(sc, ax=ax, fraction=0.03, pad=0.02,
             label="Times as Most Inefficient Transformer")
ax.set_title("Transformer Inefficiency Hotspots")
ax.set_aspect('equal')
plt.tight_layout()
plt.savefig(f"results/{case_name}/plots/losses/trafo_inefficient_map.png", dpi=300)
plt.close()

### Worst lossy trafo
fig, ax = plt.subplots(figsize=(10, 8))
plot_grid_background2(ax, df_mv_map, df_lv_map)
# background trafos
ax.scatter(df_map_loss['X'], df_map_loss['Y'],
           color='grey', s=10, alpha=0.5, zorder=2)
# highlight worst ones
mask = df_map_loss['count'] > 0
sc = ax.scatter(
    df_map_loss.loc[mask, 'X'],
    df_map_loss.loc[mask, 'Y'],
    c=df_map_loss.loc[mask, 'count'],
    cmap='plasma',
    s=70,
    edgecolors='black',
    zorder=3
)
plt.colorbar(sc, ax=ax, fraction=0.03, pad=0.02,
             label="Times as Highest-Loss Transformer")
ax.set_title("Transformer Loss Hotspots")
ax.set_aspect('equal')
plt.tight_layout()
plt.savefig(f"results/{case_name}/plots/losses/trafo_losses_map.png", dpi=300)
plt.close()


# =========================
# LINES - VISUALIZE ON MAP WORST OFFENDERS
# =========================

# how often each line is the worst (absolute losses)
line_loss_count = df_l['max_loss_line'].value_counts().reset_index()
line_loss_count.columns = ['line', 'count']
# normalized version (relative losses, better insight)
line_loss_ratio_count = df_l['max_loss_ratio_line'].value_counts().reset_index()
line_loss_ratio_count.columns = ['line', 'count_ratio']

# NOTA: in this case the most inefficient line and most lossy lines corresponds (already said)

# add to map data
df_mv_loss = df_mv_map.merge(line_loss_count, on='line', how='left')
df_lv_loss = df_lv_map.merge(line_loss_count, on='line', how='left')
df_mv_loss = df_mv_loss.merge(line_loss_ratio_count, on='line', how='left')
df_lv_loss = df_lv_loss.merge(line_loss_ratio_count, on='line', how='left')

df_mv_loss['count'] = df_mv_loss['count'].fillna(0)
df_lv_loss['count'] = df_lv_loss['count'].fillna(0)
df_mv_loss['count_ratio'] = df_mv_loss['count_ratio'].fillna(0)
df_lv_loss['count_ratio'] = df_lv_loss['count_ratio'].fillna(0)


### Worst lossy lines
fig, ax = plt.subplots(figsize=(10, 8))

# --- background grid ---
for x1, y1, x2, y2 in zip(df_lv_map.x1, df_lv_map.y1,
                          df_lv_map.x2, df_lv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=0.5, alpha=0.9, zorder=1)
for x1, y1, x2, y2 in zip(df_mv_map.x1, df_mv_map.y1,
                          df_mv_map.x2, df_mv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=1, alpha=0.9, zorder=1)

# color scale
cmap = cm.plasma
vmax = max(df_mv_loss['count'].max(), df_lv_loss['count'].max())
norm = colors.Normalize(vmin=0, vmax=vmax)

# --- LV loss lines ---
for x1, y1, x2, y2, val in zip(
    df_lv_loss.x1, df_lv_loss.y1,
    df_lv_loss.x2, df_lv_loss.y2,
    df_lv_loss['count']
):
    if val > 0:
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=0.8,
                alpha=0.7,
                zorder=2)

# --- MV loss lines ---
for x1, y1, x2, y2, val in zip(
    df_mv_loss.x1, df_mv_loss.y1,
    df_mv_loss.x2, df_mv_loss.y2,
    df_mv_loss['count']
):
    if val > 0:
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=2.0,
                zorder=3)

# colorbar
sm = cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])

plt.colorbar(sm, ax=ax, fraction=0.03, pad=0.02,
             label="Times as Highest-Loss Line")

ax.set_title("Line Loss Hotspots")
ax.set_aspect('equal')

plt.tight_layout()
plt.savefig(f"results/{case_name}/plots/losses/line_loss_map.png", dpi=300)
plt.close()


### Inefficient lines
fig, ax = plt.subplots(figsize=(10, 8))

# --- background grid ---
for x1, y1, x2, y2 in zip(df_lv_map.x1, df_lv_map.y1,
                          df_lv_map.x2, df_lv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=0.5, alpha=0.9, zorder=1)
for x1, y1, x2, y2 in zip(df_mv_map.x1, df_mv_map.y1,
                          df_mv_map.x2, df_mv_map.y2):
    ax.plot([x1, x2], [y1, y2],
            color='lightgrey', linewidth=1, alpha=0.9, zorder=1)

# color scale
cmap = cm.plasma
vmax = max(df_mv_loss['count'].max(), df_lv_loss['count'].max())
norm = colors.Normalize(vmin=0, vmax=vmax)

# --- LV loss lines ---
for x1, y1, x2, y2, val in zip(
    df_lv_loss.x1, df_lv_loss.y1,
    df_lv_loss.x2, df_lv_loss.y2,
    df_lv_loss['count']
):
    if val > 0:
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=0.8,
                alpha=0.7,
                zorder=2)

# --- MV loss lines ---
for x1, y1, x2, y2, val in zip(
    df_mv_loss.x1, df_mv_loss.y1,
    df_mv_loss.x2, df_mv_loss.y2,
    df_mv_loss['count']
):
    if val > 0:
        ax.plot([x1, x2], [y1, y2],
                color=cmap(norm(val)),
                linewidth=2.0,
                zorder=3)

# colorbar
sm = cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])

plt.colorbar(sm, ax=ax, fraction=0.03, pad=0.02,
             label="Times as Highest-Loss Line")

ax.set_title("Line Loss Hotspots")
ax.set_aspect('equal')

plt.tight_layout()
plt.savefig(f"results/{case_name}/plots/losses/line_inefficient_map.png", dpi=300)
plt.close()
'''
