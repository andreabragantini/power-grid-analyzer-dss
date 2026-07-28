import re
import os
import pandas as pd
import numpy as np


def parse_transformers_dss(file_path, terminal='bus1'):
    """
    Extract transformer name and MV bus from Transformers.dss
    """

    trafo_map = []

    with open(file_path, 'r') as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()

        # skip comments
        if not line.lower().startswith("new transformer"):
            continue

        # Extract transformer name
        name_match = re.search(r'New Transformer\.([^\s]+)', line, re.IGNORECASE)
        buses_match = re.search(r'buses=\[([^\]]+)\]', line, re.IGNORECASE)

        if name_match and buses_match:
            name = name_match.group(1)

            buses = buses_match.group(1).split()
            if terminal == 'bus1':
                bus = buses[0]  # FIRST = MV side
            elif terminal == 'bus2':
                bus = buses[1]  # SECOND = MV side

            # from mv_bus take only the part before the dot (tha actual name)
            bus = bus.split('.')[0]

            # make everything lower case
            name = name.lower()
            bus = bus.lower()

            trafo_map.append({
                'transformer': name,
                'bus': bus
            })

    return pd.DataFrame(trafo_map)


def parse_lines_dss(file_path):
    """
    Extract line topology from Lines_*.dss

    Returns:
        DataFrame with:
        - line: line name
        - bus1: sending bus
        - bus2: receiving bus
        - phases (if available)
        - length (if available)
    """

    lines_data = []

    with open(file_path, 'r') as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()

        if not line.lower().startswith("new line"):
            continue

        # --- Name ---
        name_match = re.search(r'New Line\.([^\s]+)', line, re.IGNORECASE)

        # --- Buses ---
        bus1_match = re.search(r'bus1=([^\s]+)', line, re.IGNORECASE)
        bus2_match = re.search(r'bus2=([^\s]+)', line, re.IGNORECASE)

        # --- Optional fields ---
        phases_match = re.search(r'phases=(\d+)', line, re.IGNORECASE)
        length_match = re.search(r'length=([0-9\.]+)', line, re.IGNORECASE)

        if name_match and bus1_match and bus2_match:
            name = name_match.group(1).lower()

            bus1 = bus1_match.group(1).split('.')[0].lower()
            bus2 = bus2_match.group(1).split('.')[0].lower()

            phases = int(phases_match.group(1)) if phases_match else None
            length = float(length_match.group(1)) if length_match else None

            lines_data.append({
                'line': name,
                'bus1': bus1,
                'bus2': bus2,
                'phases': phases,
                'length': length
            })

    return pd.DataFrame(lines_data)


def parse_pv_dss(file_path):
    """
    Extract PV systems data from PVShapes.dss or Generators.dss (depending on model structure)

    Returns:
        DataFrame with:
        - pv: pv name
        - bus: connected bus
        - phases
        - kva
        - kv
    """

    pv_data = []

    with open(file_path, 'r') as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()

        if not line.lower().startswith("new pvsystem"):
            continue

        # --- Name ---
        name_match = re.search(r'New PVSystem\.([^\s]+)', line, re.IGNORECASE)

        # --- Bus ---
        bus_match = re.search(r'bus1=([^\s]+)', line, re.IGNORECASE)

        # --- Optional fields ---
        phases_match = re.search(r'phases=(\d+)', line, re.IGNORECASE)
        kva_match = re.search(r'kva=([0-9\.]+)', line, re.IGNORECASE)
        kv_match = re.search(r'kv=([0-9\.]+)', line, re.IGNORECASE)

        if name_match and bus_match:
            name = name_match.group(1).lower()
            bus = bus_match.group(1).split('.')[0].lower()

            phases = int(phases_match.group(1)) if phases_match else None
            kva = float(kva_match.group(1)) if kva_match else None
            kv = float(kv_match.group(1)) if kv_match else None

            pv_data.append({
                'pv': name,
                'bus': bus,
                'phases': phases,
                'kva': kva,
                'kv': kv
            })

    return pd.DataFrame(pv_data)

# parse linecodes
def parse_linecodes_dss(file_path):
    """
    Parse LineCodes.dss and return a DataFrame with R and X per linecode.
    Assumes definitions like:
    New Linecode.xxx R1=... X1=...
    """

    linecodes = []

    with open(file_path, 'r') as f:
        for line in f:
            line = line.strip()

            # skip comments or empty lines
            if not line or line.startswith('!'):
                continue

            if line.lower().startswith('new linecode'):
                # extract linecode name
                name_match = re.search(r'linecode\.([^\s]+)', line, re.IGNORECASE)
                name = name_match.group(1) if name_match else None

                # extract R1 and X1
                r_match = re.search(r'r1\s*=\s*([\d\.eE+-]+)', line, re.IGNORECASE)
                x_match = re.search(r'x1\s*=\s*([\d\.eE+-]+)', line, re.IGNORECASE)

                r1 = float(r_match.group(1)) if r_match else None
                x1 = float(x_match.group(1)) if x_match else None

                linecodes.append({
                    'linecode': name,
                    'R_ohm_per_unit': r1,
                    'X_ohm_per_unit': x1
                })

    return pd.DataFrame(linecodes)

# parse loadshapes
def parse_loadshapes_dss(file_path):

    loadshapes = {}
    base_dir = os.path.dirname(file_path)

    with open(file_path, 'r') as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith('!'):
                continue

            if line.lower().startswith('new loadshape'):

                # name
                name_match = re.search(r'loadshape\.([^\s]+)', line, re.IGNORECASE)
                name = name_match.group(1) if name_match else None

                # extract the active-power profile from the inline array or backing CSV
                array_match = re.search(r'(?:pmult|mult)\s*=\s*\((.*?)\)', line, re.IGNORECASE)

                if array_match:
                    raw_values = array_match.group(1)

                    # clean separators (commas, multiple spaces, line breaks)
                    clean = raw_values.replace(',', ' ').replace('\n', ' ')
                    clean = re.sub(r'\s+', ' ', clean)

                    try:
                        mult = np.array([float(x) for x in clean.split()])
                        loadshapes[name] = mult
                    except Exception as e:
                        print(f"Error parsing loadshape {name}: {e}")
                    continue

                csv_match = re.search(r'(?:pqcsvfile|csvfile)\s*=\s*\(?([^\s\)]+)', line, re.IGNORECASE)
                if csv_match:
                    csv_path = csv_match.group(1).strip('()')
                    candidate_path = os.path.normpath(os.path.join(base_dir, csv_path))

                    try:
                        values = []
                        with open(candidate_path, 'r') as csv_file:
                            for csv_line in csv_file:
                                parts = [part.strip() for part in csv_line.strip().split(',') if part.strip()]
                                if not parts:
                                    continue
                                values.append(float(parts[0]))
                        loadshapes[name] = np.array(values)
                    except Exception as e:
                        print(f"Error parsing loadshape CSV {name}: {e}")

    return loadshapes

# parse loads
def parse_loads_dss(file_path):
    """
    Returns DataFrame with load → loadshape mapping + base kW
    """

    loads = []

    with open(file_path, 'r') as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith('!'):
                continue

            if line.lower().startswith('new load'):
                # load name
                name_match = re.search(r'load\.([^\s]+)', line, re.IGNORECASE)
                name = name_match.group(1) if name_match else None

                # loadshape
                shape_match = re.search(r'(?:yearly|daily)\s*=\s*([^\s]+)', line, re.IGNORECASE)
                loadshape = shape_match.group(1) if shape_match else None

                # base kW
                kw_match = re.search(r'kw\s*=\s*([\d\.eE+-]+)', line, re.IGNORECASE)
                kw = float(kw_match.group(1)) if kw_match else None

                # bus
                bus_match = re.search(r'bus1=([^\s]+)', line, re.IGNORECASE)
                bus = bus_match.group(1).split('.')[0].lower() if bus_match else None

                loads.append({
                    'load': name,
                    'loadshape': loadshape,
                    'kW_base': kw,
                    'bus': bus
                })

    return pd.DataFrame(loads)


def build_load_timeseries(df_loads, loadshapes_dict):
    """
    Direct assignment: each load gets its loadshape time series
    """

    # normalize keys once
    loadshapes_dict = {k.lower().strip(): v for k, v in loadshapes_dict.items()}

    load_ts = {}

    for _, row in df_loads.iterrows():
        load = row['load']
        shape = row['loadshape']

        if shape is None:
            continue

        shape_key = shape.lower().strip()

        # direct assignment (no scaling)
        load_ts[load] = loadshapes_dict[shape_key]

    return pd.DataFrame(load_ts)

def build_nodal_load_timeseries(df_loads, loadshapes_dict):
    """
    Build nodal load time series by summing all loads connected to the same bus.
    """

    # normalize keys once
    loadshapes_dict = {k.lower().strip(): v for k, v in loadshapes_dict.items()}

    bus_load_ts = {}

    for _, row in df_loads.iterrows():
        load = row['load']
        shape = row['loadshape']
        bus = row['bus']

        if shape is None or bus is None:
            continue

        shape_key = shape.lower().strip()

        if shape_key not in loadshapes_dict:
            continue

        load_profile = loadshapes_dict[shape_key]

        if bus not in bus_load_ts:
            bus_load_ts[bus] = np.zeros_like(load_profile)

        bus_load_ts[bus] += load_profile

    return pd.DataFrame(bus_load_ts)


# Add geo coordinate to the line dataframe by merging with bus coordinates
def build_line_geometry(df_lines, bus_coords):
    df = df_lines.merge(
        bus_coords,
        left_on='bus1',
        right_on='Bus',
        how='left'
    ).rename(columns={'X': 'x1', 'Y': 'y1'}).drop(columns=['Bus'])

    df = df.merge(
        bus_coords,
        left_on='bus2',
        right_on='Bus',
        how='left'
    ).rename(columns={'X': 'x2', 'Y': 'y2'}).drop(columns=['Bus'])

    df = df.dropna(subset=['x1', 'y1', 'x2', 'y2'])

    return df


# =========================
# 4. PLOT GRID
# =========================
def plot_grid_background1(ax, df_lines_map, color='lightgrey', linewidth=0.5):
    for _, row in df_lines_map.iterrows():
        ax.plot(
            [row['x1'], row['x2']],
            [row['y1'], row['y2']],
            color=color,
            linewidth=linewidth,
            zorder=1
        )

def plot_grid_background2(ax, df_mv_map, df_lv_map):
    # --- LV grid (background layer) ---
    for x1, y1, x2, y2 in zip(df_lv_map.x1, df_lv_map.y1,
                              df_lv_map.x2, df_lv_map.y2):
        ax.plot(
            [x1, x2],
            [y1, y2],
            color='lightgrey',
            linewidth=0.8,
            alpha=0.6,
            zorder=1
        )

    # --- MV grid (foreground structure) ---
    for x1, y1, x2, y2 in zip(df_mv_map.x1, df_mv_map.y1,
                              df_mv_map.x2, df_mv_map.y2):
        ax.plot(
            [x1, x2],
            [y1, y2],
            color='black',
            linewidth=1.2,
            alpha=0.8,
            zorder=2
        )
