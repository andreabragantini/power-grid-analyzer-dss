import os
import pandas as pd
import numpy as np


#%% MONITORS
""" Monitors are create to extract results from the simulation.
Here only 1ph asymmetrical loads are monitored. A dedicated function is used to extract results of power consumed
and voltage at the bus where the load is connected."""

### VOLTAGE
# Function to extract voltage magnitudes and angles
def bus_voltage_monitor(bus_names, DSSCircuit, t):

    voltage_results = []

    for bus in bus_names:
        DSSCircuit.SetActiveBus(bus)
        vmag = DSSCircuit.ActiveBus.puVmagAngle[::2]  # Extract voltage magnitudes
        vang = DSSCircuit.ActiveBus.puVmagAngle[1::2]  # Extract voltage angles

        # Store results with proper names
        for phase in range(len(vmag)):
            voltage_results.append({
                'Bus': bus,
                'Phase': phase + 1,
                'Magnitude': vmag[phase],
                'Angle': vang[phase],
                'Time': t
            })

    return pd.DataFrame(voltage_results)

def voltage_violation_monitor(bus_names, DSSCircuit, t,
                             v_warn_low=0.95,
                             v_crit_low=0.92,
                             v_warn_high=1.05,
                             v_crit_high=1.08):
    """
    Detect voltage violations at a given timestep.

    Returns:
        summary: dict with aggregated KPIs
        violations: list of critical/warning nodes (sparse)
    """

    v_min = 10
    v_max = 0

    n_warn_low = 0
    n_crit_low = 0
    n_warn_high = 0
    n_crit_high = 0

    violations = []  # store only problematic nodes

    for bus in bus_names:
        DSSCircuit.SetActiveBus(bus)
        v = DSSCircuit.ActiveBus.puVmagAngle[::2]
        # check only the voltage magnitudes (pu) for phase A, B, C
        v = v[:3] if len(v) > 3 else v

        for phase_idx, vmag in enumerate(v):

            # Update global min/max
            if vmag < v_min:
                v_min = vmag
                min_bus = bus
                min_phase = phase_idx + 1

            if vmag > v_max:
                v_max = vmag
                max_bus = bus
                max_phase = phase_idx + 1

            # Classification
            if vmag < v_crit_low:
                n_crit_low += 1
                violations.append((t, bus, phase_idx + 1, vmag, 'CRIT_LOW'))

            elif vmag < v_warn_low:
                n_warn_low += 1
                violations.append((t, bus, phase_idx + 1, vmag, 'WARN_LOW'))

            elif vmag > v_crit_high:
                n_crit_high += 1
                violations.append((t, bus, phase_idx + 1, vmag, 'CRIT_HIGH'))

            elif vmag > v_warn_high:
                n_warn_high += 1
                violations.append((t, bus, phase_idx + 1, vmag, 'WARN_HIGH'))

    summary = {
        'time': t,  # Simulation timestep index (corresponds to the position in your time series)
        'v_min': v_min,  # Minimum voltage magnitude (pu) observed across all buses and phases at this timestep
        'v_max': v_max,  # Maximum voltage magnitude (pu) observed across all buses and phases at this timestep
        'min_bus': min_bus,  # Name of the bus where the minimum voltage occurs
        'min_phase': min_phase,  # Phase index (1,2,3) at which the minimum voltage occurs
        'max_bus': max_bus,  # Name of the bus where the maximum voltage occurs
        'max_phase': max_phase,  # Phase index (1,2,3) at which the maximum voltage occurs
        'n_warn_low': n_warn_low,  # Number of bus-phase points with voltage below warning lower limit (e.g. <0.95 pu)
        'n_crit_low': n_crit_low,  # Number of bus-phase points with voltage below critical lower limit (e.g. <0.92 pu)
        'n_warn_high': n_warn_high,  # Number of bus-phase points with voltage above warning upper limit (e.g. >1.05 pu)
        'n_crit_high': n_crit_high  # Number of bus-phase points with voltage above critical upper limit (e.g. >1.08 pu)
    }

    return summary, violations

# TRANSFORMERS
# Function to extract results from the secondary side of the transformer
def transformer_monitor(DSSCircuit, t,
                        load_warn=0.7,
                        load_crit=0.9):
    """
    Monitor transformer loading and losses.

    Returns:
        summary: aggregated KPIs
        violations: sparse list of overloaded transformers
    """

    n_warn = 0
    n_crit = 0

    max_loading = 0
    max_trafo = None

    total_losses = 0.0
    max_loss = 0.0
    max_loss_trafo = None

    violations = []

    if DSSCircuit.Transformers.Count == 0:
        return None, []

    DSSCircuit.Transformers.First

    while True:
        name = DSSCircuit.Transformers.Name

        # Activate transformer
        DSSCircuit.SetActiveElement(f"Transformer.{name}")
        elem = DSSCircuit.ActiveCktElement

        # -----------------------
        # LOADING CALCULATION
        # -----------------------
        powers = elem.Powers

        ncond = elem.NumConductors
        end = 2 * ncond  # only terminal 1

        P = np.sum(powers[0:end:2])
        Q = np.sum(powers[1:end:2])

        S = np.sqrt(P**2 + Q**2)  # kVA

        DSSCircuit.Transformers.Name = name
        rating = DSSCircuit.Transformers.kVA

        loading = S / rating if rating > 0 else 0

        # Track max loading
        if loading > max_loading:
            max_loading = loading
            max_trafo = name

        # Classification
        if loading > load_crit:
            n_crit += 1
            violations.append((t, name, loading, 'CRIT'))

        elif loading > load_warn:
            n_warn += 1
            violations.append((t, name, loading, 'WARN'))

        # -----------------------
        # LOSSES CALCULATION
        # -----------------------
        losses = elem.Losses  # [W, var]

        # absolute losses [kW]
        P_loss_kw = losses[0] / 1000.0  # convert W → kW
        total_losses += P_loss_kw
        if P_loss_kw > max_loss:
            max_loss = P_loss_kw
            max_loss_trafo = name

        # relative losses (pu of rated kW)
        total_loss_ratio = 0.0
        max_loss_ratio = 0.0
        max_loss_ratio_trafo = None
        loss_ratio = P_loss_kw / rating if rating > 0 else 0
        total_loss_ratio += loss_ratio
        if loss_ratio > max_loss_ratio:
            max_loss_ratio = loss_ratio
            max_loss_ratio_trafo = name

        if not DSSCircuit.Transformers.Next:
            break

    summary = {
        'time': t,  # Simulation timestep index (corresponds to your time-series step)
        'n_warn': n_warn,  # Number of transformers operating above warning loading threshold (e.g. >70%)
        'n_crit': n_crit,  # Number of transformers operating above critical loading threshold (e.g. >90%)
        'max_loading': max_loading, # Highest loading (pu of rated kVA) observed among all transformers at this timestep
        'max_trafo': max_trafo,  # Name of the transformer experiencing the maximum loading
        'total_losses_kw': total_losses,  # Total active power losses (kW) summed over all transformers
        'max_loss_kw': max_loss,  # Highest active power loss (kW) among all transformers
        'max_loss_trafo': max_loss_trafo,  # Name of the transformer with the highest losses
        'avg_loss_ratio': total_loss_ratio / DSSCircuit.Transformers.Count, # Average normalized losses across all transformers
        'max_loss_ratio': max_loss_ratio,  # Highest loss-to-rating ratio among transformers
        'max_loss_ratio_trafo': max_loss_ratio_trafo  # Transformer with highest relative losses
    }

    return summary, violations



# LINES
def line_monitor(DSSCircuit, t,
                 load_warn=0.7,
                 load_crit=0.9):
    """
    Monitor line loading and losses.

    Returns:
        summary: aggregated KPIs
        violations: sparse list of overloaded lines
    """

    n_warn = 0
    n_crit = 0

    max_loading = 0
    max_line = None

    total_losses = 0.0
    max_loss = 0.0
    max_loss_line = None

    total_loss_ratio = 0.0
    max_loss_ratio = 0.0
    max_loss_ratio_line = None

    violations = []

    if DSSCircuit.Lines.Count == 0:
        return None, []

    DSSCircuit.Lines.First

    while True:
        name = DSSCircuit.Lines.Name

        DSSCircuit.SetActiveElement(f"Line.{name}")
        elem = DSSCircuit.ActiveCktElement

        # -----------------------
        # LOADING CALCULATION
        # -----------------------
        currents = elem.CurrentsMagAng

        ncond = elem.NumConductors

        # Take only terminal 1
        end = 2 * ncond

        I_mag = currents[0:end:2]

        I_max = np.max(np.abs(I_mag))

        DSSCircuit.Lines.Name = name
        norm_amps = DSSCircuit.Lines.NormAmps

        loading = I_max / norm_amps if norm_amps > 0 else 0

        # Track max loading
        if loading > max_loading:
            max_loading = loading
            max_line = name

        # Classification
        if loading > load_crit:
            n_crit += 1
            violations.append((t, name, loading, 'CRIT'))

        elif loading > load_warn:
            n_warn += 1
            violations.append((t, name, loading, 'WARN'))

        # -----------------------
        # LOSSES CALCULATION
        # -----------------------
        losses = elem.Losses  # [W, var]

        P_loss_kw = losses[0] / 1000.0

        total_losses += P_loss_kw

        if P_loss_kw > max_loss:
            max_loss = P_loss_kw
            max_loss_line = name

        # Normalize losses by ampacity (proxy)
        loss_ratio = P_loss_kw / norm_amps if norm_amps > 0 else 0

        total_loss_ratio += loss_ratio

        if loss_ratio > max_loss_ratio:
            max_loss_ratio = loss_ratio
            max_loss_ratio_line = name

        if not DSSCircuit.Lines.Next:
            break

    summary = {
        'time': t,  # Simulation timestep index
        'n_warn': n_warn,  # Number of lines above warning loading threshold
        'n_crit': n_crit,  # Number of lines above critical loading threshold
        'max_loading': max_loading,  # Highest loading (pu of NormAmps)
        'max_line': max_line,  # Line with highest loading
        'total_losses_kw': total_losses,  # Total line losses (kW)
        'max_loss_kw': max_loss,  # Highest loss (kW)
        'max_loss_line': max_loss_line,  # Line with highest losses
        'avg_loss_ratio': total_loss_ratio / DSSCircuit.Lines.Count,  # Avg normalized losses
        'max_loss_ratio': max_loss_ratio,  # Highest normalized loss
        'max_loss_ratio_line': max_loss_ratio_line  # Line with worst relative losses
    }

    return summary, violations

# GENERALLY low voltage ↔ high line loading ↔ high losses
