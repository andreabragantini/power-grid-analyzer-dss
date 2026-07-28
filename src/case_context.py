"""
CaseContext: lightweight dataclass built by parsing Master_Timeseries.dss.

Master_Timeseries.dss is the single source of truth for simulation parameters.
The parser extracts only the four solver-setting lines; everything else in the
master file is left to the OpenDSS engine itself.
"""
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CaseContext:
    case_dir: Path
    case_name: str          # folder name — used as the output sub-directory key
    master_file: Path

    # Parsed directly from Master_Timeseries.dss
    voltage_bases: list     # e.g. [11.0, 0.415] or [22.0, 0.400]
    sim_mode: str           # 'Yearly' | 'Daily' | ...
    stepsize_str: str       # raw string from master: '30m', '1m', '1h', ...
    step_minutes: int       # derived numeric value in minutes
    n_steps: int            # total simulation steps (supplied by CLI)

    # Grid type flags (derived from voltage_bases + file-presence checks)
    has_mv: bool            # any voltage base >= 1 kV
    has_lv: bool            # any voltage base < 1 kV
    has_mv_lv_split: bool   # Lines_MV.dss + Lines_LV.dss both present
    has_coords: bool        # BusCoords.csv present

    # Case-scoped output roots (set by the CLI, never hardcoded)
    data_dir: Path          # <output_root>/data/<case_name>/
    results_dir: Path       # <output_root>/results/<case_name>/


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_stepsize(raw: str) -> int:
    """Convert an OpenDSS stepsize string to an integer number of minutes.

    Examples: '30m' -> 30, '1h' -> 60, '1m' -> 1, '3600s' -> 60.
    """
    s = raw.strip().lower()
    if s.endswith('h'):
        return max(1, int(float(s[:-1]) * 60))
    if s.endswith('m'):
        return max(1, int(float(s[:-1])))
    if s.endswith('s'):
        return max(1, int(float(s[:-1]) / 60))
    # fallback: assume minutes
    return max(1, int(float(s)))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_context(case_dir: Path, output_root: Path, n_steps: int) -> CaseContext:
    """Build a CaseContext for *case_dir*.

    Reads simulation parameters from Master_Timeseries.dss and checks for
    optional files that gate conditional analyses (spatial plots, MV/LV split).

    Args:
        case_dir:    Path to the case folder (e.g. cases/mv-lv-large-3200buses).
        output_root: Root folder under which data/ and results/ sub-directories
                     will be created.
        n_steps:     Total number of simulation timesteps (CLI argument).

    Returns:
        A fully populated CaseContext.

    Raises:
        FileNotFoundError: if case_dir or Master_Timeseries.dss do not exist.
        ValueError: if required setting lines are missing from the master file.
    """
    case_dir = Path(case_dir).resolve()
    output_root = Path(output_root).resolve()
    case_name = case_dir.name
    master_file = case_dir / "Master_Timeseries.dss"

    if not case_dir.exists():
        raise FileNotFoundError(f"Case folder not found: {case_dir}")
    if not master_file.exists():
        raise FileNotFoundError(f"Master_Timeseries.dss not found in: {case_dir}")

    text = master_file.read_text(encoding="utf-8", errors="replace")

    # -- voltage bases --
    vb_match = re.search(r"set\s+voltagebases\s*=\s*\[([^\]]+)\]", text, re.IGNORECASE)
    if not vb_match:
        raise ValueError(
            f"'Set voltagebases=[...]' not found in {master_file}. "
            "Add this line to your Master_Timeseries.dss."
        )
    voltage_bases = [float(v.strip()) for v in vb_match.group(1).split(",")]

    # -- simulation mode --
    mode_match = re.search(r"set\s+mode\s*=\s*(\w+)", text, re.IGNORECASE)
    sim_mode = mode_match.group(1) if mode_match else "Yearly"

    # -- stepsize --
    step_match = re.search(r"stepsize\s*=\s*(\S+)", text, re.IGNORECASE)
    stepsize_str = step_match.group(1) if step_match else "30m"
    stepsize_str = stepsize_str.split("!")[0].strip()   # strip inline comments
    step_minutes = _parse_stepsize(stepsize_str)

    # -- grid type flags --
    has_mv = any(v >= 1.0 for v in voltage_bases)
    has_lv = any(v < 1.0 for v in voltage_bases)

    # -- optional file checks --
    has_mv_lv_split = (
        (case_dir / "Lines_MV.dss").exists()
        and (case_dir / "Lines_LV.dss").exists()
    )
    has_coords = (case_dir / "BusCoords.csv").exists()

    # -- output paths --
    data_dir = output_root / "data" / case_name
    results_dir = output_root / "results" / case_name

    return CaseContext(
        case_dir=case_dir,
        case_name=case_name,
        master_file=master_file,
        voltage_bases=voltage_bases,
        sim_mode=sim_mode,
        stepsize_str=stepsize_str,
        step_minutes=step_minutes,
        n_steps=n_steps,
        has_mv=has_mv,
        has_lv=has_lv,
        has_mv_lv_split=has_mv_lv_split,
        has_coords=has_coords,
        data_dir=data_dir,
        results_dir=results_dir,
    )
