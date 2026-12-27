"""Solar patrol sizing report: python -m quav.patrol_report [outdir]"""
import pathlib
import sys
from dataclasses import replace

from . import patrol as P
from .sizing import STRUCTURE_FRACTION

DETAIL = ("1 kg", "2 kg", "5 kg")
TRADE_FRACTIONS = (0.15, 0.25, 0.35, 0.45)
HEIGHTS_M = (120.0, 300.0)

SENSORS = {
    "1 kg": "Trillium HD40-LVV, 0.75 kg, 102 mm ball: two daylight cameras and an uncooled "
            "thermal camera. NextVision Raptor 360, 0.64 kg: 40x daylight zoom and a 1280x720 "
            "uncooled thermal camera. A Trillium HD25 (0.35 kg) leaves room to spare.",
    "2 kg": "Trillium HD45 (1.35 kg, continuous-zoom thermal) or HD59 (1.55 to 2.0 kg, 147 mm "
            "ball). The HD59 can carry a cooled mid-wave thermal camera, which sees much "
            "further at night than the uncooled cameras in the 1 kg class.",
    "5 kg": "Trillium HD80, 4.3 to 5.35 kg, 191 mm ball: 192x daylight zoom, cooled mid-wave "
            "thermal with 28x to 40x zoom, optional short-wave infrared.",
    "12 kg": "Trillium HD95 (7.6 kg) or L3Harris WESCAM MX-8 (under 6.8 kg) with room for a "
             "second sensor such as a small radar. The WESCAM MX-10 is 17.3 kg and does not fit.",
}
COST = {
    "1 kg": "Low. Hobby-scale composite airframe, off-the-shelf motor and autopilot. The camera "
            "is likely the most expensive part.",
    "2 kg": "Low to medium. A 4.5 m wing needs moulds and a two- or three-piece spar, but is "
            "still a two-person hand or bungee launch.",
    "5 kg": "Medium to high. Catapult or runway, a 6 m wing, and a cooled camera that costs "
            "far more than the airframe.",
    "12 kg": "High. Over the 55 lb limit, so every flight needs a special FAA approval; "
             "trailer, ground crew, runway.",
}


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _hours(day: P.Day) -> str:
    return "continuous" if day.continuous else f"{day.endurance_h:.1f}"


def sized() -> dict:
    return {name: P.size(spec) for name, spec in P.SPECS.items()}


def size_table(aircraft: dict) -> str:
    rows = []
    for name, a in aircraft.items():
        rows.append((name + (" (reference)" if name not in DETAIL else ""),
                     f"{a.mass_kg:.1f} kg ({a.mass_kg * P.LB_PER_KG:.0f} lb)",
                     f"{a.span_m:.1f} m ({a.span_m * P.FT_PER_M:.0f} ft)",
                     f"{a.wing_area_m2:.2f}", f"{a.spec.stall_ms:.0f}",
                     f"{a.cruise_ms:.0f} m/s ({a.cruise_ms / 0.5144:.0f} kt)",
                     f"{a.propulsion_w:.0f}", f"{a.load_w:.0f}", f"{a.battery_wh:.0f}"))
    return _table(["Payload", "All-up weight", "Span", "Wing area (m2)", "Stall (m/s)", "Cruise",
                   "Propulsion (W)", "Total draw (W)", "Battery (Wh)"], rows)


def solar_table(aircraft: dict) -> str:
    rows = []
    for name, a in aircraft.items():
        bare = P.size(replace(a.spec, solar=False))
        days = {s: P.best_day(a, s) for s in P.SEASONS}
        summer = days["midsummer"]
        rows.append((name, f"{summer.peak_w:.0f}", f"{summer.peak_w / a.load_w:.0%}",
                     f"{summer.sun_covers_load_h:.1f}", f"{bare.battery_hours:.1f}",
                     f"{a.battery_hours:.1f}", _hours(summer), _hours(days["equinox"]),
                     _hours(days["midwinter"])))
    return _table(["Payload", "Solar at midsummer noon (W)", "Share of total draw",
                   "Hours a day the sun carries everything", "No cells fitted: endurance (h)",
                   "Cells fitted, flown in the dark (h)", "Midsummer day (h)", "Equinox (h)",
                   "Midwinter (h)"], rows)


def noise_table(aircraft: dict) -> str:
    rows = []
    for name, a in aircraft.items():
        cells = [name, f"{a.design.prop_dia_m:.2f}"]
        for h in HEIGHTS_M:
            n = P.ground_noise(a, h)
            if h == HEIGHTS_M[0]:
                cells.append(f"{n['rpm']:.0f}")
            cells += [f"{n['prop_dba']:.0f}", f"{n['airframe_db']:.0f}"]
        cells.append(f"{200.0 / a.glide_sink_ms / 60.0:.1f}")
        rows.append(cells)
    head = ["Payload", "Propeller (m)", "Cruise rpm"]
    for h in HEIGHTS_M:
        head += [f"Propeller at {h:.0f} m (dBA)", f"Gliding at {h:.0f} m (dB)"]
    return _table(head + ["Silent glide per 200 m of height (min)"], rows)


def trade_rows(name: str) -> list[tuple]:
    rows = []
    for f in TRADE_FRACTIONS:
        a = P.size(replace(P.SPECS[name], battery_fraction=f))
        rows.append((name, f"{f:.0%}", f"{a.mass_kg:.1f} kg ({a.mass_kg * P.LB_PER_KG:.0f} lb)",
                     f"{a.span_m:.1f}", f"{a.load_w:.0f}", f"{a.battery_hours:.1f}",
                     _hours(P.best_day(a, "midsummer")), _hours(P.best_day(a, "midwinter"))))
    return rows


def trade_table() -> str:
    rows = [r for name in DETAIL for r in trade_rows(name)]
    return _table(["Payload", "Battery share of weight", "All-up weight", "Span (m)",
                   "Total draw (W)", "Battery alone (h)", "Midsummer day (h)", "Midwinter day (h)"],
                  rows)


OVERNIGHT_CASES = [
    ("1 kg, as sized above", P.SPECS["1 kg"]),
    ("1 kg, half the weight in 400 Wh/kg cells", replace(P.SPECS["1 kg"], battery_fraction=0.50,
                                                        battery_wh_per_kg=400.0)),
    ("1 kg, slow wing: stall 7.5 m/s, 45 % battery", replace(
        P.SPECS["1 kg"], stall_ms=7.5, aspect_ratio=18.0, battery_fraction=0.45)),
    ("2 kg, slow wing: stall 7.5 m/s, 45 % battery, 350 Wh/kg", replace(
        P.SPECS["2 kg"], stall_ms=7.5, aspect_ratio=18.0, battery_fraction=0.45,
        battery_wh_per_kg=350.0)),
]


def overnight_table() -> str:
    rows = []
    for label, spec in OVERNIGHT_CASES:
        a = P.size(spec)
        summer, equinox = P.best_day(a, "midsummer"), P.best_day(a, "equinox")
        rows.append((label, f"{a.mass_kg:.1f}", f"{a.span_m:.1f}", f"{a.cruise_ms:.0f}",
                     f"{summer.daily_wh:.0f}", f"{24 * a.load_w:.0f}", _hours(summer),
                     _hours(equinox)))
    return _table(["Case", "Weight (kg)", "Span (m)", "Cruise (m/s)",
                   "Sun collected, midsummer day (Wh)", "Used in 24 h (Wh)", "Midsummer (h)",
                   "Equinox (h)"], rows)


def plot_trade(path: pathlib.Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 5.0))
    fractions = [0.15 + 0.025 * i for i in range(13)]
    for name, colour in zip(DETAIL, ("#1b6ca8", "#c8553d", "#5b8c3a")):
        aircraft = [P.size(replace(P.SPECS[name], battery_fraction=f)) for f in fractions]
        mass = [a.mass_kg for a in aircraft]
        ax.plot(mass, [P.best_day(a, "midsummer").endurance_h for a in aircraft], color=colour,
                label=f"{name} payload, midsummer day")
        ax.plot(mass, [a.battery_hours for a in aircraft], color=colour, linestyle="--",
                label=f"{name} payload, battery alone")
    ax.axvline(P.PART_107_LIMIT_KG, color="0.4", linewidth=0.8)
    ax.text(P.PART_107_LIMIT_KG, 1.0, " 55 lb limit", color="0.3", fontsize=8)
    ax.set_xlabel("All-up weight (kg), growing as the battery share rises from 15 % to 45 %")
    ax.set_ylabel("Endurance (hours)")
    ax.set_title("More battery buys hours, but each hour costs more weight than the last")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def report() -> str:
    ac = sized()
    one, two, five, twelve = (ac[k] for k in ("1 kg", "2 kg", "5 kg", "12 kg"))
    light = P.size(replace(P.SPECS["1 kg"], battery_fraction=0.25))
    light_summer, light_winter = P.best_day(light, "midsummer"), P.best_day(light, "midwinter")
    one_summer, two_summer = P.best_day(one, "midsummer"), P.best_day(two, "midsummer")
    five_summer = P.best_day(five, "midsummer")
    nj = P.nj1_solar()
    nja, njs, njw = nj["aircraft"], nj["days"]["midsummer"], nj["days"]["midwinter"]
    base = nj["base"]
    check = P.atlantiksolar_check()
    heavy = P.size(replace(P.SPECS["1 kg"], battery_fraction=0.45))
    return f"""# Solar patrol aircraft: sizing for 1 kg, 2 kg and 5 kg of sensors

Date: 2026-12-27. Model: `quav/patrol.py`, tables from `quav/patrol_report.py`. Every figure
is model output at sea-level density under a clear sky at {P.LATITUDE_DEG:.0f} degrees north
(the US south-west border). Nothing here has been built or measured.

Scope: an unarmed aircraft that watches and reports. The payload is a camera.

## Answer

**Build for 1 to 2 kg of camera, not 9 to 14 kg (20 to 30 lb).** A 1 kg payload gives a
{one.mass_kg:.0f} kg ({one.mass_kg * P.LB_PER_KG:.0f} lb) aircraft with a {one.span_m:.1f} m
wing that flies {one_summer.endurance_h:.0f} hours on a clear midsummer day, against
{P.size(replace(one.spec, solar=False)).battery_hours:.0f} hours with no solar cells. A 12 kg payload
gives a {twelve.mass_kg:.0f} kg ({twelve.mass_kg * P.LB_PER_KG:.0f} lb) aircraft, more than
double the FAA's 55 lb small-drone limit.

Three findings drive that:

1. **Solar pays most on small aircraft.** At midsummer noon the cells make
   {one_summer.peak_w / one.load_w:.0%} of what the 1 kg aircraft uses, and
   {P.best_day(twelve, "midsummer").peak_w / twelve.load_w:.0%} of what the 12 kg aircraft uses.
   Solar roughly triples the small aircraft's midsummer endurance and doubles the large one's.
   Heavier aircraft fly faster and carry hungrier cameras, and wing area does not keep up.
2. **Flying through the night is not practical with a useful camera.** A solar array on these
   wings collects about half of a full day's consumption or less. It only closes on a very large,
   very slow aircraft (see "Overnight").
3. **Extra battery has sharply diminishing returns.** Each added hour costs more weight than
   the last, because the wing, structure and motor all grow to carry the battery.

The existing product to beat is the Kraus Hamdani K1000ULE: 19.3 kg, 5 m span, 2.5 kg payload,
about 24 hours with a typical payload, already bought by the US Army, Navy and Air Force. This
model lands in the same place for that size, which is a useful check and a warning: a 2 kg,
20-hour aircraft would be a copy of an established product. The opening is below it: a
hand-launched 4 to 6 kg aircraft that flies sunrise to sunset, is quiet, and is cheap.

## The aircraft

Each is the NJ-1 layout scaled up, with {P.SOLAR_COVERAGE:.0%} of the wing under solar cells and
{P.SPECS['1 kg'].battery_fraction:.0%} of the weight in batteries.

{size_table(ac)}

The 5 kg aircraft lands at {five.mass_kg * P.LB_PER_KG:.0f} lb, just under the 55 lb limit, with
no margin: any weight growth during design puts it over. The 12 kg row is a reference only.

## What solar does

{solar_table(ac)}

"Midsummer day" is the flight time from the best morning launch on a full battery under a clear
sky. Cloud, haze, banking in turns and dust on the cells all reduce it. The cells and their
electronics weigh {P.SOLAR_KG_PER_M2 + P.SOLAR_TRACKER_KG_PER_KW * P.SOLAR_EFFICIENCY:.2f} kg per
square metre, which is why an aircraft fitted with cells has to be bigger than one without.

## Overnight

{overnight_table()}

The first two rows show the problem is not the battery: the array simply collects less energy
in a day than the aircraft uses, so no battery can carry it through. Flight through the night
needs a wing that is lightly loaded enough to fly on about 100 W, which means stalling near
7.5 m/s and cruising near 10 m/s (19 knots). That aircraft is 17 kg with an 8.6 m wing for a
1 kg camera, cannot make headway in an ordinary breeze, and assumes the same 35 % structure
weight as a small stiff wing, which is optimistic at that span. AtlantikSolar, the research
aircraft that flew 81 hours in 2015, was built this way and flew at its no-payload weight.

## More battery, or a lighter aircraft

Same payload and stall speed, with the battery's share of all-up weight varied.

{trade_table()}

![Endurance against weight](patrol_battery_trade.png)

For the 1 kg payload, going from 25 % to 35 % battery adds
{one_summer.endurance_h - light_summer.endurance_h:.0f} summer hours for
{one.mass_kg - light.mass_kg:.1f} kg. Going from 35 % to 45 % adds
{P.best_day(heavy, "midsummer").endurance_h - one_summer.endurance_h:.0f} more hours for
{heavy.mass_kg - one.mass_kg:.1f} kg, nearly doubling the aircraft. **The light end is the
better buy.** At 25 % battery the 1 kg aircraft weighs {light.mass_kg:.1f} kg with a
{light.span_m:.1f} m wing, close to NJ-1's size, and flies {light_summer.endurance_h:.0f} hours
in midsummer and {light_winter.endurance_h:.0f} hours in midwinter. Below about 20 % the battery
is too small to bridge morning, evening and passing cloud.

## Noise on the ground

{noise_table(ac)}

120 m is 400 ft, the normal ceiling for small drones in the US; 300 m is 1,000 ft. The
propeller figures come from a general-aviation formula used far below its range, so read them
as plus or minus 10 dB and as a ranking. A quiet rural night is about 25 dBA and a quiet suburb
by day about 40 dBA. On that basis the 1 kg and 2 kg aircraft are a few dB above a quiet rural
night at 120 m and below it at 300 m, and the 12 kg aircraft is clearly audible at both. Motor and speed-controller
whine are not included and may dominate on the small aircraft. All of them can stop the
propeller and glide silently for about six minutes per 200 m of height, as NJ-1 does. Ion
thrust was not sized here; the earlier study found it no quieter than gliding.

## Cameras that fit

{_table(["Payload", "Example sensors (maker's published weights)", "Build cost class (my judgement, not priced)"],
        [(k, SENSORS[k], COST[k]) for k in ac])}

Makers do not publish power draw for these cameras. The model assumes
{", ".join(f"{s.payload_w:.0f} W for {n}" for n, s in P.SPECS.items())}, including the video
link. Thermal cameras are generally export-controlled, which matters if customers are abroad;
the specific rules were not checked here.

## Where US rules change

- **Under 55 lb (25 kg):** ordinary small-drone rules (FAA Part 107). The pilot must keep the
  aircraft in sight and stay at or below 400 ft unless the FAA grants a waiver. Patrol beyond
  line of sight needs that waiver today, case by case.
- **55 lb and over:** outside Part 107. Each operation needs an exemption under 49 USC 44807.
  This is the line the 12 kg aircraft crosses and the 5 kg aircraft sits against.
- **Part 108, the new rule for routine flight beyond line of sight, is not yet final.** White
  House review ended on 22 December 2026 and publication is expected next. As proposed it
  allows aircraft up to 1,320 lb at or below 400 ft, with lower weight caps on some permit
  types (55 lb or 110 lb), an FAA-accepted airworthiness standard and detect-and-avoid
  equipment. The final text may differ.
- "Higher flying" is the hard part: both the current and the proposed rules centre on 400 ft.
  Government customers can fly their own aircraft under separate public-aircraft approvals;
  I have not checked the current terms of those.

## Corrections to the earlier rough numbers

{_table(["Earlier figure", "Checked"], [
    ("NJ-1's wing could carry 60 to 70 W of solar",
     f"About {njs.peak_w:.0f} W at midsummer noon, {nj['days']['equinox'].peak_w:.0f} W at the "
     f"equinox and {njw.peak_w:.0f} W in midwinter, from {nja.solar_area_m2:.2f} m2 of cells. "
     "The top of the range is right for one hour of one season."),
    ("NJ-1 cruises on about 25 W",
     f"{base.cruise_power_w:.0f} W is propulsion only. With the camera allowance and avionics it "
     f"draws {nj['base_load_w']:.0f} W, and {nja.load_w:.0f} W once the cells add "
     f"{nja.mass_kg - base.mass_kg:.2f} kg."),
    ("Solar turns a 4 hour aircraft into an all-day one",
     f"Roughly right in summer: {njs.endurance_h:.0f} hours at midsummer, with the sun carrying "
     f"the whole load for {njs.sun_covers_load_h:.1f} hours. In midwinter the cells never cover "
     f"the load and it flies {njw.endurance_h:.0f} hours."),
    ("A 20 to 30 lb payload means 80 to 120 lb and a 20 to 26 ft wing",
     f"Right. 12 kg (26 lb) gives {twelve.mass_kg * P.LB_PER_KG:.0f} lb and "
     f"{twelve.span_m * P.FT_PER_M:.0f} ft with solar and 35 % battery."),
    ("A good day and night camera weighs 2 to 5 lb",
     "Right: 0.64 to 2.0 kg (1.4 to 4.4 lb) covers everything from the NextVision Raptor to the "
     "Trillium HD59 with a cooled thermal camera."),
])}

## Recommendation

1. Aim the next aircraft at a **1 kg camera, about {light.mass_kg:.0f} to {one.mass_kg:.0f} kg all-up,
   {light.span_m:.1f} to {one.span_m:.1f} m span, 25 to 35 % battery, solar on the wing.** It is
   a modest stretch of NJ-1, stays hand-launched, and flies sunrise to sunset in summer.
2. Keep the 2 kg class as the growth step if a customer needs a cooled thermal camera for
   long-range night work. It runs straight into the K1000ULE.
3. Drop the 20 to 30 lb payload. It triples NJ-1's span, crosses the 55 lb line and gets the
   least from solar.
4. Do not promise overnight flight.
5. Before any of this, the cheapest test is to fit cells to one NJ-1 wing panel and measure
   real output in flight against the {njs.peak_w:.0f} W predicted.

## How far to trust this

- **Checked against a real aircraft.** For AtlantikSolar (6.93 kg, 5.69 m, 8.6 m/s) this model
  gives {check['total_w']:.0f} W total draw against {check['reported_w'][0]:.0f} to
  {check['reported_w'][1]:.0f} W reported, and {check['peak_solar_w']:.0f} W peak solar against
  {check['reported_peak_w']:.0f} W reported. The 2 kg class at 45 % battery comes out at
  {P.size(replace(P.SPECS['2 kg'], battery_fraction=0.45)).mass_kg:.0f} kg and
  {P.best_day(P.size(replace(P.SPECS['2 kg'], battery_fraction=0.45)), 'midsummer').endurance_h:.0f}
  hours, beside the K1000ULE's 19.3 kg and about 24 hours.
- **Structure is {STRUCTURE_FRACTION:.0%} of weight at every size**, NJ-1's figure. Long thin wings
  usually cost more, so the larger aircraft are probably heavier than shown.
- **Batteries at {P.SPECS['1 kg'].battery_wh_per_kg:.0f} Wh/kg** at pack level, against 200 in the
  NJ-1 baseline. AtlantikSolar flew 251 in 2015.
- **Propulsion is 60 % efficient battery to thrust**, NJ-1's figure. A well-matched large
  propeller could do better.
- **Wing section data stops at a Reynolds number of 500 000**, so the 12 kg wing's drag is
  slightly overstated.
- **Camera ball drag is a rough estimate** ({P.TURRET_CD} on {P.TURRET_EXPOSED:.0%} of its frontal
  area) and is about a tenth of the total.
- **Wind is ignored.** A 13 m/s (25 knot) cruise is slow for patrol in open country; flying
  faster costs endurance.
- Cruise is at 1.3 times stall speed, the convention used elsewhere in this repository.

## Sources

- Trillium gimbal weights: https://trilliumeng.com/gimbals/all-gimbals
- NextVision Raptor 360: https://www.deltaquad.com/payload/surveillance/nextvision-raptor
- WESCAM MX-8 and MX-10: https://engage.l3harris.com/wescam-mx-8 and
  https://engage.l3harris.com/wescam-mx-10
- K1000ULE: https://www.airforce-technology.com/projects/k1000ule-unmanned-aerial-system-us/ and
  https://designation-systems.net/dusrm/app4/k1000ule.html
- AtlantikSolar: Oettershagen et al., Journal of Field Robotics,
  https://www.doc.ic.ac.uk/~sleutene/publications/JFR_81hFlight_paper_final-1.pdf
- Part 108 status (secondary trackers, read 27 December 2026):
  https://uashield.com/guides/part-108-bvlos-status and https://dronebundle.com/blog/part-108
"""


def write(outdir: str = "out/patrol") -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    plot_trade(out / "patrol_battery_trade.png")
    path = out / "patrol_report.md"
    path.write_text(report())
    return path


if __name__ == "__main__":
    print(write(*sys.argv[1:2]))
