"""N-001 in the browser: python -m quav.n001_viewer [outdir] [--inline]

Turns the CadQuery model in quav.n001_cad into triangles and writes a small web
page that shows them: rotate, zoom, show or hide the main parts, and read the
key dimensions and weights. Everything on the page comes from quav.n001, so
running this again after a design change refreshes the view.

Writes index.html and model.json. A browser will not load model.json from a
file:// address, so either serve the folder (python -m http.server -d out/n001_viewer)
or pass --inline to get one self-contained index.html.

An unarmed observation aircraft: the only payload is a camera.
"""
import datetime
import json
import pathlib
import subprocess
import sys

from . import n001 as N
from . import n001_cad
from . import n001_structure as S

TEMPLATE = pathlib.Path(__file__).parent / "viewer" / "n001_viewer.html"
INLINE_MARK = "<!--MODEL-->"
TOLERANCE_MM = 0.15       # how far a flat triangle may sit from the true surface
ANGLE_RAD = 0.15
UNIT_MM = 0.1             # vertices are stored as whole tenths of a millimetre

# What the person can switch on and off: (id, label, note, CAD parts, shown at first)
GROUPS = [
    ("wing", "Wing", "three panels and two ailerons, tips raised {dihedral:g} degrees",
     ("wing_centre", "wing_tip_right", "wing_tip_left", "ailerons"), True),
    ("spar", "Wing spar and joiners", "inside the wing: carbon caps, webs and the two joiners", ("wing_spar", "wing_joiners"), True),
    ("ribs", "Wing ribs", "inside the wing: {ribs} ribs", ("wing_ribs",), True),
    ("solar", "Solar cells", "{cells} cut strips on the upper surface", ("solar_cells",), True),
    ("body", "Body", "pod, tail boom and landing skids", ("fuselage", "skid"), True),
    ("frames", "Body frames and bays", "inside the body: {frames} frames, camera well, battery tray, boom tube",
     ("body_frames", "camera_bay", "battery_tray", "boom_tube"), True),
    ("camera", "Camera", "{camera}, shown lowered", ("camera",), True),
    ("tail", "Tail", "V-tail, two panels, each with a control surface", ("tail", "ruddervators"), True),
    ("tailparts", "Tail spars and mount", "inside the tail: a carbon tube and two ribs a side, and the boom mount",
     ("tail_structure",), True),
    ("prop", "Propeller, folded", "blades lying back along the nose", ("prop_folded",), True),
    ("disc", "Propeller, turning", "the {prop_mm:.0f} mm disc it sweeps", ("prop_disc",), True),
    ("hook", "Bungee hook", "under the belly, {hook_mm:.0f} mm ahead of the balance point", ("launch_hook",), True),
    ("battery", "Battery", "{battery_cells} cells inside the pod", ("battery",), True),
    ("avionics", "Avionics", "autopilot and radios, inside the nose", ("avionics",), True),
]
SEE_THROUGH = ("fuselage", "wing_centre", "wing_tip_right", "wing_tip_left", "ailerons", "tail", "ruddervators")   # by the page's "see inside" switch


def mesh(shape) -> dict:
    """Triangles for one CAD part: flat lists of vertex coordinates and corner indices."""
    vertices, triangles = shape.tessellate(TOLERANCE_MM, ANGLE_RAD)
    v = [round(c / UNIT_MM) for p in vertices for c in (p.x, p.y, p.z)]
    return {"v": v, "i": [i for t in triangles for i in t]}


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=pathlib.Path(__file__).parent, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _box(meshes: dict, names) -> dict:
    """Overall box (mm) around some parts, from their triangles. The CAD kernel's own boxes
    are loose around curved surfaces, by several millimetres on the wing."""
    out = {}
    for k, axis in enumerate("xyz"):
        values = [c * UNIT_MM for n in names if n in meshes for c in meshes[n]["v"][k::3]]
        out[axis] = (min(values), max(values))
    return out


def facts(c: N.Concept) -> list:
    """The numbers shown beside the model, in sections of (label, value)."""
    a, d, bat = c.aircraft, c.design, N.battery()
    motor = c.masses["Propulsion"]["motor"]
    climb = N.climb_out(c)["cruise speed"]
    wires = N.strings(c.cells)
    sizes = [("Wingspan", f"{d.span_m:.2f} m"), ("Wing area", f"{d.wing_area_m2:.2f} m²"),
             ("Length", f"{d.fuselage_len_m:.2f} m"), ("Propeller", f"{d.prop_dia_m * 1000:.0f} mm, folding"),
             ("Body", f"{N.POD_WIDTH_M * 1000:.0f} mm wide, {N.POD_DEPTH_M * 1000:.0f} mm deep")]
    flight = [("All-up weight", f"{c.mass_kg:.2f} kg"), ("Stall speed", f"{N.STALL_MS:.0f} m/s"),
              ("Cruise speed", f"{a.cruise_ms:.0f} m/s"),
              ("Climb at full power", f"{climb['climb_ms']:.1f} m/s (sized for {N.CLIMB_MS:g})")]
    power = [("Motor", f"{motor * 1000:.0f} g, {c.motor_peak_w:.0f} W at full power"),
             ("Battery", f"{bat['cells']} cells, {bat['wh']:.0f} Wh, {bat['kg']:.2f} kg"),
             ("Solar cells", f"{len(c.cells)} strips, {c.cell_area_m2:.2f} m² "
                             f"({c.cell_area_m2 / d.wing_area_m2:.0%} of the wing)"),
             ("Cells per panel", f"{wires['centre']['cells']} centre, {wires['right tip']['cells']} each tip")]
    if "release_ms" in c.launch:
        launch = [("Launch", "ground bungee from a cradle"),
                  ("Leaves the bungee at", f"{c.launch['release_ms']:.1f} m/s"),
                  ("Hook", f"{N.HOOK_AHEAD_OF_CG_M * 1000:.0f} mm ahead of the balance point"),
                  ("Bungee pull", f"{c.launch['pull_n']:.0f} N at full stretch")]
    else:
        launch = [("Launch", "thrown by hand"), ("Throw", f"{c.launch['throw_ms']:.0f} m/s")]
    payload = [("Camera", f"{N.CAMERA_NAME}, {N.CAMERA_KG * 1000:.0f} g"),
               ("Camera size", f"{N.CAMERA_WIDTH_M * 1000:.0f} x {N.CAMERA_HEIGHT_M * 1000:.0f} mm")]
    w = S.wing_structure(c)
    j = w["joiner"]
    wing = [("Sized for", f"{w['limit_g']:g} g, with a safety factor of {w['safety_factor']:g}"),
            ("Spar caps", f"carbon, {S.CAP_WIDTH_M * 1000:.0f} mm wide, {w['caps'][0][1] * 1000:.2f} mm thick at the "
                          f"centre, {w['caps'][-1][1] * 1000:.2f} mm at the tip"),
            ("Joiners", f"carbon bar {j['width_m'] * 1000:.0f} x {j['depth_m'] * 1000:.0f} mm, "
                        f"{j['length_m'] * 1000:.0f} mm long, {j['kg_each'] * 1000:.0f} g each"),
            ("Ribs", f"{1 + 2 * len(w['ribs'])}, {S.RIB_THICKNESS_M * 1000:.0f} mm thick"),
            ("Tip rise in level flight", f"{w['tip_deflection_1g_m'] * 1000:.0f} mm"),
            ("Wing weight from its parts", f"{w['wing_kg']:.2f} kg; the weight list still uses "
                                           f"the assumed {w['assumed_wing_kg']:.2f} kg"),
            ("Status", "first estimate from beam theory, not checked by a structures engineer")]
    b = S.body_structure(c)
    tube = b["boom"]
    body = [("Frames", f"{len(b['frames'])} plywood frames, {S.FRAME_THICKNESS_M * 1000:.0f} mm thick"),
            ("Tail boom", f"carbon tube, {tube['od_m'] * 1000:.0f} mm across, {tube['wall_m'] * 1000:.1f} mm wall, "
                          f"{tube['length_m'] * 1000:.0f} mm long, {tube['kg'] * 1000:.0f} g"),
            ("Boom sized for", f"a tail load of {tube['tail_load_n']:.0f} N at {S.DIVE_MS:g} m/s, safety factor included"),
            ("Comes apart at", f"{N.BOOM_JOINT_FRAC * c.balance['stations']['length'] * 1000:.0f} mm from the nose"),
            ("Body weight from its parts", f"{b['pod_kg']:.2f} kg; the weight list still uses "
                                           f"the assumed {b['assumed_pod_kg']:.2f} kg"),
            ("Status", "first estimate, not checked by a structures engineer")]
    t = S.tail_structure(c)
    sp = t["spar"]
    tail = [("Spars", f"carbon tube in each panel, {sp['od_m'] * 1000:.0f} mm across, {sp['wall_m'] * 1000:.1f} mm wall, "
                      f"{sp['kg_each'] * 1000:.0f} g each"),
            ("Sized for", f"{t['panel_load_n']:.0f} N on each panel at {S.DIVE_MS:g} m/s, safety factor included"),
            ("Control surfaces", f"rear {1 - S.TAIL_HINGE_FRAC:.0%} of each panel"),
            ("Tail weight from its parts", f"{t['tail_kg']:.2f} kg; assumed {t['assumed_tail_kg']:.2f} kg")]
    sm = S.summary(c)
    count = [(r["group"], f"{r['counted_kg']:.2f} kg counted, {r['assumed_kg']:.2f} kg assumed") for r in sm["rows"]]
    count += [("All structure above", f"{sm['counted_kg']:.2f} kg counted, {sm['assumed_kg']:.2f} kg assumed"),
              ("All-up weight if carried through", f"{sm['mass_kg']:.2f} kg, against {sm['design_mass_kg']:.2f} kg"),
              ("Balance point would move", f"{abs(sm['cg_shift_m']) * 1000:.0f} mm "
                                           f"{'forward' if sm['cg_shift_m'] < 0 else 'aft'}, stability margin "
                                           f"{sm['static_margin']:.1%} against {sm['design_static_margin']:.0%}"),
              ("Status", "the design still uses the assumed weights")]
    return [("Size", sizes), ("Flight", flight), ("Power", power), ("Launch", launch), ("Payload", payload),
            ("Wing structure", wing), ("Body structure", body), ("Tail structure", tail),
            ("Weight counted from parts", count)]


def dimensions(c: N.Concept, meshes: dict) -> list:
    """Dimension lines drawn in the 3D view: two end points (mm) and the text between them."""
    d = c.design
    wing = _box(meshes, ("wing_centre", "wing_tip_right", "wing_tip_left"))
    whole = _box(meshes, ("fuselage", "tail", "prop_folded"))
    tail = _box(meshes, ("tail",))
    joint = N.joint_y_m(d) * 1000
    span = wing["y"][1] - wing["y"][0]
    ahead, behind = wing["x"][0] - 90, wing["x"][1] + 90      # clear of the wing's two edges
    above = tail["z"][1] + 70
    r = d.prop_dia_m * 500
    return [
        {"a": [ahead, wing["y"][0], wing["z"][1]], "b": [ahead, wing["y"][1], wing["z"][1]],
         "text": f"{span:.0f} mm tip to tip"},
        {"a": [behind, -joint, wing["z"][0]], "b": [behind, joint, wing["z"][0]],
         "text": f"{2 * joint:.0f} mm centre panel"},
        {"a": [whole["x"][0], 0, above], "b": [whole["x"][1], 0, above],
         "text": f"{whole['x'][1] - whole['x'][0]:.0f} mm long"},
        {"a": [-60, 0, -r], "b": [-60, 0, r], "text": f"{2 * r:.0f} mm propeller"},
        {"a": [tail["x"][1] + 70, tail["y"][0], tail["z"][1]], "b": [tail["x"][1] + 70, tail["y"][1], tail["z"][1]],
         "text": f"{tail['y'][1] - tail['y'][0]:.0f} mm tail"},
    ]


def labels(c: N.Concept, meshes: dict) -> list:
    """Named points in the 3D view: where the tag points (mm) and what it says."""
    st = c.balance["stations"]
    r = N.POD_DEPTH_M * 500
    motor = c.masses["Propulsion"]["motor"]
    out = [{"at": [80, 0, 0], "text": f"Motor, {motor * 1000:.0f} g", "group": "body"},
           {"at": [st["camera"] * 1000, 0, -r - N.CAMERA_BALL_BELOW_M * 1000], "text": "Camera ball", "group": "camera"},
           {"at": [c.balance["battery_x_m"] * 1000, 0, 0], "text": "Battery", "group": "battery"},
           {"at": [st["nose_end"] * 1000 + 60, 0, 12], "text": "Avionics", "group": "avionics"},
           {"at": [c.balance["cg_x_m"] * 1000, 0, 0], "text": "Balance point", "group": None, "mark": "cg"}]
    if "wing_joiners" in meshes:
        b = _box(meshes, ("wing_joiners",))
        out.append({"at": [sum(b["x"]) / 2, N.joint_y_m(c.design) * 1000, b["z"][0]], "text": "Wing joiner", "group": "spar"})
        s = _box(meshes, ("wing_spar",))
        out.append({"at": [s["x"][0], 0.5 * N.joint_y_m(c.design) * 1000, s["z"][0]], "text": "Main spar", "group": "spar"})
    if "body_frames" in meshes:
        joint_x = N.BOOM_JOINT_FRAC * st["length"] * 1000
        out.append({"at": [joint_x, 0, S.frame_axes_m(c.design, joint_x / 1000)[1] * 1000], "text": "Transport joint",
                    "group": "frames"})
        out.append({"at": [st["boom_start"] * 1000 + 150, 0, 0], "text": "Boom tube", "group": "frames"})
    if "tail_structure" in meshes:
        tb = _box(meshes, ("tail_structure",))
        out.append({"at": [tb["x"][0] + 30, 0, S.TAIL_MOUNT_OD_M * 500], "text": "Tail mount", "group": "tailparts"})
    if "launch_hook" in meshes:
        b = _box(meshes, ("launch_hook",))
        out.append({"at": [sum(b["x"]) / 2, 0, b["z"][0]], "text": "Bungee hook", "group": "hook"})
    return out


def model(c: N.Concept, asm=None) -> dict:
    """Everything the page needs, as plain data."""
    asm = n001_cad.build(c) if asm is None else asm
    d = c.design
    names = n001_cad.part_names(asm)
    fill = dict(dihedral=N.TIP_DIHEDRAL_DEG, cells=len(c.cells), camera=N.CAMERA_NAME,
                prop_mm=d.prop_dia_m * 1000, hook_mm=N.HOOK_AHEAD_OF_CG_M * 1000,
                battery_cells=N.SERIES * N.PARALLEL,
                ribs=1 + 2 * len(S.rib_stations(d)), frames=len(S.frame_stations(c)))
    groups = [{"id": gid, "label": label, "note": note.format(**fill), "on": on,
               "parts": [p for p in parts if p in names]}
              for gid, label, note, parts, on in GROUPS if any(p in names for p in parts)]
    grouped = {p for g in groups for p in g["parts"]}
    missing = [n for n in names if n not in grouped]
    if missing:
        raise ValueError(f"CAD parts without a place in the viewer: {missing}")
    meshes = {name: mesh(asm.objects[name].obj.val()) for name in names}
    parts = {}
    for name in names:
        colour = n001_cad.COLOURS[name]
        parts[name] = {"colour": list(colour[:3]), "opacity": colour[3] if len(colour) > 3 else 1.0,
                       "see_through": name in SEE_THROUGH, **meshes[name]}
    masses = [{"group": g, "kg": round(sum(p.values()), 4),
               "parts": [{"name": n, "kg": round(kg, 4)} for n, kg in p.items()]}
              for g, p in c.masses.items()]
    return {"name": "N-001", "subtitle": "Solar observation aircraft, concept model",
            "note": "Unarmed; the only payload is a camera. Concept shapes from the design model, not for manufacture.",
            "generated": datetime.date.today().isoformat(), "commit": _commit(),
            "unit_mm": UNIT_MM, "mass_kg": round(c.mass_kg, 4),
            "facts": [{"title": t, "rows": [{"label": k, "value": v} for k, v in rows]} for t, rows in facts(c)],
            "masses": masses, "dimensions": dimensions(c, meshes), "labels": labels(c, meshes),
            "groups": groups, "parts": parts}


def write(outdir: str = "out/n001_viewer", inline: bool = False) -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(model(N.concept()), separators=(",", ":"))
    page = TEMPLATE.read_text()
    if INLINE_MARK not in page:
        raise ValueError("viewer template has lost its model marker")
    if inline:
        page = page.replace(INLINE_MARK, '<script id="model" type="application/json">'
                            + data.replace("</", "<\\/") + "</script>")
    else:
        (out / "model.json").write_text(data)
    path = out / "index.html"
    path.write_text(page)
    return path


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--inline"]
    print(write(*args[:1], inline="--inline" in sys.argv))
