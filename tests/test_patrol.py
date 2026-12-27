import math
from dataclasses import replace

import pytest

from quav import patrol as P
from quav.patrol_report import report
from quav.sizing import G, RHO, STRUCTURE_FRACTION


@pytest.fixture(scope="module")
def aircraft():
    return {name: P.size(spec) for name, spec in P.SPECS.items()}


def test_masses_sum_and_fractions_hold(aircraft):
    for a in aircraft.values():
        assert sum(a.masses.values()) == pytest.approx(a.mass_kg, rel=1e-5)
        assert a.masses["structure"] == pytest.approx(STRUCTURE_FRACTION * a.mass_kg)
        assert a.masses["battery"] == pytest.approx(a.spec.battery_fraction * a.mass_kg)
        assert a.masses["payload"] == a.spec.payload_kg


def test_wing_is_sized_by_the_stall_speed(aircraft):
    for a in aircraft.values():
        stall = math.sqrt(2 * a.mass_kg * G / (RHO * a.wing_area_m2 * a.design.cl_max))
        assert stall == pytest.approx(a.spec.stall_ms, rel=1e-4)
        assert a.design.wing_area_m2 == pytest.approx(a.wing_area_m2, rel=1e-4)


def test_heavier_payload_means_a_bigger_aircraft(aircraft):
    masses = [a.mass_kg for a in aircraft.values()]
    spans = [a.span_m for a in aircraft.values()]
    assert masses == sorted(masses) and spans == sorted(spans)


def test_weight_classes_against_the_55_lb_limit(aircraft):
    assert aircraft["5 kg"].mass_kg < P.PART_107_LIMIT_KG < aircraft["12 kg"].mass_kg
    assert 80 <= aircraft["12 kg"].mass_kg * P.LB_PER_KG <= 125


def test_motor_gives_the_design_climb_rate(aircraft):
    a = aircraft["2 kg"]
    spare = a.motor_w * 0.60 - a.drag_n * a.cruise_ms
    assert spare / (a.mass_kg * G) == pytest.approx(P.CLIMB_MS, rel=1e-4)


def test_solar_cells_add_weight():
    spec = P.SPECS["1 kg"]
    assert P.size(spec).mass_kg > P.size(replace(spec, solar=False)).mass_kg


def test_no_sun_no_power_and_noon_is_the_peak():
    assert P.clear_sky_w_m2(-0.1) == 0.0
    assert P.solar_w(1.0, 32.0, 23.44, 2.0) == 0.0
    noon = P.solar_w(1.0, 32.0, 23.44, 12.0)
    assert noon > P.solar_w(1.0, 32.0, 23.44, 9.0) > 0.0
    assert 900 < P.clear_sky_w_m2(math.radians(80)) < 1100


def test_sunrise_at_the_equinox_is_six_and_summer_days_are_longer():
    assert P.sunrise_hour(32.0, 0.0) == pytest.approx(6.0)
    assert P.sunrise_hour(32.0, 23.44) < 6.0 < P.sunrise_hour(32.0, -23.44)


def test_without_cells_the_day_is_the_battery(aircraft):
    bare = P.size(replace(P.SPECS["1 kg"], solar=False))
    day = P.fly_day(bare, "midsummer")
    assert day.peak_w == 0.0 and not day.continuous
    assert day.endurance_h == pytest.approx(bare.battery_hours, abs=0.05)


def test_sun_extends_the_day_most_in_summer(aircraft):
    a = aircraft["1 kg"]
    summer, winter = P.best_day(a, "midsummer"), P.best_day(a, "midwinter")
    assert summer.endurance_h > winter.endurance_h > a.battery_hours
    assert summer.endurance_h > 2 * a.battery_hours


def test_none_of_the_standard_aircraft_last_the_night(aircraft):
    for a in aircraft.values():
        assert not P.best_day(a, "midsummer").continuous


def test_a_slow_lightly_loaded_wing_does_last_the_night():
    spec = replace(P.SPECS["1 kg"], stall_ms=7.5, aspect_ratio=18.0, battery_fraction=0.45)
    day = P.best_day(P.size(spec), "midsummer")
    assert day.continuous and day.dawn_reserve > 0.1


def test_more_battery_gives_more_hours_at_a_rising_weight_cost():
    sized = [P.size(replace(P.SPECS["1 kg"], battery_fraction=f)) for f in (0.25, 0.35, 0.45)]
    hours = [P.best_day(a, "midsummer").endurance_h for a in sized]
    assert hours == sorted(hours)
    kg_per_hour = [(b.mass_kg - a.mass_kg) / (y - x)
                   for a, b, x, y in zip(sized, sized[1:], hours, hours[1:])]
    assert kg_per_hour[1] > kg_per_hour[0]


def test_battery_fraction_that_leaves_no_payload_is_refused():
    with pytest.raises(ValueError):
        P.size(replace(P.SPECS["1 kg"], battery_fraction=0.62))


def test_noise_falls_with_height_and_rises_with_size(aircraft):
    low, high = P.ground_noise(aircraft["1 kg"], 120.0), P.ground_noise(aircraft["1 kg"], 300.0)
    assert low["prop_dba"] - high["prop_dba"] == pytest.approx(20 * math.log10(300 / 120))
    assert P.ground_noise(aircraft["12 kg"], 120.0)["prop_dba"] > low["prop_dba"]
    assert low["airframe_db"] < low["prop_dba"]


def test_model_matches_atlantiksolar_as_flown():
    check = P.atlantiksolar_check()
    assert check["reported_w"][0] <= check["total_w"] <= check["reported_w"][1]
    assert check["peak_solar_w"] == pytest.approx(check["reported_peak_w"], rel=0.10)


def test_nj1_with_cells_added():
    nj = P.nj1_solar()
    assert nj["aircraft"].mass_kg > nj["base"].mass_kg
    assert 45 <= nj["days"]["midsummer"].peak_w <= 70
    assert nj["days"]["midsummer"].endurance_h > nj["base"].endurance_min / 60.0


def test_report_builds_and_names_every_class():
    text = report()
    for name in P.SPECS:
        assert f"| {name}" in text
    assert "{" not in text and "nan" not in text
