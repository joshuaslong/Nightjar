import math
import pytest
from quav.design import Design
from quav.sizing import performance
from quav.prop import (noise_dba, prop_report, rpm_for_thrust, shaft_power_w,
                       thrust_n, tip_mach)


def test_static_tip_mach():
    assert tip_mach(0.4, 3000) == pytest.approx(math.pi * 0.4 * 50 / 343, rel=1e-3)


def test_tip_mach_is_helical_in_forward_flight():
    assert tip_mach(0.4, 3000, v_ms=20.0) == pytest.approx(
        math.hypot(math.pi * 0.4 * 50, 20.0) / 343, rel=1e-3)


def test_rpm_for_thrust_round_trips():
    rpm = rpm_for_thrust(0.5, 5.0, 12.0)
    assert thrust_n(0.5, rpm, 12.0) == pytest.approx(5.0, rel=1e-6)


def test_bigger_prop_is_quieter_at_same_thrust():
    def level(dia):
        rpm = rpm_for_thrust(dia, 5.0, 12.0)
        return noise_dba(dia, rpm, shaft_power_w(dia, 5.0, 12.0))
    assert level(0.5) < level(0.3)


def test_noise_drops_6db_per_doubling_of_distance():
    near = noise_dba(0.5, 2500, 30.0, distance_m=100.0)
    far = noise_dba(0.5, 2500, 30.0, distance_m=200.0)
    assert near - far == pytest.approx(6.02, abs=0.1)


def test_default_design_keeps_tip_mach_below_0_3():
    d = Design(ion_module=False)
    r = prop_report(d, performance(d))
    assert r["cruise_tip_mach"] < 0.3
    assert r["climb_tip_mach"] < 0.3
    assert r["climb_rpm"] > r["cruise_rpm"]
    assert r["noise_distance_m"] == 100.0
