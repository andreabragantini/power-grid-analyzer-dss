"""
spatial_analysis.py — Spatial violation and heatmap plots (Plotly HTML).

Works in two modes:
  GIS mode      — Bus coordinates from BusCoords.csv (geographic layout).
  Topology mode — Node positions computed via NetworkX BFS/spring layout.
                  Used automatically when BusCoords.csv is absent.

Always runs — never silently skipped.
"""
import pandas as pd
import plotly.graph_objects as go
from ..case_context import CaseContext
from ..parsing import parse_transformers_dss, parse_lines_dss
from ..topology import (
    resolve_positions,
    edge_traces_background,
    edge_traces_colored,
    node_trace_colored,
    base_layout,
)


def run(ctx: CaseContext) -> None:
    plot_dir = ctx.results_dir / "plots" / "spatial"
    plot_dir.mkdir(parents=True, exist_ok=True)
    ev_dir = ctx.data_dir / "events"

    pos, line_mv, line_lv, is_gis = resolve_positions(ctx)
    if not pos:
        print("  Spatial: no bus positions available (empty graph), skipping.")
        return

    print(f"  Spatial mode: {'GIS' if is_gis else 'Topology layout'}")

    all_lines = (
        pd.concat([line_mv, line_lv], ignore_index=True)
        if not line_lv.empty else line_mv
    )

    df_v_viol = pd.read_parquet(ev_dir / "voltage_violations.parquet")
    df_t_viol = pd.read_parquet(ev_dir / "trafo_overloads.parquet")
    df_l_viol = pd.read_parquet(ev_dir / "line_overloads.parquet")

    trafo_dss = ctx.case_dir / "Transformers.dss"
    df_trafo_map = (
        parse_transformers_dss(str(trafo_dss)) if trafo_dss.exists() else pd.DataFrame()
    )

    _plot_voltage_violations(ctx, pos, all_lines, df_v_viol, is_gis, plot_dir)
    _plot_trafo_violations(ctx, pos, all_lines, df_t_viol, df_trafo_map, is_gis, plot_dir)
    _plot_line_heatmap(ctx, pos, line_mv, line_lv, df_l_viol, is_gis, plot_dir)

    print(f"  Spatial plots saved to: {plot_dir}")


# ---------------------------------------------------------------------------

def _plot_voltage_violations(ctx, pos, all_lines, df_v_viol, is_gis, plot_dir):
    if df_v_viol.empty:
        return

    viol_map = dict(df_v_viol.groupby("bus").size())
    crit     = df_v_viol[df_v_viol["type"].str.contains("CRIT")]
    crit_map = dict(crit.groupby("bus").size()) if not crit.empty else {}

    hover_map = {
        b: (
            f"Bus: {b}<br>"
            f"Total violations: {viol_map.get(b, 0)}<br>"
            f"Critical: {crit_map.get(b, 0)}"
        )
        for b in pos
    }

    traces = []
    if not all_lines.empty:
        traces.append(edge_traces_background(pos, all_lines))
    traces.append(node_trace_colored(
        pos, viol_map, hover_map,
        colorbar_title="Violations", size=5, colorscale="YlOrRd",
    ))
    fig = go.Figure(data=traces)
    fig.update_layout(**base_layout(
        f"Voltage Violations Density — {ctx.case_name}", is_gis=is_gis
    ))
    fig.write_html(str(plot_dir / "voltage_violations_map.html"))

    if crit_map:
        hover_crit = {
            b: f"Bus: {b}<br>Critical violations: {crit_map.get(b, 0)}" for b in pos
        }
        traces2 = []
        if not all_lines.empty:
            traces2.append(edge_traces_background(pos, all_lines, color="#ebebeb"))
        traces2.append(node_trace_colored(
            pos, crit_map, hover_crit,
            colorbar_title="Critical", size=5, colorscale="Reds",
        ))
        fig2 = go.Figure(data=traces2)
        fig2.update_layout(**base_layout(
            f"Critical Voltage Violations — {ctx.case_name}", is_gis=is_gis
        ))
        fig2.write_html(str(plot_dir / "critical_voltage_map.html"))


def _plot_trafo_violations(ctx, pos, all_lines, df_t_viol, df_trafo_map, is_gis, plot_dir):
    if df_t_viol.empty or df_trafo_map.empty:
        return

    trafo_counts = df_t_viol.groupby("transformer").size().reset_index(name="n_viol")
    crit_df      = df_t_viol[df_t_viol["type"] == "CRIT"]
    crit_counts  = (
        crit_df.groupby("transformer").size().reset_index(name="n_crit")
        if not crit_df.empty else pd.DataFrame(columns=["transformer", "n_crit"])
    )

    df_tm = (
        df_trafo_map
        .merge(trafo_counts, on="transformer", how="left")
        .merge(crit_counts,  on="transformer", how="left")
    )
    df_tm[["n_viol", "n_crit"]] = df_tm[["n_viol", "n_crit"]].fillna(0)
    df_tm["x"] = df_tm["bus"].map(lambda b: pos.get(b, (None, None))[0])
    df_tm["y"] = df_tm["bus"].map(lambda b: pos.get(b, (None, None))[1])
    df_tm = df_tm.dropna(subset=["x", "y"])
    if df_tm.empty:
        return

    for label, col, fname in [
        ("Overloads", "n_viol", "trafo_violations_with_grid.html"),
        ("Critical",  "n_crit", "trafo_critical_with_grid.html"),
    ]:
        t_pos  = {row["bus"]: (row["x"], row["y"]) for _, row in df_tm.iterrows()}
        vmap   = dict(zip(df_tm["bus"], df_tm[col]))
        hmap   = {
            row["bus"]: (
                f"Trafo: {row['transformer']}<br>"
                f"Bus: {row['bus']}<br>"
                f"{label}: {row[col]:.0f}"
            )
            for _, row in df_tm.iterrows()
        }
        traces = []
        if not all_lines.empty:
            traces.append(edge_traces_background(pos, all_lines))
        traces.append(node_trace_colored(
            t_pos, vmap, hmap, colorbar_title=label, size=7, colorscale="plasma",
        ))
        fig = go.Figure(data=traces)
        fig.update_layout(**base_layout(
            f"Transformer {label} — {ctx.case_name}", is_gis=is_gis
        ))
        fig.write_html(str(plot_dir / fname))


def _plot_line_heatmap(ctx, pos, line_mv, line_lv, df_l_viol, is_gis, plot_dir):
    if df_l_viol.empty:
        return

    line_counts = df_l_viol.groupby("line").size().reset_index(name="n_viol")
    parts = []
    for df_lines in (line_mv, line_lv):
        if not df_lines.empty:
            part = df_lines.merge(line_counts, on="line", how="left")
            part["n_viol"] = part["n_viol"].fillna(0)
            parts.append(part)
    if not parts:
        return

    all_with_counts = pd.concat(parts, ignore_index=True)
    traces = edge_traces_colored(
        pos, all_with_counts, value_col="n_viol",
        label="overloads", n_bins=5, colorscale="plasma",
    )
    if not traces:
        return

    fig = go.Figure(data=traces)
    fig.update_layout(**base_layout(
        f"Line Overload Heatmap — {ctx.case_name}", is_gis=is_gis
    ))
    fig.write_html(str(plot_dir / "line_heatmap.html"))
