"""Power-system calculators."""

from __future__ import annotations

import math
from typing import Iterable


def three_phase_power(line_voltage: float, line_current: float, power_factor: float) -> dict[str, float]:
    """Real (W), reactive (var) and apparent (VA) power of a balanced 3-phase load."""
    if not 0 <= power_factor <= 1:
        raise ValueError("power factor must be between 0 and 1")
    s = math.sqrt(3.0) * line_voltage * line_current
    return {"S": s, "P": s * power_factor, "Q": s * math.sin(math.acos(power_factor))}


def pf_correction_kvar(real_power_kw: float, pf_initial: float, pf_target: float) -> float:
    """Capacitor bank rating (kvar) to raise the power factor of a load."""
    for pf in (pf_initial, pf_target):
        if not 0 < pf <= 1:
            raise ValueError("power factors must be in (0, 1]")
    if pf_target < pf_initial:
        raise ValueError("target power factor is below the initial one")
    return real_power_kw * (math.tan(math.acos(pf_initial)) - math.tan(math.acos(pf_target)))


def capacitance_for_kvar(kvar: float, line_voltage: float, frequency_hz: float = 50.0) -> float:
    """Per-phase capacitance (F) of a delta-connected bank delivering ``kvar``."""
    if line_voltage <= 0 or frequency_hz <= 0:
        raise ValueError("voltage and frequency must be positive")
    return (kvar * 1e3 / 3.0) / (2.0 * math.pi * frequency_hz * line_voltage**2)


def base_impedance(base_kv: float, base_mva: float) -> float:
    """Per-unit base impedance (ohm) from line-line kV and 3-phase MVA."""
    if base_kv <= 0 or base_mva <= 0:
        raise ValueError("base kV and base MVA must be positive")
    return base_kv**2 / base_mva


def per_unit_change_of_base(z_pu: float, kv_old: float, mva_old: float, kv_new: float, mva_new: float) -> float:
    """Convert a per-unit impedance to a new voltage / MVA base."""
    if min(kv_old, mva_old, kv_new, mva_new) <= 0:
        raise ValueError("base voltages and base MVAs must be positive")
    return z_pu * (kv_old / kv_new) ** 2 * (mva_new / mva_old)


def transformer_efficiency(
    rated_kva: float, load_fraction: float, power_factor: float, core_loss_kw: float, full_load_copper_loss_kw: float
) -> float:
    """Efficiency (0..1) of a transformer at a fraction of rated load."""
    if rated_kva <= 0 or load_fraction <= 0:
        raise ValueError("rated kVA and load fraction must be positive")
    if not 0 < power_factor <= 1:
        raise ValueError("power factor must be in (0, 1]")
    if core_loss_kw < 0 or full_load_copper_loss_kw < 0:
        raise ValueError("losses must not be negative")
    output = rated_kva * load_fraction * power_factor
    losses = core_loss_kw + load_fraction**2 * full_load_copper_loss_kw
    return output / (output + losses)


def max_efficiency_load_fraction(core_loss_kw: float, full_load_copper_loss_kw: float) -> float:
    """Load fraction at which transformer efficiency peaks (core loss = copper loss)."""
    if core_loss_kw <= 0 or full_load_copper_loss_kw <= 0:
        raise ValueError("losses must be positive")
    return math.sqrt(core_loss_kw / full_load_copper_loss_kw)


def all_day_efficiency(
    rated_kva: float,
    core_loss_kw: float,
    full_load_copper_loss_kw: float,
    hours: Iterable[float],
    load_fractions: Iterable[float],
    power_factors: Iterable[float],
) -> dict[str, float]:
    """All-day (energy) efficiency of a distribution transformer over 24 hours.

    The day is given as periods: ``hours[i]`` hours at ``load_fractions[i]`` of
    rated kVA and power factor ``power_factors[i]``. Hours not listed are taken
    as no load. The core loss is counted for all 24 hours, because the
    transformer stays energised; the copper loss scales with the load squared.
    Returns energies in kWh and the efficiency (0..1).
    """
    hours, load_fractions, power_factors = list(hours), list(load_fractions), list(power_factors)
    if not len(hours) == len(load_fractions) == len(power_factors):
        raise ValueError("hours, load_fractions and power_factors must have the same number of entries")
    if not hours:
        raise ValueError("give at least one load period")
    if rated_kva <= 0:
        raise ValueError("rated kVA must be positive")
    if core_loss_kw < 0 or full_load_copper_loss_kw < 0:
        raise ValueError("losses must not be negative")
    if any(h < 0 for h in hours):
        raise ValueError("hours must not be negative")
    if sum(hours) > 24 + 1e-9:
        raise ValueError(f"the periods add up to {sum(hours):g} hours, more than a day")
    if any(x < 0 for x in load_fractions):
        raise ValueError("load fractions must not be negative")
    if any(not 0 < pf <= 1 for pf in power_factors):
        raise ValueError("power factors must be in (0, 1]")
    output = sum(h * rated_kva * x * pf for h, x, pf in zip(hours, load_fractions, power_factors))
    copper = sum(h * x**2 * full_load_copper_loss_kw for h, x in zip(hours, load_fractions))
    core = 24.0 * core_loss_kw
    if output + copper + core == 0:
        raise ValueError("no output and no losses: efficiency is undefined")
    return {
        "output_kwh": output,
        "core_loss_kwh": core,
        "copper_loss_kwh": copper,
        "efficiency": output / (output + core + copper),
    }


def fault_level_mva(base_mva: float, z_pu: float) -> float:
    """Three-phase short-circuit level behind a per-unit impedance."""
    if z_pu <= 0:
        raise ValueError("impedance must be positive")
    return base_mva / z_pu


def voltage_drop_percent(
    line_current: float, resistance: float, reactance: float, power_factor: float, line_voltage: float
) -> float:
    """Approximate 3-phase feeder voltage drop, % of line voltage (lagging load)."""
    if not 0 <= power_factor <= 1:
        raise ValueError("power factor must be between 0 and 1")
    if line_voltage <= 0:
        raise ValueError("line voltage must be positive")
    sin_phi = math.sin(math.acos(power_factor))
    drop = math.sqrt(3.0) * line_current * (resistance * power_factor + reactance * sin_phi)
    return 100.0 * drop / line_voltage


def delta_to_star(r_ab: float, r_bc: float, r_ca: float) -> dict[str, float]:
    """Star (Y) equivalent of three delta-connected resistances or reactances (ohm).

    ``R_a`` is the star arm at the terminal shared by ``r_ab`` and ``r_ca``.
    """
    if min(r_ab, r_bc, r_ca) <= 0:
        raise ValueError("delta impedances must be positive")
    total = r_ab + r_bc + r_ca
    return {"R_a": r_ab * r_ca / total, "R_b": r_ab * r_bc / total, "R_c": r_bc * r_ca / total}


def star_to_delta(r_a: float, r_b: float, r_c: float) -> dict[str, float]:
    """Delta equivalent of three star-connected resistances or reactances (ohm).

    ``R_ab`` is the delta branch between terminals a and b.
    """
    if min(r_a, r_b, r_c) <= 0:
        raise ValueError("star impedances must be positive")
    p = r_a * r_b + r_b * r_c + r_c * r_a
    return {"R_ab": p / r_c, "R_bc": p / r_a, "R_ca": p / r_b}
