# Power Grid Analysis 

**Author:** Andrea Bragantini

## Overview

This project performs **analysis and visualization** of a distribution grid based on OpenDSS data.

It includes:

* Time-series grid simulation post-processing
* Detection of constraint violations (voltage, lines, transformers)
* Loss analysis and ranking of critical components
* Spatial and temporal visualization of grid behavior

The workflow is designed to be modular and reproducible.

---

## Project Structure

```
pravah_tech_assignment/
│
├── main_timeserie.py              # Main script for time-series analysis
│
├── aux_fun_*.py                  # Core utilities (parsing, graph)
│
├── dss/                          # OpenDSS grid model
├── data/                         # Processed time-series & event data
│
├── postprocess_*.py              # Analysis & plotting scripts
│
├── results/                      # Outputs (plots, rankings, summaries)
│   ├── plots/
│   └── *.txt / *.xlsx
│
├── misc/                         # Supporting material
├── requirements.txt              # Python dependencies
```

---

## Folder Contents

### `dss/`

This folder contains the substation model and supporting files for a small distribution grid.

- `Master.dss`: base snapshot entrypoint for compiling the network without loads.
- `Master_Timeseries.dss`: entrypoint that also redirects load shapes, PV, and generators.
- `LineCodes.dss`: electrical parameters and current limits for MV/LV conductors.
- `Lines_MV.dss`: MV network topology.
- `Lines_LV.dss`: LV network topology.
- `Transformers.dss`: distribution transformers, ratings, and MV/LV bus connectivity.
- `Loads.dss`: consumer loads.
- `LoadShapes.dss`: load profiles referenced by `Loads.dss`.
- `PVShapes.dss`: PV generation shapes used by the time-series master.
- `Generators.dss`: generator definitions.
- `BusCoords.csv`: geographic coordinates for buses, useful for maps and distance-based heuristics.

---


## Installation

Create first a virtual environment (good practice to create a new python env) and install dependencies:

```bash
pip install -r requirements.txt
```

---

## Usage

### 1. Time-Series Analysis

Run:

```bash
python main_timeserie.py
```

This will:

* Parse DSS files
* Build time-series datasets
* Compute:

  * Voltage violations
  * Line and transformer overloads
  * Losses
* Store results in:

  ```
  data/
  results/
  ```

---

### 2. Post-Processing & Visualization

The following scripts generate insights and plots:

```bash
python postprocess_time.py        # Time evolution plots
python postprocess_space.py       # Spatial maps
python postprocess_losses.py      # Loss analysis
python postprocess_ranking.py     # Ranking of critical elements
```

Outputs include:

* Time-series plots (loading, voltage, losses)
* Geographic heatmaps
* Ranked lists of worst offenders

---

## Key Features

### Grid Modeling

* Full parsing of OpenDSS files (lines, transformers, loads, PV)
* Graph-based representation of the network

### Event Detection

* Voltage violations
* Line overloads
* Transformer overloads

### Loss Analysis

* Absolute and relative losses
* Identification of inefficient assets

### Visualization

* Time-series plots
* Spatial maps using bus coordinates
* Grid overlays with violations and losses

## Data
* **Input:** OpenDSS model (`dss/`)
* **Intermediate:** `.parquet` time-series and event files (`data/`)
* **Output:** plots, rankings, summaries (`results/`)

---

## Contact

Andrea Bragantini
[andrea.bragantini@upc.edu](mailto:andrea.bragantini@upc.edu)
