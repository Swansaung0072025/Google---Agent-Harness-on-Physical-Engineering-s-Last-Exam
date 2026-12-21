"""Deterministic unit-aware calculation helpers for engineering disciplines.

Provides safe unit conversion so the harness never silently mixes units — a
common engineering-agent failure mode. Every conversion is explicit and
traceable.
"""

from __future__ import annotations

from pint import UnitRegistry

_ureg = UnitRegistry()


def convert(value: float, from_unit: str, to_unit: str) -> float:
    """Convert `value` from `from_unit` to `to_unit` using Pint.

    Raises on incompatible dimensions so callers cannot silently produce
    dimensionally wrong results.
    """
    q = _ureg.Quantity(float(value), from_unit)
    return float(q.to(to_unit).magnitude)


def check_dimension(expr_unit: str, expected: str) -> bool:
    """Return True if `expr_unit` is dimensionally compatible with `expected`."""
    try:
        return _ureg.Unit(expr_unit).is_compatible_with(_ureg.Unit(expected))
    except Exception:
        return False
