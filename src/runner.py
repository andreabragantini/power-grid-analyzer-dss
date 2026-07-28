"""
runner.py — DSS compile, time-series loop, and result persistence.

Extracted from main_timeserie.py. All hardcoded paths and solver settings
are replaced by values from CaseContext, which reads them from
Master_Timeseries.dss.
"""
import time
import pandas as pd
from tqdm import tqdm
from tabulate import tabulate
import dss

from .case_context import CaseContext
from .monitors import voltage_violation_monitor, transformer_monitor, line_monitor


def run(ctx: CaseContext) -> None:
    """Compile the DSS model, run the time-series loop, and save results to parquet."""

    # -- Create output directories --
    (ctx.data_dir / "time_series").mkdir(parents=True, exist_ok=True)
    (ctx.data_dir / "events").mkdir(parents=True, exist_ok=True)
    ctx.results_dir.mkdir(parents=True, exist_ok=True)

    # -- DSS engine setup --
    dss_engine = dss.DSS
    DSSText = dss_engine.Text
    DSSCircuit = dss_engine.ActiveCircuit
    DSSSolution = dss_engine.ActiveCircuit.Solution
    dss_engine.AllowForms = 0

    # -- Compile master file --
    DSSText.Command = f'Compile "{ctx.master_file}"'
    print(f"Compiled: {ctx.master_file}")

    # -- Auto-detect n_steps from load shapes if not explicitly set --
    if ctx.n_steps == 0:
        ctx.n_steps = DSSCircuit.LoadShapes.Npts
        print(f"Auto-detected {ctx.n_steps} steps from load shape length.")

    # Re-apply solver settings so the engine is in a known state
    # (values come from ctx, which parsed them from the master file)
    DSSText.Command = "set controlmode=static"
    vb_str = ",".join(str(v) for v in ctx.voltage_bases)
    DSSText.Command = f"Set voltagebases=[{vb_str}]"
    DSSText.Command = "calcvoltagebases"
    DSSText.Command = f"Set mode={ctx.sim_mode} number=1 stepsize={ctx.stepsize_str}"

    # -- Circuit summary --
    bus_names = DSSCircuit.AllBusNames

    def _count(names_list):
        """OpenDSS returns ['NONE'] when no elements exist."""
        return 0 if names_list == ['NONE'] else len(names_list)

    summary_data = [
        ["Case",             ctx.case_name],
        ["Buses",            len(bus_names)],
        ["Transformers",     DSSCircuit.Transformers.Count],
        ["Lines",            DSSCircuit.Lines.Count],
        ["Generators",       _count(DSSCircuit.Generators.AllNames)],
        ["Loads",            DSSCircuit.Loads.Count],
        ["Simulation mode",  ctx.sim_mode],
        ["Step size",        ctx.stepsize_str],
        ["Total steps",      ctx.n_steps],
    ]
    print(tabulate(summary_data, headers=["Parameter", "Value"], tablefmt="fancy_grid"))
    with open(ctx.results_dir / "circuit_summary.txt", "w", encoding="utf-8") as f:
        f.write(tabulate(summary_data, headers=["Parameter", "Value"], tablefmt="fancy_grid"))

    # -- Pre-allocate result containers --
    voltage_summary    = []
    voltage_violations = []
    trafo_summary      = []
    trafo_violations   = []
    line_summary       = []
    line_violations    = []

    # -- Time-series loop --
    print(f"\nRunning {ctx.n_steps} simulation steps...")
    t_start = time.time()

    for t in tqdm(range(ctx.n_steps)):
        DSSSolution.Solve()
        if not DSSSolution.Converged:
            print(f"  Warning: solution did not converge at step {t}")

        # Voltage
        summary, viol = voltage_violation_monitor(bus_names, DSSCircuit, t)
        voltage_summary.append(summary)
        voltage_violations.extend(viol)

        # Transformers
        summary, viol = transformer_monitor(DSSCircuit, t)
        if summary is not None:
            trafo_summary.append(summary)
        trafo_violations.extend(viol)

        # Lines
        summary, viol = line_monitor(DSSCircuit, t)
        if summary is not None:
            line_summary.append(summary)
        line_violations.extend(viol)

    print(f"Simulation completed in {time.time() - t_start:.1f}s")

    # -- Save time-series KPIs --
    ts_dir = ctx.data_dir / "time_series"
    pd.DataFrame(voltage_summary).to_parquet(ts_dir / "voltage_summary.parquet", index=False)
    pd.DataFrame(trafo_summary).to_parquet(ts_dir / "trafo_summary.parquet",   index=False)
    pd.DataFrame(line_summary).to_parquet(ts_dir / "line_summary.parquet",     index=False)

    # -- Save events --
    ev_dir = ctx.data_dir / "events"
    _save_events(
        voltage_violations,
        columns=["time", "bus", "phase", "v_pu", "type"],
        path=ev_dir / "voltage_violations.parquet",
    )
    _save_events(
        trafo_violations,
        columns=["time", "transformer", "loading", "type"],
        path=ev_dir / "trafo_overloads.parquet",
    )
    _save_events(
        line_violations,
        columns=["time", "line", "loading", "type"],
        path=ev_dir / "line_overloads.parquet",
    )

    print(f"Results saved to: {ctx.data_dir}")


def _save_events(records, columns, path):
    """Persist event records to parquet, writing an empty file when there are none."""
    if records:
        pd.DataFrame(records, columns=columns).to_parquet(path, index=False)
    else:
        pd.DataFrame(columns=columns).to_parquet(path, index=False)
