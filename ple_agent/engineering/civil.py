"""Civil engineering calculations and validation.

Deterministic, unit-aware functions for geotechnical and civil tasks:
bearing capacity, settlement (total and differential), foundation design,
grading/drainage, and cost estimation. Every function returns a traceable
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
# Bearing capacity (Terzaghi / Meyerhof simplified, shallow foundation)
# ---------------------------------------------------------------------- #
def ultimate_bearing_capacity(
    c: float, gamma: float, B: float, D_f: float,
    N_c: float, N_q: float, N_gamma: float,
) -> float:
    """q_ult = c*N_c + gamma*D_f*N_q + 0.5*gamma*B*N_gamma (Terzaghi)."""
    return c * N_c + gamma * D_f * N_q + 0.5 * gamma * B * N_gamma


def allowable_bearing_pressure(
    q_ult: float, FS: float = 3.0,
) -> float:
    """q_all = q_ult / FS."""
    return q_ult / FS


def bearing_check(
    q_applied: float, q_ult: float, FS_req: float = 3.0,
) -> CalcResult:
    q_all = allowable_bearing_pressure(q_ult, FS_req)
    util = q_applied / q_all
    return CalcResult(
        parameter="Bearing capacity check",
        formula="q_applied <= q_ult / FS",
        inputs={"q_applied": q_applied, "q_ult": q_ult, "FS_req": FS_req, "q_all": q_all},
        result=q_all,
        unit="pressure",
        acceptance_limit=q_applied,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Settlement (elastic, shallow foundation)
# ---------------------------------------------------------------------- #
def elastic_settlement(
    q: float, B: float, E_s: float, nu: float, I_s: float = 1.0,
) -> float:
    """S = q * B * (1 - nu^2) * I_s / E_s (elastic settlement, simplified)."""
    return q * B * (1.0 - nu ** 2) * I_s / E_s


def settlement_check(
    S_total: float, S_allow: float,
) -> CalcResult:
    util = S_total / S_allow
    return CalcResult(
        parameter="Total settlement check",
        formula="S_total <= S_allow",
        inputs={"S_total": S_total, "S_allow": S_allow},
        result=S_allow,
        unit="length",
        acceptance_limit=S_total,
        utilization=util,
        status=_status(util),
    )


def differential_settlement_check(
    S_diff: float, L: float, limit_ratio: float = 500.0,
) -> CalcResult:
    """Differential settlement limit: S_diff <= L / limit_ratio (typical L/500)."""
    allowable = L / limit_ratio
    util = S_diff / allowable
    return CalcResult(
        parameter="Differential settlement check",
        formula="S_diff <= L / L_limit",
        inputs={"S_diff": S_diff, "L": L, "L_limit": limit_ratio, "allowable": allowable},
        result=allowable,
        unit="length",
        acceptance_limit=S_diff,
        utilization=util,
        status=_status(util),
    )


# ---------------------------------------------------------------------- #
# Cost estimate (simple quantity * unit price)
# ---------------------------------------------------------------------- #
def cost_estimate(
    quantities: dict[str, float], unit_prices: dict[str, float],
) -> dict[str, float]:
    """Return {item: extended_cost} and total."""
    extended: dict[str, float] = {}
    total = 0.0
    for item, qty in quantities.items():
        price = unit_prices.get(item, 0.0)
        ext = qty * price
        extended[item] = ext
        total += ext
    extended["__total__"] = total
    return extended


__all__ = [
    "CalcResult",
    "ultimate_bearing_capacity",
    "allowable_bearing_pressure",
    "bearing_check",
    "elastic_settlement",
    "settlement_check",
    "differential_settlement_check",
    "cost_estimate",
]
