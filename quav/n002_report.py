"""N-002 concept report and drawings: python -m quav.n002_report [outdir]"""
import datetime
import math
import pathlib
import sys

from . import n001 as N
from . import n002 as M
from . import perpetual as Q
from . import perpetual_data as D
from .geometry import fuselage_radius, section_points, tail_panel_dims
from .sizing import G

LATITUDES = ((25.0, "south Florida, south Texas"), (32.0, "south-west border"),
             (40.0, "Denver, Philadelphia"), (47.0, "Seattle, North Dakota"))
SPEEDS_MS = (9.0, 12.0, 15.0, 18.0)
LATE_SUMMER = 244                # 1 September
SOURCES = [
    ("Amprius product portfolio, Q4 2026: SiCore SA504 pouch cell, 11.05 Ah, 37.57 Wh, 97.3 g, "
     "390 Wh/kg, 500 cycles at 1C to 80 % (data sheet AMP-TDS-SA504-R1 on pages 26 and 27, read on the"
     " page itself, 28 December 2026)", "https://amprius.com/documents/Amprius_Product_Catalog.pdf"),
    ("Multi-day solar study, which this design starts from", "2026-12-27-multi-day-solar.md"),
    ("N-001 concept, for the camera, cells, motor reference and launch", "2026-12-27-n001-concept.md"),
]


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _date(day: int) -> str:
    d = datetime.date(2026, 1, 1) + datetime.timedelta(days=int(day) - 1)
    return f"{d.day} {d.strftime('%b')}"


def _season(s) -> str:
    return "never" if not s else f"{_date(s[0])} to {_date(s[1])} ({s[2]} days)"


def _kg(kg: float) -> str:
    return f"{kg:.1f} kg ({kg * M.LB:.0f} lb)"


def _m(m: float) -> str:
    return f"{m:.1f} m ({m * 3.28084:.0f} ft)"


def _day(a: Q.Aircraft, **kw):
    return Q.day_night(a, D.clear(**kw))


# --- Tables -----------------------------------------------------------------------------------
def headline_table(c: M.Concept, studied: M.Concept, study: Q.Aircraft) -> str:
    def col(a, cells_share, structure, battery_wh_kg, drive):
        r = _day(a)
        return [_kg(a.mass_kg), _m(a.span_m), f"{a.wing_area_m2:.2f} m2", f"{a.battery_wh:.0f} Wh",
                f"{battery_wh_kg:.0f} Wh/kg", f"{cells_share:.0%}", f"{a.solar_area_m2:.2f} m2",
                f"{structure:.1f} kg", f"{drive:.0%}", f"{a.hotel_w:.0f} W", f"{a.load_w:.0f} W",
                f"{r.solar_wh:.0f} Wh", f"{r.dawn_reserve:.0%}",
                _season(M.season(a)), _season(M.season(a, aged=True))]
    labels = ["All-up weight", "Wingspan", "Wing area", "Battery", "Battery pack", "Solar cells, share of wing",
              "Solar cell area", "Structure and fittings", "Battery to thrust", "Camera, link and avionics draw",
              "Total draw in still air", "Sun collected, clear 21 June", "Battery left at dawn, 21 June",
              "Stays up at 32 N, new battery", "Stays up at 32 N, aged battery"]
    cols = [col(study, study.concept.coverage, study.masses["structure"] + study.masses["wiring"],
                study.concept.battery.wh_per_kg, 0.60)]
    for v in (studied, c):
        a = v.aircraft
        cols.append(col(a, v.solar["coverage"], v.group_kg["Structure"],
                        a.battery_wh / v.group_kg["Battery"], v.drive["total"]))
    return _table(["", "Study (rules of thumb)", "Same wing and battery, real parts",
                   "**N-002 (this design)**"], [[l, *(col[i] for col in cols)] for i, l in enumerate(labels)])


def weight_options_table() -> str:
    rows = []
    for lb in (45.0, 50.0, 55.0):
        v = M.longest_season(lb / M.LB)
        a = v.aircraft
        rows.append((f"{lb:.0f} lb" + (" (N-002)" if lb == M.DESIGN_LB else ""), _kg(a.mass_kg), _m(a.span_m),
                     f"{v.design.aspect_ratio:.0f}", f"{a.battery_wh:.0f} Wh",
                     _season(M.season(a)), _season(M.season(a, aged=True))))
    return _table(["Weight limit", "Weight", "Span", "Aspect ratio", "Battery", "Stays up, new battery",
                   "Stays up, aged battery"], rows)


def lever_table(c: M.Concept) -> str:
    base = M.season(c.aircraft, aged=True)
    rows = [("N-002 as designed", f"{c.mass_kg:.1f}", _season(M.season(c.aircraft)), _season(base), "")]
    cases = [(label, {"constants": k}) for label, k in M.LEVERS]
    cases += [("Wing moulded like N-001's in place of ribs and film", {"build": "moulded"}),
              (f"Ordinary lithium-ion cells ({N.CELL_NAME}), the same weight of battery", {"cell_key": "ordinary"})]
    for label, kw in cases:
        v = M.variant(c, build=kw.get("build"), cell_key=kw.get("cell_key"), **kw.get("constants", {}))
        aged = v["aged"]
        change = (aged[2] if aged else 0) - base[2]
        rows.append((label, f"{v['concept'].mass_kg:.1f}", _season(v["new"]), _season(aged), f"{change:+d}"))
    return _table(["Change", "Weight (kg)", "Stays up, new battery", "Stays up, aged battery",
                   "Days gained, aged"], rows)


def mass_table(c: M.Concept, study: Q.Aircraft) -> str:
    against = {"Camera and link": f"study: {study.masses['payload']:.2f} kg",
               "Battery": f"study: {study.masses['battery']:.2f} kg",
               "Structure": f"study: {study.masses['structure'] + study.masses['wiring']:.2f} kg with wiring",
               "Solar array": f"study: {study.masses['solar']:.2f} kg",
               "Propulsion": f"study: {study.masses['propulsion']:.2f} kg",
               "Avionics": f"study: {study.masses['avionics']:.2f} kg",
               "Growth allowance": "study: none"}
    rows = []
    for group, parts in c.masses.items():
        total = sum(parts.values())
        rows.append((f"**{group}**", f"**{total:.2f}**", f"**{total / c.mass_kg:.0%}**", against[group]))
        if len(parts) > 1:
            rows += [(f"&nbsp;&nbsp;{name}", f"{kg:.2f}", "", "") for name, kg in parts.items()]
    rows.append(("**All-up**", f"**{c.mass_kg:.2f}**", "**100%**", f"study: {study.mass_kg:.2f} kg"))
    return _table(["Part", "kg", "Share", "Against the study"], rows)


def wing_table(c: M.Concept) -> str:
    rows = [(name, f"{kg:.2f}") for name, kg in c.wing["parts_kg"].items()]
    rows.append(("**Wing**", f"**{c.wing['wing_kg']:.2f}**"))
    return _table(["Part of the wing", "kg"], rows)


def balance_table(c: M.Concept) -> str:
    rows = sorted(c.balance["items"].items(), key=lambda kv: kv[1][1])
    return _table(["Item", "kg", "Distance from the nose (mm)"],
                  [(name, f"{m:.2f}", f"{x * 1000:.0f}") for name, (m, x) in rows])


def window_table(c: M.Concept, study: Q.Aircraft) -> str:
    rows = []
    for lat, place in LATITUDES:
        rows.append((f"{lat:.0f} N ({place})", _season(M.season(c.aircraft, lat)),
                     _season(M.season(c.aircraft, lat, aged=True)), _season(M.season(study, lat, aged=True))))
    return _table(["Latitude", "N-002, new battery", "N-002, aged battery", "The study's aircraft, aged battery"], rows)


def ageing_table(c: M.Concept) -> str:
    rows = []
    for health in (1.0, 0.9, 0.8, 0.7):
        kw = {} if health == 1.0 else {"battery_health": health, "cell_health": 0.95}
        r = [_day(c.aircraft, day=d, **kw) for d in (D.MIDSUMMER, LATE_SUMMER)]
        rows.append((f"{health:.0%}", *(f"{x.dawn_reserve:.0%}" if x.continuous else
                                         ("comes down before dawn" if x.dawn_reserve <= 0 else
                                          f"{x.dawn_reserve:.0%}, but the day no longer pays the night back")
                                         for x in r)))
    return _table(["Battery capacity left", "Charge at dawn, 21 June", "Charge at dawn, 1 September"], rows)


def cloud_table(c: M.Concept) -> str:
    def dull(k, **kw):
        n, h = D.dull_days(c.aircraft, k, **kw)
        return f"{max(n, 0)}" + ("" if math.isinf(h) else f" (down after {h:.0f} h)")
    rows = [(label, f"{D.min_clearness(c.aircraft, **kw):.0%}", dull(0.5, **kw), dull(0.25, **kw))
            for label, kw in (("New battery", {}), ("Aged battery", D.AGED))]
    return _table(["21 June at 32 N", "Least sunlight, every day, that still pays the night back",
                   "Days in a row at half sun it flies through", "Days in a row at a quarter sun it flies through"], rows)


def wind_table(c: M.Concept) -> str:
    rows = []
    for v in SPEEDS_MS:
        w = M.at_speed(c, v)
        rows.append((f"{v:.0f} m/s ({v * 1.944:.0f} kt)", f"{w['load_w']:.0f}", f"{w['battery_h']:.0f}",
                     f"yes, {w['reserve']:.0%} left at dawn" if w["continuous"] else "no"))
    return _table(["Airspeed held all day and night", "Draw (W)", "Hours on a full battery alone",
                   "Clear midsummer day still pays for it"], rows)


def drag_rows(c: M.Concept) -> str:
    parts = M.drag_table(c)
    total = sum(parts.values())
    rows = [(k, f"{v:.2f}", f"{v / total:.0%}") for k, v in parts.items() if v > 0.005]
    rows.append(("**Total**", f"**{total:.2f}**", "**100%**"))
    return _table(["Source", "N", "Share"], rows)


def transport_table(c: M.Concept) -> str:
    return _table(["Piece", "Length x width (mm)", "kg each"],
                  [(n, f"{l * 1000:.0f} x {w * 1000:.0f}", f"{kg:.2f}") for n, l, w, kg in M.transport(c)])


# --- Figures ------------------------------------------------------------------------------------
def trace(a: Q.Aircraft, day: int, hours: float = 72.0, step_h: float = 0.05, **kw) -> dict:
    """Array output and battery charge from noon on a full battery, through three days."""
    c = D.clear(day, **kw)
    dec = Q.declination_deg(day)
    load = a.propulsion_w * c.extra_power + a.hotel_w
    cap = a.battery_wh * c.battery_health
    t, charge, ts, sun, soc = 0.0, cap, [], [], []
    from . import patrol as P
    while t < hours:
        s = a.solar_area_m2 * a.solar_efficiency * c.cell_health * P.clear_sky_w_m2(
            P.sun_elevation_rad(c.latitude_deg, dec, (12.0 + t) % 24.0))
        net = s - load
        charge = max(0.0, min(cap, charge + net * step_h * (Q.CHARGE_EFFICIENCY if net > 0 else 1.0)))
        ts.append(t), sun.append(s), soc.append(charge / a.battery_wh * 100)
        t += step_h
    return {"t": ts, "sun": sun, "soc": soc, "load": load}


def plot_days(c: M.Concept, path: pathlib.Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a = c.aircraft
    cases = [("21 June, new battery", D.MIDSUMMER, {}, "#c8553d", "-"),
             ("23 September, new battery", D.EQUINOX, {}, "#5b8c3a", "-"),
             ("23 September, aged battery", D.EQUINOX, D.AGED, "#5b8c3a", "--"),
             ("21 December, new battery", 355, {}, "#1b6ca8", "-")]
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(8.0, 6.2), sharex=True)
    for label, day, kw, colour, style in cases:
        t = trace(a, day, **kw)
        if style == "-":
            top.plot(t["t"], t["sun"], color=colour, label=label.split(",")[0])
        bottom.plot(t["t"], t["soc"], color=colour, linestyle=style, label=label)
    load = a.propulsion_w * M.REAL_POWER + a.hotel_w
    top.axhline(load, color="0.3", linewidth=0.8, linestyle="--")
    top.text(11.0, load + 14, f"draw {load:.0f} W", fontsize=8, color="0.3")
    top.set_ylabel("Solar array output (W)")
    top.set_title("N-002 under a clear sky at 32 N, starting at noon on a full battery")
    top.legend(fontsize=8, frameon=False)
    bottom.set_ylabel("Battery charge (% of a new battery)")
    bottom.set_xlabel("Hours after noon on the first day")
    bottom.set_xticks(range(0, 73, 12))
    bottom.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4)
    for ax in (top, bottom):
        ax.grid(alpha=0.3)
        for night in range(3):
            ax.axvspan(7 + 24 * night, 17 + 24 * night, color="0.5", alpha=0.08, linewidth=0)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="#ffffff")
    plt.close(fig)


def plot_three_view(c: M.Concept, path: pathlib.Path) -> None:
    """Top, front and side outlines drawn from the model's own dimensions. Not a 3D model."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Ellipse, Polygon, Rectangle
    d, b, sol = c.design, c.balance, c.solar
    half, chord, length = d.span_m / 2, d.mean_chord_m, d.fuselage_len_m
    le, panel = b["wing_le_m"], sol["panel_m"]
    tail = tail_panel_dims(d)
    t_len, t_root, t_tip = tail["length_mm"] / 1000, tail["root_mm"] / 1000, tail["tip_mm"] / 1000
    dih = math.radians(tail["dihedral_deg"])
    tail_le = b["wing_qc_m"] + d.tail_arm_m - 0.25 * t_root
    ink, cell_c, light = "#22303c", "#1b6ca8", "#8a9aa8"
    fig = plt.figure(figsize=(11.0, 9.0))
    top = fig.add_axes([0.04, 0.42, 0.92, 0.55])
    front = fig.add_axes([0.04, 0.22, 0.92, 0.18])
    side = fig.add_axes([0.04, 0.02, 0.92, 0.18])

    # top view: span across the page, nose up
    xs = [length * i / 200 for i in range(201)]
    w = [fuselage_radius(x, length, M.POD_WIDTH_M / 2, d.pod_end_frac, d.boom_start_frac) for x in xs]
    top.add_patch(Polygon([(wi, -x) for x, wi in zip(xs, w)] + [(-wi, -x) for x, wi in zip(xs[::-1], w[::-1])],
                          closed=True, facecolor="#e9edf0", edgecolor=ink, linewidth=1.0))
    top.add_patch(Rectangle((-half, -le - chord), 2 * half, chord, facecolor="#f6f7f8", edgecolor=ink, linewidth=1.0))
    for y, whole, strips in sol["columns"]:
        for sign in (1, -1):
            x0 = y if sign > 0 else -y - N.CELL_SPAN_M
            z = le + N.CELL_FRONT_FRAC * chord
            for k in range(whole):
                top.add_patch(Rectangle((x0, -z - N.CELL_SPAN_M), N.CELL_SPAN_M, N.CELL_SPAN_M,
                                        facecolor=cell_c, edgecolor="white", linewidth=0.2))
                z += N.CELL_SPAN_M + N.CELL_GAP_M
            for k in range(strips):
                top.add_patch(Rectangle((x0, -z - N.CELL_STRIP_M), N.CELL_SPAN_M, N.CELL_STRIP_M,
                                        facecolor="#4f93c4", edgecolor="white", linewidth=0.2))
                z += N.CELL_STRIP_M + N.CELL_GAP_M
    for k in (0.5, 1.5):
        for sign in (1, -1):
            top.plot([sign * k * panel] * 2, [-le, -le - chord], color=ink, linewidth=0.8)
    hinge = le + N.HINGE_FRAC * chord
    for sign in (1, -1):
        top.plot([sign * sol["aileron_from_m"], sign * (half - 0.02)], [-hinge, -hinge], color=ink, linewidth=0.8)
        top.plot([sign * sol["aileron_from_m"]] * 2, [-hinge, -le - chord], color=ink, linewidth=0.8)
        reach = t_len * math.cos(dih)
        top.add_patch(Polygon([(0, -tail_le), (sign * reach, -tail_le - 0.25 * (t_root - t_tip)),
                               (sign * reach, -tail_le - 0.25 * (t_root - t_tip) - t_tip), (0, -tail_le - t_root)],
                              closed=True, facecolor="#f6f7f8", edgecolor=ink, linewidth=1.0))
    top.plot([-M.PROP_DIA_M / 2, M.PROP_DIA_M / 2], [-0.02, -0.02], color=light, linewidth=1.0)
    top.annotate("", (-half, 0.22), (half, 0.22), arrowprops={"arrowstyle": "<->", "color": ink, "linewidth": 0.7})
    top.text(0, 0.27, f"span {d.span_m:.2f} m ({d.span_m * 3.28084:.1f} ft)", ha="center", fontsize=9, color=ink)
    top.annotate("", (half + 0.18, -le), (half + 0.18, -le - chord),
                 arrowprops={"arrowstyle": "<->", "color": ink, "linewidth": 0.7})
    top.text(half + 0.24, -le - chord / 2, f"chord\n{chord * 1000:.0f} mm", va="center", fontsize=8, color=ink)
    top.annotate("", (-half - 0.18, 0), (-half - 0.18, -length),
                 arrowprops={"arrowstyle": "<->", "color": ink, "linewidth": 0.7})
    top.text(-half - 0.24, -length / 2, f"length {length:.2f} m", va="center", ha="right", fontsize=8, color=ink,
             rotation=90)
    fig.text(0.04, 0.945, f"Five wing panels of {panel:.2f} m. {sol['whole']} whole cells and {sol['strips']} cut strips, "
             f"{sol['coverage']:.0%} of the wing. Ailerons on the outer {half - sol['aileron_from_m']:.2f} m of each side.",
             fontsize=8.5, color=ink)
    top.set_xlim(-half - 0.6, half + 0.75)
    top.set_ylim(-length - 0.1, 0.42)

    # front view
    up = math.radians(N.TIP_DIHEDRAL_DEG)
    zw = 0.6 * M.POD_DEPTH_M / 2
    y1 = 1.5 * panel
    for sign in (1, -1):
        front.plot([0, sign * y1], [zw, zw], color=ink, linewidth=2.0)
        front.plot([sign * y1, sign * half], [zw, zw + (half - y1) * math.tan(up)], color=ink, linewidth=2.0)
        front.plot([0, sign * t_len * math.cos(dih)], [0, t_len * math.sin(dih)], color=ink, linewidth=1.4)
    front.add_patch(Ellipse((0, 0), M.POD_WIDTH_M, M.POD_DEPTH_M, facecolor="#e9edf0", edgecolor=ink, linewidth=1.0))
    front.add_patch(Circle((0, 0), M.PROP_DIA_M / 2, facecolor="none", edgecolor=light, linewidth=0.8, linestyle="--"))
    front.add_patch(Circle((0, -M.POD_DEPTH_M / 2 - 0.02), N.CAMERA_WIDTH_M / 2, facecolor=ink, edgecolor=ink))
    front.text(half, zw + (half - y1) * math.tan(up) + 0.08, f"outer panels raised {N.TIP_DIHEDRAL_DEG:.0f} degrees",
               ha="right", fontsize=8, color=ink)
    front.set_xlim(-half - 0.6, half + 0.75)
    front.set_ylim(-0.55, 1.0)

    # side view, nose to the left
    r = [fuselage_radius(x, length, M.POD_DEPTH_M / 2, d.pod_end_frac, d.boom_start_frac) for x in xs]
    side.add_patch(Polygon(list(zip(xs, r)) + [(x, -ri) for x, ri in zip(xs[::-1], r[::-1])], closed=True,
                           facecolor="#e9edf0", edgecolor=ink, linewidth=1.0))
    upper, lower = section_points(d.wing_section)
    side.add_patch(Polygon([(le + x * chord, zw + z * chord) for x, z in upper]
                           + [(le + x * chord, zw + z * chord) for x, z in lower[::-1]], closed=True,
                           facecolor="#f6f7f8", edgecolor=ink, linewidth=1.0))
    rise = t_len * math.sin(dih)
    side.add_patch(Polygon([(tail_le, 0), (tail_le + 0.25 * (t_root - t_tip), rise),
                            (tail_le + 0.25 * (t_root - t_tip) + t_tip, rise), (tail_le + t_root, 0)], closed=True,
                           facecolor="#f6f7f8", edgecolor=ink, linewidth=1.0))
    side.add_patch(Circle((b["camera_x_m"], -M.POD_DEPTH_M / 2 - 0.02), N.CAMERA_WIDTH_M / 2, facecolor=ink))
    front_b, back_b = b["battery_span_m"]
    side.add_patch(Rectangle((front_b, -0.07), back_b - front_b, 0.10, facecolor="#c8553d", edgecolor="none", alpha=0.8))
    side.plot([0.02, 0.02], [-M.PROP_DIA_M / 2, M.PROP_DIA_M / 2], color=light, linewidth=1.0)
    side.plot([b["cg_x_m"]], [zw + 0.12], marker="v", color=ink, markersize=5)
    side.text(b["cg_x_m"], zw + 0.17, "balance point", ha="center", fontsize=8, color=ink)
    side.text(b["camera_x_m"], -0.30, "camera", ha="center", fontsize=8, color=ink)
    side.text(0.5 * (front_b + back_b), -0.30, "battery", ha="left", fontsize=8, color="#c8553d")
    side.set_xlim(-0.6, 2 * half + 0.75)
    side.set_ylim(-0.55, 1.0)
    for ax in (top, front, side):
        ax.set_aspect("equal")
        ax.axis("off")
    fig.text(0.04, 0.975, f"N-002 concept: {c.mass_kg:.1f} kg ({c.mass_kg * M.LB:.0f} lb), outlines from the model's "
             "dimensions, not a 3D model", fontsize=10, color=ink)
    fig.savefig(path, dpi=150, facecolor="#ffffff")
    plt.close(fig)


# --- Report -------------------------------------------------------------------------------------
def report(c: M.Concept | None = None) -> str:
    c = c or M.concept()
    studied, study = M.as_studied(), M.study_aircraft()
    a, d, b, sol, w = c.aircraft, c.design, c.balance, c.solar, c.wing
    new, aged = M.season(a), M.season(a, aged=True)
    s_new, s_aged = M.season(study), M.season(study, aged=True)
    st_new, st_aged = M.season(studied.aircraft), M.season(studied.aircraft, aged=True)
    fifty, fiftyfive = M.longest_season(50.0 / M.LB), M.longest_season(55.0 / M.LB)
    mid, eq, winter = _day(a), _day(a, day=LATE_SUMMER), _day(a, day=355)
    windy, gale = M.at_speed(c, SPEEDS_MS[2]), M.at_speed(c, SPEEDS_MS[3])
    la, no, ld = M.launch(c), M.noise(c), M.landing(c)
    weak = M.launch(c, pull_n=0.8 * M.BUNGEE_PULL_N)
    tail = tail_panel_dims(d)
    night_depth = 1.0 - mid.dawn_reserve
    pack_wh_kg = a.battery_wh / c.group_kg["Battery"]
    parallel = c.cells // M.SERIES
    volts = M.CELL_WH / 11.05
    peak_w = sol["area_m2"] * M.SOLAR_EFFICIENCY * 1000.0
    moulded = M.variant(c, build="moulded")
    piece = max(M.transport(c), key=lambda p: p[1])
    return f"""# N-002: concept design of the multi-day solar aircraft, first pass

Date: 2026-12-28. Model: `quav/n002.py`, this report and its drawings from `quav/n002_report.py`.
The day and night energy balance is the multi-day study's (`quav/perpetual.py`), unchanged. Every
figure is model output at sea-level density under a clear sky. Nothing here has been built or
measured.

Scope: an unarmed aircraft that watches and reports. The only payload is a camera. N-001 stays
the main aircraft; N-002 is a second model beside it.

## Answer

**At 45 lb, with real parts, N-002 flies through the night from {_date(new[0])} to {_date(new[1])} at 32 N,
and from {_date(aged[0])} to {_date(aged[1])} once its battery has aged. That is {new[2]} and {aged[2]} days a
year. The study promised {s_new[2]} and {s_aged[2]}.** The weight held. The energy did not.

- **N-002 is {_kg(a.mass_kg)} with a {_m(a.span_m)} wing {d.mean_chord_m * 1000:.0f} mm wide**, a
  {a.battery_wh:.0f} Wh battery of {c.cells} silicon-anode cells, and {sol['area_m2']:.1f} m2 of solar cells.
  It stalls at {a.stall_ms:.1f} m/s and cruises at {a.cruise_ms:.1f} m/s ({a.cruise_ms * 1.944:.0f} knots).
- **On a clear 21 June it has {mid.dawn_reserve:.0%} of its battery left at dawn** and is full again by
  {mid.full_at_solar_hour:.1f} h solar time. On 1 September it has {eq.dawn_reserve:.0%} left and is full again by
  {eq.full_at_solar_hour:.1f} h. By the September equinox the day no longer pays the night back.
- **The study's own wing and battery, weighed from real parts, came to {_kg(studied.mass_kg)}** against the
  study's {_kg(study.mass_kg)}, but stayed up only {st_new[2]} days new and {st_aged[2]} aged. N-002's
  longer, narrower wing wins back {aged[2] - st_aged[2]} of those days at the same weight.
- **Two things took most of the season away:** fewer solar cells fit than the study assumed
  ({sol['coverage']:.0%} of the wing, not 80 %), and the camera, video link and avionics draw {a.hotel_w:.0f} W, not 23 W.
  A growth allowance the study did not carry took a little more.
- **The study's season comes back at 50 to 55 lb**: {_kg(fifty.mass_kg)} and {_m(fifty.aircraft.span_m)} stays up
  {M.season(fifty.aircraft, aged=True)[2]} days aged, and {_kg(fiftyfive.mass_kg)} and {_m(fiftyfive.aircraft.span_m)}
  stays up {M.season(fiftyfive.aircraft, aged=True)[2]}. Both wings are very long and narrow, and 55 lb is the
  legal limit for a small drone, so the second has no room to grow.
- **It only works if the wing is built light.** N-002's wing is ribs, a nose skin and film, like
  AtlantikSolar's, at {w['kg_per_m2']:.2f} kg per m2. Moulded like N-001's it weighs
  {moulded['concept'].mass_kg:.1f} kg and stays up {moulded['aged'][2] if moulded['aged'] else 0} days aged.
- **It is still a fair-weather summer aircraft.** On 21 December it collects {winter.solar_wh / winter.used_wh:.0%} of
  what it uses. Holding position against a {SPEEDS_MS[2]:.0f} m/s ({SPEEDS_MS[2] * 1.944:.0f} knot) wind all day and night leaves
  {windy['reserve']:.0%} at a midsummer dawn; against {SPEEDS_MS[3]:.0f} m/s it comes down.

{headline_table(c, studied, study)}

"Stays up" means a clear sky every day, with a tenth of the battery left at dawn, and 15 % added to
propulsion power for real air. "Aged" is a battery at 80 % of its capacity and cells at 95 %.

![Outline drawing](n002_three_view.png)

## Why the season shrank

The study used rules fitted to AtlantikSolar. Each one was checked against a part:

| | Study | N-002 | Effect |
|---|---|---|---|
| Solar cells, share of wing | 80% | {sol['coverage']:.0%} | The largest loss from the study. Whole 125 mm cells leave gaps at the nose, the trailing edge, the ailerons, the joints and the tips |
| Camera, video link and avionics | 23 W | {a.hotel_w:.0f} W | N-001's parts: the camera's published 15 W, 6 W for the link, 10 W of avionics. It runs all night |
| Battery pack | 350 Wh/kg | {pack_wh_kg:.0f} Wh/kg | A real 390 Wh/kg cell with an assumed {M.PACK_OVERHEAD:.0%} for the pack. Close to the study |
| Battery to thrust | 60% | {c.drive['total']:.0%} | Worked out from a propeller and a motor. Close to the study |
| Structure, fittings and wiring | {study.masses['structure'] + study.masses['wiring']:.1f} kg | {c.group_kg['Structure']:.1f} kg | Counted from parts, with the light wing |
| Growth allowance | none | {c.group_kg['Growth allowance']:.2f} kg | 3 % of everything else, as N-001 |

What each of these is worth, changed one at a time on N-002 without resizing it:

{lever_table(c)}

- **Fitting as many cells as the study assumed adds four weeks with a new battery and nothing with an
  aged one.** N-002 is sized so that the sun and the battery run short on about the same date. More
  sun alone leaves the aged battery as the limit, and the extra cells add weight. I do not see how to
  reach 80 % with whole cells and ailerons anyway; smaller cells or a flexible laminate might.
- **Better cells would do the most**, at something like twenty times the price. Their efficiency and
  weight are makers' claims that I have not checked.
- **The allowance for real air matters as much as anything on the aircraft.** It is one number, taken
  from one flight of AtlantikSolar. Measuring it is the cheapest way to learn the real season.
- **Running the camera at lower power at night** is worth about two weeks. I do not know whether the
  camera has a low-power mode; its maker publishes only an average.
- **Removing the ailerons gains little** and gives up roll control in gusts, so they stay.
- **Ordinary lithium-ion cells do not work**: the aged battery cannot last a night at any time of year.

## More weight buys the season back

{weight_options_table()}

Each row is the wing and battery that stay up the most days a year with an aged battery, under that
weight; the best one under 55 lb weighs {fiftyfive.mass_kg * M.LB:.0f} lb. The search prefers a longer, narrower wing every time: span gives both low drag and room for
cells. An aspect ratio of {fifty.design.aspect_ratio:.0f} is past AtlantikSolar's 18.7 and close to a competition
sailplane's. This model does not check twisting or flutter, which is what limits such wings.

## Layout

- **N-001's layout, stretched:** pod and tail boom, shoulder wing, V-tail, folding propeller on the nose,
  the same camera bay under the belly, the same avionics.
- **Wing:** {d.span_m:.2f} m span, constant {d.mean_chord_m * 1000:.0f} mm chord, {a.wing_area_m2:.2f} m2, aspect ratio
  {d.aspect_ratio:.1f}, SD7037 section. Five panels of {sol['panel_m']:.2f} m; the two outer ones are raised
  {N.TIP_DIHEDRAL_DEG:.0f} degrees. Ailerons on the outer {d.span_m / 2 - sol['aileron_from_m']:.2f} m of each side. A constant
  chord costs a few percent in drag against a tapered wing and lets every cell be a whole cell in a
  straight row.
- **Tail:** V-tail, two panels {tail['length_mm'] / 1000:.2f} m long, {tail['area_m2']:.2f} m2 in total, on a
  {d.tail_arm_m:.2f} m arm.
- **Fuselage:** {d.fuselage_len_m:.2f} m long, the same {M.POD_WIDTH_M * 1000:.0f} by {M.POD_DEPTH_M * 1000:.0f} mm pod
  as N-001. From the nose: motor, avionics, camera, battery, then the boom. The battery sits
  {b['battery_span_m'][0] * 1000:.0f} to {b['battery_span_m'][1] * 1000:.0f} mm from the nose, under the front of the wing.

## Weight

{mass_table(c, study)}

Structure and fittings are {c.group_kg['Structure'] / c.mass_kg:.0%} of the weight and the battery is
{c.group_kg['Battery'] / c.mass_kg:.0%}. AtlantikSolar flew at 22 % and 42 %; N-001 is at 35 % and 33 %.

## Wing structure

{wing_table(c)}

- **Build:** a sandwich skin round the nose back to the spar at {M.DBOX_FRAC:.0%} of chord, ribs every
  {M.RIB_PITCH_M * 1000:.0f} mm behind it, film on the underside, and the solar laminate closing the top. This is how
  AtlantikSolar and most aircraft of this kind are built. It is {w['kg_per_m2']:.2f} kg per m2 of wing;
  N-001's moulded wing counted from its parts is 1.07.
- **Spar:** two carbon caps {M.CAP_WIDTH_M * 1000:.0f} mm wide and a foam web, {w['spar_depth_m'] * 1000:.0f} mm deep. Sized for
  {M.LIMIT_G:.0f} g with a safety factor of {M.SAFETY_FACTOR}; the bending at the root is {w['root_moment_nm']:.0f} N m.
  {"Stiffness decides the caps, not strength: they are thickened until the tips rise no more than " + f"{w['tip_rise_1g_m'] * 1000:.0f} mm in level flight." if w['stiffness_governs'] else "Strength decides the caps."}
- **Joiners:** four, one at each panel joint, {w['joiners_kg']:.2f} kg together.
- **Not checked:** twisting, flutter, the skin between ribs under the cells, handling loads on the
  ground, and whether cells survive on a wing that flexes this much. A wing this light is the
  hardest part of the aircraft to build, and the {M.LIMIT_G:.0f} g case is my assumption. Estimates from simple
  beam theory; a structures engineer must check them before anything is made.

## Solar cells

- **Cells:** the same Maxeon back-contact cells as N-001. {sol['whole']} whole cells in rows of
  three along the wing, and {sol['strips']} strips (a third of a cell) filling what is left of the chord:
  {sol['area_m2']:.2f} m2, {sol['coverage']:.0%} of the wing, {sol['stc_w']:.0f} W rated in lab conditions.
- **Kept clear, as on N-001:** the front 7 % of chord and the rear 10 %, the ailerons and a margin ahead
  of their hinge, {N.JOINT_KEEPOUT_M * 1000:.0f} mm each side of every joint, the wing bolts and the tips.
- **In flight:** the model takes {M.SOLAR_EFFICIENCY:.0%} of the sunlight on the cells as power at the battery,
  about {peak_w:.0f} W with the sun overhead. One tracker per panel.
- **Not designed:** how the cells are wired into strings. At N-001's 18 to 25 V this array delivers
  about {peak_w / 21.0:.0f} A, which is why the wiring is taken at AtlantikSolar's measured weight per metre.
  A higher battery voltage would save copper and is worth a look.

## Battery

- **Cell:** {M.CELL_NAME}, a silicon-anode pouch cell: 11.05 Ah, {M.CELL_WH} Wh, {M.CELL_KG * 1000:.1f} g,
  {M.CELL_WH_PER_KG:.0f} Wh/kg, from the maker's catalogue.
- **Pack:** {M.SERIES} in series and {parallel} in parallel, {c.cells} cells, {a.battery_wh:.0f} Wh,
  {c.group_kg['Battery']:.2f} kg with an assumed {M.PACK_OVERHEAD:.0%} for tabs, frames, balance board and case:
  {pack_wh_kg:.0f} Wh/kg. About {M.SERIES * volts:.0f} V nominal.
- **Shape:** cells on edge in blocks of {M.CELLS_PER_BLOCK}, {b['pack_length_m'] * 1000:.0f} mm long in the pod.
- **Load:** {a.load_w * 1.0 / (M.SERIES * volts):.0f} A in cruise, which empties the pack in about
  {a.battery_wh / a.load_w:.0f} hours. Very gentle for these cells.
- **Life is the open question.** The maker gives {M.CELL_CYCLES} cycles to 80 % at a full discharge every hour.
  N-002 takes out {night_depth:.0%} each midsummer night over about {mid.night_h:.0f} hours. A season of
  {new[2]} nights is {new[2]} cycles, so the "aged" figures in this report may arrive in the third season
  or sooner. Slow, partial cycles usually last longer, but I found no data for this cell used this way.
- **It does not need to be held under pressure.** The data sheet asks for none, and its cycle chart
  shows nearly the same life with and without. The cells in the same catalogue that need it say so.
- **Cold:** the data sheet allows charging from 0 to 45 C and discharge from -20 to 60 C. The first
  sun of the day arrives after the coldest hour, so a dawn below freezing needs a heater or a late start
  to charging. Neither is in the weight or the energy budget.
- **Not checked:** its price.

## Propeller and motor

- **Propeller:** two folding blades, {M.PROP_DIA_M * 1000:.0f} mm across, turning at {no['cruise_rpm']:.0f} rpm in
  cruise with the tips at {no['tip_ms']:.0f} m/s.
- **Motor:** direct drive, {c.masses['Propulsion']['motor'] * 1000:.0f} g, sized by torque for a steady
  {M.CLIMB_MS:.0f} m/s climb: {c.motor_peak_w:.0f} W at full power. Cruise needs {a.propulsion_w:.0f} W. Scaled from
  the same reference motor as N-001; no specific motor is chosen.
- **Battery to thrust in cruise: {c.drive['total']:.0%}** (propeller {c.drive['prop']:.0%}, motor {c.drive['motor']:.0%},
  controller {c.drive['esc']:.0%}). A motor big enough to climb is lightly loaded in cruise. AtlantikSolar
  used a gearbox for this reason; one is not modelled here.
- **Noise below at 120 m:** {no['cruise_dba']:.0f} dBA in cruise from the propeller, {no['glide_db']:.0f} dB gliding,
  {no['climb_dba']:.0f} dBA at full power. The same formula as N-001, good to about 10 dB either way.

## Drag in cruise

{drag_rows(c)}

The glide ratio at cruise speed is {ld['glide_ratio']:.0f} with the propeller folded.

## Balance

{balance_table(c)}

The wing is placed so that the battery sits just behind the camera bay with the centre of gravity at
{b['cg_frac']:.0%} of the chord, {M.CG_STATIC_MARGIN:.0%} of chord ahead of the point where the aircraft would become
unstable. It balances without ballast.

## Launch, landing and transport

- **Launch:** N-001's ground bungee with a stronger rubber ({M.BUNGEE_PULL_N:.0f} N) and a {M.BUNGEE_RAMP_M:.0f} m cradle.
  The aircraft leaves the cradle at {la['ramp_exit_ms']:.1f} m/s and the line drops off at {la['release_ms']:.1f} m/s,
  {la['margin']:.0%} above the stall, after {la['peak_g']:.1f} g. With rubber 20 % weak the margin is
  {weak['margin']:.0%}. The stall is slower than N-001's, so less speed is needed, but a {d.span_m:.0f} m wing
  starting this low needs flat ground and no cross wind. A car-roof launch, which the K1000ULE uses, is
  the alternative.
- **Landing:** on the belly at {ld['approach_ms']:.1f} m/s, sliding about {ld['slide_m']:.0f} m. It glides too well to land
  short: {ld['clean_over_obstacle_m']:.0f} m beyond a 15 m tree line clean, {ld['brakes_over_obstacle_m']:.0f} m with the
  ailerons raised as brakes (assumed, as N-001).
- **Transport:**

{transport_table(c)}

The longest piece is the {piece[0].lower()} at {piece[1]:.2f} m; it could be made in two. The pod is heavy
because the battery is in it, and the battery lifts out.

## Where and when it stays up

{window_table(c, study)}

![Solar output and battery charge through three days](n002_days.png)

### Ageing

{ageing_table(c)}

### Cloud

{cloud_table(c)}

Each run starts with a full battery at noon. One properly overcast day is about all it survives, so
it has to be brought home ahead of weather, at {a.cruise_ms:.0f} m/s.

### Wind

{wind_table(c)}

## Assumptions to check, most important first

1. **The light wing.** {w['kg_per_m2']:.2f} kg per m2 from gauges I chose, a {M.LIMIT_G:.0f} g load case, and no check
   of twisting or flutter.
2. **15 % on propulsion power for real air**, from one aircraft's one flight.
3. **Battery life** under nightly slow cycling, and the {M.PACK_OVERHEAD:.0%} pack overhead.
4. **Cell capacity is the maker's typical figure**, 37.57 Wh. The data sheet's minimum is 36.72 Wh,
   2 % less. The figures were read on the data sheet page itself on 28 December 2026 and match.
5. **Solar: {M.SOLAR_EFFICIENCY:.0%} of sunlight to the battery** on a level wing, and cells that survive on a
   flexing wing. The raised outer panels and banking are not counted.
6. **Camera power:** 15 W average is published; 6 W for the link and 10 W of avionics are assumed.
   A link that reaches beyond sight may draw more.
7. **Motor and propeller** scaled from one reference motor; blade and controller figures assumed.
8. **Everything the study listed:** clear sky, sea level, a cruise only 16 % above the stall, section
   data from a calculation and not a wind tunnel, no rising or sinking air.

## Cheapest next tests

1. Build one {sol['panel_m']:.1f} m wing panel the light way with cells on it. Weigh it, load it to {M.LIMIT_G:.0f} g
   with sandbags, and measure its output in the sun. This settles the two numbers that decide the design.
2. Cycle six SA504 cells on the bench through simulated nights and days, warm and cold.
3. Measure the camera's real draw through a night, including any standby mode.
4. Fly N-001 for an hour in ordinary air and compare its draw with the model, to replace the 15 %.

## Not done in this pass

A 3D model and STEP file, the wiring of the cells into strings, a structure check of the body and
tail from their parts (their weights are area rules carried from N-001), and the US rules, which the
study covers and which have not changed.

## Sources

""" + "\n".join(f"- {t}: {u}" for t, u in SOURCES) + """

## Rebuild

`python -m quav.n002_report out/n002` writes this report, `n002_three_view.png` and `n002_days.png`.
"""


def write(outdir: str = "out/n002") -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    c = M.concept()
    plot_three_view(c, out / "n002_three_view.png")
    plot_days(c, out / "n002_days.png")
    path = out / "n002_report.md"
    path.write_text(report(c))
    return path


if __name__ == "__main__":
    print(write(*sys.argv[1:2]))
