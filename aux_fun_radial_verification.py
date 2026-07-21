""" algothmic steps:
"""
import os
import pandas as pd
from aux_fun_misc import parse_transformers_dss, parse_lines_dss
from collections import defaultdict
import networkx as nx

# Load the data
static_dir = "dss/"
bus_coords = pd.read_csv(os.path.join(static_dir, "BusCoords.csv"))
df_trafo_map = parse_transformers_dss("dss/Transformers.dss", terminal="bus2")
df_lines_mv = parse_lines_dss("dss/Lines_MV.dss")
df_lines_lv = parse_lines_dss("dss/Lines_LV.dss")
df_lines = pd.concat([df_lines_mv, df_lines_lv], ignore_index=True)


#%% Step 1 — Build the graph (edges + nodes)

G = nx.Graph()
for _, row in df_lines.iterrows():
    b1 = row['bus1']
    b2 = row['bus2']
    line = row['line']

    G.add_edge(b1, b2, name=line)


#%% Step 2 — Check radiality per connected component
def check_radiality(G):
    results = []

    for i, comp in enumerate(nx.connected_components(G)):
        subG = G.subgraph(comp)

        n_nodes = subG.number_of_nodes()
        n_edges = subG.number_of_edges()

        is_tree = nx.is_tree(subG)  # strongest check

        results.append({
            "component_id": i,
            "nodes": n_nodes,
            "edges": n_edges,
            "is_radial": is_tree,
            "has_loops": not is_tree
        })

    return results

radiality_report = check_radiality(G)

#%% Step 3 - Quick summary
all_radial = all(r['is_radial'] for r in radiality_report)
print("Grid is purely radial:", all_radial)

for r in radiality_report:
    if not r['is_radial']:
        print(f"Component {r['component_id']} is NOT radial "
              f"(nodes={r['nodes']}, edges={r['edges']})")


#%% Step 4 — (Very useful) Identify the actual loops
cycles = nx.cycle_basis(G)

print(f"Number of loops: {len(cycles)}")

for i, cycle in enumerate(cycles[:10]):  # show first 10
    print(f"Loop {i}: {cycle}")

# THE GRID IS RADIAL!