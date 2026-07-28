# Power Grid Analyzer — OpenDSS Time-Series Analysis

**Author:** Andrea Bragantini

## Overview

This project performs **time-series simulation, violation detection, loss quantification, and spatial/temporal visualization** of electrical distribution grids modeled in OpenDSS.

It supports multiple independent case studies (grid models), each with its own input data under `cases/`. All outputs are scoped per case under `data/` (intermediate parquet files) and `results/` (plots, rankings, summaries), keeping analyses perfectly isolated.

---

## Repository Structure

```
.
├── main.py                          # CLI entry point (new modular pipeline)
├── requirements.txt                 # Python dependencies
│
├── src/                             # Core library package
│   ├── __init__.py
│   ├── case_context.py              # CaseContext dataclass + Master_Timeseries.dss parser
│   ├── runner.py                    # DSS compile, time-series loop, parquet persistence
│   ├── monitors.py                  # Voltage, transformer, and line monitoring functions
│   ├── parsing.py                   # DSS file parsers (lines, transformers, loads, PV, loadshapes)
│   ├── topology.py                  # NetworkX graph, layout computation, Plotly trace builders
│   └── postprocess/
│       ├── __init__.py              # Orchestrates all post-processing steps
│       ├── time_analysis.py         # Interactive time-series charts (Plotly HTML)
│       ├── spatial_analysis.py      # Geographic/topology network maps with violations
│       ├── loss_analysis.py         # Energy loss time series, tables, and spatial maps
│       └── ranking.py               # Ranked lists of worst offenders + bar charts
│
├── scripts/                         # Debug / development scripts (legacy flat versions)
│   ├── main_timeserie.py            # Original monolithic time-series script
│   ├── aux_fun_timeseries.py        # Monitoring helpers (voltage, transformers, lines)
│   ├── aux_fun_misc.py              # DSS parsing and geometry utilities
│   ├── aux_fun_radial_verification.py  # Standalone radiality check (not imported anywhere)
│   ├── postprocess_time.py          # Legacy time-series plots
│   ├── postprocess_space.py         # Legacy spatial maps
│   ├── postprocess_losses.py        # Legacy loss analysis
│   └── postprocess_ranking.py       # Legacy ranking reports
│
├── cases/                           # Case study input data
│   ├── lv-medium-76buses/           # Small LV + medium-voltage grid (76 buses, 54 loads)
│   │   ├── Master_Timeseries.dss    #   Main simulation entry point
│   │   ├── LineCodes.dss            #   Conductor electrical parameters
│   │   ├── Lines.dss                #   Single file (no MV/LV split)
│   │   ├── Transformers.dss         #   1 distribution transformer
│   │   ├── Loads.dss                #   Consumer loads
│   │   ├── LoadShapes.dss           #   Load profiles
│   │   ├── Measurements.dss         #   Monitor / meter definitions
│   │   └── BusCoords.csv            #   (absent — spatial plots use topology layout)
│   │
│   └── mv-lv-large-3200buses/       # Larger MV+LV network
│       ├── Master_Timeseries.dss    #   Master entry point
│       ├── Lines_MV.dss             #   MV topology (split files)
│       ├── Lines_LV.dss             #   LV topology
│       ├── Generators.dss           #   Generator definitions
│       ├── PVShapes.dss             #   PV generation profiles
│       ├── PVsystems.dss            #   PV system definitions
│       ├── BusCoords.csv            #   Geographic coordinates for spatial plotting
│       └── ...                      #   (same structure as above)
│
├── data/                            # Intermediate simulation outputs (parquet)
│   ├── lv-medium-76buses/
│   │   ├── time_series/             #   Aggregated KPIs per timestep
│   │   │   ├── voltage_summary.parquet
│   │   │   ├── trafo_summary.parquet
│   │   │   └── line_summary.parquet
│   │   └── events/                  #   Sparse violation records
│   │       ├── voltage_violations.parquet
│   │       ├── trafo_overloads.parquet
│   │       └── line_overloads.parquet
│   └── mv-lv-large-3200buses/       # (same structure)
│
├── results/                         # Post-processing outputs
│   ├── lv-medium-76buses/
│   │   ├── circuit_summary.txt      #   Grid element counts and settings
│   │   ├── energy_loss_summary.txt  #   Aggregated loss table
│   │   ├── top_violations_*.txt     #   Ranked violation frequency lists
│   │   ├── top_loss_*.txt           #   Top lossy elements
│   │   └── plots/
│   │       ├── time/                #   Voltage, loading, loss time series
│   │       ├── spatial/             #   GIS/topology network maps
│   │       ├── losses/              #   Loss heatmaps and time charts
│   │       └── rankings/            #   Bar charts of worst offenders
│   └── mv-lv-large-3200buses/       # (same structure)
│
└── misc/                            # Supporting material (presentations, notes)
```

---

## Installation

Create a Python virtual environment and install dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # Linux/macOS

pip install -r requirements.txt
```

Key dependencies:
- **OpenDSS** — `dss-python` (COM interface) or `opendssdirect.py` (direct bindings)
- **Data** — `pandas`, `numpy`, `pyarrow` / `fastparquet`
- **Visualization** — `plotly`, `matplotlib`, `seaborn`
- **Graph** — `networkx`
- **Misc** — `tabulate`, `tqdm`, `openpyxl`, `scikit-learn`, `statsmodels`

---

## Usage

### New Modular Pipeline (Recommended)

```bash
# Full pipeline: simulate + post-process
python main.py --case cases/lv-medium-76buses

# Simulation only (skip post-processing)
python main.py --case cases/lv-medium-76buses --skip-postprocess

# Post-processing only (requires existing data/)
python main.py --case cases/lv-medium-76buses --skip-simulation

# Override simulation steps (default = auto-detect from load shapes)
python main.py --case cases/mv-lv-large-3200buses --n-steps 500

# Custom output root
python main.py --case cases/lv-medium-76buses --output-root /some/other/path
```

The pipeline:

1. **Build Context** — Parses `Master_Timeseries.dss` to extract voltage bases, simulation mode, stepsize, and optional feature flags (MV/LV split, BusCoords presence).
2. **Simulation** — Compiles the DSS model, auto-detects the number of timesteps from the load shape length (`DSSCircuit.LoadShapes.Npts`), runs the time-series loop, and saves per-step voltage/transformer/line KPIs plus sparse violation events as **parquet** files.
3. **Post-Processing** — Generates:
   - **Time analysis** — Interactive HTML charts of voltage profile, transformer loading, line loading, and losses over time.
   - **Spatial analysis** — GIS maps (if `BusCoords.csv` exists) or topology-based layout (via NetworkX BFS/spring) with violations overlaid.
   - **Loss analysis** — Energy loss time series, summary tables, spatial loss hotpot maps, and ranked loss elements.
   - **Rankings** — Text tables and interactive bar charts of the top-10 most violated buses, lines, and transformers.

### Legacy Scripts (for debugging / comparison)

```bash
# Full time-series simulation
python scripts/main_timeserie.py

# Individual post-processing steps
python scripts/postprocess_time.py
python scripts/postprocess_space.py
python scripts/postprocess_losses.py
python scripts/postprocess_ranking.py
```

The legacy scripts use hardcoded paths pointing to `cases/lv-medium-76buses/`. They are kept as a stable reference while the new `main.py` + `src/` pipeline matures.

---

## Architecture

### How the New Pipeline Works

```mermaid
flowchart LR
    A["main.py (CLI)"] --> B["src/case_context.py"]
    A --> C["src/runner.py"]
    A --> D["src/postprocess/__init__.py"]

    B --> E["CaseContext dataclass"]
    C --> F["DSS engine (dss-python)"]
    C --> G["Parquet files (data/)"]
    D --> H["Time analysis"]
    D --> I["Spatial analysis"]
    D --> J["Loss analysis"]
    D --> K["Rankings"]
    H & I & J & K --> L["HTML + TXT (results/)"]

    E --> C
    E --> D
```

**`CaseContext`** (`src/case_context.py`) is a dataclass that holds all configuration for a single run. It is built by parsing `Master_Timeseries.dss` (the single source of truth for simulation parameters) and combines it with CLI arguments. It also derives feature flags (`has_mv`, `has_lv`, `has_mv_lv_split`, `has_coords`) and computes output paths.

**`runner.run()`** (`src/runner.py`) is the simulation orchestrator. It:
1. Creates case-scoped output directories.
2. Initializes the OpenDSS engine.
3. Compiles the master file.
4. Auto-detects `n_steps` from `DSSCircuit.LoadShapes.Npts` if not explicitly set.
5. Applies solver settings (voltage bases, mode, stepsize).
6. Prints a circuit summary table (buses, transformers, lines, generators, loads).
7. Runs the time-series loop, calling `voltage_violation_monitor`, `transformer_monitor`, and `line_monitor` at each step.
8. Persists the aggregated KPIs and sparse events as parquet files.

**`monitors.py`** contains the three per-step monitoring functions:
- `voltage_violation_monitor` — Scans all buses and phases, tracks min/max voltage, counts warning/critical low/high violations.
- `transformer_monitor` — Iterates transformers, computes loading (S / rated kVA) and losses (kW, normalized), flags overloads.
- `line_monitor` — Iterates lines, computes loading (Imax / NormAmps) and losses (kW, normalized), flags overloads.

**`topology.py`** builds a NetworkX graph from the DSS line/transformer files and computes node positions via:
- BFS hierarchical layout (radial tree from source bus) when a root bus is found.
- Kamada-Kawai layout for small graphs (< 400 nodes).
- Spring layout for large graphs.
- Disconnected components are handled and placed side by side.

It also provides shared Plotly trace builders (`edge_traces_background`, `edge_traces_colored`, `node_trace_colored`) used by both spatial and loss analysis.

### MV/LV Split Handling

The codebase detects whether a case uses a single `Lines.dss` or split `Lines_MV.dss` + `Lines_LV.dss` by checking file presence. This is stored in the `has_mv_lv_split` flag and used throughout:
- In the circuit summary banner.
- In topology graph construction (edges tagged with `MV` / `LV` / `LINE` / `TRAFO` types).
- In spatial map rendering (MV and LV layers drawn with different styles).

### Auto-Detection of Simulation Steps

When `--n-steps` is `0` (the default), the runner reads `DSSCircuit.LoadShapes.Npts` after compilation and uses that value. This ensures the simulation always covers the full load profile regardless of the case study.

---

## Case Study Organization

Each case folder under `cases/` is self-contained:

| File | Required | Description |
|------|----------|-------------|
| `Master_Timeseries.dss` | **Yes** | Simulation entry point; must contain `Set voltagebases=[...]`, `Set mode=...`, and `stepsize=...` |
| `LineCodes.dss` | No | Conductor electrical parameters (R, X per unit length) |
| `Lines.dss`¹ | No | Single file with all line definitions |
| `Lines_MV.dss`¹ | No | MV line definitions (split topology) |
| `Lines_LV.dss`¹ | No | LV line definitions (split topology) |
| `Transformers.dss` | No | Distribution transformer definitions |
| `Loads.dss` | No | Consumer load definitions |
| `LoadShapes.dss` | No | Time-series load profiles |
| `Generators.dss` | No | Generator / PV definitions |
| `BusCoords.csv` | No | Geographic bus coordinates (X, Y) for spatial maps |

¹ Either a single `Lines.dss` OR both `Lines_MV.dss` + `Lines_LV.dss` are expected, never both sets.

To add a new case study:
1. Create `cases/<new-case>/` with a valid `Master_Timeseries.dss`.
2. Run `python main.py --case cases/<new-case>`.
3. Outputs will appear in `data/<new-case>/` and `results/<new-case>/` automatically.

---

## Output Artifacts

### Intermediate Data (`data/<case>/`)

| File | Contents |
|------|----------|
| `time_series/voltage_summary.parquet` | Per-step min/max voltage, violation counts, min/max bus and phase |
| `time_series/trafo_summary.parquet` | Per-step overload counts, max loading, total losses, max loss transformer |
| `time_series/line_summary.parquet` | Per-step overload counts, max loading, total losses, max loss line |
| `events/voltage_violations.parquet` | Sparse records: time, bus, phase, v_pu, type (WARN_LOW/CRIT_LOW/WARN_HIGH/CRIT_HIGH) |
| `events/trafo_overloads.parquet` | Sparse records: time, transformer, loading, type (WARN/CRIT) |
| `events/line_overloads.parquet` | Sparse records: time, line, loading, type (WARN/CRIT) |

### Post-Processing Results (`results/<case>/`)

| File | Contents |
|------|----------|
| `circuit_summary.txt` | Grid element counts and simulation parameters |
| `energy_loss_summary.txt` | Total energy losses per component type |
| `top_violations_buses.txt` | Buses ranked by number of voltage violations |
| `top_violations_lines.txt` | Lines ranked by number of overload events |
| `top_violations_transformers.txt` | Transformers ranked by number of overload events |
| `top_loss_line.txt` | Lines ranked by absolute energy loss |
| `top_loss_ratio_line.txt` | Lines ranked by loss-to-ampacity ratio |
| `top_loss_trafo.txt` | Transformers ranked by absolute energy loss |
| `top_loss_ratio_trafo.txt` | Transformers ranked by loss-to-rating ratio |
| `plots/time/*.html` | Interactive voltage, loading, and loss time-series charts |
| `plots/spatial/*.html` | Geographic or topology network maps with violation overlays |
| `plots/losses/*.html` | Loss time series and spatial loss heatmaps |
| `plots/rankings/*.html` | Bar charts of top-10 worst elements |

---

## Key Features

### Automated Case Detection
- Reads simulation mode, stepsize, and voltage bases directly from `Master_Timeseries.dss`.
- Detects MV/LV split topology and BusCoords presence automatically.
- Auto-detects the number of time steps from the load shape length.

### Violation Detection (configurable thresholds)
- **Voltage:** warning low < 0.95 pu, critical low < 0.92 pu, warning high > 1.05 pu, critical high > 1.08 pu.
- **Transformers:** warning > 70% loading, critical > 90% loading.
- **Lines:** warning > 70% loading, critical > 90% loading.

### Loss Analysis
- Absolute losses (kW) and normalized losses (loss-to-rating / loss-to-ampacity).
- Energy losses integrated over the full simulation period.
- Spatial loss hotspot maps.

### Visualization Modes
- **GIS mode** — Uses `BusCoords.csv` coordinates for geographically accurate plots.
- **Topology mode** — Falls back to NetworkX layout (BFS hierarchical / Kamada-Kawai / spring) when coordinates are absent.

### Robustness
- Graceful skip of spatial plots when coordinates are missing.
- Reports non-converged timesteps without aborting.

---

## Contact

Andrea Bragantini
[andrea.bragantini@upc.edu](mailto:andrea.bragantini@upc.edu)
