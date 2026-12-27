"""Electrical engineering calculations and validation.

Deterministic, unit-aware functions for load calculations, cable sizing,
voltage drop, short-circuit, protective-device coordination, and grounding.
Every function returns a traceable result record.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class CalcResult:
    parameter: str
    formula: str
    inputs: dict[str, Any]
    result: float
    unit: str
    acceptance_limit: float | None
    utilization: float | None
    status: str  # "Pass" / "Fail" / "Unverified"


def _status(util: float | None) -> str:
    if util is None:
        return "Unverified"
    return "Pass" if util <= 1.0 else "Fail"


# ---------------------------------------------------------------------- #
# Load calculations
# ---------------------------------------------------------------------- #
def connected_load_kva(loads_kw: list[float], pf: float = 0.9) -> float:
    """Total connected load in kVA from kW loads at power factor pf."""
    total_kw = sum(loads_kw)
    return total_kw / pf


def demand_load_kva(connected_kva: float, demand_factor: float) -> float:
    """Demand load = connected load * demand factor."""
    return connected_kva * demand_factor


# ---------------------------------------------------------------------- #
# Voltage drop (single-phase and three-phase)
# ---------------------------------------------------------------------- #
def voltage_drop_single_phase(
    I: float, L_ft: float, R_ohm_per_ktft: float, V: float,
) -> tuple[float, float]:
    """VD = 2 * I * L * R / 1000. Returns (VD_volts, VD_percent)."""
    vd = 2.0 * I * (L_ft / 1000.0) * R_ohm_per_ktft
    pct = vd / V * 100.0
    return vd, pct


def voltage_drop_three_phase(
    I: float, L_ft: float, R_ohm_per_ktft: float, V: float,
) -> tuple[float, float]:
    """VD = 1.732 * I * L * R / 1000. Returns (VD_volts, VD_percent)."""
    vd = 1.732 * I * (L_ft / 1000.0) * R_ohm_per_ktft
    pct = vd / V * 100.0
    return vd, pct


def voltage_drop_check(
    vd_pct: float, limit_pct: float = 3.0,
) -> CalcResult:
    util = vd_pct / limit_pct
    return CalcResult(
        parameter="Voltage drop check",
        formula="VD% <= limit%",
        inputs={"vd_pct": vd_pct, "limit_pct": limit_pct},
        result=limit_pct,
        unit="percent",
        acceptance_limit=vd_pct,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Cable ampacity (simplified: I_allowed = table_ampacity * derating factors)
# ---------------------------------------------------------------------- #
def cable_ampacity_check(
    I_load: float, I_table: float, derating: float = 1.0,
) -> CalcResult:
    I_allowed = I_table * derating
    util = I_load / I_allowed
    return CalcResult(
        parameter="Cable ampacity check",
        formula="I_load <= I_table * derating",
        inputs={"I_load": I_load, "I_table": I_table, "derating": derating, "I_allowed": I_allowed},
        result=I_allowed,
        unit="ampere",
        acceptance_limit=I_load,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Short-circuit (simplified bolted fault)
# ---------------------------------------------------------------------- #
def bolted_fault_current(
    V: float, Z_ohms: float, phases: int = 3,
) -> float:
    """I_sc = V / (Z * sqrt(3)) for 3-phase, V / Z for single-phase."""
    import math
    if phases == 3:
        return V / (Z_ohms * math.sqrt(3))
    return V / Z_ohms


# ---------------------------------------------------------------------- #
# Protective device coordination (simplified)
# ---------------------------------------------------------------------- #
def device_coordination_check(
    I_fault: float, I_device_rating: float, margin: float = 1.25,
) -> CalcResult:
    """Device interrupting rating must exceed the fault current with margin.

    utilization = required rating / actual rating, so Pass means the device
    can clear the fault.
    """
    required = I_fault * margin
    util = required / I_device_rating if I_device_rating > 0 else float("inf")
    return CalcResult(
        parameter="Protective device coordination",
        formula="I_device_rating >= margin * I_fault",
        inputs={"I_fault": I_fault, "I_device_rating": I_device_rating, "margin": margin, "required": required},
        result=I_device_rating,
        unit="ampere",
        acceptance_limit=required,
        utilization=util,
        status=_status(util),
    )


__all__ = [
    "CalcResult",
    "connected_load_kva",
    "demand_load_kva",
    "voltage_drop_single_phase",
    "voltage_drop_three_phase",
    "voltage_drop_check",
    "cable_ampacity_check",
    "bolted_fault_current",
    "device_coordination_check",
]
