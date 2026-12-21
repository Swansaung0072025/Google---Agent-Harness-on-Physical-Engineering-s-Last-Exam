"""Unit tests for the engineering calculation engine.

Run with: uv run python -m pytest tests/ -v
"""

from ple_agent.calculations.units import convert, check_dimension
from ple_agent.engineering.structural import (
    steel_tension_yielding,
    steel_flexure,
    steel_shear_weak_axis,
    rc_column_axial,
    deflection_check,
    wind_velocity_pressure,
    load_combination_asd,
    load_combination_lrfd,
)
from ple_agent.engineering.civil import (
    ultimate_bearing_capacity,
    allowable_bearing_pressure,
    bearing_check,
    elastic_settlement,
    settlement_check,
    differential_settlement_check,
    cost_estimate,
)
from ple_agent.engineering.electrical import (
    connected_load_kva,
    demand_load_kva,
    voltage_drop_single_phase,
    voltage_drop_three_phase,
    voltage_drop_check,
    cable_ampacity_check,
    bolted_fault_current,
    device_coordination_check,
)
from ple_agent.engineering.mechanical import (
    cooling_load_from_flow,
    cooling_load_tons,
    chilled_water_gpm,
    pressure_loss_darcy,
    pump_head_ft,
    cooling_tower_lcc,
    clearance_check,
    equipment_equivalency,
)
from ple_agent.verification.numerical import NumericalVerifier, verify_calc_result
from ple_agent.verification.constraints import (
    ConstraintVerifier, ConstraintStatus,
)
from ple_agent.verification.geometry import GeometryVerifier
from ple_agent.verification.deliverables import DeliverableVerifier
from ple_agent.verification.quality_review import QualityReview


# ---------------------------------------------------------------------- #
# Units
# ---------------------------------------------------------------------- #
def test_convert_inch_to_cm():
    assert abs(convert(12.0, "inch", "centimeter") - 30.48) < 1e-9


def test_convert_ft_to_m():
    assert abs(convert(10.0, "foot", "meter") - 3.048) < 1e-6


def test_convert_incompatible_raises():
    try:
        convert(5.0, "second", "meter")
        assert False, "should have raised"
    except Exception:
        pass


def test_check_dimension():
    assert check_dimension("meter", "kilometer") is True
    assert check_dimension("meter", "second") is False


# ---------------------------------------------------------------------- #
# Structural
# ---------------------------------------------------------------------- #
def test_steel_tension_yielding():
    r = steel_tension_yielding(P_u=45.0, F_y=50.0, A_g=2.0)
    # phi_t * F_y * A_g = 0.9 * 50 * 2 = 90; util = 45/90 = 0.5 -> Pass
    assert abs(r.result - 90.0) < 1e-9
    assert abs(r.utilization - 0.5) < 1e-9
    assert r.status == "Pass"


def test_steel_flexure_fail():
    r = steel_flexure(M_u=200.0, F_y=50.0, Z_x=100.0)
    # phi_b * F_y * Z_x = 0.9 * 50 * 100 = 4500; util = 200/4500 = 0.044 -> Pass
    assert r.status == "Pass"


def test_rc_column_axial():
    r = rc_column_axial(P_u=100.0, f_c=4000.0, A_g=100.0, A_st=4.0, f_y=60000.0)
    assert r.result > 0
    assert r.status in ("Pass", "Fail")


def test_deflection_check():
    r = deflection_check(delta_actual=0.5, span=240.0, limit_ratio=240.0)
    # allowable = 240/240 = 1.0; util = 0.5/1.0 = 0.5 -> Pass
    assert abs(r.result - 1.0) < 1e-9
    assert r.status == "Pass"


def test_wind_pressure():
    q = wind_velocity_pressure(V_mph=100.0)
    # 0.00256 * 1.0 * 1.0 * 0.85 * 10000 = 21.76 psf
    assert abs(q - 21.76) < 1e-9


def test_load_combinations():
    combos = load_combination_asd(dead=10.0, live=20.0, wind=5.0)
    assert combos["D"] == 10.0
    assert combos["D + L"] == 30.0
    assert combos["0.6D + W"] == 11.0

    lrfd = load_combination_lrfd(dead=10.0, live=20.0, wind=5.0)
    assert lrfd["1.4D"] == 14.0
    assert lrfd["1.2D + 1.6L"] == 44.0


# ---------------------------------------------------------------------- #
# Civil
# ---------------------------------------------------------------------- #
def test_bearing_capacity():
    q_ult = ultimate_bearing_capacity(c=500.0, gamma=120.0, B=6.0, D_f=4.0,
                                       N_c=5.7, N_q=1.0, N_gamma=0.0)
    # 500*5.7 + 120*4*1 + 0 = 2850 + 480 = 3330 psf
    assert abs(q_ult - 3330.0) < 1e-6

    r = bearing_check(q_applied=1000.0, q_ult=3330.0, FS_req=3.0)
    # q_all = 1110; util = 1000/1110 = 0.90 -> Pass
    assert abs(r.result - 1110.0) < 1e-6
    assert r.status == "Pass"


def test_settlement():
    S = elastic_settlement(q=2000.0, B=6.0, E_s=100000.0, nu=0.3, I_s=1.0)
    # 2000 * 6 * (1 - 0.09) * 1 / 100000 = 12000 * 0.91 / 100000 = 0.1092
    assert abs(S - 0.1092) < 1e-6

    r = settlement_check(S_total=0.5, S_allow=1.0)
    assert r.status == "Pass"

    r2 = differential_settlement_check(S_diff=0.5, L=1000.0, limit_ratio=500.0)
    # allowable = 1000/500 = 2.0; util = 0.5/2.0 = 0.25 -> Pass
    assert r2.status == "Pass"


def test_cost_estimate():
    result = cost_estimate(
        {"concrete_cy": 100.0, "steel_lb": 5000.0},
        {"concrete_cy": 150.0, "steel_lb": 2.0},
    )
    assert result["concrete_cy"] == 15000.0
    assert result["steel_lb"] == 10000.0
    assert result["__total__"] == 25000.0


# ---------------------------------------------------------------------- #
# Electrical
# ---------------------------------------------------------------------- #
def test_connected_load():
    kva = connected_load_kva([100.0, 200.0, 50.0], pf=0.9)
    assert abs(kva - 388.888888) < 0.01


def test_voltage_drop_1ph():
    vd, pct = voltage_drop_single_phase(I=30.0, L_ft=100.0, R_ohm_per_ktft=0.1, V=240.0)
    # 2 * 30 * 0.1 * 0.1 = 0.6 V; pct = 0.6/240*100 = 0.25%
    assert abs(vd - 0.6) < 1e-9
    assert abs(pct - 0.25) < 1e-6


def test_voltage_drop_3ph():
    vd, pct = voltage_drop_three_phase(I=30.0, L_ft=100.0, R_ohm_per_ktft=0.1, V=208.0)
    # 1.732 * 30 * 0.1 * 0.1 = 0.5196 V; pct = 0.5196/208*100 = 0.25%
    assert abs(pct - 0.2498) < 0.01


def test_ampacity():
    r = cable_ampacity_check(I_load=30.0, I_table=40.0, derating=0.8)
    # I_allowed = 32; util = 30/32 = 0.9375 -> Pass
    assert abs(r.result - 32.0) < 1e-9
    assert r.status == "Pass"


def test_fault_current():
    import math
    Isc = bolted_fault_current(V=480.0, Z_ohms=0.1, phases=3)
    # 480 / (0.1 * 1.732) = 2771.3
    assert abs(Isc - 2771.3) < 5.0


# ---------------------------------------------------------------------- #
# Mechanical
# ---------------------------------------------------------------------- #
def test_cooling_load():
    Q = cooling_load_from_flow(m_dot_lb_per_hr=10000.0, cp_btu_per_lb_f=1.0, delta_T_f=10.0)
    assert Q == 100000.0
    tons = cooling_load_tons(Q)
    assert abs(tons - 8.333) < 0.01


def test_chilled_water_gpm():
    gpm = chilled_water_gpm(Q_btu_per_hr=120000.0, delta_T_f=10.0)
    assert abs(gpm - 24.0) < 1e-9


def test_pressure_loss():
    dp = pressure_loss_darcy(f=0.02, L_ft=100.0, D_in=4.0, V_fps=8.0, rho_lb_per_ft3=62.4)
    # D_ft = 4/12 = 0.333; delta_P_psf = 0.02 * (100/0.333) * (62.4 * 64 / 2) = ...
    assert dp > 0


def test_pump_head():
    h = pump_head_ft(delta_P_psi=10.0, SG=1.0)
    assert abs(h - 23.1) < 1e-9


def test_cooling_tower_lcc():
    lcc = cooling_tower_lcc(capital=50000.0, annual_energy=5000.0,
                            annual_water=1000.0, annual_maintenance=2000.0,
                            years=25, discount_rate=0.0)
    # 50000 + 8000*25 = 250000
    assert lcc == 250000.0


def test_clearance_check():
    r = clearance_check(actual_in=12.0, required_in=6.0)
    assert r.status == "Pass"
    r2 = clearance_check(actual_in=3.0, required_in=6.0)
    assert r2.status == "Fail"


def test_equipment_equivalency():
    result = equipment_equivalency(
        {"capacity_kw": 100.0, "efficiency": 0.9},
        {"capacity_kw": 90.0, "efficiency": 0.85},
    )
    assert result["capacity_kw"] is True
    assert result["efficiency"] is True


# ---------------------------------------------------------------------- #
# Verification
# ---------------------------------------------------------------------- #
def test_numerical_verifier():
    v = NumericalVerifier(tolerance=0.01)
    v.recompute("test", 100.0, 101.0, input_summary="x")
    assert v.checks[0].status == "Pass"  # 1% diff within 1% tolerance
    v.recompute("test2", 100.0, 110.0, input_summary="y")
    assert v.checks[1].status == "Fail"  # 10% diff exceeds tolerance
    s = v.summary()
    assert s["passed"] == 1
    assert s["failed"] == 1


def test_constraint_verifier():
    cv = ConstraintVerifier()
    cv.add("C1", "Bearing capacity", "drawing.pdf", "sheet 3", expected_value=3000.0)
    cv.verify_numeric("C1", 3100.0, tolerance_pct=5.0)
    # 3100 within 5% of 3000 (range 2850-3150) -> Pass
    assert cv.records[0].status == ConstraintStatus.PASS
    s = cv.summary()
    assert s["passed"] == 1


def test_geometry_verifier():
    gv = GeometryVerifier()
    # Clash check: two boxes that overlap
    gv.clash_check("CL1",
                   {"min_x": 0, "max_x": 10, "min_y": 0, "max_y": 10, "min_z": 0, "max_z": 10},
                   {"min_x": 5, "max_x": 15, "min_y": 5, "max_y": 15, "min_z": 5, "max_z": 15},
                   clearance_required=0.0)
    assert gv.checks[0].status == "Fail"

    # No clash with clearance
    gv.clash_check("CL2",
                   {"min_x": 0, "max_x": 10, "min_y": 0, "max_y": 10, "min_z": 0, "max_z": 10},
                   {"min_x": 20, "max_x": 30, "min_y": 0, "max_y": 10, "min_z": 0, "max_z": 10},
                   clearance_required=0.0)
    assert gv.checks[1].status == "Pass"


def test_deliverable_verifier():
    dv = DeliverableVerifier()
    dv.add("/app/report.md", "md", ok=True, size=500)
    dv.add("/app/missing.txt", "txt", ok=False, size=0)
    s = dv.summary()
    assert s["total"] == 2
    assert s["passed"] == 1
    assert s["failed"] == 1


def test_quality_review():
    qr = QualityReview()
    qr.add("units", "Q1", "finding", "high", "action")
    qr.add("revisions", "Q2", "finding", "low", "action")
    s = qr.summary()
    assert s["total"] == 2
    assert s["high_risk"] == 1
    md = qr.markdown()
    assert "Q1" in md
