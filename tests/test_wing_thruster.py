import dataclasses
import pytest
from quav.design import Design
from quav.sizing import (AVIONICS_W, BATTERY_USABLE, MOTOR_ESC_KG, STRUCTURE_FRACTION,
                         level_drag_n, mass_breakdown, performance)
from quav.wing_thruster import exposed_span_m, ion_cruise, simulate_wing, sweep

D = Design(ion_module=False)


def test_level_drag_matches_performance_at_cruise():
    p = performance(D)
    assert level_drag_n(D, p.mass_kg, p.cruise_ms) == pytest.approx(p.cruise_drag_n)


def test_removing_the_motor_lightens_the_aircraft():
    with_motor = mass_breakdown(D)["total"]
    without = mass_breakdown(D, motor_esc_kg=0.0)["total"]
    assert with_motor - without == pytest.approx(MOTOR_ESC_KG / (1 - STRUCTURE_FRACTION))


def test_exposed_span_excludes_the_fuselage():
    assert exposed_span_m(D) == pytest.approx(D.span_m - D.fuselage_dia_m)


CURVE = [(20e3, 0.05, 10.0), (40e3, 0.40, 60.0), (60e3, 1.00, 180.0)]  # V, N/m, W/m discharge


def test_cruise_closes_where_thrust_meets_drag():
    c = ion_cruise(D, CURVE, v_ms=11.6)
    assert c.closes
    assert 40e3 < c.voltage_v < 60e3
    assert c.thrust_n == pytest.approx(c.drag_n, rel=1e-3)
    assert c.input_power_w > c.discharge_power_w
    assert c.endurance_min == pytest.approx(
        D.battery_wh * BATTERY_USABLE / (c.input_power_w + D.payload_power_w + AVIONICS_W) * 60)
    assert c.shortfall_n == 0.0
    assert c.mass_kg > mass_breakdown(D, motor_esc_kg=0.0)["total"]  # converter and wires added


def test_cruise_that_does_not_close_reports_the_shortfall():
    weak = [(v, t / 10, p) for v, t, p in CURVE]
    c = ion_cruise(D, weak, v_ms=11.6)
    assert not c.closes
    assert c.shortfall_n > 0
    assert c.endurance_min is None


def test_cruise_below_safe_speed_is_refused():
    with pytest.raises(ValueError, match="stall"):
        ion_cruise(D, CURVE, v_ms=6.0)


def test_arcing_layout_is_flagged_and_not_simulated():
    r = simulate_wing(D, gap_m=0.03, z_m=0.0, voltage_v=80e3, v_ms=11.6, h=0.004)
    assert r.arcs and not r.usable
    assert r.thrust_n_per_m is None


@pytest.fixture(scope="module")
def run():
    return simulate_wing(D, gap_m=0.08, z_m=0.0, voltage_v=60e3, v_ms=11.6, h=0.004)


def test_wing_as_collector_produces_thrust(run):
    assert run.usable and run.converged and not run.arcs
    assert run.thrust_n_per_m > 0
    assert run.net_thrust_n_per_m < run.thrust_n_per_m     # wire drag removed
    assert 0.0 < run.collected_fraction <= 1.0
    assert run.min_gap_m == pytest.approx(0.08, abs=0.006)
    assert run.input_power_w_per_m > run.power_w_per_m


def test_wire_inside_the_wing_raises():
    with pytest.raises(ValueError, match="collector"):
        simulate_wing(D, gap_m=-0.05, z_m=0.005, voltage_v=20e3, v_ms=11.6, h=0.004)


def test_sweep_returns_only_usable_points():
    pts = sweep(D, 11.6, gaps=[0.03, 0.08], zs=[0.0], voltages=[60e3], h=0.004)
    assert len(pts) == 1 and pts[0].gap_m == 0.08 and pts[0].usable
