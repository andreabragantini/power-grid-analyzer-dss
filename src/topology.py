"""
topology.py — NetworkX graph utilities for topology-based network visualisation.

Builds a connectivity graph from DSS files and computes a layout when
BusCoords.csv is absent (topology mode). Also exposes shared Plotly trace
builders reused by spatial_analysis and loss_analysis.

Layout strategy for topology mode:
  1. BFS hierarchical layout from the source bus (radial/tree view)
  2. Kamada-Kawai for small graphs (< 400 nodes)
  3. Spring layout for large graphs (>= 400 nodes)
  Disconnected components are handled and placed side by side.
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Optional, List, Tuple

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import plotly.colors as pc

from .case_context import CaseContext
from .parsing import parse_lines_dss


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def get_source_bus(ctx: CaseContext) -> Optional[str]:
    """Parse Master_Timeseries.dss to find the substation / source bus name.

    Returns the lower-cased bus name (without phase suffixes), or None.
    """
    text = ctx.master_file.read_text(encoding="utf-8", errors="replace")
    # Pattern 1: New Circuit.xxx ... bus1=<name>
    m = re.search(r"new\s+circuit\.\S+[^!\n]*bus1=([^\s.]+)", text, re.IGNORECASE)
    if m:
        return m.group(1).lower()
    # Pattern 2: edit Vsource.xxx ... bus1=<name>
    m = re.search(r"edit\s+vsource\.\S+[^!\n]*bus1=([^\s.]+)", text, re.IGNORECASE)
    if m:
        return m.group(1).lower()
    return None


def build_network_graph(ctx: CaseContext) -> nx.Graph:
    """Build undirected NetworkX graph: nodes=buses, edges=lines+transformers.

    Edge attributes:
      name      – element name (lower-cased)
      edge_type – 'MV' | 'LV' | 'LINE' | 'TRAFO'
      length    – float in DSS length units, or None
    """
    G = nx.Graph()

    # ── Lines ────────────────────────────────────────────────────────────────
    if ctx.has_mv_lv_split:
        file_pairs: List[Tuple[Path, str]] = [
            (ctx.case_dir / "Lines_MV.dss", "MV"),
            (ctx.case_dir / "Lines_LV.dss", "LV"),
        ]
    else:
        file_pairs = [(ctx.case_dir / "Lines.dss", "LINE")]

    for lf, level in file_pairs:
        if not lf.exists():
            continue
        df = parse_lines_dss(str(lf))
        for _, row in df.iterrows():
            raw_len = row.get("length")
            G.add_edge(
                row["bus1"], row["bus2"],
                name=row["line"],
                edge_type=level,
                length=float(raw_len) if pd.notna(raw_len) else None,
            )

    # ── Transformers (both terminals needed for full connectivity) ────────────
    trafo_file = ctx.case_dir / "Transformers.dss"
    if trafo_file.exists():
        for name, b1, b2 in _parse_trafo_buses(trafo_file):
            G.add_edge(b1, b2, name=name, edge_type="TRAFO")

    return G


def compute_layout(G: nx.Graph, root: Optional[str] = None) -> dict:
    """Compute (x, y) positions for every node in *G*.

    Disconnected components are laid out independently and placed side by side.
    Returns a dict {node_name: (x, y)}.
    """
    if len(G) == 0:
        return {}

    components = sorted(nx.connected_components(G), key=len, reverse=True)

    if len(components) == 1:
        return _layout_component(G, root)

    all_pos: dict = {}
    x_offset = 0.0
    for comp in components:
        sub = G.subgraph(comp).copy()
        comp_root = root if (root and root in comp) else None
        sub_pos = _layout_component(sub, comp_root)
        if not sub_pos:
            continue
        xs = [p[0] for p in sub_pos.values()]
        width = (max(xs) - min(xs)) if len(xs) > 1 else 1.0
        for node, (x, y) in sub_pos.items():
            all_pos[node] = (x + x_offset, y)
        x_offset += width + 2.5
    return all_pos


# ---------------------------------------------------------------------------
# Plotly trace builders — shared by spatial_analysis and loss_analysis
# ---------------------------------------------------------------------------

def edge_traces_background(
    pos: dict,
    lines_df: pd.DataFrame,
    color: str = "#d8d8d8",
    width: float = 0.5,
) -> go.Scatter:
    """Single grey background trace for all lines (no violation colour)."""
    ex, ey = [], []
    for _, row in lines_df.iterrows():
        b1, b2 = str(row["bus1"]).lower(), str(row["bus2"]).lower()
        if b1 in pos and b2 in pos:
            x1, y1 = pos[b1]
            x2, y2 = pos[b2]
            ex += [x1, x2, None]
            ey += [y1, y2, None]
    return go.Scatter(
        x=ex, y=ey, mode="lines",
        line=dict(color=color, width=width),
        hoverinfo="none", showlegend=False,
    )


def edge_traces_colored(
    pos: dict,
    lines_df: pd.DataFrame,
    value_col: str,
    label: str = "violations",
    n_bins: int = 5,
    colorscale: str = "plasma",
) -> List[go.Scatter]:
    """Lines coloured by *value_col*. Zero-value edges = grey; others binned.

    Returns a list of go.Scatter traces ready to add to a Figure.
    """
    import numpy as np

    traces: List[go.Scatter] = []
    lines_df = lines_df.copy()
    lines_df[value_col] = lines_df[value_col].fillna(0)

    zero_df  = lines_df[lines_df[value_col] == 0]
    nonzero_df = lines_df[lines_df[value_col] > 0]

    if not zero_df.empty:
        traces.append(edge_traces_background(pos, zero_df, color="#d8d8d8", width=0.4))

    if nonzero_df.empty:
        return traces

    vmax = float(nonzero_df[value_col].max())
    if vmax == 0:
        return traces

    bin_edges = np.linspace(0.0, vmax, n_bins + 1)
    palette = pc.sample_colorscale(
        colorscale,
        [i / max(n_bins - 1, 1) for i in range(n_bins)],
    )

    for i in range(n_bins):
        lo, hi = bin_edges[i], bin_edges[i + 1]
        bucket = nonzero_df[
            (nonzero_df[value_col] >= lo) & (nonzero_df[value_col] <= hi)
        ]
        if bucket.empty:
            continue
        ex, ey = [], []
        for _, row in bucket.iterrows():
            b1 = str(row["bus1"]).lower()
            b2 = str(row["bus2"]).lower()
            if b1 in pos and b2 in pos:
                x1, y1 = pos[b1]
                x2, y2 = pos[b2]
                ex += [x1, x2, None]
                ey += [y1, y2, None]
        if ex:
            traces.append(go.Scatter(
                x=ex, y=ey, mode="lines",
                line=dict(color=palette[i], width=0.8 + i * 0.5),
                hoverinfo="none",
                name=f"{lo:.0f}–{hi:.0f} {label}",
                showlegend=True,
            ))

    return traces


def node_trace_colored(
    pos: dict,
    value_map: dict,
    hover_map: dict,
    colorbar_title: str = "Count",
    size: int = 5,
    colorscale: str = "Viridis",
) -> go.Scatter:
    """Scatter trace: one marker per bus, coloured by value_map.

    Args:
        pos:             {bus_name: (x, y)}
        value_map:       {bus_name: numeric_value}
        hover_map:       {bus_name: html_hover_string}
        colorbar_title:  label on the colour bar
    """
    buses = list(pos.keys())
    return go.Scatter(
        x=[pos[b][0] for b in buses],
        y=[pos[b][1] for b in buses],
        mode="markers",
        marker=dict(
            size=size,
            color=[value_map.get(b, 0) for b in buses],
            colorscale=colorscale,
            colorbar=dict(title=colorbar_title, thickness=14),
            showscale=True,
            line=dict(width=0),
        ),
        text=[hover_map.get(b, f"Bus: {b}") for b in buses],
        hovertemplate="%{text}<extra></extra>",
        showlegend=False,
    )


def base_layout(title: str, is_gis: bool = True) -> dict:
    """Return a clean Plotly layout dict for network figures."""
    axis_kw = dict(
        showgrid=is_gis,
        zeroline=False,
        showticklabels=is_gis,
    )
    note = (
        "" if is_gis
        else "<br><sup>Topology layout — positions are schematic, not geographic</sup>"
    )
    return dict(
        title=dict(text=title + note, font=dict(size=14)),
        showlegend=True,
        hovermode="closest",
        xaxis=axis_kw,
        yaxis=axis_kw,
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin=dict(l=20, r=20, t=70, b=20),
    )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _layout_component(G: nx.Graph, root: Optional[str]) -> dict:
    n = len(G)
    if n == 0:
        return {}
    if root and root in G:
        try:
            return _bfs_hierarchical_layout(G, root)
        except Exception:
            pass
    if n < 400:
        try:
            return nx.kamada_kawai_layout(G)
        except Exception:
            pass
    return nx.spring_layout(G, k=2.0 / (n ** 0.5), iterations=40, seed=42)


def _bfs_hierarchical_layout(G: nx.Graph, root: str) -> dict:
    """Top-down hierarchical layout via BFS from *root*.

    Mirrors how pandapower draws radial distribution networks:
    the substation is at the top; feeder depth increases downward.
    """
    levels: dict = defaultdict(list)
    visited = {root}
    queue = [(root, 0)]

    while queue:
        node, depth = queue.pop(0)
        levels[depth].append(node)
        for nbr in G.neighbors(node):
            if nbr not in visited:
                visited.add(nbr)
                queue.append((nbr, depth + 1))

    # Nodes unreachable from root (isolated parts)
    unreachable = [n for n in G.nodes if n not in visited]
    if unreachable:
        extra_depth = max(levels.keys(), default=0) + 2
        for node in unreachable:
            levels[extra_depth].append(node)

    pos: dict = {}
    for depth, nodes in levels.items():
        n = len(nodes)
        for i, node in enumerate(nodes):
            x = (i - (n - 1) / 2.0) / max(n, 1) * max(n, 4)
            pos[node] = (x, -float(depth))
    return pos


def resolve_positions(ctx: CaseContext):
    """Return ``(pos, line_mv_df, line_lv_df, is_gis)`` for the given case.

    Shared entry point used by both spatial_analysis and loss_analysis.

    - GIS mode  (is_gis=True):  pos = {bus: (X_coord, Y_coord)} from BusCoords.csv.
    - Topo mode (is_gis=False): pos = {bus: (nx_x, nx_y)}  computed via NetworkX.

    In both modes pos keys are lower-cased bus names.
    """
    from .parsing import parse_lines_dss  # local import to avoid circular reference

    # Load line DataFrames (always needed for edge traces)
    if ctx.has_mv_lv_split:
        mv_file = ctx.case_dir / "Lines_MV.dss"
        lv_file = ctx.case_dir / "Lines_LV.dss"
        line_mv = parse_lines_dss(str(mv_file)) if mv_file.exists() else pd.DataFrame()
        line_lv = parse_lines_dss(str(lv_file)) if lv_file.exists() else pd.DataFrame()
    else:
        lines_file = ctx.case_dir / "Lines.dss"
        line_mv = parse_lines_dss(str(lines_file)) if lines_file.exists() else pd.DataFrame()
        line_lv = pd.DataFrame()

    if ctx.has_coords:
        bc = pd.read_csv(ctx.case_dir / "BusCoords.csv")
        bc["Bus"] = bc["Bus"].str.lower()
        pos = {
            str(row["Bus"]): (float(row["X"]), float(row["Y"]))
            for _, row in bc.iterrows()
        }
        return pos, line_mv, line_lv, True
    else:
        G    = build_network_graph(ctx)
        root = get_source_bus(ctx)
        pos  = compute_layout(G, root)
        return pos, line_mv, line_lv, False


def _parse_trafo_buses(trafo_file: Path):
    """Yield (name, bus1, bus2) from Transformers.dss (both terminals)."""
    text = trafo_file.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        line = line.strip()
        if not line.lower().startswith("new transformer"):
            continue
        name_m  = re.search(r"New Transformer\.([^\s]+)", line, re.IGNORECASE)
        buses_m = re.search(r"buses=\[([^\]]+)\]",        line, re.IGNORECASE)
        if name_m and buses_m:
            buses = buses_m.group(1).split()
            if len(buses) >= 2:
                yield (
                    name_m.group(1).lower(),
                    buses[0].split(".")[0].lower(),
                    buses[1].split(".")[0].lower(),
                )
