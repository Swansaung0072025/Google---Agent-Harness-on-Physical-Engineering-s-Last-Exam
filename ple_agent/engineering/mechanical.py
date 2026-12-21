"""Mechanical engineering calculations and validation.

Deterministic, unit-aware functions for HVAC/cooling loads, chilled-water
flow and pipe sizing, pressure losses, pump head, cooling-tower life-cycle
cost, and MEP clash/clearance checks. Every function returns a traceable
result record.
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
# Cooling load (simplified: Q = m_dot * cp * delta_T)
# ---------------------------------------------------------------------- #
def cooling_load_from_flow(
    m_dot_lb_per_hr: float, cp_btu_per_lb_f: float, delta_T_f: float,
) -> float:
    """Q = m_dot * cp * delta_T, returns Btu/hr."""
    return m_dot_lb_per_hr * cp_btu_per_lb_f * delta_T_f


def cooling_load_tons(Q_btu_per_hr: float) -> float:
    """Convert Btu/hr to tons of refrigeration (1 ton = 12,000 Btu/hr)."""
    return Q_btu_per_hr / 12000.0


# ---------------------------------------------------------------------- #
# Chilled-water flow: gpm = Q_btu_per_hr / (500 * delta_T_f)
# ---------------------------------------------------------------------- #
def chilled_water_gpm(
    Q_btu_per_hr: float, delta_T_f: float = 10.0,
) -> float:
    """Required chilled-water flow in gpm."""
    return Q_btu_per_hr / (500.0 * delta_T_f)


# ---------------------------------------------------------------------- #
# Pipe pressure loss (Darcy-Weisbach simplified)
# ---------------------------------------------------------------------- #
def pressure_loss_darcy(
    f: float, L_ft: float, D_in: float, V_fps: float, rho_lb_per_ft3: float,
) -> float:
    """Delta_P = f * (L/D) * (rho * V^2 / 2) / 144, returns psi."""
    D_ft = D_in / 12.0
    delta_P_psf = f * (L_ft / D_ft) * (rho_lb_per_ft3 * V_fps ** 2 / 2.0)
    return delta_P_psf / 144.0


# ---------------------------------------------------------------------- #
# Pump head
# ---------------------------------------------------------------------- #
def pump_head_ft(
    delta_P_psi: float, SG: float = 1.0,
) -> float:
    """Head (ft) = 2.31 * delta_P(psi) / SG."""
    return 2.31 * delta_P_psi / SG


# ---------------------------------------------------------------------- #
# Cooling tower life-cycle cost (25-year, simplified)
# ---------------------------------------------------------------------- #
def cooling_tower_lcc(
    capital: float, annual_energy: float, annual_water: float,
    annual_maintenance: float, years: int = 25, discount_rate: float = 0.0,
) -> float:
    """Simple LCC = capital + sum of annual costs (undiscounted if rate=0)."""
    annual = annual_energy + annual_water + annual_maintenance
    if discount_rate == 0.0:
        return capital + annual * years
    # Present value of annuity
    factor = (1.0 - (1.0 + discount_rate) ** -years) / discount_rate
    return capital + annual * factor


# ---------------------------------------------------------------------- #
# MEP clearance check (simplified: required clearance vs actual)
# ---------------------------------------------------------------------- #
def clearance_check(
    actual_in: float, required_in: float,
) -> CalcResult:
    """Clearance check: Pass when actual >= required (util >= 1.0)."""
    util = actual_in / required_in
    return CalcResult(
        parameter="MEP clearance check",
        formula="actual_clearance >= required_clearance",
        inputs={"actual_in": actual_in, "required_in": required_in},
        result=required_in,
        unit="inch",
        acceptance_limit=actual_in,
        utilization=util,
        status="Pass" if util >= 1.0 else "Fail",
    )


# ---------------------------------------------------------------------- #
# Equipment equivalency (compare performance specs)
# ---------------------------------------------------------------------- #
def equipment_equivalency(
    candidate: dict[str, float], required: dict[str, float],
) -> dict[str, bool]:
    """Return {spec: passes} comparing candidate vs required performance."""
    return {spec: bool(candidate.get(spec, 0.0) >= required.get(spec, 0.0)) for spec in required}


__all__ = [
    "CalcResult",
    "cooling_load_from_flow",
    "cooling_load_tons",
    "chilled_water_gpm",
    "pressure_loss_darcy",
    "pump_head_ft",
    "cooling_tower_lcc",
    "clearance_check",
    "equipment_equivalency",
]
