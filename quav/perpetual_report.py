"""Multi-day solar aircraft study: python -m quav.perpetual_report [outdir]

The sizing searches take about 12 minutes in all."""
import datetime
import math
import pathlib
import sys

from . import patrol as P
from . import perpetual as Q
from . import perpetual_data as D

LB = P.LB_PER_KG
FT = P.FT_PER_M
PART_108_SPAN_FT = 25.0          # as proposed, per a secondary tracker; not checked at source


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _date(day: int) -> str:
    d = datetime.date(2027, 1, 1) + datetime.timedelta(days=day - 1)
    return f"{d.day} {d.strftime('%b')}"


def _kg(kg: float) -> str:
    return f"{kg:.1f} kg ({kg * LB:.0f} lb)"


def _m(m: float) -> str:
    return f"{m:.1f} m ({m * FT:.0f} ft)"


def _night_h(latitude: float, day: int) -> float:
    return 2.0 * P.sunrise_hour(latitude, Q.declination_deg(day))


def check_table() -> str:
    a = Q.atlantiksolar()
    r = Q.day_night(a, Q.Conditions(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY))
    rows = [("All-up weight (kg)", f"{a.mass_kg:.2f}", f"{Q.AS_MASS_KG:.2f}"),
            ("Structure (kg)", f"{a.masses['structure']:.2f}", f"{Q.AS_STRUCTURE_KG:.2f} (calibrated to this)"),
            ("Stall speed (m/s)", f"{a.stall_ms:.1f}", "7.4"),
            ("Power in level flight at night (W)", f"{a.load_w:.0f}", "35 to 46, mean 44"),
            ("Lowest battery charge at dawn", f"{r.dawn_reserve:.0%}",
             f"{Q.AS_MIN_CHARGE[0]:.0%} to {Q.AS_MIN_CHARGE[1]:.0%}"),
            ("Battery full again (solar time)", f"{r.full_at_solar_hour:.1f} h",
             f"{Q.AS_FULL_AT_SOLAR_HOUR:.1f} h")]
    return _table(["AtlantikSolar, mid-July at 47.6 N", "This model", "Reported"], rows)


def ladder_table() -> str:
    rows = []
    for label, a in D.ladder():
        rows.append((label, f"{a.mass_kg:.1f}", f"{a.span_m:.1f}", f"{a.load_w:.0f}",
                     f"{a.masses['battery'] / a.mass_kg:.0%}"))
    return _table(["Assumption added (each row keeps the ones above)", "Lightest aircraft (kg)",
                   "Span (m)", "Draw (W)", "Battery share"], rows)


def size_table() -> str:
    rows = []
    for payload in D.PAYLOADS:
        for req, label in (("paper", "On paper"), ("useful", "Useful margin"),
                           ("comfortable", "Comfortable")):
            cells = []
            for tech in D.TECH:
                a = D.sized(payload, req, tech)
                cells.append("does not close" if a is None else
                             f"{a.mass_kg:.1f} kg, {a.span_m:.1f} m")
            rows.append((payload, label, *cells))
    return _table(["Payload", "Requirement", *[t[0].upper() + t[1:] for t in D.TECH]], rows)


def aircraft_table(pairs) -> str:
    header = ["", *[name for name, _ in pairs]]
    def row(label, fn):
        return (label, *[fn(a) for _, a in pairs])
    day = lambda a: Q.day_night(a, D.clear())
    rows = [
        row("All-up weight", lambda a: _kg(a.mass_kg)),
        row("Span", lambda a: _m(a.span_m)),
        row("Wing area (m2) and aspect ratio",
            lambda a: f"{a.wing_area_m2:.2f}, {a.concept.aspect_ratio:.0f}"),
        row("Mean chord (m)", lambda a: f"{a.wing_area_m2 / a.span_m:.2f}"),
        row("Stall and cruise (m/s)", lambda a: f"{a.stall_ms:.1f} and {a.cruise_ms:.1f} ({a.cruise_ms / 0.5144:.0f} kt)"),
        row("Battery", lambda a: f"{a.masses['battery']:.1f} kg, {a.battery_wh:.0f} Wh, {a.masses['battery'] / a.mass_kg:.0%} of weight"),
        row("Structure", lambda a: f"{a.masses['structure']:.1f} kg, {a.masses['structure'] / a.mass_kg:.0%} of weight"),
        row("Solar cells", lambda a: f"{a.solar_area_m2:.2f} m2, {a.masses['solar']:.1f} kg, {a.solar_area_m2 * a.solar_efficiency * 1000:.0f} W in full sun"),
        row("Payload, avionics, wiring, propulsion (kg)", lambda a: f"{a.masses['payload']:.1f}, {a.masses['avionics']:.1f}, {a.masses['wiring']:.1f}, {a.masses['propulsion']:.1f}"),
        row("Draw in still air, and as sized with 15 % added (W)", lambda a: f"{a.load_w:.0f} and {a.propulsion_w * D.REAL_POWER + a.hotel_w:.0f}"),
        row("Sun collected on a clear 21 June at 32 N (Wh)", lambda a: f"{day(a).solar_wh:.0f}"),
        row("Used in 24 hours (Wh)", lambda a: f"{day(a).used_wh:.0f}"),
        row("Hours a night on the battery", lambda a: f"{day(a).night_h:.1f}"),
        row("Battery left at dawn", lambda a: f"{day(a).dawn_reserve:.0%}"),
        row("Battery full again (solar time)", lambda a: f"{day(a).full_at_solar_hour:.1f} h"),
    ]
    return _table(header, rows)


def window_table(pairs) -> str:
    rows = []
    for lat, place in ((25.0, "south Florida, south Texas"), (32.0, "south-west border"),
                       (40.0, "Denver, Philadelphia"), (47.0, "Seattle, North Dakota")):
        cells = []
        for _, a in pairs:
            for kw in ({}, D.AGED):
                w = D.window(a, lat, **kw)
                cells.append("never" if w is None else "all year" if w[2] == 365 else
                             f"{_date(w[0])} to {_date(w[1])} ({w[2]} days)")
        rows.append((f"{lat:.0f} N ({place})", *cells))
    header = ["Latitude"]
    for name, _ in pairs:
        header += [f"{name}, new", f"{name}, aged"]
    return _table(header, rows)


def cloud_table(pairs) -> str:
    def dull(a, k, **kw):
        n, h = D.dull_days(a, k, **kw)
        return f"{n} ({'still flying' if math.isinf(h) else f'down after {h:.0f} h'})"
    rows = []
    for name, a in pairs:
        for label, kw in (("new", {}), ("aged", D.AGED)):
            c = D.min_clearness(a, **kw)
            rows.append((f"{name}, {label}", f"{c:.0%}",
                         dull(a, 0.5, **kw), dull(a, 0.25, **kw)))
    return _table(["Aircraft", "Least sunlight, every day, that still pays the night back",
                   "Days in a row at half sun (thin cloud) it flies through",
                   "Days in a row at a quarter sun (overcast) it flies through"], rows)


def wind_table(pairs) -> str:
    rows = []
    for name, a in pairs:
        for v in (a.cruise_ms, 12.0, 15.0, 18.0):
            w = D.wind_row(a, v)
            rows.append((name, f"{v:.0f} m/s ({v / 0.5144:.0f} kt)", f"{w['load_w']:.0f}",
                         f"{w['battery_h']:.0f}",
                         f"yes, {w['reserve']:.0%} left at dawn" if w["continuous"] else "no"))
    return _table(["Aircraft", "Airspeed held all day and night", "Draw (W)",
                   "Hours on a full battery alone", "Clear midsummer day still pays for it"], rows)


def height_table(pairs) -> str:
    rows = []
    for name, a in pairs:
        for h in (120.0, 1000.0, 3000.0):
            r = D.height_row(a, h)
            rows.append((name, f"{h:.0f} m ({h * FT:,.0f} ft)", f"{r['glide_min']:.0f}",
                         f"{r['gain']:+.1%}", f"{r['battery_kg_equal']:.2f}"))
    return _table(["Aircraft", "Height gained in the afternoon", "Minutes of motor-off glide after dusk",
                   "Change in battery left at dawn", "Same as adding this much battery (kg)"], rows)


def ageing_table(pairs) -> str:
    rows = []
    for health in (1.0, 0.9, 0.8, 0.7):
        cells = []
        for _, a in pairs:
            r = Q.day_night(a, D.clear(battery_health=health, cell_health=0.95 if health < 1 else 1.0))
            cells.append(f"{r.dawn_reserve:.0%}" if r.dawn_reserve > 0 else "comes down before dawn")
        rows.append((f"{health:.0%}", *cells))
    return _table(["Battery capacity left", *[f"{n}: charge at dawn, midsummer" for n, _ in pairs]],
                  rows)


def cost_table(pairs) -> str:
    rows = []
    for name, a in pairs:
        watts = a.solar_area_m2 * a.concept.cells.efficiency * 1000.0
        rows.append((name, f"${watts * a.concept.cells.usd_per_w:,.0f}",
                     f"${a.battery_wh / 1000 * a.concept.battery.usd_per_kwh:,.0f}",
                     f"${watts * Q.GALLIUM.usd_per_w:,.0f}"))
    return _table(["Aircraft", "Silicon cells, bare", "Silicon-anode battery",
                   "Gallium arsenide cells instead"], rows)


def plot_map(path, pairs) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    import numpy as np

    ramp = LinearSegmentedColormap.from_list(
        "blue", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
    ramp.set_bad("#efefef")
    lats = np.arange(0.0, 61.0, 2.0)
    days = np.arange(1, 366, 4)
    months = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
    fig, axes = plt.subplots(len(pairs), 2, figsize=(10.5, 3.3 * len(pairs)), sharex=True,
                             sharey=True, constrained_layout=True)
    mesh = None
    for i, (name, a) in enumerate(pairs):
        for j, (label, kw) in enumerate((("new", {}), ("aged: battery at 80 %, cells at 95 %", D.AGED))):
            grid = D.reserve_map(a, lats, days, **kw)
            z = np.array([[np.nan if v is None else 100.0 * v for v in row] for row in grid])
            ax = axes[i][j]
            mesh = ax.pcolormesh(days, lats, np.ma.masked_invalid(z), cmap=ramp, vmin=0, vmax=60,
                                 shading="nearest")
            ax.set_title(f"{name}, {label}", fontsize=10, color="#191919", loc="left")
            ax.set_xticks(months)
            ax.set_xticklabels("JFMAMJJASOND", color="#666666")
            ax.tick_params(colors="#666666", length=0)
            for s in ax.spines.values():
                s.set_visible(False)
            ax.axhline(D.LATITUDE, color="#191919", lw=0.8, ls=(0, (2, 3)))
            if j == 0:
                ax.set_ylabel("Latitude (deg N)", color="#666666")
                ax.text(4, D.LATITUDE + 1.5, "32 N", fontsize=8, color="#191919")
    bar = fig.colorbar(mesh, ax=axes, shrink=0.6, pad=0.02)
    bar.set_label("Battery left at dawn (% of a new battery)", color="#666666")
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors="#666666", length=0)
    fig.suptitle("Where and when it stays up under a clear sky (grey: it does not last the night, "
                 "or the day does not pay the night back)", fontsize=10, color="#191919", x=0.01,
                 ha="left")
    fig.savefig(path, dpi=150, facecolor="#ffffff")
    plt.close(fig)


def report() -> str:
    s, c = D.small(), D.comfortable()
    light = D.sized("0.3 kg camera", "useful", D.MAIN_TECH)
    light_c = D.sized("0.3 kg camera", "comfortable", D.MAIN_TECH)
    plain = D.sized("1 kg camera", "useful", "silicon cells, ordinary lithium-ion")
    pairs = [("Smallest", s), ("Comfortable", c)]
    three = pairs + [("Smallest, 0.3 kg camera", light)]
    ds, dc = Q.day_night(s, D.clear()), Q.day_night(c, D.clear())
    rungs = D.ladder()
    bare_none, with_camera, patrol_like = rungs[0][1], rungs[4][1], rungs[-1][1]
    before_camera = rungs[3][1]
    worth = Q.altitude_worth()
    as_night, sw_night = _night_h(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY), _night_h(D.LATITUDE, D.MIDSUMMER)
    ws, wc = D.window(s, D.LATITUDE), D.window(c, D.LATITUDE, **D.AGED)
    span_ft = c.span_m * FT
    return f"""# Multi-day solar aircraft: can a Nightjar stay up through the night?

Date: 2026-12-27. Model: `quav/perpetual.py`, numbers from `quav/perpetual_data.py`, tables
from `quav/perpetual_report.py`. Every sizing figure is model output at sea-level density.
Nothing here has been built or measured. Assumptions are marked where they are used and
listed at the end.

Scope: an unarmed civil aircraft that observes, measures or relays radio. The payload is a
camera.

## Answer

**Yes, it is feasible, as a summer aircraft, and it is worth a staged look. It is not a
year-round product at this size, and it is not new: two aircraft have already done it.**

- **Smallest that flies through the night with a useful margin, carrying the 1 kg camera:**
  {_kg(s.mass_kg)}, {_m(s.span_m)} span, {s.masses['battery']:.1f} kg of battery. It needs the
  best battery cells sold today. With ordinary lithium-ion cells the same job takes
  {_kg(plain.mass_kg)} and {_m(plain.span_m)}.
- **Comfortable size:** {_kg(c.mass_kg)}, {_m(c.span_m)} span. It still works at 32 N from
  {_date(wc[0])} to {_date(wc[1])} after its battery has aged to 80 %.
- **With a 0.3 kg camera instead:** {_kg(light.mass_kg)} and {_m(light.span_m)} for the
  smallest, {_kg(light_c.mass_kg)} and {_m(light_c.span_m)} for the comfortable one.
- **The smallest one is a demonstrator, not a product.** New, it stays up at 32 N from
  {_date(ws[0])} to {_date(ws[1])} under clear skies. Once its battery has lost a fifth of
  its capacity it has {Q.day_night(s, D.clear(**D.AGED)).dawn_reserve:.0%} left at dawn at
  midsummer, and one overcast day brings it down.
- **All of them cruise at about {s.cruise_ms:.0f} m/s ({s.cruise_ms / 0.5144:.0f} knots).**
  That is the price of flying on {s.load_w:.0f} to {c.load_w:.0f} W. In a wind stronger than
  that they go backwards.

## How the others did it

**AtlantikSolar (ETH Zurich): 81.5 hours, 14 to 17 July 2015, Rafz, Switzerland, 47.6 N.**
It is a 6.93 kg aircraft with a 5.69 m straight wing only 0.305 m wide, hand-launched. Four
things made the flight work, all from the team's paper:

1. **It needed very little power.** About 42 W in level flight, because it flew at 8.6 m/s
   on a long narrow wing.
2. **42 % of its weight was battery** (2.92 kg, 733 Wh, 251 Wh/kg) and only 22 % was
   structure (1.52 kg).
3. **88 SunPower silicon cells covered about 79 % of the wing** and gave up to 275 W, six
   times what it drew.
4. **It carried no payload**, and it flew in fine July weather at a latitude where the
   midsummer night is short ({as_night:.1f} hours of darkness on those dates).

The battery never fell below 35 % and was full again by about noon each day. The team's
own analysis says a 0.8 kg, 10 W payload would make continuous flight "barely feasible in
mid-June" at that size. (That last point is from a summary of the paper's later sections,
not text I read directly.)

**Kraus Hamdani K1000ULE: 26 hours in 2021, and a claimed 75 hours 53 minutes in 2023.**
It is 19.3 kg with a 5 m wing and carries up to 2.5 kg at 30 to 40 knots. It is a
sailplane with solar cells on the wing, lithium-ion batteries and a folding propeller. Its
distinctive trick is software that finds rising air and circles in it with the motor off,
as a glider pilot does; the company says the motor is needed about 20 % of the time in
good conditions. The 26 hour flight was under continuous thrust without soaring. The
75 hour flight, at the Pendleton test range in Oregon in late July 2023, is the company's
claim; the international record body had not confirmed it when the trade press reported
it. It launches from the roof of a moving car and lands on a skid. I found no published
battery weight, cell type or glide figures, so I cannot say how much of its endurance is
sun and how much is rising air.

**Others that have flown through several nights:**

| Aircraft | Size | Longest flight | Note |
|---|---|---|---|
| SoLong (AC Propulsion) | about 13 kg | 48 hours, 2005 | The record AtlantikSolar beat |
| Zephyr 6 and 7 (QinetiQ) | 53 kg (Zephyr 7) | 82 hours in 2008, 14 days in 2010 | Stratosphere |
| Zephyr 8 (Airbus) | 60 kg, 25 m span, 5 kg payload | 64 days, June to August 2022 | Lost in turbulence at 17 km; gallium arsenide cells, 435 Wh/kg silicon-anode cells |
| Skydweller | 236 ft span, 800 lb payload | 73 hours, 2025, with the US Navy | A converted crewed aircraft |

Every one of these is either a stratospheric aircraft, which climbs above the weather, or a
low-altitude aircraft that flew in summer.

### Checking the summary you were given

| Claim | Checked |
|---|---|
| AtlantikSolar weighed about 15 lb, the same as N-001 | Right: 6.93 kg (15.3 lb) against N-001's 6.9 kg. But it carried no camera and N-001 carries 1 kg. |
| It flew 81 hours straight in 2015 | Right: 81.5 hours. |
| The K1000ULE flies about 24 hours | Understated. 26 hours in 2021, and the company claims 75 hours 53 minutes in 2023. |
| Staying up for days would set you apart from most products | Only partly. The nearest existing product already claims three days, and is in US military service. |
| Climbing in the afternoon and gliding after dark helps | It helps a little. See "Trading height for time": 1,000 m buys {D.height_row(s, 1000.0)['glide_min']:.0f} minutes. |
| The hard parts are winter, cloud and wind | Right, and battery ageing belongs on the list. |

## How far to trust the model

{check_table()}

The model is slightly optimistic by day: the real aircraft was full again about
{Q.AS_FULL_AT_SOLAR_HOUR - Q.day_night(Q.atlantiksolar(), Q.Conditions(Q.AS_LATITUDE_DEG, Q.AS_FLIGHT_DAY)).full_at_solar_hour:.1f}
hours later than predicted, because in real air it drew 44 W at night and 54 W by day
against a still-air figure of 39 W. All sizing below therefore adds 15 % to the propulsion
power, which matches the night figure. Daytime turbulence costs more than that and is not
included.

## Why the earlier study said 17 kg and AtlantikSolar weighs 7 kg

The [solar patrol study](2026-12-27-solar-patrol-sizing.md) found that overnight flight with
a 1 kg camera needed 17.4 kg and 8.6 m. Both numbers are right for their own assumptions.
This table walks from one to the other.

{ladder_table()}

Three things explain it:

1. **AtlantikSolar was far bigger than the minimum for its own job.** The lightest aircraft
   that just lasts its night with no payload is about {bare_none.mass_kg:.0f} kg. The team
   built 6.93 kg to carry margin: 35 % left at dawn and about six hours of spare charging time.
2. **The camera is most of the difference.** Adding 1 kg and 15 W takes the lightest
   aircraft from {before_camera.mass_kg:.1f} kg to {with_camera.mass_kg:.1f} kg. The camera
   runs all night, so its 15 W and the 8 W of avionics are {(15 + 8) / with_camera.load_w:.0%}
   of everything the aircraft draws, and each kilogram of payload needs about
   {(with_camera.mass_kg - before_camera.mass_kg):.0f} kg of aircraft to carry it.
3. **The earlier study used cautious daytime assumptions.** Cells on 65 % of the wing, 85 %
   of the battery usable, and a cruise at 1.3 times stall speed bring this model to
   {patrol_like.mass_kg:.1f} kg. The rest of the gap to 17.4 kg is structure: the earlier
   study took 35 % of weight, and this one weighs the structure from AtlantikSolar's
   figures plus 30 %, which comes to {patrol_like.masses['structure'] / patrol_like.mass_kg:.0%}.

The latitude matters less than expected at midsummer: the night at 32 N is
{sw_night - as_night:.1f} hours longer than AtlantikSolar's, but the sun is higher by day.

## Sizing

Three requirements, all at 32 N on 21 June with 15 % added to propulsion power:

- **On paper:** a clear day pays back the night and the battery reaches zero at dawn.
- **Useful margin:** a quarter of the battery is left at dawn, and the day collects 1.5 times
  what the night took.
- **Comfortable:** it also stays up at the September equinox with an aged battery (80 %
  capacity, cells at 95 %) and on a midsummer day with only 70 % of clear-sky sunlight,
  with 15 % left at dawn.

{size_table()}

"Does not close" means no aircraft up to 15 m span met the requirement with a stall speed
at or below 9 m/s. Reading the table:

- **The battery matters more than the solar cells.** Going from 250 to 350 Wh/kg roughly
  halves the aircraft. Going on to gallium arsenide cells saves a further 15 to 25 %.
- **Payload sets the size almost in proportion.** The 0.3 kg camera needs about 60 % of
  the aircraft the 1 kg camera does.
- **A comfortable aircraft is about twice the smallest one.**

### The two aircraft

Both use silicon cells on 80 % of the wing and a silicon-anode battery at 350 Wh/kg.

{aircraft_table(three)}

**Wing shape.** A straight, narrow wing with an aspect ratio near 16, like AtlantikSolar's
18.7. The search tried 14 to 21 and preferred 16: narrower wings have less drag but the spar
gets heavy quickly and there is less chord to lay cells on. A constant chord of
{s.wing_area_m2 / s.span_m:.2f} to {c.wing_area_m2 / c.span_m:.2f} m takes three rows of
standard 125 mm cells with no cut cells.

**Cells.** Silicon cells of the SunPower type (23.7 % as a finished module, 0.59 kg per m2,
AtlantikSolar's measured figures) are the sensible first choice. Thin-film gallium arsenide
is lighter and about a fifth more efficient, and shrinks the aircraft 15 to 25 %, at
something like twenty times the price. The efficiency and weight I used for it
match what MicroLink Devices publishes for its solar sheets (over 30 %, 250 W per m2 at more than
700 W/kg, so about 0.36 kg per m2). The price is unverified.

**Battery.** This is the choice that decides the project. Ordinary lithium-ion cells in a
pack give about 250 Wh/kg, which AtlantikSolar already flew in 2015. Silicon-anode cells
are sold at 435 Wh/kg (the figure quoted for Zephyr's Amprius cells); I assumed 350 Wh/kg
once built into a pack, and I assumed they last fewer cycles. The maker's Q4 2026
catalogue lists a 390 Wh/kg cell at 500 cycles and a 445 Wh/kg cell at 300, so both roughly hold. An aircraft that cycles its battery every night
ages it faster than almost any other use.

## Trading height for time

{height_table(pairs)}

Height is a poor battery. One kilometre of height stores {worth['height_wh_per_kg_km']:.1f} Wh
for each kilogram of aircraft, the same as a battery weighing
{worth['battery_share_per_km']:.1%} of the aircraft. Climbing 1,000 m on spare afternoon sun
buys about {D.height_row(s, 1000.0)['glide_min']:.0f} minutes with the motor off, out of a
{ds.night_h:.0f} hour night. It is worth doing where the airspace allows, because the sun
that pays for it would otherwise be wasted once the battery is full. Under the ordinary US
400 ft ceiling it is worth six minutes.

Rising air by day is the bigger free gain, and it is what the K1000ULE is built around. It
is not modelled here. It also works against you: AtlantikSolar's 30 % higher daytime draw
was mostly sinking and rough air.

## Where and when it stays up

![Where and when it stays up](perpetual_map.png)

Dates between which each aircraft stays up under a clear sky with at least 10 % left at dawn:

{window_table(pairs)}

Further north the summer nights are shorter but the season is too. Further south the season
is longer. Nothing at this size stays up through a US winter: on 21 December at 32 N the
comfortable aircraft collects
{Q.day_night(c, D.clear(355)).solar_wh / Q.day_night(c, D.clear(355)).used_wh:.0%} of what it
uses in a day.

### Ageing

{ageing_table(pairs)}

Cells are taken at 95 % of new in every row but the first. The smallest aircraft has no
room for an aged battery. The comfortable one is sized for it.

### Cloud

{cloud_table(pairs)}

Each run starts with a full battery at noon. Thin cloud is survivable for the comfortable
aircraft; a properly overcast day is roughly one day's grace and no more. In practice the
aircraft has to be brought home ahead of a front, which means a forecast and a landing site
within reach at {s.cruise_ms:.0f} m/s.

### Wind

{wind_table(pairs)}

This is the hard limit on usefulness. To hold position against a 15 m/s (29 knot) wind the
smallest aircraft needs more power than a clear midsummer day gives it. I did not pull
wind statistics for specific sites, so I cannot say how many days a year that is, but winds
of 10 m/s and more a few hundred metres up are ordinary over open country. The sizing also
assumes sea-level air; from a field at 1,500 m the aircraft needs about 8 % more power.

## Launch and landing

- **Smallest ({s.mass_kg:.0f} kg, stall {s.stall_ms:.0f} m/s):** AtlantikSolar was thrown by hand
  at 6.9 kg. At this weight the N-001 bungee cradle is the safer assumption. The
  {s.span_m:.0f} m wing breaks into three panels.
- **Comfortable ({c.mass_kg:.0f} kg, stall {c.stall_ms:.0f} m/s):** a bungee rail or a
  car-roof launch, which is what the K1000ULE uses at 19.3 kg.
- **Landing:** on a belly skid on grass, with the propeller folded and the cells on the
  upper surface out of harm's way. A wing this light is most at risk on the ground and in
  the last metre of the landing, and a multi-day flight may have to land at night or in
  the wind it was recalled for.

## US rules that matter for a flight this long

- **Under 55 lb, so ordinary small-drone rules (Part 107) apply**, and both aircraft qualify.
  Those rules require the pilot to keep the aircraft in sight and stay at or below 400 ft.
  Night flight is allowed with anti-collision lights. A multi-day flight out of sight needs
  a waiver, granted case by case.
- **Crew, not aircraft, is the practical limit.** Someone has to be responsible for the
  aircraft for every hour of a three-day flight, in shifts.
- **The 400 ft ceiling rules out trading height for time** without a specific approval.
- **Part 108, the new rule for routine flight out of sight, is still not published** as of
  28 December 2026: the Federal Register lists no final rule. White House review finished on
  22 December. As proposed in August 2025 (section 108.805) it limits wingspan to 25 ft, weight to
  1,320 lb and speed to 87 knots, and keeps the 400 ft ceiling. The comfortable aircraft's wing is
  {span_ft:.0f} ft, so it would not qualify for routine flight out of sight unless the final rule differs.
- **The realistic place for a first multi-day flight is an FAA test site** such as
  Pendleton, where the K1000ULE flew its 75 hours.
- Thermal cameras are generally export-controlled; not checked here.

## Rough cost

My judgement, not quotes. The cell and battery prices per watt and per kWh are unverified.

{cost_table(pairs)}

- A first flying prototype of the smallest aircraft: roughly $20,000 to $40,000 in parts,
  of which the camera is the largest single item, before moulds and labour.
- Moulds for a {s.span_m:.0f} m wing: roughly $30,000 to $80,000 once.
- Gallium arsenide cells would cost more than everything else on the aircraft together.
- A battery replaced every few hundred nights is a running cost a daytime aircraft does not have.

## The hardest engineering risk

**Building the wing as light as the model assumes, and having it survive real handling and
weather.** The model's structure is {s.masses['structure'] / s.mass_kg:.0%} to
{c.masses['structure'] / c.mass_kg:.0%} of all-up weight, taken from one research aircraft
with 30 % added. N-001 is at 35 %. At 35 % the comfortable aircraft would be much heavier, and
I have not shown that it would close at all. The structure rule here is two terms fitted to a single data point and
has not been through `quav/n001_structure.py`.

Behind it, in order: battery life under nightly deep cycling; surviving wind and rough air
at 9 m/s; and bringing a fragile {c.span_m:.0f} m aircraft down safely at night.

## What would make it different

Flying through the night is not the difference: AtlantikSolar did it in 2015 and the
K1000ULE claims it now. What neither offers:

- **Small and hand-portable with a real camera.** The K1000ULE is 19 kg, car-launched and
  sold to the military. AtlantikSolar was a research aircraft with no payload on its record
  flight. A {s.mass_kg:.0f} kg aircraft that carries a 1 kg stabilised camera through a
  summer night sits between them.
- **Quiet.** A {s.load_w:.0f} W aircraft at {s.cruise_ms:.0f} m/s should be quieter than N-001.
  That is not calculated here; the noise tools already in this repository would do it.
- **A civil price.**

The honest weakness is the same for all of them: summer only, fair weather only, slow.

## Recommendation

**Pursue it as a second-stage project behind N-001, in three steps, and stop at any step
that fails.**

1. **Do not start with a multi-day aircraft. Start by measuring.** Fit cells to an N-001
   wing panel and fly a battery through simulated nightly cycles on the bench. That
   settles the two numbers this study leans on hardest, real array output and real
   battery life, for a few thousand dollars.
2. **Then build the smallest aircraft with the 0.3 kg camera** ({_kg(light.mass_kg)},
   {_m(light.span_m)}). It is close to N-001's weight, reuses its launcher and avionics, and
   one dusk-to-dusk flight at a test site proves the claim.
3. **Only then decide on the comfortable aircraft** for the 1 kg camera
   ({_kg(c.mass_kg)}, {_m(c.span_m)}), which is the one that could be a product. Sell it as
   "stays up for days from {_date(wc[0])[-3:]} to {_date(wc[1])[-3:]} in fair weather", not
   as an aircraft that never lands.

Do not pursue it if the plan depends on year-round or all-weather flight, or on carrying
more than about 1 kg. Neither closes at a size under 55 lb.

## Assumptions

- **Propulsion is 60 % efficient battery to thrust**, as elsewhere in this repository
  (AtlantikSolar measured 62 %), with 15 % added to propulsion power for real air.
- **Cruise at {Q.SPEED_OVER_STALL} times stall speed**, AtlantikSolar's ratio. This is a
  thin margin and suits calm air. The rest of the repository uses 1.3.
- **Maximum lift coefficient 1.2**, stall speed no higher than 9 m/s.
- **Structure:** {Q.SHELL_KG_PER_M2} kg per m2 of wing for skins, tail and pod, plus a spar that
  scales with weight times span squared over chord, fitted to AtlantikSolar's 1.52 kg and
  multiplied by {Q.STRUCTURE_FACTOR_PRODUCT}. The 60/40 split and the 1.3 are my assumptions.
- **Avionics {Q.AVIONICS_KG} kg and {Q.AVIONICS_W:.0f} W, wiring {Q.WIRING_KG_PER_M_SPAN} kg per metre
  of span, propulsion {Q.PROPULSION_KG_PER_KG:.0%} of weight**, from AtlantikSolar's weight table.
- **Camera: 1 kg and 15 W, or 0.3 kg and 5 W**, running day and night. Makers do not
  publish power draw.
- **Sunlight:** clear sky at sea level on a level wing, the same formula as the patrol
  study. Cells deliver {Q.SOLAR_CHAIN:.0%} of their rated efficiency at the battery; charging
  is {Q.CHARGE_EFFICIENCY:.0%} efficient.
- **The whole battery is usable when new.** Margin is carried as charge left at dawn.
  Cold nights, which reduce capacity, are not modelled.
- **Not modelled:** rising and sinking air, wind, turns, the weight of a parachute or
  landing gear, temperature, altitude above sea level.

## Sources

- AtlantikSolar: Oettershagen et al., "Design of small hand-launched solar-powered UAVs:
  From concept study to a multi-day world endurance record flight", Journal of Field Robotics,
  https://www.doc.ic.ac.uk/~sleutene/publications/JFR_81hFlight_paper_final-1.pdf and
  https://robohub.org/solar-powered-flight-for-81-hours-a-new-endurance-world-record
- K1000ULE: https://www.airforce-technology.com/projects/k1000ule-unmanned-aerial-system-us/ ,
  https://designation-systems.net/dusrm/app4/k1000ule.html ,
  https://www.defenseone.com/technology/2021/07/bird-mimicking-electric-drone-hits-new-endurance-record/183906/
  and https://flightglobal.com/military-uavs/solar-uav-breaks-endurance-record-with-three-day-flight/154446.article
- Zephyr: https://www.wikiwand.com/en/articles/Airbus_Zephyr
- Skydweller: https://www.usff.navy.mil/Press-Room/News-Stories/Article/4354688/navy-demonstrates-multi-day-solar-uas-flight/
  and https://electrek.co/2025/08/14/massive-skydweller-solar-drone-flies-for-days-on-end-without-recharging/
- Amprius cells: "over 435 Wh/kg" in https://amprius.com/corporate-announcements/amprius-silicon-nanowire-lithium-ion-batteries-power-airbus-zephyr-s-haps-solar-aircraft
  and the Q4 2026 catalogue, https://amprius.com/documents/Amprius_Product_Catalog.pdf
- Gallium arsenide solar sheets, MicroLink Devices: https://mldevices.com/photovoltaics-2/
- Part 108 as proposed, Federal Register, 7 August 2025, section 108.805:
  https://www.federalregister.gov/documents/2025/08/07/2025-14992/normalizing-unmanned-aircraft-systems-beyond-visual-line-of-sight-operations
- Part 108 review finished, AVweb, 24 December 2026: https://avweb.com/aviation-news/part-108-clears-white-house-review/
- Part 108 status (secondary trackers, read 27 December 2026):
  https://dronebundle.com/blog/part-108 , https://thedronegeek.com/2026/12/23/faa-part-108-bvlos-rule-update/
  and https://www.flyusi.org/guides/get-108-ready
"""


def write(outdir: str = "out/perpetual") -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    plot_map(out / "perpetual_map.png", [("Smallest", D.small()), ("Comfortable", D.comfortable())])
    path = out / "perpetual_report.md"
    path.write_text(report())
    return path


if __name__ == "__main__":
    print(write(*sys.argv[1:2]))
