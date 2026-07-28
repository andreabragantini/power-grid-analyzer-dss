"""
time_analysis.py — Interactive time-series charts (Plotly HTML).

All paths come from CaseContext. The time axis uses elapsed hours.
Charts are saved as self-contained HTML files for interactive exploration.
"""
import pandas as pd
import plotly.graph_objects as go
from ..case_context import CaseContext


def run(ctx: CaseContext) -> None:
    ts_dir   = ctx.data_dir / "time_series"
    plot_dir = ctx.results_dir / "plots" / "time"
    plot_dir.mkdir(parents=True, exist_ok=True)

    df_v = pd.read_parquet(ts_dir / "voltage_summary.parquet")
    df_t = pd.read_parquet(ts_dir / "trafo_summary.parquet")
    df_l = pd.read_parquet(ts_dir / "line_summary.parquet")

    step_h = ctx.step_minutes / 60.0
    for df in (df_v, df_t, df_l):
        df["time_h"] = df["time"] * step_h

    xlabel = f"Elapsed time (h)  [step = {ctx.stepsize_str}]"
    case   = ctx.case_name

    # Ensure hover label columns don't contain NaN
    for col in ("min_bus", "max_bus", "min_phase", "max_phase"):
        if col in df_v.columns:
            df_v[col] = df_v[col].fillna("—")
    for col in ("max_trafo", "max_loss_trafo"):
        if col in df_t.columns:
            df_t[col] = df_t[col].fillna("—")
    for col in ("max_line", "max_loss_line"):
        if col in df_l.columns:
            df_l[col] = df_l[col].fillna("—")

    _layout = dict(
        template="plotly_white",
        hovermode="x unified",
        xaxis_title=xlabel,
        margin=dict(t=55, b=40),
    )

    # ── 1. Voltage envelope ──────────────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_v["time_h"], y=df_v["v_min"], name="V min",
        line=dict(color="#1f77b4"),
        customdata=list(zip(
            df_v.get("min_bus",   pd.Series(["—"] * len(df_v))),
            df_v.get("min_phase", pd.Series(["—"] * len(df_v))),
        )),
        hovertemplate=(
            "t=%{x:.2f}h | V_min=%{y:.4f} pu"
            " | bus: %{customdata[0]} ph%{customdata[1]}<extra></extra>"
        ),
    ))
    fig.add_trace(go.Scatter(
        x=df_v["time_h"], y=df_v["v_max"], name="V max",
        line=dict(color="#ff7f0e"),
        customdata=list(zip(
            df_v.get("max_bus",   pd.Series(["—"] * len(df_v))),
            df_v.get("max_phase", pd.Series(["—"] * len(df_v))),
        )),
        hovertemplate=(
            "t=%{x:.2f}h | V_max=%{y:.4f} pu"
            " | bus: %{customdata[0]} ph%{customdata[1]}<extra></extra>"
        ),
    ))
    for _y, _dash, _color, _label in [
        (0.92, "dot",  "red",    "Crit 0.92"),
        (0.95, "dash", "orange", "Warn 0.95"),
        (1.05, "dash", "orange", "Warn 1.05"),
        (1.08, "dot",  "red",    "Crit 1.08"),
    ]:
        fig.add_hline(y=_y, line_dash=_dash, line_color=_color, opacity=0.6,
                      annotation_text=_label, annotation_position="right")
    fig.update_layout(title=f"Voltage Envelope — {case}",
                      yaxis_title="Voltage (pu)", **_layout)
    fig.write_html(str(plot_dir / "voltage_envelope.html"))

    # ── 2. Voltage violation counts ──────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_v["time_h"],
        y=df_v["n_warn_low"] + df_v["n_warn_high"],
        name="Warning", line=dict(color="orange"),
        hovertemplate="t=%{x:.2f}h | warnings: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_v["time_h"],
        y=df_v["n_crit_low"] + df_v["n_crit_high"],
        name="Critical", line=dict(color="red"),
        hovertemplate="t=%{x:.2f}h | critical: %{y}<extra></extra>",
    ))
    fig.update_layout(title=f"Voltage Violations Count — {case}",
                      yaxis_title="Bus-phase count", **_layout)
    fig.write_html(str(plot_dir / "voltage_violations.html"))

    # ── 3. Transformer max loading ───────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["max_loading"], name="Max loading",
        line=dict(color="#2ca02c"),
        customdata=df_t.get("max_trafo", pd.Series(["—"] * len(df_t))),
        hovertemplate=(
            "t=%{x:.2f}h | loading=%{y:.3f}"
            " | trafo: %{customdata}<extra></extra>"
        ),
    ))
    fig.add_hline(y=0.7, line_dash="dash", line_color="orange", opacity=0.6,
                  annotation_text="Warn 0.7", annotation_position="right")
    fig.add_hline(y=0.9, line_dash="dot",  line_color="red",    opacity=0.6,
                  annotation_text="Crit 0.9", annotation_position="right")
    fig.update_layout(title=f"Max Transformer Loading — {case}",
                      yaxis_title="Loading (pu of rated kVA)", **_layout)
    fig.write_html(str(plot_dir / "trafo_loading.html"))

    # ── 4. Total transformer losses ──────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["total_losses_kw"], name="Trafo losses",
        line=dict(color="#9467bd"),
        customdata=df_t.get("max_loss_trafo", pd.Series(["—"] * len(df_t))),
        hovertemplate=(
            "t=%{x:.2f}h | losses=%{y:.2f} kW"
            " | worst: %{customdata}<extra></extra>"
        ),
    ))
    fig.update_layout(title=f"Total Transformer Losses — {case}",
                      yaxis_title="Losses (kW)", **_layout)
    fig.write_html(str(plot_dir / "trafo_losses.html"))

    # ── 5. Transformer overload count ────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["n_warn"], name="Warning",
        line=dict(color="orange"),
        hovertemplate="t=%{x:.2f}h | warn overloads: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["n_crit"], name="Critical",
        line=dict(color="red"),
        hovertemplate="t=%{x:.2f}h | crit overloads: %{y}<extra></extra>",
    ))
    fig.update_layout(title=f"Transformer Overloads Count — {case}",
                      yaxis_title="# Transformers", **_layout)
    fig.write_html(str(plot_dir / "trafo_violations.html"))

    # ── 6. Line max loading ──────────────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["max_loading"], name="Max loading",
        line=dict(color="#8c564b"),
        customdata=df_l.get("max_line", pd.Series(["—"] * len(df_l))),
        hovertemplate=(
            "t=%{x:.2f}h | loading=%{y:.3f}"
            " | line: %{customdata}<extra></extra>"
        ),
    ))
    fig.add_hline(y=0.7, line_dash="dash", line_color="orange", opacity=0.6,
                  annotation_text="Warn 0.7", annotation_position="right")
    fig.add_hline(y=0.9, line_dash="dot",  line_color="red",    opacity=0.6,
                  annotation_text="Crit 0.9", annotation_position="right")
    fig.update_layout(title=f"Max Line Loading — {case}",
                      yaxis_title="Loading (pu of NormAmps)", **_layout)
    fig.write_html(str(plot_dir / "line_loading.html"))

    # ── 7. Total line losses ─────────────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["total_losses_kw"], name="Line losses",
        line=dict(color="#e377c2"),
        customdata=df_l.get("max_loss_line", pd.Series(["—"] * len(df_l))),
        hovertemplate=(
            "t=%{x:.2f}h | losses=%{y:.2f} kW"
            " | worst: %{customdata}<extra></extra>"
        ),
    ))
    fig.update_layout(title=f"Total Line Losses — {case}",
                      yaxis_title="Losses (kW)", **_layout)
    fig.write_html(str(plot_dir / "line_losses.html"))

    # ── 8. Line overload count ───────────────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["n_warn"], name="Warning",
        line=dict(color="orange"),
        hovertemplate="t=%{x:.2f}h | warn overloads: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["n_crit"], name="Critical",
        line=dict(color="red"),
        hovertemplate="t=%{x:.2f}h | crit overloads: %{y}<extra></extra>",
    ))
    fig.update_layout(title=f"Line Overloads Count — {case}",
                      yaxis_title="# Lines", **_layout)
    fig.write_html(str(plot_dir / "line_violations.html"))

    # ── 9. Network losses: transformers vs lines ─────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_t["time_h"], y=df_t["total_losses_kw"],
        name="Transformers", line=dict(color="#9467bd"),
        hovertemplate="t=%{x:.2f}h | trafo losses=%{y:.2f} kW<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_l["time_h"], y=df_l["total_losses_kw"],
        name="Lines", line=dict(color="#e377c2"),
        hovertemplate="t=%{x:.2f}h | line losses=%{y:.2f} kW<extra></extra>",
    ))
    fig.update_layout(title=f"Network Losses Over Time — {case}",
                      yaxis_title="Losses (kW)", **_layout)
    fig.write_html(str(plot_dir / "losses.html"))

    print(f"  Time plots saved to: {plot_dir}")
