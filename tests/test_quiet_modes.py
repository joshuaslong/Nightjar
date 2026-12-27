import math

import pytest

from quav.design import Design
from quav.quiet_modes import (ION_CURVES, a_weight_db, airframe_db_fink, airframe_db_lilley,
                              audible_distance_m, climb_back, corona_dba, db_sum, hybrid_mass_kg,
                              ion_point, level_ion_voltage, modes, total_flight_min,
                              voltage_for_thrust)
from quav.sizing import mass_breakdown


def by_name(ms, start):
    return next(m for m in ms if m.name.startswith(start))


def test_ion_point_interpolates_and_rejects_out_of_range():
    t, p = ion_point(0.090, 75e3)
    assert t == pytest.approx((0.3857 + 0.5081) / 2)
    assert p == pytest.approx((65.33 + 95.95) / 2)
    with pytest.raises(ValueError):
        ion_point(0.090, 90e3)


def test_voltage_for_thrust_round_trips_and_stops_at_table_end():
    u = voltage_for_thrust(0.150, 0.5)
    assert ion_point(0.150, u)[0] == pytest.approx(0.5)
    assert voltage_for_thrust(0.090, ION_CURVES[0.090][-1][1] + 0.01) is None


def test_hybrid_is_heavier_than_propeller_only():
    d = Design()
    assert hybrid_mass_kg(d, 0.0) == pytest.approx(mass_breakdown(d)["total"])
    assert hybrid_mass_kg(d, 230.0) > hybrid_mass_kg(d, 0.0) + 0.3


def test_lilley_reproduces_published_example():
    # Lockard and Lilley quote 95.4 dB for 2e6 N, CL 0.5, 125 m/s at 120 m.
    intensity = 5.6e-7 * 2e6 * 125 * (125 / 343.0) ** 2 / (0.5 * 120**2)
    assert 120 + 10 * math.log10(intensity) == pytest.approx(95.4, abs=1.5)


def test_two_airframe_methods_agree_within_5_db():
    d = Design()
    assert abs(airframe_db_lilley(d, 3.0, 12.4, 100.0) - airframe_db_fink(d, 12.4, 100.0)) < 5.0


def test_a_weighting_reference_points():
    assert a_weight_db(1000.0) == pytest.approx(0.0, abs=0.1)
    assert a_weight_db(100.0) == pytest.approx(-19.1, abs=0.3)


def test_corona_noise_scales_with_unsteady_force_and_distance():
    base = corona_dba(1.0, 0.01, 100.0)
    assert corona_dba(1.0, 0.10, 100.0) - base == pytest.approx(20.0)
    assert corona_dba(1.0, 0.01, 200.0) - base == pytest.approx(-6.02, abs=0.01)
    assert corona_dba(0.0, 0.01, 100.0) == -math.inf


def test_db_sum_and_audible_distance():
    assert db_sum(30.0, 30.0) == pytest.approx(33.01, abs=0.01)
    assert db_sum(30.0, -math.inf) == pytest.approx(30.0)
    assert audible_distance_m(45.0, 25.0) == pytest.approx(1000.0)


def test_glide_is_the_quietest_mode_and_ion_never_beats_it():
    ms = modes()
    glide = by_name(ms, "Glide, propeller stopped")
    for m in ms:
        for case in ("low", "mid", "high"):
            assert m.total_dba(case) >= glide.total_dba(case) - 1e-9


def test_ion_assist_stretches_the_glide_but_costs_power():
    ms = modes()
    glide = by_name(ms, "Glide, propeller stopped")
    assist = by_name(ms, "Glide with ion assist, 80")
    assert assist.sink_ms < 0.3 * glide.sink_ms
    assert assist.quiet_min_height > 3 * glide.quiet_min_height
    assert assist.battery_w > 10 * glide.battery_w
    assert 0.7 < assist.ion_thrust_n / assist.drag_n < 1.0   # does not hold level at 80 kV


def test_level_ion_needs_the_wide_gap_and_over_100_kv():
    d = Design()
    assert level_ion_voltage(d, 0.090) is None
    volts, mass = level_ion_voltage(d, 0.150)
    assert volts > 100e3
    level = by_name(modes(d), "Ion level flight")
    assert level.sink_ms == 0.0
    assert level.ion_thrust_n == pytest.approx(level.drag_n, rel=1e-3)


def test_quiet_minutes_on_ion_cost_several_propeller_minutes():
    d = Design()
    ms = modes(d)
    prop, level = by_name(ms, "Propeller"), by_name(ms, "Ion level flight")
    none = total_flight_min(d, prop, level, 0.0)
    ten = total_flight_min(d, prop, level, 10.0)
    assert none == pytest.approx(prop.quiet_min_battery)
    assert 4.0 < (none - ten) / 10.0 < 8.0
    with pytest.raises(ValueError):
        total_flight_min(d, prop, level, 60.0)


def test_climb_back_is_cheap():
    d = Design()
    c = climb_back(d, modes(d)[0].mass_kg)
    assert c["seconds"] < 60 and c["wh"] < 5.0
