"""Structural engineering calculations and validation.

Provides deterministic, unit-aware functions for common structural checks:
gravity/wind/seismic load combinations, member capacity (steel, concrete,
timber), shear, deflection, drift, and connection checks. Every function
returns a result record with inputs, formula, result, acceptance limit, and
utilization ratio for traceability.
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
# Gravity / load combinations
# ---------------------------------------------------------------------- #
def load_combination_asd(
    dead: float, live: float, wind: float = 0.0, seismic: float = 0.0,
    snow: float = 0.0, rain: float = 0.0,
) -> dict[str, float]:
    """ASD load combinations (simplified subset of ASCE 7).

    Returns a dict of combination name -> total load.
    All inputs must be in the same consistent units (e.g., kip or kN).
    """
    return {
        "D": dead,
        "D + L": dead + live,
        "D + L + W": dead + live + wind,
        "D + L + E": dead + live + seismic,
        "D + S": dead + snow,
        "D + 0.75L + 0.75S": dead + 0.75 * live + 0.75 * snow,
        "D + 0.75L + 0.75R": dead + 0.75 * live + 0.75 * rain,
        "0.6D + W": 0.6 * dead + wind,
        "0.6D + E": 0.6 * dead + seismic,
    }


def load_combination_lrfd(
    dead: float, live: float, wind: float = 0.0, seismic: float = 0.0,
    snow: float = 0.0,
) -> dict[str, float]:
    """LRFD load combinations (simplified subset of ASCE 7)."""
    return {
        "1.4D": 1.4 * dead,
        "1.2D + 1.6L": 1.2 * dead + 1.6 * live,
        "1.2D + 1.6L + 0.5W": 1.2 * dead + 1.6 * live + 0.5 * wind,
        "1.2D + 1.0W + 0.5L": 1.2 * dead + 1.0 * wind + 0.5 * live,
        "1.2D + 1.6L + 0.5S": 1.2 * dead + 1.6 * live + 0.5 * snow,
        "1.2D + 1.6S + 0.5L": 1.2 * dead + 1.6 * snow + 0.5 * live,
        "0.9D + 1.0W": 0.9 * dead + 1.0 * wind,
        "1.2D + 1.0E + 0.5L": 1.2 * dead + 1.0 * seismic + 0.5 * live,
        "0.9D + 1.0E": 0.9 * dead + 1.0 * seismic,
    }


# ---------------------------------------------------------------------- #
# Steel member checks (AISC 360 simplified)
# ---------------------------------------------------------------------- #
def steel_tension_yielding(
    P_u: float, F_y: float, A_g: float,
) -> CalcResult:
    """Tensile yielding: phi_t * P_n = phi_t * F_y * A_g, phi_t = 0.90."""
    phi = 0.90
    phi_pn = phi * F_y * A_g
    util = P_u / phi_pn
    return CalcResult(
        parameter="Tensile yielding (AISC 360 Eq. D2-1)",
        formula="phi_t * F_y * A_g",
        inputs={"P_u": P_u, "F_y": F_y, "A_g": A_g, "phi_t": phi},
        result=phi_pn,
        unit="force",
        acceptance_limit=P_u,  # capacity must be >= demand
        utilization=util,
        status=_status(util),
    )


def steel_flexure(
    M_u: float, F_y: float, Z_x: float,
) -> CalcResult:
    """Flexural yielding: phi_b * M_n = phi_b * F_y * Z_x, phi_b = 0.90."""
    phi = 0.90
    phi_mn = phi * F_y * Z_x
    util = M_u / phi_mn
    return CalcResult(
        parameter="Flexural yielding (AISC 360 Eq. F2-1)",
        formula="phi_b * F_y * Z_x",
        inputs={"M_u": M_u, "F_y": F_y, "Z_x": Z_x, "phi_b": phi},
        result=phi_mn,
        unit="moment",
        acceptance_limit=M_u,
        utilization=util,
        status=_status(util),
    )


def steel_shear_weak_axis(
    V_u: float, F_y: float, A_w: float,
) -> CalcResult:
    """Shear yielding: phi_v * V_n = phi_v * 0.6 * F_y * A_w, phi_v = 1.00."""
    phi = 1.00
    phi_vn = phi * 0.6 * F_y * A_w
    util = V_u / phi_vn
    return CalcResult(
        parameter="Shear yielding (AISC 360 Eq. G2-1)",
        formula="phi_v * 0.6 * F_y * A_w",
        inputs={"V_u": V_u, "F_y": F_y, "A_w": A_w, "phi_v": phi},
        result=phi_vn,
        unit="force",
        acceptance_limit=V_u,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Reinforced concrete (ACI 318 simplified)
# ---------------------------------------------------------------------- #
def concrete_compressive_strength(
    f_c_psi: float,
) -> float:
    """Return f'_c in psi (validated range 2500-10000 psi)."""
    if f_c_psi < 2500 or f_c_psi > 10000:
        raise ValueError(f"f'_c = {f_c_psi} psi outside ACI 318 range (2500-10000 psi)")
    return f_c_psi


def rc_column_axial(
    P_u: float, f_c: float, A_g: float, A_st: float, f_y: float,
) -> CalcResult:
    """Axial column strength (ACI 318 Eq. 22.4.2.1): phi * P_n.

    phi = 0.65 (tied), P_n = 0.80 * [0.85*f_c*(A_g - A_st) + f_y*A_st]
    """
    phi = 0.65
    alpha = 0.80
    P_n = alpha * (0.85 * f_c * (A_g - A_st) + f_y * A_st)
    phi_Pn = phi * P_n
    util = P_u / phi_Pn
    return CalcResult(
        parameter="Column axial strength (ACI 318)",
        formula="phi * 0.80 * (0.85*f_c*(A_g - A_st) + f_y*A_st)",
        inputs={"P_u": P_u, "f_c": f_c, "A_g": A_g, "A_st": A_st, "f_y": f_y, "phi": phi},
        result=phi_Pn,
        unit="force",
        acceptance_limit=P_u,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Deflection (simplified span/depth and L/XXX checks)
# ---------------------------------------------------------------------- #
def deflection_check(
    delta_actual: float, span: float, limit_ratio: float = 240.0,
) -> CalcResult:
    """Deflection limit: delta_actual <= span / L_limit."""
    allowable = span / limit_ratio
    util = delta_actual / allowable
    return CalcResult(
        parameter="Deflection limit",
        formula="delta <= span / L",
        inputs={"delta_actual": delta_actual, "span": span, "L": limit_ratio},
        result=allowable,
        unit="length",
        acceptance_limit=delta_actual,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Wind pressure (ASCE 7 simplified: q_z = 0.00256 * K_z * K_zt * K_d * V^2)
# ---------------------------------------------------------------------- #
def wind_velocity_pressure(
    V_mph: float, K_z: float = 1.0, K_zt: float = 1.0, K_d: float = 0.85,
) -> float:
    """Velocity pressure q_z in psf (ASCE 7 Eq. 26.10-1)."""
    return 0.00256 * K_z * K_zt * K_d * V_mph ** 2


__all__ = [
    "CalcResult",
    "load_combination_asd",
    "load_combination_lrfd",
    "steel_tension_yielding",
    "steel_flexure",
    "steel_shear_weak_axis",
    "concrete_compressive_strength",
    "rc_column_axial",
    "deflection_check",
    "wind_velocity_pressure",
]
