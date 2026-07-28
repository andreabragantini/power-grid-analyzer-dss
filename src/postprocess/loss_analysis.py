"""
loss_analysis.py — Energy loss quantification and spatial loss hotspot maps (Plotly HTML).

Non-spatial charts (time series, energy summary, text rankings) are always produced.
Spatial maps work in both GIS mode (with BusCoords.csv) and Topology mode (without).
"""
import pandas as pd
import plotly.graph_objects as go
from tabulate import tabulate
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
    ts_dir   = ctx.data_dir / "time_series"
    plot_dir = ctx.results_dir / "plots" / "losses"
    plot_dir.mkdir(parents=True, exist_ok=True)

    df_t = pd.read_parquet(ts_dir / "trafo_summary.parquet")
    df_l = pd.read_parquet(ts_dir / "line_summary.parquet")

    step_h = ctx.step_minutes / 60.0
    df_t["time_h"] = df_t["time"] * step_h
    df_l["time_h"] = df_l["time"] * step_h
    xlabel = "Elapsed time (h)"

    # ── 1. Stacked loss composition ──────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["total_losses_kw"],
        name="Transformers", stackgroup="losses", line=dict(color="#9467bd"),
        hovertemplate="t=%{x:.2f}h | trafo=%{y:.2f} kW<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["total_losses_kw"],
        name="Lines", stackgroup="losses", line=dict(color="#e377c2"),
        hovertemplate="t=%{x:.2f}h | lines=%{y:.2f} kW<extra></extra>",
    ))
    fig.update_layout(
        title=f"Loss Composition — {ctx.case_name}",
        xaxis_title=xlabel, yaxis_title="Losses (kW)",
        template="plotly_white", hovermode="x unified",
        margin=dict(t=55, b=40),
    )
    fig.write_html(str(plot_dir / "losses_stack.html"))

    # ── 2. Losses vs transformer loading scatter ──────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["max_loading"], y=df_t["total_losses_kw"],
        mode="markers",
        marker=dict(opacity=0.5, color="#9467bd"),
        customdata=df_t.get("max_trafo", pd.Series(["—"] * len(df_t))),
        hovertemplate=(
            "Loading=%{x:.3f} | Losses=%{y:.2f} kW<br>"
            "Worst trafo: %{customdata}<extra></extra>"
        ),
    ))
    fig.update_layout(
        title=f"Losses vs Loading — {ctx.case_name}",
        xaxis_title="Max Transformer Loading",
        yaxis_title="Total Trafo Losses (kW)",
        template="plotly_white",
    )
    fig.write_html(str(plot_dir / "loss_vs_loading.html"))

    # ── 3. Energy loss summary (text) ────────────────────────────────────────
    E_trafo = (df_t["total_losses_kw"] * step_h).sum()
    E_lines = (df_l["total_losses_kw"] * step_h).sum()
    E_total = E_trafo + E_lines
    summary_data = [
        ["Transformers", f"{E_trafo:.2f} kWh"],
        ["Lines",        f"{E_lines:.2f} kWh"],
        ["Total",        f"{E_total:.2f} kWh"],
    ]
    with open(ctx.results_dir / "energy_loss_summary.txt", "w", encoding="utf-8") as f:
        f.write(tabulate(summary_data, headers=["Element", "Energy Losses"], tablefmt="fancy_grid"))

    # ── 4. Top loss offenders (text rankings) ────────────────────────────────
    _save_top(df_t, "max_loss_trafo",       ctx.results_dir / "top_loss_trafo.txt")
    _save_top(df_t, "max_loss_ratio_trafo", ctx.results_dir / "top_loss_ratio_trafo.txt")
    _save_top(df_l, "max_loss_line",        ctx.results_dir / "top_loss_line.txt")
    _save_top(df_l, "max_loss_ratio_line",  ctx.results_dir / "top_loss_ratio_line.txt")

    # ── 5. Spatial loss hotspot maps (GIS or Topology) ───────────────────────
    pos, line_mv, line_lv, is_gis = resolve_positions(ctx)
    if not pos:
        print(f"  Loss plots saved to: {plot_dir}")
        return

    print(f"  Spatial loss mode: {'GIS' if is_gis else 'Topology layout'}")

    all_lines = (
        pd.concat([line_mv, line_lv], ignore_index=True)
        if not line_lv.empty else line_mv
    )

    trafo_dss = ctx.case_dir / "Transformers.dss"
    df_trafo_map = (
        parse_transformers_dss(str(trafo_dss)) if trafo_dss.exists() else pd.DataFrame()
    )

    _plot_trafo_loss_maps(ctx, pos, all_lines, df_t, df_trafo_map, is_gis, plot_dir)
    _plot_line_loss_maps(ctx, pos, line_mv, line_lv, df_l, is_gis, plot_dir)

    print(f"  Loss plots saved to: {plot_dir}")


# ---------------------------------------------------------------------------

def _plot_trafo_loss_maps(ctx, pos, all_lines, df_t, df_trafo_map, is_gis, plot_dir):
    if df_trafo_map.empty:
        return

    for col_src, col_out, colorbar, fname in [
        ("max_loss_trafo",       "count",       "Times highest-loss",     "trafo_losses_map.html"),
        ("max_loss_ratio_trafo", "count_ratio", "Times most inefficient", "trafo_inefficient_map.html"),
    ]:
        vc = df_t[col_src].value_counts().reset_index()
        vc.columns = ["transformer", col_out]
        df_plot = df_trafo_map.merge(vc, on="transformer", how="left")
        df_plot[col_out] = df_plot[col_out].fillna(0)
        df_plot["x"] = df_plot["bus"].map(lambda b: pos.get(b, (None, None))[0])
        df_plot["y"] = df_plot["bus"].map(lambda b: pos.get(b, (None, None))[1])
        df_plot = df_plot.dropna(subset=["x", "y"])
        if df_plot.empty:
            continue

        t_pos = {row["bus"]: (row["x"], row["y"]) for _, row in df_plot.iterrows()}
        vmap  = dict(zip(df_plot["bus"], df_plot[col_out]))
        hmap  = {
            row["bus"]: (
                f"Trafo: {row['transformer']}<br>"
                f"Bus: {row['bus']}<br>"
                f"{colorbar}: {row[col_out]:.0f}"
            )
            for _, row in df_plot.iterrows()
        }
        traces = []
        if not all_lines.empty:
            traces.append(edge_traces_background(pos, all_lines))
        traces.append(node_trace_colored(
            t_pos, vmap, hmap, colorbar_title=colorbar, size=8, colorscale="plasma",
        ))
        fig = go.Figure(data=traces)
        fig.update_layout(**base_layout(
            f"Transformer Loss Hotspots — {ctx.case_name}", is_gis=is_gis
        ))
        fig.write_html(str(plot_dir / fname))


def _plot_line_loss_maps(ctx, pos, line_mv, line_lv, df_l, is_gis, plot_dir):
    for col_src, col_out, colorbar, fname in [
        ("max_loss_line",       "count",       "Times highest-loss",     "line_loss_map.html"),
        ("max_loss_ratio_line", "count_ratio", "Times most inefficient", "line_inefficient_map.html"),
    ]:
        vc = df_l[col_src].value_counts().reset_index()
        vc.columns = ["line", col_out]
        parts = []
        for df_lines in (line_mv, line_lv):
            if not df_lines.empty:
                part = df_lines.merge(vc, on="line", how="left")
                part[col_out] = part[col_out].fillna(0)
                parts.append(part)
        if not parts:
            continue
        all_with_counts = pd.concat(parts, ignore_index=True)
        traces = edge_traces_colored(
            pos, all_with_counts, value_col=col_out,
            label="steps as worst", n_bins=5, colorscale="Reds",
        )
        if not traces:
            continue
        fig = go.Figure(data=traces)
        fig.update_layout(**base_layout(
            f"Line Loss Hotspots — {ctx.case_name}", is_gis=is_gis
        ))
        fig.write_html(str(plot_dir / fname))


def _save_top(df, col, path, n=10):
    counts = df[col].value_counts().reset_index()
    counts.columns = ["element", "count"]
    with open(path, "w", encoding="utf-8") as f:
        f.write(tabulate(counts.head(n), headers="keys", tablefmt="fancy_grid"))


# ---------------------------------------------------------------------------

def _save_top(df, col, path, n=10):
    """Save a ranked frequency table for *col* to a text file."""
    counts = df[col].value_counts().reset_index()
    counts.columns = ["element", "count"]
    with open(path, "w", encoding="utf-8") as f:
        f.write(tabulate(counts.head(n), headers="keys", tablefmt="fancy_grid"))
