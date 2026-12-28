"""How many days a year the real weather lets N-002 fly, and for how long at a stretch.

quav.n002 and quav.n002_weather give the aircraft and its limits under a clear sky. This module
flies the same energy model hour by hour through ten years of recorded weather at a site
(quav.n002_flydays_data) and applies the weather limits of the weather note as rules:

- no thunderstorm reported at the airport, no rain, no gust over the limit, no wind at flight
  height over the limit, and the aircraft is on the ground LEAD_H hours before any of those;
- the battery never below a tenth of a new battery;
- it launches in the morning, in light wind, only when the next LAUNCH_CLEAR_H hours are clear.

The rules see the recorded weather, which is a perfect forecast. A real forecast is worse, so
these counts are an upper bound on what the rules allow. Model output; nothing built or measured.
"""
import math
from datetime import timedelta
from dataclasses import dataclass, replace
from functools import lru_cache

from . import n002 as M
from . import patrol as P
from . import perpetual as Q
from . import perpetual_data as D
from .n002_flydays_data import Weather

RESERVE = 0.10                # share of a new battery, as the N-002 report
CAUSES = ("thunderstorm", "gust", "rain", "wind", "battery")


@dataclass(frozen=True)
class Rules:
    gust_ms: float = 11.0         # the up-gust that reaches 4 g at the 12 m/s rough-air speed
    wind_ms: float = 15.0         # the wind it holds against through a clear midsummer night
    rain_mm_h: float = 0.1        # any measurable rain; "assume none until tested"
    wet_report_grounds: bool = True   # the airport reporting rain or drizzle also counts
    lead_h: int = 3               # hours on the ground before the weather arrives
    launch_wind_ms: float = 5.0   # at 10 m; the bungee needs flat ground and no cross wind (assumed)
    launch_gust_ms: float = 8.0   # assumed
    launch_clear_h: int = 24      # do not launch unless this many hours ahead are clear
    launch_sun_deg: float = 10.0  # launch in daylight, before solar noon
    aged: bool = False
    sun_factor: float = 1.0       # on the recorded sunlight
    wind_factor: float = 1.0      # on the recorded wind at flight height


BASE = Rules()


@lru_cache(maxsize=None)
def _power_table() -> tuple:
    """Propulsion draw at sea level, with the allowance for real air, every 0.5 m/s from cruise."""
    c = M.concept()
    a = c.aircraft
    v0 = a.cruise_ms
    table = [a.propulsion_w * M.REAL_POWER]
    v = v0
    while v < 30.0:
        v += 0.5
        table.append(M.at_speed(c, v)["load_w"] - a.hotel_w)
    return v0, tuple(table)


def load_w(wind_ms: float, density: float) -> float:
    """Total draw holding position against a wind at flight height, in air of a density ratio.
    It flies at cruise, or as fast as the wind if that is faster. At the same lift coefficient
    drag is unchanged in thin air and true airspeed and power rise as 1 / sqrt(density)."""
    a = M.concept().aircraft
    v0, table = _power_table()
    k = 1.0 / math.sqrt(density)
    x = max(0.0, (wind_ms / k - v0) / 0.5)             # equivalent airspeed above cruise, in steps
    i = min(int(x), len(table) - 2)
    return (table[i] + (table[i + 1] - table[i]) * (x - i)) * k + a.hotel_w


def solar_hour(w: Weather, i: int) -> float:
    t = w.time(i)
    return (t.hour + t.minute / 60.0 - 0.5 + w.site.longitude / 15.0) % 24.0   # middle of the hour


def local_day(w: Weather, i: int):
    """(year, day of year) by local solar time for the hour ending at stamp i."""
    t = w.time(i) + timedelta(hours=w.site.longitude / 15.0 - 0.5)
    return t.year, t.timetuple().tm_yday, t.month


def hazards(w: Weather, r: Rules = BASE) -> list:
    """For every hour, the reason it cannot be in the air, or None."""
    out = []
    for i in range(len(w)):
        if w.thunder[i]:
            out.append("thunderstorm")
        elif w.gust_ms[i] >= r.gust_ms:
            out.append("gust")
        elif w.rain_mm[i] >= r.rain_mm_h or (r.wet_report_grounds and w.wet[i]):
            out.append("rain")
        elif w.wind100_ms[i] * r.wind_factor >= r.wind_ms:
            out.append("wind")
        else:
            out.append(None)
    return out


@dataclass(frozen=True)
class Flight:
    launch: int                   # hour index
    hours: int
    ended_by: str                 # one of CAUSES, or "end of record"
    month: int
    year: int

    @property
    def nights(self) -> int:
        return self.hours // 24


def simulate(w: Weather, r: Rules = BASE) -> list:
    """Fly the record: launch when the rules allow, land ahead of weather or on a low battery."""
    a = M.concept().aircraft
    health = D.AGED if r.aged else {"battery_health": 1.0, "cell_health": 1.0}
    capacity = a.battery_wh * health["battery_health"]
    floor = a.battery_wh * RESERVE
    gain = a.solar_area_m2 * a.solar_efficiency * health["cell_health"] * r.sun_factor
    hz = hazards(w, r)
    n = len(w)
    nxt = [n] * (n + 1)                                 # index of the next hazard hour at or after i
    for i in range(n - 1, -1, -1):
        nxt[i] = i if hz[i] else nxt[i + 1]
    lat = w.site.latitude
    flights, i = [], 0
    while i < n:
        year, doy, month = local_day(w, i)
        h = solar_hour(w, i)
        up = math.degrees(P.sun_elevation_rad(lat, Q.declination_deg(doy), h))
        if not (up >= r.launch_sun_deg and h < 12.0 and w.wind10_ms[i] <= r.launch_wind_ms
                and w.gust_ms[i] <= r.launch_gust_ms and nxt[i] - i >= r.launch_clear_h):
            i += 1
            continue
        charge, j, why = capacity, i, "end of record"
        while j < n:
            if nxt[j] < n and nxt[j] - j <= r.lead_h:
                why = hz[nxt[j]]
                break
            net = gain * w.sun_w_m2[j] - load_w(w.wind100_ms[j] * r.wind_factor, w.density[j])
            charge = min(capacity, charge + net * (Q.CHARGE_EFFICIENCY if net > 0 else 1.0))
            if charge < floor:
                why = "battery"
                break
            j += 1
        flights.append(Flight(i, j - i, why, month, year))
        i = j + 1
    return flights


def clear_sky_days(w: Weather, aged: bool = False) -> int:
    """Days a year a clear sky and still air would keep it up at this site's height and latitude:
    the N-002 report's season, moved from sea level to the site's mean air density."""
    a = M.concept().aircraft
    k = 1.0 / math.sqrt(sum(w.density) / len(w))
    kw = D.AGED if aged else {}
    return sum(Q.stays_up(a, Q.Conditions(w.site.latitude, d, extra_power=M.REAL_POWER * k, **kw), RESERVE)
               for d in range(1, 366))


def day_table(w: Weather, r: Rules = BASE) -> dict:
    """Every local day sorted by the worst thing in it. Returns {(year, month): {cause: days}}."""
    hz = hazards(w, r)
    days = {}
    for i in range(len(w)):
        y, d, m = local_day(w, i)
        days.setdefault((y, d, m), set()).add(hz[i])
    out = {}
    for (y, d, m), seen in days.items():
        worst = next((c for c in CAUSES if c in seen), "clear")
        slot = out.setdefault((y, m), {})
        slot[worst] = slot.get(worst, 0) + 1
    return out


def summary(w: Weather, r: Rules = BASE) -> dict:
    """The counts the report prints, as averages per year of record."""
    flights = simulate(w, r)
    years = len(w) / 8766.0
    multi = [f for f in flights if f.hours >= 48]
    by_month = [0.0] * 12
    for f in flights:
        if f.hours >= 48:
            for k in range(f.hours):
                by_month[local_day(w, f.launch + k)[2] - 1] += 1.0 / 24.0 / years
    ends = {c: sum(1 for f in multi if f.ended_by == c) / years for c in CAUSES}
    lengths = sorted(f.hours / 24.0 for f in multi)
    per_year = {}
    for f in multi:
        per_year[f.year] = per_year.get(f.year, 0.0) + f.hours / 24.0
    return {
        "years": years,
        "flights": len(flights) / years,
        "days_up": sum(f.hours for f in flights) / 24.0 / years,
        "multi_flights": len(multi) / years,
        "multi_days": sum(lengths) / years,
        "week_flights": sum(1 for x in lengths if x >= 7.0) / years,
        "month_flights": sum(1 for x in lengths if x >= 30.0) / years,
        "median_days": lengths[len(lengths) // 2] if lengths else 0.0,
        "longest_days": lengths[-1] if lengths else 0.0,
        "multi_days_by_month": by_month,
        "ended_by": ends,
        "best_year": max(per_year.values(), default=0.0),
        "worst_year": min((per_year.get(y, 0.0) for y in {f.year for f in flights}), default=0.0),
    }


def clear_day_sun_ratio(w: Weather) -> float:
    """Recorded sunlight on the clearest June days over this project's clear-sky model: a check
    that the two agree before the recorded sun replaces the modelled one."""
    totals = {}
    for i in range(len(w)):
        y, d, m = local_day(w, i)
        if m == 6:
            totals[(y, d)] = totals.get((y, d), 0.0) + w.sun_w_m2[i]
    best = sorted(totals.values())[-len(totals) // 10:]
    dec = Q.declination_deg(D.MIDSUMMER)
    model = sum(P.clear_sky_w_m2(P.sun_elevation_rad(w.site.latitude, dec, (k + 0.5) / 4.0)) / 4.0
                for k in range(96))
    return sum(best) / len(best) / model


ENERGY_ONLY = Rules(gust_ms=1e9, wind_ms=1e9, rain_mm_h=1e9, wet_report_grounds=False, lead_h=0,
                    launch_wind_ms=1e9, launch_gust_ms=1e9, launch_clear_h=0)


def hazards_off(w: Weather) -> Weather:
    """The same record with no thunderstorms, for the sun-and-wind-only count."""
    return replace(w, thunder=[False] * len(w))


def gust_days(w: Weather, limit_ms: float, source: str = "gust_ms") -> float:
    """Days a year with a gust at or over a limit, from one source or the larger of both."""
    v = getattr(w, source)
    return len({local_day(w, i)[:2] for i in range(len(w)) if v[i] >= limit_ms}) / (len(w) / 8766.0)


def thunder_days(w: Weather) -> float:
    return len({local_day(w, i)[:2] for i in range(len(w)) if w.thunder[i]}) / (len(w) / 8766.0)


def variants() -> dict:
    return {
        "Base rules": BASE,
        "Gust limit 8 m/s (stricter)": replace(BASE, gust_ms=8.0),
        "Gust limit 15 m/s (wing reaches 4 g at cruise)": replace(BASE, gust_ms=15.0),
        "Light rain allowed (under 1 mm an hour)": replace(BASE, rain_mm_h=1.0, wet_report_grounds=False),
        "On the ground 6 hours ahead, not 3": replace(BASE, lead_h=6),
        "Launch in up to 8 m/s wind": replace(BASE, launch_wind_ms=8.0, launch_gust_ms=11.0),
        "Launch with only 12 clear hours ahead": replace(BASE, launch_clear_h=12),
        "Sunlight 5 % weaker than recorded": replace(BASE, sun_factor=0.95),
        "Wind at flight height 30 % stronger than recorded": replace(BASE, wind_factor=1.3),
    }
