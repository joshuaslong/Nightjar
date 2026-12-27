"""N-001 concept report, drawing and 3D model: python -m quav.n001_report [outdir]"""
import math
import pathlib
import sys

from . import n001 as N
from . import patrol as P
from .sizing import BATTERY_USABLE, G, RHO, STRUCTURE_FRACTION

SEASON_COLOURS = {"midsummer": "#c8553d", "equinox": "#5b8c3a", "midwinter": "#1b6ca8"}
THROWS_MS = (6.0, 7.0, 8.0)
SOURCES = [
    ("Trillium HD40-LVV data sheet (2026): 750 g, 102 x 152 mm, 15 W average, 75 W peak, 24 V",
     "https://www.trilliumeng.com/uploads/documents/Trillium-HD40-2026.pdf"),
    ("Maxeon (SunPower) Gen III cell data sheet: 3.64 W, 23.7 %, 0.62 V at best power, 165 micron",
     "https://midsummerwholesale.co.uk/pdfs/sunpower-back-contact-gen3-solar-cell-ds-en-a4-m3.pdf"),
    ("LG INR21700-M58T, independent test thread: 20.3 Wh at 0.2C, 70.8 g bare",
     "https://budgetlightforum.com/t/lg-inr21700-m58t-5570-mah/70609"),
    ("T-Motor MN5008 KV170 maker's page: 128 g, 0.27 ohm, 0.4 A idle at 22 V, 15 A and 720 W for 180 s",
     "https://www.ligpower.com/product/mn5008-kv170-motor-antigravity-type.html"),
    ("AeroVironment Puma 3 AE data sheet (2025): 7.1 kg, 2.8 m, hand-launched, deep-stall landing",
     "https://avinc.com/images/uploads/product_docs/2025_Puma_3_Datasheet_250211_v01.pdf"),
]


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _kg(x: float) -> str:
    return f"{x:.2f}"


def stall_ms(c: N.Concept) -> float:
    return math.sqrt(2 * c.mass_kg * G / (RHO * c.aircraft.wing_area_m2 * c.design.cl_max))


def _column(c: N.Concept) -> list:
    a, d, n, g = c.aircraft, N.days(c), N.noise(c), N.glide(c)
    return [f"{a.mass_kg:.1f} kg ({a.mass_kg * P.LB_PER_KG:.1f} lb)", f"{a.span_m:.2f} m",
            f"{a.wing_area_m2:.2f} m2", f"{a.battery_wh:.0f} Wh",
            f"{c.cell_area_m2 / a.wing_area_m2:.0%}", f"{d['midsummer'].peak_w:.0f} W",
            f"{a.drag_n:.2f} N", f"{a.drag_n * a.cruise_ms / a.propulsion_w:.0%}", f"{a.load_w:.0f} W",
            f"{d['midsummer'].endurance_h:.1f} h", f"{d['equinox'].endurance_h:.1f} h",
            f"{d['midwinter'].endurance_h:.1f} h", f"{N.dark_hours(c):.1f} h",
            f"{n['heights'][120.0]['cruise_dba']:.0f} dBA", f"{n['heights'][120.0]['glide_db']:.0f} dB",
            f"{g['min_per_200m']:.1f} min", f"{c.motor_peak_w:.0f} W",
            f"{c.masses['Propulsion']['motor'] * 1000:.0f} g",
            "bungee and cradle" if "release_ms" in c.launch else "hand"]


def headline_table(c: N.Concept, study: P.Aircraft, first: N.Concept, second: N.Concept) -> str:
    sd = {s: P.best_day(study, s) for s in P.SEASONS}
    sn = P.ground_noise(study, 120.0)
    labels = ["All-up weight", "Wingspan", "Wing area", "Battery", "Solar cells, share of wing",
              "Solar output, midsummer noon", "Cruise drag at 13 m/s", "Battery to thrust, cruise",
              "Total electrical draw in cruise", "Midsummer clear day", "Equinox clear day",
              "Midwinter clear day", "In the dark, battery alone",
              "Propeller noise below, cruise at 120 m", "Gliding noise below at 120 m",
              "Silent glide per 200 m of height", "Motor full power", "Motor weight", "Launch"]
    theirs = [f"{study.mass_kg:.1f} kg ({study.mass_kg * P.LB_PER_KG:.1f} lb)", f"{study.span_m:.2f} m",
              f"{study.wing_area_m2:.2f} m2", f"{study.battery_wh:.0f} Wh",
              f"{study.solar_area_m2 / study.wing_area_m2:.0%}", f"{sd['midsummer'].peak_w:.0f} W",
              f"{study.drag_n:.2f} N", "60% assumed", f"{study.load_w:.0f} W",
              f"{sd['midsummer'].endurance_h:.1f} h", f"{sd['equinox'].endurance_h:.1f} h",
              f"{sd['midwinter'].endurance_h:.1f} h", f"{study.battery_hours:.1f} h",
              f"{sn['prop_dba']:.0f} dBA", f"{sn['airframe_db']:.0f} dB",
              f"{200 / study.glide_sink_ms / 60:.1f} min", "not sized",
              f"{study.masses['motor'] * 1000:.0f} g", "hand, not checked"]
    one = _column(first)
    one[7] = "60% assumed"
    return _table(["", "Sizing study", "First pass", "Second pass", "Third pass (this design)"],
                  list(zip(labels, theirs, one, _column(second), _column(c))))


STEPS = [
    ("First pass", {}),
    ("Deeper pod only", dict(POD_WIDTH_M=N.POD_WIDTH_M, POD_DEPTH_M=N.POD_DEPTH_M,
                             CAMERA_STROKE_M=N.CAMERA_STROKE_M, SKID_DEPTH_M=N.SKID_DEPTH_M,
                             SKID_CDA_M2=N.SKID_CDA_M2)),
    ("More cells only", dict(CELL_FRONT_FRAC=N.CELL_FRONT_FRAC, HINGE_FRAC=N.HINGE_FRAC,
                             HINGE_MARGIN_FRAC=N.HINGE_MARGIN_FRAC,
                             AILERON_SPAN_FRAC=N.AILERON_SPAN_FRAC)),
    ("Motor and propeller as real parts only", dict(FIXED_CRUISE_EFFICIENCY=None)),
]


def steps_table(c: N.Concept) -> str:
    def row(label, v):
        d, a = N.days(v), v.aircraft
        return (label, f"{v.mass_kg:.2f}", f"{v.design.span_m:.2f}", len(v.cells), f"{a.drag_n:.2f}",
                f"{a.load_w:.0f}", f"{d['midsummer'].endurance_h:.1f}", f"{d['midwinter'].endurance_h:.1f}",
                f"{N.noise(v)['heights'][120.0]['cruise_dba']:.1f}", f"{v.motor_peak_w:.0f}")
    rows = [row(label, N.variant(**{**N.FIRST_PASS, **change})) for label, change in STEPS]
    rows.append(row("Second pass: all three", N.second_pass()))
    rows.append(row("**Third pass: bungee launch, motor sized for the climb**", c))
    return _table(["Change from the first pass", "Weight (kg)", "Span (m)", "Cell strips", "Cruise drag (N)",
                   "Draw (W)", "Midsummer (h)", "Midwinter (h)", "Propeller noise at 120 m (dBA)",
                   "Motor full power (W)"], rows)


def drive_table(c: N.Concept) -> str:
    dr = N.cruise_drive(c)
    rows = [("Propeller", f"{dr['prop']:.0%}", "momentum loss, blade drag at 75 % radius, 3 % for tip and hub"),
            ("Motor", f"{dr['motor']:.0%}", f"{dr['torque_nm']:.2f} N m at {dr['rpm']:.0f} rpm; copper and running losses scaled from the {N.MOTOR_REF_NAME}"),
            ("Speed controller", f"{dr['esc']:.0%}", "assumed"),
            ("**Battery to thrust**", f"**{dr['total']:.0%}**", "the repository has assumed 60 % since NJ-1")]
    return _table(["Stage", "Efficiency in cruise", "Basis"], rows)


def launch_compare(second: N.Concept, first: N.Concept) -> str:
    rows = []
    for label, v in (("First pass", first), ("Second pass", second)):
        drops = [max(0.0, -N.launch(v.design, v.mass_kg, v.motor_peak_w, v0=t)["lowest_m"]) for t in THROWS_MS]
        rows.append((label, f"{v.mass_kg:.1f} kg", f"{v.motor_peak_w:.0f} W",
                     f"{N.launch_torque_nm(v.design, v.motor_peak_w):.1f} N m",
                     f"{v.launch['static_thrust_n']:.0f} N") + tuple(f"{x:.1f} m" for x in drops))
    return _table(["", "Weight", "Motor power needed", "Motor torque at launch", "Static thrust"]
                  + [f"Height lost, {t:.0f} m/s throw" for t in THROWS_MS], rows)


def mass_table(c: N.Concept, study: P.Aircraft) -> str:
    rows = []
    for group, parts in c.masses.items():
        total = sum(parts.values())
        rows.append((f"**{group}**", f"**{_kg(total)}**", f"**{total / c.mass_kg:.0%}**", ""))
        if len(parts) > 1:
            rows += [(f"&nbsp;&nbsp;{name}", _kg(kg), "", "") for name, kg in parts.items()]
    rows.append(("**All-up**", f"**{_kg(c.mass_kg)}**", "**100%**", ""))
    notes = {"**Structure**": f"study: {STRUCTURE_FRACTION:.0%} ({_kg(study.masses['structure'])} kg)",
             "**Battery**": f"study: 35% ({_kg(study.masses['battery'])} kg)",
             "**Solar array**": f"study: {_kg(study.masses['solar'])} kg",
             "**Propulsion**": f"study: {_kg(study.masses['motor'])} kg, no propeller counted",
             "**Growth allowance**": "study: none",
             "**All-up**": f"study: {_kg(study.mass_kg)} kg"}
    rows = [(r[0], r[1], r[2], notes.get(r[0], "")) for r in rows]
    return _table(["Part", "kg", "Share", "Against the sizing study"], rows)


def solar_table(c: N.Concept) -> str:
    rows = []
    for panel, s in N.strings(c.cells).items():
        rows.append((panel.capitalize(), s["cells"], s["strings"], s["cells_per_string"],
                     f"{s['vmp']:.1f} V", f"{s['voc']:.1f} V", f"{s['stc_w']:.0f} W"))
    return _table(["Wing panel", "Cell strips", "Strings", "Strips per string",
                   "Voltage at best power", "Open-circuit voltage", "Rated output (lab conditions)"], rows)


def season_table(c: N.Concept) -> str:
    rows = []
    for s, day in N.days(c).items():
        rows.append((s.capitalize(), f"{day.peak_w:.0f}", f"{day.daily_wh:.0f}",
                     f"{day.sun_covers_load_h:.1f}", f"{day.endurance_h:.1f}"))
    return _table(["Season", "Array at noon (W)", "Array over the day (Wh)",
                   "Hours the sun carries the whole load", "Flight from a full battery (h)"], rows)


def drag_rows(c: N.Concept, study: P.Aircraft) -> str:
    mine = N.drag_table(c)
    from .drag import drag
    theirs = dict(drag(study.design, study.mass_kg, study.cruise_ms).parts_n)
    theirs["Camera ball"] = 0.5 * RHO * study.cruise_ms**2 * P.turret_cda_m2(study.spec.turret_dia_m)
    theirs["Skid rails"] = 0.0
    total = sum(mine.values())
    rows = [(k, f"{theirs[k]:.2f}", f"{v:.2f}", f"{v / total:.0%}") for k, v in mine.items() if v > 0.0005]
    rows.append(("**Total**", f"**{study.drag_n:.2f}**", f"**{total:.2f}**", "**100%**"))
    return _table(["Source", "Sizing study (N)", "N-001 (N)", "Share"], rows)


def noise_table(c: N.Concept) -> str:
    n = N.noise(c)
    rows = [(f"{h:.0f} m ({h * P.FT_PER_M:.0f} ft)", f"{v['cruise_dba']:.0f}", f"{v['glide_db']:.0f}",
             f"{v['climb_dba']:.0f}") for h, v in n["heights"].items()]
    return _table(["Height above the listener", "Cruise, propeller (dBA)", "Gliding, propeller folded (dB)",
                   "Full power, climbing (dBA)"], rows)


def prop_table(c: N.Concept) -> str:
    rows = []
    for r in N.prop_trade(c):
        v = c if r["chosen"] else N.variant(PROP_DIA_PER_SPAN=r["dia_m"] / c.design.span_m)
        dr, d = N.cruise_drive(v), N.days(v)
        ok = v.balance["camera_clear_of_wing"] and v.balance["battery_fits"]
        rows.append((f"{r['dia_m'] * 1000:.0f} mm ({r['dia_m'] / 0.0254:.0f} in)" + (" (chosen)" if r["chosen"] else ""),
                     f"{dr['rpm']:.0f}", f"{N.noise(v)['heights'][120.0]['cruise_dba']:.0f}",
                     f"{v.masses['Propulsion']['motor'] * 1000:.0f}", f"{v.motor_peak_w:.0f}",
                     f"{dr['total']:.0%}", f"{v.mass_kg:.2f}", f"{d['midsummer'].endurance_h:.1f}",
                     "" if ok else "folded blades reach the camera"))
    return _table(["Propeller diameter", "Cruise rpm", "Noise below at 120 m (dBA)", "Motor (g)",
                   "Full power (W)", "Battery to thrust", "Aircraft (kg)", "Midsummer (h)", "Note"], rows)


def before_after_table(c: N.Concept, second: N.Concept) -> str:
    def col(v):
        d, n = N.days(v), N.noise(v)["heights"][120.0]
        return [f"{v.mass_kg:.2f} kg", f"{v.design.span_m:.2f} m",
                f"{v.masses['Propulsion']['motor'] * 1000:.0f} g", f"{v.motor_peak_w:.0f} W",
                f"{v.aircraft.load_w:.0f} W", f"{d['midsummer'].endurance_h:.1f} h",
                f"{d['equinox'].endurance_h:.1f} h", f"{d['midwinter'].endurance_h:.1f} h",
                f"{N.dark_hours(v):.1f} h", f"{n['cruise_dba']:.0f} dBA", f"{n['climb_dba']:.0f} dBA",
                f"{n['glide_db']:.0f} dB"]
    labels = ["All-up weight", "Wingspan", "Motor weight", "Motor full power", "Draw in cruise",
              "Midsummer clear day", "Equinox clear day", "Midwinter clear day", "In the dark",
              "Propeller noise below at 120 m, cruise", "Propeller noise below at 120 m, full power",
              "Gliding noise below at 120 m"]
    return _table(["", "Second pass, hand launch", f"Bungee launch, motor for {P.CLIMB_MS:g} m/s",
                   f"Bungee launch, motor for {N.CLIMB_MS:g} m/s (this design)"],
                  list(zip(labels, col(second), col(N.gentle_climb()), col(c))))


def options_table(c: N.Concept) -> str:
    d, m = c.design, c.mass_kg
    held = N.bungee_launch(d, m, pull_n=N.HAND_HOLD_N, ramp_m=0.0)
    rail = N.rail_launch(d, m, c.motor_peak_w)
    kit, b = N.bungee_kit(), c.launch
    rows = [("Bungee, aircraft held overhead by hand", "about 1.5 kg", f"{kit['lane_m']:.0f} m lane, one stake",
             f"{held['release_ms']:.0f} m/s, but drops {-held['lowest_m']:.1f} m first, from a {N.LAUNCH_HEIGHT_M:g} m hold",
             f"**Does not work.** A person can hold back about {N.HAND_HOLD_N:.0f} N (assumed), which is "
             f"{N.HAND_HOLD_N / (m * G):.1f} times the weight: too slow off the mark"),
            ("**Bungee with a short cradle and foot release (chosen)**", f"{kit['kg']:.1f} kg",
             f"{kit['lane_m']:.0f} m lane, ground that holds a stake",
             f"{b['release_ms']:.0f} m/s, {b['margin']:.0%} above the stall",
             "Light; the rubber keeps pulling after the cradle, so the margin is large. Needs open ground"),
            (f"Rail, {N.RAIL['length_m']:g} m", f"about {N.RAIL['kg']:.0f} kg (assumed)",
             f"{N.RAIL['length_m']:g} m of any ground, folds to {N.RAIL['packed_m']:g} m",
             f"{rail['exit_ms']:.0f} m/s, {rail['margin']:.0%} above the stall, {rail['g']:.1f} g",
             "Works on rock, roofs and vehicles and repeats exactly. Heavy; all the speed must come "
             "in the rail's length, so the margin is small unless the rail is longer or harsher")]
    return _table(["Option", "Kit weight", "Space", "Speed when it lets go", "Verdict"], rows)


def bungee_table(c: N.Concept) -> str:
    d, m = c.design, c.mass_kg
    cases = [("As designed", c.launch),
             ("Rubber 20 % weak (old or cold)", N.bungee_launch(d, m, pull_n=0.8 * N.BUNGEE_PULL_N)),
             ("Aircraft 10 % heavier", N.bungee_launch(d, 1.1 * m)),
             ("Cradle half as long", N.bungee_launch(d, m, ramp_m=0.5 * N.BUNGEE_RAMP_M))]
    rows = [(label, f"{r['ramp_exit_ms']:.1f} m/s", f"{r['release_ms']:.1f} m/s", f"{r['margin']:.0%}",
             f"{max(0.0, -r['lowest_m']):.1f} m", f"{r['height_m']:.1f} m", f"{r['peak_g']:.1f} g") for label, r in cases]
    return _table(["Case", "Speed leaving the cradle", "Speed when the line drops off",
                   "Margin over the 10 m/s stall", "Height lost after the cradle",
                   "Height gained by then", "Peak load"], rows)


def kit_table() -> str:
    kit = N.bungee_kit()
    rows = [(name, _kg(kg)) for name, kg in kit["parts"].items()] + [("**Total**", f"**{kit['kg']:.1f}**")]
    return _table(["Item", "kg"], rows)


def climb_table(c: N.Concept) -> str:
    rows = [(label, f"{r['speed_ms']:.0f} m/s", f"{r['thrust_n']:.1f} N", f"{r['drag_n']:.1f} N",
             f"{r['climb_ms']:.1f} m/s", f"{r['obstacle_m']:.0f} m", f"{r['electrical_w']:.0f} W")
            for label, r in N.climb_out(c).items()]
    return _table(["Case", "Speed", "Thrust", "Drag", "Climb rate",
                   f"Ground covered to clear {N.OBSTACLE_M:.0f} m", "Battery power"], rows)


def launch_table(c: N.Concept) -> str:
    rows = []
    for v in THROWS_MS:
        r = N.launch(c.design, c.mass_kg, c.motor_peak_w, v0=v)
        verdict = ("flies away" if r["lowest_m"] > -N.LAUNCH_MAX_DROP_M - 1e-9 else
                   "marginal" if r["lowest_m"] > -1.2 else "hits the ground")
        rows.append((f"{v:.0f} m/s", f"{max(0.0, -r['lowest_m']):.1f} m", f"{r['time_s']:.1f} s", verdict))
    return _table(["Throw speed", "Height lost below the release", "Time to flying speed", "Result"], rows)


def balance_table(c: N.Concept) -> str:
    rows = [(name, _kg(kg), f"{x * 1000:.0f}") for name, (kg, x) in
            sorted(c.balance["items"].items(), key=lambda kv: kv[1][1])]
    return _table(["Item", "kg", "Distance from the nose (mm)"], rows)


def transport_table(c: N.Concept) -> str:
    rows = [(name, f"{length * 1000:.0f} x {width * 1000:.0f}", _kg(kg))
            for name, length, width, kg in N.transport(c)]
    return _table(["Piece", "Length x width (mm)", "kg each"], rows)


SENSITIVITIES = [
    ("Third pass as designed", {}),
    ("Motor sized to climb at 2 m/s instead of 3", dict(CLIMB_MS=P.CLIMB_MS)),
    ("Best-case blades and controller (blade lift-to-drag 30, controller 96 %)",
     dict(BLADE_LIFT_TO_DRAG=30.0, ESC_EFFICIENCY=0.96)),
    ("No growth allowance", dict(MARGIN_FRACTION=0.0)),
    ("24-cell battery instead of 30", dict(PARALLEL=4)),
]


def sensitivity_table() -> str:
    rows = []
    for label, change in SENSITIVITIES:
        v = N.variant(**change)
        d = N.days(v)
        rows.append((label, f"{v.mass_kg:.1f}", f"{v.design.span_m:.2f}", f"{v.aircraft.load_w:.0f}",
                     f"{d['midsummer'].endurance_h:.1f}", f"{d['midwinter'].endurance_h:.1f}",
                     f"{N.dark_hours(v):.1f}",
                     "" if v.balance["battery_fits"] else "pod must be re-arranged to balance"))
    return _table(["Case", "Weight (kg)", "Span (m)", "Draw (W)", "Midsummer (h)", "Midwinter (h)",
                   "Dark (h)", "Note"], rows)


def plot_day(c: N.Concept, path: pathlib.Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(7.5, 6.0), sharex=True)
    for season, colour in SEASON_COLOURS.items():
        t = N.day_trace(c, season)
        top.plot(t["hours"], t["solar_w"], color=colour,
                 label=f"{season}: {t['day'].endurance_h:.1f} h")
        bottom.plot(t["hours"], [q / c.aircraft.usable_wh * 100 for q in t["charge_wh"]], color=colour)
    top.axhline(c.aircraft.load_w, color="0.3", linewidth=0.8, linestyle="--")
    top.text(4.3, c.aircraft.load_w - 5, f"cruise draw {c.aircraft.load_w:.0f} W", fontsize=8, color="0.3")
    top.set_ylabel("Solar array output (W)")
    top.set_title("N-001 on a clear day at 32 N: launched on a full battery, flown until it is empty")
    top.legend(fontsize=8, frameon=False, title="Flight time", title_fontsize=8)
    bottom.set_ylabel("Usable battery charge (%)")
    bottom.set_xlabel("Local solar time (hours)")
    for ax in (top, bottom):
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def report(c: N.Concept | None = None, drawing: str = "n001_three_view.svg",
           plot: str = "n001_day.png") -> str:
    c = c or N.concept()
    study = N.study_point()
    a, d = c.aircraft, c.design
    days, bat, g, n = N.days(c), N.battery(), N.glide(c), N.noise(c)
    land, st, bal = N.landing(c), c.balance["stations"], c.balance
    wires = N.strings(c.cells)
    pack = N.battery_pack_dims()
    sd = P.best_day(study, "midsummer")
    first, second = N.first_pass(), N.second_pass()
    sdays = N.days(second)
    kit, b = N.bungee_kit(), c.launch
    climbs = N.climb_out(c)
    gentle = N.gentle_climb()
    go = climbs["missed landing, air brakes still out"]
    n2 = N.noise(second)["heights"][120.0]
    n3 = n["heights"][120.0]
    climb_min_120 = 120.0 / N.CLIMB_MS / 60.0
    dr = N.cruise_drive(c)
    on_ailerons = sum(1 for cell in c.cells if cell.x_frac >= N.HINGE_FRAC)
    aileron_chord = (1 - N.HINGE_FRAC) * N.chord_at(d, N.aileron_start_y_m(d))
    cruise_a = a.load_w / bat["nominal_v"]
    full_a = c.motor_peak_w / bat["nominal_v"]
    structure = c.group_kg["Structure"]
    tail = __import__("quav.geometry", fromlist=["tail_panel_dims"]).tail_panel_dims(d)
    joint = N.joint_y_m(d)
    ail_len = d.span_m / 2 - N.aileron_start_y_m(d)
    case_len = max(t[1] for t in N.transport(c))
    return f"""# N-001: concept design of the solar observation aircraft, third pass

Date: 2026-12-27. Model: `quav/n001.py`, 3D model and drawing from `quav/n001_cad.py`, this report
from `quav/n001_report.py`. Every figure is model output at sea-level density under a clear sky at
32 degrees north. Nothing here has been built or measured.

Scope: an unarmed aircraft that watches and reports, for civil and patrol use. The only payload is
a camera.

## Answer

**N-001 comes out at {a.mass_kg:.1f} kg and {a.span_m:.1f} m span and flies {days['midsummer'].endurance_h:.0f} hours on a clear midsummer
day and {days['midwinter'].endurance_h:.0f} in midwinter.** The sizing study, which worked in shares of weight, said {study.mass_kg:.1f} kg,
{study.span_m:.1f} m and {sd.endurance_h:.0f} hours. It still flies sunrise to sunset in summer and is still quiet. **It no
longer launches by hand: it leaves a {N.BUNGEE_RAMP_M:g} m cradle on a ground bungee, at {b['release_ms']:.0f} m/s, {b['margin']:.0%} above
its stall speed.** The launch kit weighs {kit['kg']:.1f} kg and needs a {kit['lane_m']:.0f} m lane.

### Third pass: bungee launch and a smaller motor

Dropping the hand launch lets the motor be sized for the climb. Against the second pass:

{before_after_table(c, second)}

The motor was first sized for a {P.CLIMB_MS:g} m/s climb. That left no reserve in sinking air, so it is now
sized for {N.CLIMB_MS:g} m/s, which costs {(c.masses['Propulsion']['motor'] - gentle.masses['Propulsion']['motor']) * 1000:.0f} g of motor and {(c.mass_kg - gentle.mass_kg) * 1000:.0f} g of aircraft.

- **Weight:** {second.mass_kg - c.mass_kg:.2f} kg lighter. The motor is {(second.masses['Propulsion']['motor'] - c.masses['Propulsion']['motor']) * 1000:.0f} g lighter and the wing shrinks with it.
- **Endurance:** {days['midsummer'].endurance_h - sdays['midsummer'].endurance_h:+.1f} h in midsummer and {days['midwinter'].endurance_h - sdays['midwinter'].endurance_h:+.1f} h in midwinter. A small gain: the motor was
  never a large share of the weight.
- **Noise:** unchanged in cruise. At full power it is {n2['climb_dba'] - n3['climb_dba']:.0f} dB quieter, because full power is now
  {c.motor_peak_w:.0f} W and not {second.motor_peak_w:.0f} W.
- **Launch:** certain where it was the least certain part of the design. The cost is {kit['kg']:.1f} kg of
  kit, a few minutes to set up, and open ground.
- **Climb:** {N.CLIMB_MS:g} m/s at full power, and {go['climb_ms']:.1f} m/s from a missed landing even with the air brakes
  still out. See "Climb and a missed landing".

### How it got here

The first pass listed real parts and found three gaps from the study:
fewer solar cells fit than assumed, the parts weigh more, and the camera alone draws the power
the study allowed for camera and video link. The second pass made the three changes asked for:

1. **Deeper pod: done, and it works.** The pod is now {N.POD_WIDTH_M * 1000:.0f} mm wide and {N.POD_DEPTH_M * 1000:.0f} mm deep, and the
   camera retracts completely for launch and landing. It costs weight and a little drag.
2. **Motor and propeller matched as real parts: no gain.** I had hoped for 70 % from battery to
   thrust. Worked out from a real motor's data it is {dr['total']:.0%}, about the 60 % the repository
   always assumed. The same sums show the first pass's motor was too light by half: a large
   slow propeller needs torque, and torque is what makes a motor heavy. The motor goes from
   {first.masses['Propulsion']['motor'] * 1000:.0f} g to {c.masses['Propulsion']['motor'] * 1000:.0f} g.
3. **More solar cells: a small gain.** {len(c.cells)} strips against {len(first.cells)}. {"No strip fits on the ailerons themselves" if on_ailerons == 0 else f"{on_ailerons} strips sit on the ailerons themselves"}:
   they are at most {aileron_chord * 1000:.0f} mm wide and a strip is {N.CELL_STRIP_M * 1000:.0f} mm. The gain came from moving the hinge
   back, shortening the ailerons and starting the cells nearer the nose of the wing.

**Net of the second pass: the camera is safe, endurance was unchanged within a few minutes, the
aircraft was {second.mass_kg - first.mass_kg:.2f} kg heavier, and the hand launch was a little harder.** The third pass took
the hand launch away.

{headline_table(c, study, first, second)}

### What each change did

{steps_table(c)}

Each of the first rows applies one change to the first pass and lets the wing regrow to hold the
10 m/s stall. The last row is the second pass with the bungee launch.

## Layout

![Three-view drawing]({drawing})

The 3D model is `n001.step` (written by the command at the end; it is not stored in the repository).

- **NJ-1's layout, scaled up:** a pod and slim tail boom, shoulder wing, V-tail, and a folding
  propeller on the nose. This keeps the low-drag lessons from NJ-1: SD7037 wing section, HT14
  tail section, a pod-to-boom taper no steeper than 9 degrees, filleted joints, sealed hinge lines.
- **Wing:** {a.span_m:.2f} m span, {a.wing_area_m2:.2f} m2, aspect ratio {d.aspect_ratio:g}, chord {d.root_chord_m * 1000:.0f} mm at the root and
  {d.tip_chord_m * 1000:.0f} mm at the tip. Three pieces: a flat {2 * joint:.2f} m centre panel and two {d.span_m / 2 - joint:.2f} m tip
  panels raised {N.TIP_DIHEDRAL_DEG:g} degrees. Ailerons on the outer {ail_len:.2f} m of each tip, hinged at {N.HINGE_FRAC:.0%} of chord.
  There are no flaps, so that the centre panel can carry cells to {N.CELL_BACK_FRAC:.0%} of its chord.
- **Tail:** V-tail, two panels {tail['length_mm']:.0f} mm long at {tail['dihedral_deg']:.0f} degrees, {tail['area_m2']:.2f} m2 in total, on a
  {d.tail_arm_m:.2f} m arm. It stays clear of the ground in a belly landing.
- **Fuselage:** {d.fuselage_len_m:.2f} m long, an oval pod {N.POD_WIDTH_M * 1000:.0f} mm wide and {N.POD_DEPTH_M * 1000:.0f} mm deep. From the nose: motor, avionics,
  camera, battery under the wing, then the tail cone and boom.

### Layouts considered

| Layout | For | Against |
|---|---|---|
| Propeller on the nose, camera under the belly (chosen) | Clean air into the propeller, which is the quietest arrangement; NJ-1's drag work carries over unchanged; folded blades lie flat on the nose. | The camera cannot look forward above about level, and it hangs where a landing can hit it, so it needs a lift. |
| Propeller behind the pod, camera in the nose | The camera sees forward and up; nothing to protect on landing except the nose. | The propeller runs in the wake of the pod and wing, which makes it louder, and it sits beside the tail boom. NJ-1's drag study rejected it for the noise. |
| Twin booms with the propeller between them | Camera in the nose and a protected propeller. | More skin, more joints and more weight on a 6 kg aircraft; the wake problem remains. |

## Weight

{mass_table(c, study)}

The structure figures are area and length weights that I chose: {N.WING_KG_PER_M2:g} kg per m2 for a moulded
wing without cells, {N.TAIL_KG_PER_M2:g} kg per m2 for the tail, {N.POD_KG_PER_M2:g} kg per m2 of pod skin. They
have not been checked against a built part. Structure and fittings come to {structure / c.mass_kg:.0%} of the weight,
close to the {STRUCTURE_FRACTION:.0%} the study assumed, which is some comfort and no more than that.

At {a.mass_kg:.2f} kg the clean stall speed is {stall_ms(c):.1f} m/s.

## Solar cells on the wing

Cells are Maxeon Gen III back-contact cells, 125 mm square, each cut into three strips of
125 x {N.CELL_STRIP_M * 1000:.1f} mm so that they follow the taper of the wing. They sit under a clear film,
flush with the skin.

- No cells ahead of {N.CELL_FRONT_FRAC:.0%} of chord, where the skin curves too tightly, or behind {N.CELL_BACK_FRAC:.0%}.
- Where there is an aileron, cells stop {N.HINGE_MARGIN_FRAC:.0%} of chord ahead of the hinge.
- Kept clear: {N.ROOT_KEEPOUT_M * 1000:.0f} mm each side of the centreline for the wing bolts, {N.JOINT_KEEPOUT_M * 1000:.0f} mm each side of
  each panel joint, {N.TIP_KEEPOUT_M * 1000:.0f} mm at each tip.

That gives **{len(c.cells)} strips, {c.cell_area_m2:.3f} m2, {c.cell_area_m2 / a.wing_area_m2:.0%} of the wing.**

{solar_table(c)}

Each wing panel is its own electrical unit with its own tracker (the small converter that keeps
the cells at their best voltage), so a tip panel in shade or banked away from the sun does not
drag the others down, and each joint needs only a two-pin power connector. Strings are kept short
enough that their open-circuit voltage stays below the empty battery ({bat['empty_v']:.0f} V). The tracker
then only ever has to step the voltage up, which is the simplest and lightest kind.

In flight the model takes {P.SOLAR_EFFICIENCY:.0%} of the sunlight falling on the cells as electricity, the
study's figure: 23.7 % cells less the film, the curve of the wing, heat and the tracker. The
raised tips and banking in turns are not counted.

## Battery and charging

- **Pack:** {N.SERIES} cells in series, {N.PARALLEL} in parallel: {bat['cells']} {N.CELL_NAME} cells, {bat['wh']:.0f} Wh,
  {bat['kg']:.2f} kg with an assumed {N.PACK_OVERHEAD:.0%} for holders, strip, balance board and wrap. That is
  {bat['wh_per_kg']:.0f} Wh/kg for the pack; the study assumed 250.
- **Voltage:** {bat['empty_v']:.0f} to {bat['full_v']:.1f} V, {bat['nominal_v']:.1f} V nominal. This matches the camera's 24 V input
  range (10 to 30 V with the maker's external regulator).
- **Current:** {cruise_a:.1f} A in cruise, {full_a:.0f} A at full power, against {bat['max_a']:.0f} A the
  cells are rated for. These are high-energy cells and like the gentle cruise load.
- **Shape:** the cells lie along the fuselage in {pack['layers']} layers of {pack['per_layer']}, a brick
  {pack['width_m'] * 1000:.0f} mm wide, {pack['height_m'] * 1000:.0f} mm high and {pack['length_m'] * 1000:.0f} mm long. It sits low in the pod under the
  wing's centre section and is reached with the wing off.
- **Usable share:** {BATTERY_USABLE:.0%}, as in the rest of the repository.
- **Charging in flight:** the three trackers feed the battery bus directly. Whatever the motor,
  camera and avionics do not use goes into the battery, at {P.CHARGE_EFFICIENCY:.0%} efficiency in the model.
- **Charging on the ground:** from empty, a 250 W mains or vehicle charger takes about
  {bat['wh'] / 250:.1f} hours. Left in the sun with the wing on, the array alone gives about {days['midsummer'].daily_wh:.0f} Wh on a
  midsummer day and {days['midwinter'].daily_wh:.0f} Wh on a midwinter day, so it refills itself in a summer day but not
  in a winter one.
- **Cold:** lithium-ion cells must not be charged below freezing. A winter dawn launch needs a
  pack that is warm from the vehicle or a small heater; neither is designed here.

The cell figures are from an independent test, not from LG's own data sheet, which I could not
find published.

## Propeller, motor and gliding

- **Propeller:** two folding blades, {d.prop_dia_m * 1000:.0f} mm ({d.prop_dia_m / 0.0254:.0f} in) across. In cruise it turns at
  {n['cruise_rpm']:.0f} rpm with the tips at {math.pi * d.prop_dia_m * n['cruise_rpm'] / 60:.0f} m/s, about a seventh of the speed of sound. Slow
  tips are what keep it quiet.
- **Stopping cleanly:** the speed controller brakes the motor, the airflow folds the blades back
  along the nose, where their tips end {N.BLADE_CLEARANCE_M * 1000:.0f} mm short of the camera wherever the propeller
  happens to stop (blade tips at {st['folded_blade_tip'] * 1000:.0f} mm from the nose, camera centre at {st['camera'] * 1000:.0f} mm). NJ-1's drag study put
  a stopped but unfolded propeller at about the drag of the whole aircraft, which is why it folds.
- **Motor:** a direct-drive outrunner of about {c.masses['Propulsion']['motor'] * 1000:.0f} g, sized for a steady {N.CLIMB_MS:g} m/s climb:
  {c.motor_peak_w:.0f} W from the battery at full power. Cruise needs {a.propulsion_w:.0f} W. Its weight is scaled from the
  {N.MOTOR_REF_NAME} (128 g, 0.84 N m for three minutes) by the torque the climb needs; no specific
  motor is chosen yet. The second pass's hand-launch motor was {second.masses['Propulsion']['motor'] * 1000:.0f} g and {second.motor_peak_w:.0f} W.
- **Gliding:** with the propeller folded the aircraft sinks at {g['sink_ms']:.2f} m/s at {a.cruise_ms:.0f} m/s, a glide
  ratio of {g['ratio']:.0f}, which is {g['min_per_200m']:.1f} minutes of silent flight for every 200 m of height.

### Battery to thrust

{drive_table(c)}

The hoped-for 70 % does not appear. A quiet propeller is a large, slow one, and a large slow
propeller asks its motor for high torque at low speed, which is where a direct-drive motor
wastes most as heat in its windings. The blade figure (lift to drag of {N.BLADE_LIFT_TO_DRAG:g}) and the
controller figure are assumptions; a thrust stand would settle both.

### Propeller size against motor, noise and endurance

{prop_table(c)}

Endurance barely moves with propeller size: a smaller propeller needs a lighter motor but is a
little less efficient, and the two cancel. Noise does move, by about 2 dB per 100 mm. So the
propeller is chosen for quietness, at the study's proportion of a fifth of the span. Going
larger pushes the folded blade tips into the camera.

## Camera bay

- **Camera:** {N.CAMERA_NAME}: {N.CAMERA_KG * 1000:.0f} g, {N.CAMERA_WIDTH_M * 1000:.0f} mm wide and {N.CAMERA_HEIGHT_M * 1000:.0f} mm tall, daylight
  camera with 180x zoom and a 1280 x 1024 thermal camera, sealed to IP65. It draws {N.CAMERA_W:.0f} W on
  average and up to {N.CAMERA_PEAK_W:.0f} W. Other cameras of the same class fit the same bay.
- **Position:** under the belly, {st['camera'] * 1000:.0f} mm from the nose: behind the folded blade tips and
  {(st['wing_le'] - bal['camera_span_m'][1]) * 1000:.0f} mm ahead of the wing, so that there is room above it to lift it. The nose is
  {(N.FUSELAGE_LEN_PER_SPAN - P.FUSELAGE_LEN_PER_SPAN) * d.span_m * 1000:.0f} mm longer than NJ-1's proportions to make that gap. The camera is {(bal['cg_x_m'] - st['camera']) * 1000:.0f} mm ahead
  of the centre of gravity, so a lighter camera needs the battery slid forward to rebalance.
- **Lift:** the camera rides on a servo lift with {N.CAMERA_STROKE_M * 1000:.0f} mm of travel. Lowered for flight, {N.CAMERA_BALL_BELOW_M * 1000:.0f} mm
  of the ball is in the airflow. Raised for launch and landing, the whole camera is inside the
  pod, {(N.CAMERA_STROKE_M - N.CAMERA_BALL_BELOW_M) * 1000:.0f} mm above the belly line, with two {N.SKID_DEPTH_M * 1000:.0f} mm skid rails ahead of the opening. The
  first pass's round {first.design.fuselage_dia_m * 1000:.0f} mm pod left {(N.CAMERA_BALL_BELOW_M - N.FIRST_PASS['CAMERA_STROKE_M']) * 1000:.0f} mm of the ball exposed. The opening has no door;
  one would keep dirt out on landing and is left for later.
- **View:** all round below the aircraft. Ahead and level, the pod is in the way.
- **Budget:** {sum(N.PAYLOAD_PARTS.values()):.2f} kg in all: camera {N.CAMERA_KG:.2f}, lift {N.CAMERA_LIFT_KG:.2f}, video and data radio
  {N.VIDEO_LINK_KG:.2f}, mount and cable {N.CAMERA_MOUNT_KG:.2f}. Only the camera's weight is published; the rest is assumed.
- **Drag:** the lowered ball costs {N.drag_table(c)['Camera ball']:.2f} N, {N.drag_table(c)['Camera ball'] / a.drag_n:.0%} of the total.

## Balance

{balance_table(c)}

The battery is placed so that the centre of gravity sits at {bal['cg_frac']:.0%} of the mean chord,
{N.CG_STATIC_MARGIN:.0%} of chord ahead of the point where the aircraft would become unstable (estimated at
{bal['neutral_point_frac']:.0%}). The battery ends up between {bal['battery_span_m'][0] * 1000:.0f} and {bal['battery_span_m'][1] * 1000:.0f} mm from the
nose, inside the pod, behind the camera and under the wing. {"The layout balances without ballast." if bal['battery_fits'] else "**The battery does not fit there; the layout needs rework.**"}

## Launch: bungee or rail

A 7 kg aircraft with a small motor cannot be thrown, so something on the ground has to bring it
to flying speed. Three ways were compared:

{options_table(c)}

**Chosen: the ground bungee with a short cradle.** It is the lightest kit, and it gives the
largest speed margin because the rubber goes on pulling for {N.BUNGEE_STRETCH_M - N.BUNGEE_RAMP_M:.1f} m after the aircraft has left
the cradle. A rail is the fallback for sites with no open lane or no ground to stake; the same
hook position would serve a rail carriage.

### How the launch goes

The aircraft sits on the cradle at {N.BUNGEE_ANGLE_DEG:g} degrees with the propeller folded and the motor off. A ring
on the line sits on an open hook under the pod, ahead of the balance point. A foot pedal lets it
go. The line falls off the hook when it goes slack, and the motor starts then.

{bungee_table(c)}

- **Speed margin:** the line drops off at {b['release_ms']:.1f} m/s, {b['margin']:.0%} above the {N.STALL_MS:g} m/s stall and above the
  {a.cruise_ms:.0f} m/s cruise. The aircraft is then {b['height_m']:.1f} m above where it started and carries enough spare
  speed to trade for about {(b['release_ms'] ** 2 - a.cruise_ms ** 2) / (2 * G):.0f} m of height before the motor has done anything.
- **It leaves the cradle at {b['ramp_exit_ms']:.1f} m/s, just under the stall,** but the rubber is still pulling at more
  than three times its weight, and the model shows no height lost.
- **Load:** {b['peak_g']:.1f} g along the fuselage for under a second. The hook mount, the battery restraint and
  the camera lift must be designed for it; {N.LAUNCH_HOOK_KG * 1000:.0f} g is allowed for the hook. The camera's own limit for
  this is not published and must be asked of the maker.
- Still air is assumed. Launch into the wind; a tail wind eats the margin one for one.

### The kit a small crew carries

{kit_table()}

- **Rubber:** {N.BUNGEE_RUBBER_M:g} m of latex tube with about {kit['rubber_area_mm2']:.0f} mm2 of rubber in its wall (for example 20 mm outside,
  12 mm bore), stretched to three times its length for a {N.BUNGEE_PULL_N:.0f} N pull. Then {N.BUNGEE_LINE_M:g} m of line.
- **Size:** the cradle folds to two 0.75 m halves; everything else goes in a small bag. It all
  fits in the aircraft's case.
- **Setup, two people, about five minutes:** drive the stake, lay the rubber and line down wind,
  stand the cradle {kit['lane_m']:.0f} m from the stake, peg the foot release, put the aircraft on, walk the line
  back and hook on. One person can do it more slowly.
- **Site:** a clear lane {kit['lane_m']:.0f} m long into the wind, clear ahead for the climb, and ground that
  holds a stake against {N.BUNGEE_PULL_N:.0f} N (a vehicle tow point also works).
- **Safety:** nobody stands in line with the rubber, in front or behind. A weak-link and a safety
  pin in the release are needed and are not designed here.

The rubber's stiffness, the cradle weight and the kit weights are my estimates, not products.

## Climb and a missed landing

The motor gives its rated torque at any speed, so thrust is about the same from launch to cruise.

{climb_table(c)}

- **After launch** it climbs at {climbs['cruise speed']['climb_ms']:.1f} m/s and reaches 120 m in about {climb_min_120 * 60:.0f} seconds. The reference
  motor's full-power rating is for three minutes, so one climb to about {N.CLIMB_MS * 180:.0f} m is inside it; higher
  needs a pause or a gentler climb. The continuous rating of a motor this size is not yet known.
- **A missed landing is safe on this model.** At the {land['approach_ms']:.0f} m/s approach speed it climbs at
  {climbs['missed landing, air brakes in']['climb_ms']:.1f} m/s clean, and still {go['climb_ms']:.1f} m/s if the air brakes stay out. The propeller takes about a
  second to unfold and spin up, so the decision height should allow for it.
- **What was given up:** the hand-launch motor could climb at about 4 m/s. In sinking air
  stronger than {N.CLIMB_MS:g} m/s, or with ice or a fouled propeller, this motor cannot hold height. A motor
  sized for {P.CLIMB_MS:g} m/s, as first proposed, is in the table under "What could still buy hours".

### What the hand launch looked like (second pass, for the record)

{launch_compare(second, first)}

Thrown at 7 m/s the second pass lost half a metre; at 6 m/s it hit the ground. That swing is why
the hand launch was dropped.

## Landing

- **Belly landing** on the two skid rails with the camera raised and the propeller folded.
- Approach at {land['approach_ms']:.0f} m/s. The slide is about {land['slide_m']:.0f} m on dry grass (friction {N.SKID_FRICTION:g}, assumed).
- **The aircraft glides too well to land short without help.** Clean, it needs about
  {land['clean_over_obstacle_m']:.0f} m beyond a {N.OBSTACLE_M:.0f} m tree line. With both ailerons raised as air brakes I assume a
  glide ratio of {N.SPOILERON_GLIDE_RATIO:g}, which gives {land['spoileron_over_obstacle_m']:.0f} m. That figure is a guess to be measured on NJ-1.
- The Puma lands by a deliberate deep stall, dropping nearly vertically. That would suit small
  clearings but puts the load on the camera and the cells. Not designed here; worth a test on NJ-1.

## Transport

{transport_table(c)}

The longest piece is {case_len:.2f} m, so everything fits a case about {case_len + 0.1:.1f} m long, the size
of a ski bag. The wing panels join on carbon tubes with a pin and one connector each; the fuselage
parts at {N.BOOM_JOINT_FRAC:.0%} of its length; the tail panels plug into the boom. No tools are intended.

## Endurance through the year

{season_table(c)}

![Solar output and battery charge through a clear day]({plot})

Each flight starts at sunrise on a full battery and ends when the usable charge is gone. In
midsummer the array carries the whole load for {days['midsummer'].sun_covers_load_h:.1f} hours around noon; at the equinox and
in midwinter it never does, and only slows the drain. Cloud, haze, wind, banking and dust on the
cells all reduce these figures.

## Drag

{drag_rows(c, study)}

N-001 has {a.drag_n / study.drag_n - 1:+.0%} drag at the same speed because it is heavier, its wing is larger and its pod is deeper\n(the first pass had {first.aircraft.drag_n:.2f} N). The
split is the same as NJ-1's: the wing's own drag and the drag that comes with making lift are
three quarters of the total. Best glide ratio is {g['best_ratio']:.0f} at {g['best_speed_ms']:.0f} m/s.

Not counted: the edges of the cell film. NJ-1's drag study found that the front 60 to 70 % of
the upper surface must stay smooth, and the cells sit exactly there. If the film is not flush
the wing's drag will rise; that needs a test panel.

## Noise on the ground

{noise_table(c)}

A quiet rural night is about 25 dBA and a quiet suburb by day about 40 dBA. The propeller figures
come from a general-aviation formula used far below its range: read them as plus or minus 10 dB.
Motor and speed-controller whine are not included and may be the loudest thing on an aircraft
this size. In cruise N-001 is the same as the study's aircraft to within 1 dB. At full power it is
about {n3['climb_dba'] - n3['cruise_dba']:.0f} dB louder than in cruise, for the minute or less of the climb; with the hand-launch motor it was {n2['climb_dba'] - n2['cruise_dba']:.0f} dB.
The bungee launch itself is silent apart from the rubber.

## What could still buy hours

{sensitivity_table()}

- **A gentler climb** saves little: a motor for {P.CLIMB_MS:g} m/s is {(c.masses['Propulsion']['motor'] - gentle.masses['Propulsion']['motor']) * 1000:.0f} g lighter and endurance barely moves.
- **Better blades and controller** is the most a direct drive can plausibly give. A geared
  drive could do better but adds weight and gear whine, and is not modelled.
- **The growth allowance** is not a saving to plan on. It is there because first weight estimates
  usually come in light, as the motor just showed.
- **A 24-cell battery** makes a smaller, lighter aircraft that flies about an hour less in
  every season.
- **The remaining lever on solar is the wing itself:** only about half of it can take whole
  cell strips. Flexible thin-film cells could cover more of the curve at a lower efficiency;
  not studied here.

## Room for an ion-thrust experiment

Not part of this design, and nothing above depends on it. Three provisions cost almost nothing
now: {N.ION_PROVISION['hardpoints']}; {N.ION_PROVISION['power']}; and a note that an
experiment may weigh up to {N.ION_PROVISION['mass_allowance_kg']:.1f} kg, which would come out of the growth allowance. The
earlier studies found ion thrust no quieter than gliding.

## Assumptions to check, most important first

1. **Bungee launch:** a {N.BUNGEE_PULL_N:.0f} N pull from rubber of assumed stiffness, a point-mass model in still
   air, and a {b['peak_g']:.1f} g load the camera and cells must accept. Kit weights are estimates.
2. **Motor and propeller:** motor weight and losses scaled from one real motor to a size not
   yet chosen; blade lift to drag of {N.BLADE_LIFT_TO_DRAG:g}; controller {N.ESC_EFFICIENCY:.0%}. Together {dr['total']:.0%} battery to thrust.
3. **Solar: {P.SOLAR_EFFICIENCY:.0%} of sunlight to the battery bus**, {P.SOLAR_KG_PER_M2:g} kg per m2 for encapsulated cells, and
   cells that survive on a wing skin that flexes.
4. **Structure weights** per square metre of wing, tail and pod.
5. **Camera power:** 15 W average is published; how often it peaks at 75 W is not.
6. **Air brakes:** a glide ratio of {N.SPOILERON_GLIDE_RATIO:g} with both ailerons raised.
7. **Battery pack overhead of {N.PACK_OVERHEAD:.0%}** and cell data from an independent tester.
8. **Camera lift, video link, avionics** weights and power.
9. Everything the sizing study already listed: clear sky, no wind, sea level, cruise at 1.3
   times stall, section data from a calculation and not a wind tunnel.

## Cheapest next tests

1. Fit a strip of cut cells to one NJ-1 wing panel and measure output and drag in flight.
2. Run the motor and a {d.prop_dia_m / 0.0254:.0f} in folding propeller on a thrust stand: static thrust, cruise
   efficiency, and how loud it really is.
3. Bungee-launch a {a.mass_kg:.1f} kg dummy glider off the cradle with a speed gun, before the real aircraft.
4. Raise both ailerons on NJ-1 and measure the glide ratio.

## Sources

{chr(10).join(f"- {text}: {url}" for text, url in SOURCES)}
- Sizing study: `docs/2026-12-27-solar-patrol-sizing.md`. NJ-1 drag study: `quav/drag.py` and its report.

## Rebuild

`python -m quav.n001_report out/n001` writes this report, `n001_three_view.svg`, `n001_day.png` and `n001.step`.
`python -m quav.n001_viewer out/n001_viewer` writes a 3D view of the same model for a web browser.
"""


def write(outdir: str = "out/n001", cad: bool = True) -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    c = N.concept()
    plot_day(c, out / "n001_day.png")
    if cad:
        from . import n001_cad
        asm = n001_cad.build(c)
        asm.export(str(out / "n001.step"))
        n001_cad.three_view(asm, c, str(out / "n001_three_view.svg"))
    path = out / "n001_report.md"
    path.write_text(report(c))
    return path


if __name__ == "__main__":
    print(write(*sys.argv[1:2]))
