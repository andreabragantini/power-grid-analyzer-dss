# Agent Instructions

This repository is a small OpenDSS analysis suite. Treat it as a script-based codebase with a clear data flow rather than as a package that has already been modularized.

## What This Project Does

- Compiles and runs OpenDSS grid models.
- Extracts time-series KPIs and violation events.
- Produces reports and plots under [data/](data/) and [results/](results/).
- Supports different OpenDSS input layouts inside [dss/](dss/), so do not assume every model follows the same file structure.

For the high-level description and existing usage commands, prefer [README.md](README.md) instead of repeating that content here.

## Codebase Entry Points

- [main_timeserie.py](main_timeserie.py) is the orchestration script. It compiles the DSS model, runs the time-series loop, writes parquet outputs, and launches post-processing.
- [aux_fun_timeseries.py](aux_fun_timeseries.py) contains the monitoring logic for voltage, transformer loading and losses, and line loading and losses.
- [aux_fun_misc.py](aux_fun_misc.py) contains DSS parsing helpers and grid-geometry utilities used by the reporting scripts.
- [postprocess_time.py](postprocess_time.py), [postprocess_space.py](postprocess_space.py), [postprocess_losses.py](postprocess_losses.py), and [postprocess_ranking.py](postprocess_ranking.py) generate the plots and text summaries.

## Working Rules

- Keep changes simple, readable, and close to production quality.
- Prefer explicit data transformations over clever abstractions.
- Preserve the current folder contract unless the user asks for a structural redesign.
- Treat the OpenDSS inputs as heterogeneous and harmonization-focused work: identify the master format first, then adapt the helpers and post-processing to it.
- When improving visual outputs, aim for publication-quality figures and consider interactive plots only when they fit the existing dependency set or the user explicitly asks for them.
- If you add a dependency, update [requirements.txt](requirements.txt) and explain why it is needed.
- The tool must be working with different power grid models in input therefore it must be organized in the way it can accept different case studies also the consultation of results and produce plots and analysis must be organized for each case study 

## Before Editing

- Inspect the nearest DSS master file and helper function before changing parsing or simulation behavior.
- Check the exact input and output filenames before renaming, moving, or consolidating artifacts.
- Keep output locations stable under [data/](data/) and [results/](results/) unless the change explicitly requires a new layout.
- Prefer improving documentation and structure over adding another layer of abstraction.

## Validation Expectations

- For behavior changes, run the narrowest check that exercises the touched script or helper.
- For plotting or reporting changes, verify that the expected files are still written to [results/](results/).
- If a change touches project conventions, update this file so future agents do not need to rediscover them.

## Ongoing Refinement

- Use `/chronicle improve` when recurring friction appears in future sessions so these instructions can be tightened over time.

## Code Execution
When running code please use always the provided local python environment .venv in the project root. Do not create or install new python env.
