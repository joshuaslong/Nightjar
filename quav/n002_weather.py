"""N-002 against height, wind and rough air: how high it can stay, what a climb costs, how far
it can run from weather, and what gusts do to it.

Everything is quav.n002's aircraft moved to thinner air by one rule: at the same lift
coefficient the drag is unchanged and the true airspeed, and so the propulsion power, rise as
one over the square root of the density ratio. Not counted: the loss of section and propeller
performance at lower Reynolds number (which makes these ceilings optimistic), the slightly
stronger sun and cooler cells at height (pessimistic), and the cold battery. Model output;
nothing has been built or measured. Run `python -m quav.n002_weather` for the tables.
"""
import math

from . import n002 as M
from . import perpetual as Q
from . import perpetual_data as D
from .sizing import G, RHO

FT = 3.28084
RESERVE = 0.10                 # share of the new battery left at dawn, as the N-002 report
CLIMB_EFFICIENCY = Q.CLIMB_EFFICIENCY      # battery to height; assumed, as the study
FIELD_M = 1200.0               # typical ground height along the south-west border; assumed
LIFT_SLOPE_2D = 2.0 * math.pi


def density_ratio(h_m: float) -> float:
    """Standard atmosphere, air density over sea-level density."""
    if h_m <= 11000.0:
        return (1.0 - 0.0065 * h_m / 288.15) ** 4.2559
    return 0.2971 * math.exp(-(h_m - 11000.0) / 6341.6)


def at_height(h_m: float, day: int = D.MIDSUMMER, aged: bool = False, latitude: float = D.LATITUDE) -> dict:
    """Cruise and the day and night balance with the whole day spent at h_m."""
    a = M.concept().aircraft
    k = 1.0 / math.sqrt(density_ratio(h_m))
    r = Q.day_night(a, Q.Conditions(latitude, day, extra_power=M.REAL_POWER * k, **(D.AGED if aged else {})))
    return {"h_m": h_m, "true_ms": a.cruise_ms * k, "load_w": a.propulsion_w * M.REAL_POWER * k + a.hotel_w,
            "reserve": r.dawn_reserve, "recharge": r.recharge,
            "stays_up": r.continuous and r.dawn_reserve >= RESERVE}


def sustained_ceiling_m(day: int = D.MIDSUMMER, aged: bool = False, latitude: float = D.LATITUDE) -> float:
    """Greatest height it can hold day after day under a clear sky; 0 if not even sea level."""
    lo, hi = 0.0, 20000.0
    if not at_height(lo, day, aged, latitude)["stays_up"]:
        return 0.0
    while hi - lo > 10.0:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if at_height(mid, day, aged, latitude)["stays_up"] else (lo, mid)
    return lo


def climb(h_from_m: float, h_to_m: float) -> dict:
    """Battery energy and time to climb at full power, and the glide that pays some of it back."""
    c = M.concept()
    a = c.aircraft
    lift_wh = a.mass_kg * G * (h_to_m - h_from_m) / 3600.0
    # full power is sized for CLIMB_MS at sea level; at the same torque the rate rises with true airspeed
    rate = M.CLIMB_MS / math.sqrt(density_ratio(0.5 * (h_from_m + h_to_m)))
    hours = (h_to_m - h_from_m) / rate / 3600.0
    sink = a.sink_ms / math.sqrt(density_ratio(0.5 * (h_from_m + h_to_m)))
    glide_h = (h_to_m - h_from_m) / sink / 3600.0
    return {"wh": lift_wh / CLIMB_EFFICIENCY, "share_of_battery": lift_wh / CLIMB_EFFICIENCY / a.battery_wh,
            "minutes": hours * 60.0, "glide_h": glide_h,
            "glide_saves_wh": a.propulsion_w * M.REAL_POWER * glide_h}


def run(v_ms: float, headwind_ms: float, charge: float = 1.0) -> dict:
    """Flying away on the battery alone at an airspeed, into a headwind, at low level."""
    r = M.at_speed(M.concept(), v_ms)
    hours = r["battery_h"] * charge
    ground = v_ms - headwind_ms
    return {"v": v_ms, "load_w": r["load_w"], "hours": hours, "ground_ms": ground,
            "km": max(0.0, ground) * hours * 3.6, "km_per_h": max(0.0, ground) * 3.6}


def gusts(v_ms: float | None = None) -> dict:
    """Textbook gust response: the load from an up-gust, and the gust that stalls the wing.
    Pratt's alleviation factor for a gust that builds over a distance; `sharp` is no alleviation."""
    c = M.concept()
    a, d = c.aircraft, c.design
    v = v_ms or a.cruise_ms
    slope = LIFT_SLOPE_2D * d.aspect_ratio / (d.aspect_ratio + 2.0)
    loading = a.mass_kg * G / a.wing_area_m2
    chord = a.wing_area_m2 / a.span_m
    mu = 2.0 * loading / (RHO * chord * slope * G)
    kg = 0.88 * mu / (5.3 + mu)
    g_per_ms = RHO * v * slope / (2.0 * loading)           # extra g per m/s of sharp-edged gust
    cl = loading / (0.5 * RHO * v * v)
    stall_sharp = (Q.CL_MAX - cl) / slope * v
    return {"v": v, "wing_loading": loading, "alleviation": kg, "cl": cl,
            "gust_to_limit_ms": (M.LIMIT_G - 1.0) / (g_per_ms * kg),
            "gust_to_limit_sharp_ms": (M.LIMIT_G - 1.0) / g_per_ms,
            "gust_to_stall_ms": stall_sharp / kg, "gust_to_stall_sharp_ms": stall_sharp}


def main():
    a = M.concept().aircraft
    print("| Height | Air density | True airspeed | Draw | Dawn charge 21 Jun, new | aged | 1 Sep, new | aged |")
    print("|---|---|---|---|---|---|---|---|")
    for h in (0, 1200, 3000, 5000, 8000, 12000, 15000, 18000):
        r = [at_height(h, day, aged) for day in (D.MIDSUMMER, 244) for aged in (False, True)]
        cells = " | ".join(f"{x['reserve']:.0%}" if x["reserve"] > 0 and x["recharge"] >= 1 else "comes down" for x in r)
        print(f"| {h / 1000:.1f} km ({h * FT / 1000:.0f},000 ft) | {density_ratio(h):.0%} | {r[0]['true_ms']:.0f} m/s | "
              f"{r[0]['load_w']:.0f} W | {cells} |")
    print()
    for day, name in ((D.MIDSUMMER, "21 June"), (244, "1 September")):
        for aged in (False, True):
            h = sustained_ceiling_m(day, aged)
            print(f"ceiling {name} {'aged' if aged else 'new'}: {h:.0f} m ({h * FT:.0f} ft)")
    print()
    for lo, hi in ((0, 3000), (0, 8000), (0, 15000)):
        k = climb(lo, hi)
        print(f"climb {lo}-{hi} m: {k['wh']:.0f} Wh ({k['share_of_battery']:.0%}), {k['minutes']:.0f} min, "
              f"glide back {k['glide_h']:.1f} h saving {k['glide_saves_wh']:.0f} Wh")
    print()
    print("| Airspeed | Draw | Hours on a full battery | Still air | 10 m/s headwind | 15 m/s headwind |")
    print("|---|---|---|---|---|---|")
    for v in (9, 12, 15, 18, 20):
        r = [run(v, w) for w in (0, 10, 15)]
        print(f"| {v} m/s | {r[0]['load_w']:.0f} W | {r[0]['hours']:.0f} | " + " | ".join(
            f"{x['km_per_h']:.0f} km/h, {x['km']:.0f} km" if x["ground_ms"] > 0 else "goes backwards" for x in r) + " |")
    print()
    for v in (a.cruise_ms, 12.0, 15.0):
        g = gusts(v)
        print(f"gusts at {v:.1f} m/s: CL {g['cl']:.2f}, alleviation {g['alleviation']:.2f}, "
              f"stall {g['gust_to_stall_sharp_ms']:.1f} sharp / {g['gust_to_stall_ms']:.1f} m/s, "
              f"{M.LIMIT_G:.0f} g {g['gust_to_limit_sharp_ms']:.1f} sharp / {g['gust_to_limit_ms']:.1f} m/s")


if __name__ == "__main__":
    main()
