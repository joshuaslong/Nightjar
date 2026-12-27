import math
from dataclasses import replace

import pytest

from quav import perpetual as Q

C = Q.Conditions


@pytest.fixture(scope="module")
def atlantik():
    return Q.atlantiksolar()


def test_masses_sum(atlantik):
    assert sum(atlantik.masses.values()) == pytest.approx(atlantik.mass_kg, rel=1e-6)


def test_reproduces_atlantiksolar(atlantik):
    assert atlantik.mass_kg == pytest.approx(Q.AS_MASS_KG, rel=0.03)
    assert atlantik.masses["structure"] == pytest.approx(Q.AS_STRUCTURE_KG, rel=0.03)
    assert atlantik.stall_ms == pytest.approx(7.4, abs=0.3)
    assert 35.0 <= atlantik.load_w <= 46.0
    r = Q.day_night(atlantik, C(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY))
    assert r.continuous
    assert Q.AS_MIN_CHARGE[0] - 0.05 <= r.dawn_reserve <= Q.AS_MIN_CHARGE[1] + 0.05


def test_declination_at_the_solstices_and_equinox():
    assert Q.declination_deg(172) == pytest.approx(23.44, abs=0.1)
    assert Q.declination_deg(355) == pytest.approx(-23.44, abs=0.1)
    assert abs(Q.declination_deg(81)) < 1.0


def test_energy_balance_closes(atlantik):
    r = Q.day_night(atlantik, C(32.0, 172))
    # sun collected = load met directly by day + surplus before charging losses
    direct = r.used_wh - r.night_wh
    assert r.solar_wh == pytest.approx(direct + r.surplus_wh / Q.CHARGE_EFFICIENCY, rel=1e-3)
    assert r.dawn_reserve == pytest.approx(1.0 - r.night_wh / atlantik.battery_wh)


def test_winter_cloud_ageing_and_wind_all_cut_the_margin(atlantik):
    base = Q.day_night(atlantik, C(32.0, 172)).dawn_reserve
    assert not Q.day_night(atlantik, C(47.6, 355)).continuous
    assert Q.day_night(atlantik, C(32.0, 172, clearness=0.6)).dawn_reserve < base
    assert Q.day_night(atlantik, C(32.0, 172, battery_health=0.8)).dawn_reserve == \
        pytest.approx(base - 0.2, abs=1e-6)
    assert Q.day_night(atlantik, C(32.0, 172, extra_power=1.3)).dawn_reserve < base


def test_payload_costs_margin(atlantik):
    loaded = Q.build(replace(atlantik.concept, payload_kg=1.0, payload_w=15.0, turret_dia_m=0.10))
    assert loaded.mass_kg > atlantik.mass_kg + 1.0
    assert loaded.load_w > atlantik.load_w + 15.0
    cond = C(32.0, 172)
    assert Q.day_night(loaded, cond).dawn_reserve < Q.day_night(atlantik, cond).dawn_reserve - 0.2


def test_stored_height_is_worth_little(atlantik):
    cond = C(32.0, 172)
    base = Q.day_night(atlantik, cond)
    high = Q.day_night(atlantik, replace(cond, height_stored_m=1000.0))
    assert high.glide_h == pytest.approx(1000.0 / atlantik.sink_ms / 3600.0)
    assert 0.0 < high.dawn_reserve - base.dawn_reserve < 0.08
    assert Q.altitude_worth()["battery_share_per_km"] < 0.03


def test_structure_grows_faster_than_span():
    light = Q.structure_kg(5.0, 5.0**2 / 16, 8.0, 1.0)
    big = Q.structure_kg(10.0, 10.0**2 / 16, 32.0, 1.0)     # same wing loading
    assert big > 4.0 * light


def test_survive_runs_out_under_cloud_and_not_under_sun(atlantik):
    clear = C(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY)
    assert Q.survive_h(atlantik, [clear] * 3) == pytest.approx(72.0)
    dark = replace(clear, clearness=0.0)
    hours = Q.survive_h(atlantik, [dark] * 3)
    assert hours == pytest.approx(atlantik.battery_wh / atlantik.load_w, abs=1.0)


def test_smallest_meets_its_requirement():
    base = Q.Concept("t", 0.0, 0.0, 0.0, 5.0, 16.0, 3.0)
    req = Q.Requirement("t", (C(32.0, 172),), 0.2, 1.2)
    a = Q.smallest(base, req, spans=[4.0, 5.0], ratios=(16.0,))
    assert a is not None and a.stall_ms <= 9.0
    r = Q.day_night(a, req.conditions[0])
    assert r.continuous and r.dawn_reserve >= 0.19 and r.recharge >= 1.2
    assert math.isclose(sum(a.masses.values()), a.mass_kg, rel_tol=1e-6)
