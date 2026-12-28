import math
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from quav import n002 as M
from quav import n002_flydays as F
from quav import patrol as P
from quav import perpetual as Q
from quav.n002_flydays_data import Site, Weather

SITE = Site("test", "Test", 32.0, -105.0, "XXX", "")       # 105 W: solar time is UTC less 7 hours


def weather(days=20, first=datetime(2020, 6, 1, tzinfo=timezone.utc), sun=1.0, **over) -> Weather:
    """Clear, calm, sea-level days with the project's own clear-sky sun."""
    n = days * 24
    w = Weather(SITE, 0.0, first, [0.0] * n, [1.0] * n, [2.0] * n, [3.0] * n, [3.0] * n, [0.0] * n, [0.0] * n,
                [20.0] * n, [1.0] * n, [False] * n, [False] * n, [True] * n)
    for i in range(n):
        _, doy, _ = F.local_day(w, i)
        w.sun_w_m2[i] = sun * P.clear_sky_w_m2(P.sun_elevation_rad(32.0, Q.declination_deg(doy), F.solar_hour(w, i)))
    for k, v in over.items():
        for i, x in v.items():
            getattr(w, k)[i] = x
    return w


def test_draw_matches_the_n002_report():
    assert F.load_w(0.0, 1.0) == pytest.approx(148.0, abs=1.0)
    assert F.load_w(12.0, 1.0) == pytest.approx(159.0, abs=1.0)
    assert F.load_w(15.0, 1.0) == pytest.approx(211.0, abs=1.0)


def test_thin_air_raises_propulsion_power_by_one_over_root_density():
    a = M.concept().aircraft
    thin = F.load_w(0.0, 0.81) - a.hotel_w
    assert thin == pytest.approx((F.load_w(0.0, 1.0) - a.hotel_w) / 0.9, rel=1e-6)


def test_clear_calm_midsummer_is_one_flight_to_the_end_of_the_record():
    w = weather()
    flights = F.simulate(w)
    assert len(flights) == 1
    assert flights[0].ended_by == "end of record"
    assert flights[0].hours > 19 * 24 - 24
    assert 0.0 <= F.solar_hour(w, flights[0].launch) < 12.0


def test_a_thunderstorm_brings_it_down_lead_hours_ahead_and_it_relaunches():
    storm = 5 * 24 + 22                                   # mid afternoon by solar time
    w = weather(thunder={storm: True})
    first, second = F.simulate(w)[:2]
    assert first.ended_by == "thunderstorm"
    assert first.launch + first.hours == storm - F.BASE.lead_h
    assert second.launch > storm


def test_it_does_not_launch_into_weather_inside_the_clear_window():
    w = weather(days=3, gust_ms={30: 20.0})               # gusts on the first evening
    assert F.simulate(w)[0].launch > 30


def test_gust_and_rain_limits_ground_it():
    w = weather(gust_ms={100: 11.0}, rain_mm={200: 0.2}, wet={300: True}, wind100_ms={400: 15.0})
    hz = F.hazards(w)
    assert (hz[100], hz[200], hz[300], hz[400]) == ("gust", "rain", "rain", "wind")
    assert hz[101] is None
    assert F.hazards(w, replace(F.BASE, gust_ms=15.0))[100] is None


def test_midwinter_flight_ends_on_the_battery_within_two_days():
    w = weather(days=6, first=datetime(2020, 12, 18, tzinfo=timezone.utc))
    f = F.simulate(w)[0]
    assert f.ended_by == "battery"
    assert 12 < f.hours < 48


def test_an_aged_battery_never_outlasts_a_new_one():
    w = weather(days=40, first=datetime(2020, 9, 10, tzinfo=timezone.utc))
    new = F.simulate(w)[0].hours
    aged = F.simulate(w, replace(F.BASE, aged=True))[0].hours
    assert aged <= new


def test_days_are_sorted_by_the_worst_weather_in_them():
    w = weather(days=4, thunder={30: True}, gust_ms={31: 20.0, 60: 20.0})
    kinds = {}
    for d in F.day_table(w).values():
        for k, n in d.items():
            kinds[k] = kinds.get(k, 0) + n
    assert kinds["thunderstorm"] == 1 and kinds["gust"] == 1
    assert sum(kinds.values()) in (4, 5)                  # four days, split at local midnight


def test_summary_counts_only_flights_of_two_days_or_more_as_multi_day():
    s = F.summary(weather())
    assert s["multi_flights"] * s["years"] == pytest.approx(1.0)
    assert s["longest_days"] > 18.0
    assert math.isclose(sum(s["multi_days_by_month"]), s["multi_days"], rel_tol=1e-9)
