import math

from quav import n002 as M
from quav import n002_weather as W


def test_density_ratio_matches_the_standard_atmosphere():
    assert W.density_ratio(0.0) == 1.0
    assert math.isclose(W.density_ratio(5000.0), 0.601, abs_tol=0.003)
    assert math.isclose(W.density_ratio(11000.0), 0.297, abs_tol=0.003)
    assert math.isclose(W.density_ratio(18000.0), 0.099, abs_tol=0.003)


def test_sea_level_agrees_with_the_n002_report():
    a = M.concept().aircraft
    r = W.at_height(0.0)
    assert math.isclose(r["true_ms"], a.cruise_ms)
    assert math.isclose(r["reserve"], 0.40, abs_tol=0.01)
    assert r["stays_up"]


def test_power_rises_and_the_ceiling_falls_with_age_and_season():
    assert W.at_height(8000.0)["load_w"] > W.at_height(3000.0)["load_w"] > W.at_height(0.0)["load_w"]
    new, aged = W.sustained_ceiling_m(), W.sustained_ceiling_m(aged=True)
    assert 6000.0 < new < 10000.0
    assert aged < new
    assert W.sustained_ceiling_m(day=244, aged=True) < aged
    assert not W.at_height(12000.0)["stays_up"]          # well below a thunderstorm's top


def test_running_into_wind():
    assert W.run(9.0, 10.0)["km"] == 0.0
    assert W.run(18.0, 15.0)["km"] > 0.0
    assert W.run(12.0, 0.0)["km"] > W.run(9.0, 0.0)["km"]
    assert math.isclose(W.run(12.0, 0.0, charge=0.5)["km"], 0.5 * W.run(12.0, 0.0)["km"])


def test_gusts():
    slow, fast = W.gusts(), W.gusts(15.0)
    assert fast["gust_to_stall_ms"] > slow["gust_to_stall_ms"]       # speed buys stall margin
    assert fast["gust_to_limit_ms"] < slow["gust_to_limit_ms"]       # and costs structural margin
    assert 0.0 < slow["alleviation"] < 1.0
