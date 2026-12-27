"""Every number in the multi-day solar study, worked out once: quav.perpetual_report prints them."""
from dataclasses import replace
from functools import lru_cache

from . import perpetual as Q

C = Q.Conditions
LATITUDE = 32.0                 # US south-west border, as the patrol study
MIDSUMMER, EQUINOX = 172, 266   # 21 June, 23 September
REAL_POWER = 1.15               # AtlantikSolar measured 44 W at night; this model says 39 W
AGED = {"battery_health": 0.80, "cell_health": 0.95}

BARE = Q.Requirement("On paper: clear midsummer day, nothing left at dawn",
                     (C(LATITUDE, MIDSUMMER, extra_power=REAL_POWER),), 0.0, 1.0)
USEFUL = Q.Requirement("Useful margin: a quarter of the battery left at dawn, sun 1.5 times the night's draw",
                       (C(LATITUDE, MIDSUMMER, extra_power=REAL_POWER),), 0.25, 1.5)
COMFORT = Q.Requirement("Comfortable: equinox with an aged battery, and a hazy midsummer day",
                        (C(LATITUDE, MIDSUMMER, extra_power=REAL_POWER, clearness=0.7),
                         C(LATITUDE, EQUINOX, extra_power=REAL_POWER, **AGED)), 0.15, 1.2)
REQUIREMENTS = {"paper": BARE, "useful": USEFUL, "comfortable": COMFORT}

PAYLOADS = {"1 kg camera": (1.0, 15.0, 0.10),       # as the patrol study's 1 kg case
            "0.3 kg camera": (0.3, 5.0, 0.05),      # fixed or small gimballed camera; assumed
            "no payload": (0.0, 0.0, 0.0)}
TECH = {"silicon cells, ordinary lithium-ion": (Q.SILICON, Q.LI_ION),
        "silicon cells, silicon-anode battery": (Q.SILICON, Q.SILICON_ANODE),
        "gallium arsenide cells, silicon-anode battery": (Q.GALLIUM, Q.SILICON_ANODE)}
SPANS = tuple(3.0 + 0.25 * i for i in range(49))


def concept(payload: str, tech: str, **changes) -> Q.Concept:
    kg, w, dia = PAYLOADS[payload]
    cells, battery = TECH[tech]
    return replace(Q.Concept(payload, kg, w, dia, 5.0, 16.0, 3.0, cells=cells, battery=battery),
                   **changes)


@lru_cache(maxsize=None)
def sized(payload: str, requirement: str, tech: str):
    return Q.smallest(concept(payload, tech), REQUIREMENTS[requirement], spans=SPANS)


@lru_cache(maxsize=None)
def ladder():
    """From AtlantikSolar to the patrol study's overnight case, one assumption at a time.
    Each rung is the lightest aircraft that just lasts a clear night with nothing spare."""
    base = replace(Q.atlantiksolar().concept, name="ladder")
    rungs, c = [], base
    cond = C(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY)

    def add(label):
        a = Q.smallest(c, Q.Requirement(label, (cond,), 0.0, 1.0), spans=SPANS)
        rungs.append((label, a))

    add("AtlantikSolar's own case: no payload, 47.6 N in mid-July, built as a research aircraft")
    cond = C(LATITUDE, MIDSUMMER)
    add("Move it to 32 N at midsummer, where the night is longer")
    cond = replace(cond, extra_power=REAL_POWER)
    add("Draw 15 % more power than still-air theory, as it did in flight")
    c = replace(c, structure_factor=Q.STRUCTURE_FACTOR_PRODUCT, battery=Q.LI_ION, coverage=0.80)
    add("Build the structure 30 % heavier, as a product that is handled and repaired")
    c = replace(c, payload_kg=1.0, payload_w=15.0, turret_dia_m=0.10, avionics_w=Q.AVIONICS_W,
                avionics_kg=Q.AVIONICS_KG)
    add("Carry the 1 kg camera and its 15 W, day and night")
    c = replace(c, coverage=P_COVERAGE)
    add("Cover 65 % of the wing with cells instead of 80 %")
    cond = replace(cond, battery_health=0.85)
    add("Use only 85 % of the battery")
    c = replace(c, speed_over_stall=1.3)
    add("Cruise at 1.3 times stall speed instead of 1.16")
    return rungs


P_COVERAGE = 0.65


# --- The two aircraft carried through the rest of the study --------------------------------
MAIN_TECH = "silicon cells, silicon-anode battery"


def small():
    return sized("1 kg camera", "useful", MAIN_TECH)


def comfortable():
    return sized("1 kg camera", "comfortable", MAIN_TECH)


def clear(day=MIDSUMMER, latitude=LATITUDE, **kw) -> Q.Conditions:
    return C(latitude, day, extra_power=REAL_POWER, **kw)


def window(a, latitude: float, reserve: float = 0.10, **kw):
    """First and last day of the year it stays up under a clear sky with a tenth of the
    battery left at dawn, and the number of such days."""
    good = [d for d in range(1, 366) if Q.stays_up(a, clear(d, latitude, **kw), reserve)]
    if not good:
        return None
    if len(good) == 365:
        return (1, 365, 365)
    # the window is centred on midsummer; walk out from it
    lo = hi = MIDSUMMER
    if MIDSUMMER not in good:
        return (good[0], good[-1], len(good))      # low latitudes: best away from midsummer
    while lo - 1 in good:
        lo -= 1
    while hi + 1 in good:
        hi += 1
    return (lo, hi, len(good))


def reserve_map(a, latitudes, days, **kw):
    """Dawn reserve (share of a new battery) on a grid; None where it does not stay up."""
    out = []
    for lat in latitudes:
        row = []
        for d in days:
            r = Q.day_night(a, clear(d, lat, **kw), step_h=0.1)
            row.append(r.dawn_reserve if r.continuous else None)
        out.append(row)
    return out


def min_clearness(a, day=MIDSUMMER, latitude=LATITUDE, **kw) -> float:
    """Least share of clear-sky sunlight, every day, that still pays the night back."""
    lo, hi = 0.05, 1.0
    if not Q.stays_up(a, clear(day, latitude, **kw)):
        return float("nan")
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        if Q.stays_up(a, clear(day, latitude, clearness=mid, **kw)):
            hi = mid
        else:
            lo = mid
    return hi


def dull_days(a, clearness: float, day=MIDSUMMER, latitude=LATITUDE, limit: int = 10, **kw):
    """Whole dull days in a row it flies through, starting full at noon on a clear day,
    and the hours flown in all if it comes down."""
    for n in range(limit + 1):
        run = [clear(day, latitude, **kw)] + [clear(day, latitude, clearness=clearness, **kw)] * n \
              + [clear(day, latitude, **kw)]
        h = Q.survive_h(a, run)
        if h < 24.0 * len(run) - 1e-6:
            return n - 1, h
    return limit, float("inf")


def wind_row(a, v_ms: float, day=MIDSUMMER, latitude=LATITUDE):
    """Flying at v instead of the slow cruise: draw, hours on the battery alone, and
    whether a clear day still pays for a night flown at that speed throughout."""
    prop = Q.level_power_w(a.concept, a.mass_kg, v_ms)
    ratio = prop / a.propulsion_w
    load = prop * REAL_POWER + a.hotel_w
    r = Q.day_night(a, C(latitude, day, extra_power=REAL_POWER * ratio))
    return {"v": v_ms, "load_w": load, "battery_h": a.battery_wh / load,
            "continuous": r.continuous, "reserve": r.dawn_reserve}


def height_row(a, height_m: float, day=MIDSUMMER, latitude=LATITUDE):
    base = Q.day_night(a, clear(day, latitude))
    r = Q.day_night(a, clear(day, latitude, height_stored_m=height_m))
    return {"height_m": height_m, "glide_min": r.glide_h * 60.0,
            "reserve": r.dawn_reserve, "gain": r.dawn_reserve - base.dawn_reserve,
            "battery_kg_equal": (r.dawn_reserve - base.dawn_reserve) * a.concept.battery_kg}
