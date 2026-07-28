"""
main.py — CLI entry point for the OpenDSS Power Grid Analyzer.

Usage
-----
    python main.py --case cases/mv-lv-large-3200buses [options]

Options
-------
    --case              Path to the case folder (required).
                        Must contain Master_Timeseries.dss.
    --n-steps           Total simulation timesteps (default: 1488).
    --output-root       Root folder for data/ and results/ (default: project root).
    --skip-simulation   Skip DSS simulation; run post-processing on existing data.
    --skip-postprocess  Run simulation only; skip post-processing.
"""
import argparse
import sys
from pathlib import Path

from src.case_context import build_context
from src import runner
from src import postprocess


def main() -> None:
    parser = argparse.ArgumentParser(
        description="OpenDSS Power Grid Analyzer — time-series simulation and post-processing.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--case", required=True,
        help="Path to the case folder, e.g. cases/mv-lv-large-3200buses",
    )
    parser.add_argument(
        "--n-steps", type=int, default=0,
        help="Total simulation steps. 0 (default) = auto-detect from load shape length.",
    )
    parser.add_argument(
        "--output-root", default=".",
        help="Root folder for data/ and results/ outputs (default: project root).",
    )
    parser.add_argument(
        "--skip-simulation", action="store_true",
        help="Skip DSS simulation and run post-processing only (requires existing data/).",
    )
    parser.add_argument(
        "--skip-postprocess", action="store_true",
        help="Run simulation only; skip post-processing.",
    )
    args = parser.parse_args()

    case_dir    = Path(args.case)
    output_root = Path(args.output_root)

    # ------------------------------------------------------------------ #
    # Pre-flight checks
    # ------------------------------------------------------------------ #
    if not case_dir.exists():
        print(f"ERROR: Case folder not found: {case_dir}", file=sys.stderr)
        sys.exit(1)
    if not (case_dir / "Master_Timeseries.dss").exists():
        print(
            f"ERROR: Master_Timeseries.dss not found in: {case_dir}\n"
            "Each case folder must contain Master_Timeseries.dss with "
            "Set voltagebases, Set mode, and stepsize lines.",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.n_steps < 0:
        print("ERROR: --n-steps must be a non-negative integer.", file=sys.stderr)
        sys.exit(1)

    # ------------------------------------------------------------------ #
    # Build context
    # ------------------------------------------------------------------ #
    ctx = build_context(case_dir, output_root, args.n_steps)

    grid_type = (
        "MV + LV (mixed)" if ctx.has_mv and ctx.has_lv
        else "MV only" if ctx.has_mv
        else "LV only"
    )

    print(f"\n{'='*62}")
    print(f"  Case        : {ctx.case_name}")
    print(f"  Mode        : {ctx.sim_mode}  |  Step: {ctx.stepsize_str}  |  Steps: {ctx.n_steps}")
    print(f"  Volt bases  : {ctx.voltage_bases}  ({grid_type})")
    print(f"  MV/LV split : {'yes' if ctx.has_mv_lv_split else 'no — single Lines.dss'}")
    print(f"  Coords      : {'yes' if ctx.has_coords else 'no (spatial plots skipped)'}")
    print(f"  Data dir    : {ctx.data_dir}")
    print(f"  Results dir : {ctx.results_dir}")
    print(f"{'='*62}\n")

    # ------------------------------------------------------------------ #
    # Run
    # ------------------------------------------------------------------ #
    if not args.skip_simulation:
        runner.run(ctx)

    if not args.skip_postprocess:
        postprocess.run_all(ctx)

    print("\nDone.")


if __name__ == "__main__":
    main()
