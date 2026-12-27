import pytest
from quav.ead import EadGeometry, ead_performance

GEO = EadGeometry(gap_m=0.05, emitter_radius_m=1e-4, pair_spacing_m=0.1, span_m=0.8, stages=2)


def test_below_onset_gives_zero_thrust():
    r = ead_performance(GEO, 2e3)
    assert r.thrust_n == 0 and r.power_w == 0
    assert r.valid is False and "onset" in r.reason


def test_above_breakdown_is_invalid_not_extrapolated():
    r = ead_performance(GEO, 200e3)
    assert r.thrust_n == 0
    assert r.valid is False and "breakdown" in r.reason


def test_matches_mit_2018_flight_to_order_of_magnitude():
    # MIT 2018: about 3.2 N and about 5 N/kW at 40 kV, 4.8 m/s.
    mit = EadGeometry(0.05, 1e-4, 0.1, span_m=6.0, stages=4)
    r = ead_performance(mit, 40e3, v_ms=4.8)
    assert r.valid
    assert 1.0 < r.thrust_n < 8.0
    assert 2 < r.thrust_per_power_n_per_kw < 12


def test_thrust_per_power_falls_as_voltage_rises():
    low = ead_performance(GEO, 25e3)
    high = ead_performance(GEO, 40e3)
    assert high.thrust_n > low.thrust_n
    assert high.thrust_per_power_n_per_kw < low.thrust_per_power_n_per_kw


def test_airspeed_costs_efficiency_and_net_thrust():
    still = ead_performance(GEO, 40e3, v_ms=0.0)
    moving = ead_performance(GEO, 40e3, v_ms=12.0)
    assert moving.thrust_per_power_n_per_kw < still.thrust_per_power_n_per_kw
    assert moving.drag_n > 0 and still.drag_n == 0
    assert moving.net_thrust_n < still.net_thrust_n


def test_mass_includes_converter_and_electrodes():
    r = ead_performance(GEO, 40e3)
    assert r.mass_kg >= 0.1 + 0.02 * 0.8 * 2
    idle = ead_performance(GEO, 2e3)
    assert idle.mass_kg >= 0.1  # hardware still weighs something when off


def test_more_stages_add_thrust_with_diminishing_returns():
    one = ead_performance(EadGeometry(0.05, 1e-4, 0.1, 0.8, 1), 40e3)
    two = ead_performance(EadGeometry(0.05, 1e-4, 0.1, 0.8, 2), 40e3)
    assert one.thrust_n < two.thrust_n < 2 * one.thrust_n


@pytest.mark.parametrize("kw", [dict(gap_m=0.0), dict(emitter_radius_m=-1e-4), dict(stages=0)])
def test_nonphysical_geometry_raises(kw):
    base = dict(gap_m=0.05, emitter_radius_m=1e-4, pair_spacing_m=0.1, span_m=0.8, stages=2)
    with pytest.raises(ValueError):
        ead_performance(EadGeometry(**{**base, **kw}), 40e3)
