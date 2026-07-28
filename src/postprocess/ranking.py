"""
ranking.py — Rank transformers, lines, and buses by violation frequency.

All paths come from CaseContext. Text summaries are written to ctx.results_dir.
Interactive bar charts are saved to ctx.results_dir/plots/rankings/.
"""
import pandas as pd
import plotly.graph_objects as go
from tabulate import tabulate
from ..case_context import CaseContext


def run(ctx: CaseContext) -> None:
    ts_dir    = ctx.data_dir / "time_series"
    ev_dir    = ctx.data_dir / "events"
    out       = ctx.results_dir
    chart_dir = ctx.results_dir / "plots" / "rankings"
    out.mkdir(parents=True, exist_ok=True)
    chart_dir.mkdir(parents=True, exist_ok=True)

    df_v      = pd.read_parquet(ts_dir / "voltage_summary.parquet")
    df_t_viol = pd.read_parquet(ev_dir / "trafo_overloads.parquet")
    df_l_viol = pd.read_parquet(ev_dir / "line_overloads.parquet")
    df_v_viol = pd.read_parquet(ev_dir / "voltage_violations.parquet")

    n_steps = df_v["time"].nunique()
    TOP_N   = 10

    # ── Transformer ranking ──────────────────────────────────────────────────
    if not df_t_viol.empty:
        trafo_rank = df_t_viol.groupby("transformer").agg(
            n_viol=("loading", "count"),
            n_crit=("type",    lambda x: (x == "CRIT").sum()),
            max_loading=("loading", "max"),
            avg_loading=("loading", "mean"),
        ).reset_index()
        trafo_rank["viol_rate"] = trafo_rank["n_viol"] / n_steps
        trafo_rank["crit_rate"] = trafo_rank["n_crit"] / n_steps
        trafo_rank = trafo_rank.sort_values("crit_rate", ascending=False)
        top_trafo = trafo_rank.head(TOP_N)
    else:
        top_trafo = pd.DataFrame(columns=["transformer"])

    with open(out / "top_violations_transformers.txt", "w") as f:
        f.write(tabulate(top_trafo, headers="keys", tablefmt="pretty"))
    if not top_trafo.empty and "crit_rate" in top_trafo.columns:
        _bar_chart(
            top_trafo, "transformer", "crit_rate",
            title=f"Top Transformers by Critical Overload Rate — {ctx.case_name}",
            yaxis_title="Critical overload rate",
            color="#d62728",
            path=chart_dir / "top_transformers.html",
            hover_extra=["max_loading", "avg_loading"],
        )

    # ── Line ranking ─────────────────────────────────────────────────────────
    if not df_l_viol.empty:
        line_rank = df_l_viol.groupby("line").agg(
            n_viol=("loading", "count"),
            n_crit=("type",    lambda x: (x == "CRIT").sum()),
            max_loading=("loading", "max"),
            avg_loading=("loading", "mean"),
        ).reset_index()
        line_rank["viol_rate"] = line_rank["n_viol"] / n_steps
        line_rank["crit_rate"] = line_rank["n_crit"] / n_steps
        line_rank = line_rank.sort_values("n_viol", ascending=False)
        top_lines = line_rank.head(TOP_N)
    else:
        top_lines = pd.DataFrame(columns=["line"])

    with open(out / "top_violations_lines.txt", "w") as f:
        f.write(tabulate(top_lines, headers="keys", tablefmt="pretty"))
    if not top_lines.empty and "viol_rate" in top_lines.columns:
        _bar_chart(
            top_lines, "line", "viol_rate",
            title=f"Top Lines by Violation Rate — {ctx.case_name}",
            yaxis_title="Violation rate",
            color="#ff7f0e",
            path=chart_dir / "top_lines.html",
            hover_extra=["max_loading", "avg_loading"],
        )

    # ── Bus voltage ranking ───────────────────────────────────────────────────
    if not df_v_viol.empty:
        bus_rank = df_v_viol.groupby("bus").agg(
            n_viol=("v_pu",  "count"),
            n_crit=("type",  lambda x: x.str.contains("CRIT").sum()),
            v_min=("v_pu",   "min"),
            v_max=("v_pu",   "max"),
        ).reset_index()
        bus_rank["viol_rate"] = bus_rank["n_viol"] / n_steps
        bus_rank["crit_rate"] = bus_rank["n_crit"] / n_steps
        bus_rank = bus_rank.sort_values("crit_rate", ascending=False)
        top_buses = bus_rank.head(TOP_N)
    else:
        top_buses = pd.DataFrame(columns=["bus"])

    with open(out / "top_violations_buses.txt", "w") as f:
        f.write(tabulate(top_buses, headers="keys", tablefmt="pretty"))
    if not top_buses.empty and "crit_rate" in top_buses.columns:
        _bar_chart(
            top_buses, "bus", "crit_rate",
            title=f"Top Buses by Critical Voltage Violation Rate — {ctx.case_name}",
            yaxis_title="Critical violation rate",
            color="#1f77b4",
            path=chart_dir / "top_buses.html",
            hover_extra=["v_min", "v_max"],
        )

    print(f"  Rankings saved to: {out}")


# ---------------------------------------------------------------------------

def _bar_chart(df, name_col, value_col, title, yaxis_title, color, path,
               hover_extra=None):
    """Horizontal bar chart of top N elements saved as self-contained HTML."""
    df_plot = df.sort_values(value_col, ascending=True).tail(10)

    hover_parts = [f"{name_col}: %{{y}}", f"{value_col}: %{{x:.4f}}"]
    customdata  = None

    if hover_extra:
        available = [c for c in hover_extra if c in df_plot.columns]
        if available:
            customdata = df_plot[available].values
            for i, col in enumerate(available):
                hover_parts.append(f"{col}: %{{customdata[{i}]:.4f}}")

    fig = go.Figure(go.Bar(
        x=df_plot[value_col],
        y=df_plot[name_col].astype(str),
        orientation="h",
        marker_color=color,
        customdata=customdata,
        hovertemplate="<br>".join(hover_parts) + "<extra></extra>",
    ))
    fig.update_layout(
        title=title,
        xaxis_title=yaxis_title,
        yaxis_title=name_col.capitalize(),
        template="plotly_white",
        margin=dict(l=180, r=20, t=55, b=40),
        height=max(300, len(df_plot) * 28 + 100),
    )
    fig.write_html(str(path))
