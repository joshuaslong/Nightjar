"""N-002 in the browser: python -m quav.n002_viewer [outdir] [--inline]

Turns the CadQuery model in quav.n002_cad into triangles and writes the same web
page N-001 uses: rotate, zoom, show or hide the main parts, and read the key
dimensions and weights. Everything on the page comes from quav.n002, so running
this again after a design change refreshes the view.

Writes index.html and model.json. A browser will not load model.json from a
file:// address, so either serve the folder or pass --inline to get one
self-contained index.html.

An unarmed observation aircraft: the only payload is a camera.
"""
import datetime
import json
import pathlib
import sys

from . import n001 as N
from . import n002 as M
from . import n002_cad
from . import n001_viewer as V

# What the person can switch on and off: (id, label, note, CAD parts, shown at first)
GROUPS = [
    ("wing", "Wing", "five panels of {panel_mm:.0f} mm and two ailerons, outer panels raised {dihedral:g} degrees",
     ("wing_centre", "wing_inner_right", "wing_inner_left", "wing_outer_right", "wing_outer_left", "ailerons"), True),
    ("spar", "Wing spar and joiners", "inside the wing: carbon caps, a web and the four joiners",
     ("wing_spar", "wing_joiners"), True),
    ("ribs", "Wing ribs", "inside the wing: {ribs} ribs", ("wing_ribs",), True),
    ("solar", "Solar cells", "{whole} whole cells and {strips} cut strips on the upper surface", ("solar_cells",), True),
    ("body", "Body", "pod and landing skid", ("fuselage", "skid"), True),
    ("boom", "Tail boom", "carbon tube, {boom_mm:.0f} mm across", ("boom_tube",), True),
    ("camera", "Camera", "{camera}, shown lowered", ("camera",), True),
    ("tail", "Tail", "V-tail, two panels, each with a control surface", ("tail", "ruddervators"), True),
    ("prop", "Propeller, folded", "blades lying back along the nose", ("prop_folded",), True),
    ("disc", "Propeller, turning", "the {prop_mm:.0f} mm disc it sweeps", ("prop_disc",), True),
    ("hook", "Bungee hook", "under the belly, ahead of the balance point", ("launch_hook",), True),
    ("battery", "Battery", "{battery_cells} cells inside the pod, behind the camera", ("battery",), True),
    ("avionics", "Avionics", "autopilot and radios, inside the nose", ("avionics",), True),
]
SEE_THROUGH = ("fuselage", "wing_centre", "wing_inner_right", "wing_inner_left", "wing_outer_right", "wing_outer_left",
               "ailerons", "tail", "ruddervators")
WING = SEE_THROUGH[1:6]
PAGE_TEXT = [   # the shared page names N-001 in a few fixed places
    ("<title>N-001 3D model</title>", "<title>N-002 3D model</title>"),
    ("A 3D view of the N-001 solar observation aircraft concept",
     "A 3D view of the N-002 multi-day solar observation aircraft concept"),
    ("3D model of N-001.", "3D model of N-002."),
    ('<h1 id="name">N-001</h1><p id="subtitle">Solar observation aircraft, concept model</p>',
     '<h1 id="name">N-002</h1><p id="subtitle">Multi-day solar observation aircraft, concept model</p>'),
]


def facts(c: M.Concept) -> list:
    """The numbers shown beside the model, in sections of (label, value)."""
    a, d, sol, w, b = c.aircraft, c.design, c.solar, c.wing, c.balance
    pack, tube = M.pack_dims(c.cells, c.cell), M.boom(d)
    motor = c.masses["Propulsion"]["motor"]
    new, aged = M.season(a), M.season(a, aged=True)
    go = M.launch(c)
    sizes = [("Wingspan", f"{d.span_m:.2f} m"), ("Wing chord", f"{d.mean_chord_m * 1000:.0f} mm, constant"),
             ("Wing area", f"{d.wing_area_m2:.2f} m²"), ("Length", f"{d.fuselage_len_m:.2f} m"),
             ("Propeller", f"{d.prop_dia_m * 1000:.0f} mm, folding"),
             ("Body", f"{M.POD_WIDTH_M * 1000:.0f} mm wide, {M.POD_DEPTH_M * 1000:.0f} mm deep")]
    flight = [("All-up weight", f"{c.mass_kg:.1f} kg ({c.mass_kg * M.LB:.0f} lb)"),
              ("Stall speed", f"{a.stall_ms:.1f} m/s"), ("Cruise speed", f"{a.cruise_ms:.1f} m/s"),
              ("Power to cruise", f"{a.propulsion_w:.0f} W, {a.load_w:.0f} W with camera and avionics"),
              ("Stays up day and night", f"{new[2]} days a year with new parts, {aged[2]} once they have aged, "
                                         f"at {M.D.LATITUDE:g} degrees north")]
    power = [("Motor", f"{motor * 1000:.0f} g, {c.motor_peak_w:.0f} W at full power"),
             ("Battery", f"{c.cells} {c.cell['name']} cells, {a.battery_wh:.0f} Wh, "
                         f"{sum(c.masses['Battery'].values()):.2f} kg"),
             ("Battery block", f"{pack['length_m'] * 1000:.0f} x {pack['width_m'] * 1000:.0f} x "
                               f"{pack['height_m'] * 1000:.0f} mm"),
             ("Solar cells", f"{sol['whole']} whole and {sol['strips']} strips, {sol['area_m2']:.2f} m² "
                             f"({sol['coverage']:.0%} of the wing)"),
             ("Solar power in full sun", f"{sol['stc_w']:.0f} W at the standard test rating")]
    launch = [("Launch", "ground bungee from a cradle"), ("Leaves the bungee at", f"{go['release_ms']:.1f} m/s"),
              ("Bungee pull", f"{go['pull_n']:.0f} N at full stretch")]
    payload = [("Camera", f"{N.CAMERA_NAME}, {N.CAMERA_KG * 1000:.0f} g"),
               ("Camera size", f"{N.CAMERA_WIDTH_M * 1000:.0f} x {N.CAMERA_HEIGHT_M * 1000:.0f} mm")]
    j = w["joiners"][0]
    wing = [("Sized for", f"{M.LIMIT_G:g} g"),
            ("Spar caps", f"carbon, {M.CAP_WIDTH_M * 1000:.0f} mm wide, {w['caps'][0][1] * 1000:.2f} mm thick at the "
                          f"centre, {w['caps'][-1][1] * 1000:.2f} mm at the tip"),
            ("Joiners", f"four carbon bars, the inner pair {j['width_m'] * 1000:.0f} x {j['depth_m'] * 1000:.0f} mm "
                        f"and {2 * M.JOINER_HALF_LENGTH_M * 1000:.0f} mm long"),
            ("Ribs", f"{len(M.rib_stations(d))}, about {M.RIB_PITCH_M * 1000:.0f} mm apart"),
            ("Tip rise in level flight", f"{w['tip_rise_1g_m'] * 1000:.0f} mm"),
            ("Wing weight", f"{w['wing_kg']:.2f} kg, {w['kg_per_m2']:.2f} kg per m²"),
            ("Tail boom", f"carbon tube, {M.BOOM_OD_M * 1000:.0f} mm across, {tube['wall_m'] * 1000:.1f} mm wall, "
                          f"{tube['length_m'] * 1000:.0f} mm long, {tube['kg'] * 1000:.0f} g"),
            ("Status", "first estimate from beam theory. Not checked for flutter or by a structures engineer")]
    balance = [("Balance point", f"{b['cg_x_m'] * 1000:.0f} mm from the nose, {b['cg_frac']:.0%} of the wing chord"),
               ("Stability margin", f"{b['neutral_point_frac'] - b['cg_frac']:.0%} of the chord")]
    return [("Size", sizes), ("Flight", flight), ("Power", power), ("Launch", launch), ("Payload", payload),
            ("Structure", wing), ("Balance", balance)]


def dimensions(c: M.Concept, meshes: dict) -> list:
    """Dimension lines drawn in the 3D view: two end points (mm) and the text between them."""
    d = c.design
    wing = V._box(meshes, WING)
    whole = V._box(meshes, ("fuselage", "boom_tube", "tail", "prop_folded"))
    tail = V._box(meshes, ("tail",))
    panel = c.solar["panel_m"] * 1000
    ahead, behind = wing["x"][0] - 110, wing["x"][1] + 110      # clear of the wing's two edges
    above = tail["z"][1] + 90
    r = d.prop_dia_m * 500
    return [
        {"a": [ahead, wing["y"][0], wing["z"][1]], "b": [ahead, wing["y"][1], wing["z"][1]],
         "text": f"{wing['y'][1] - wing['y'][0]:.0f} mm tip to tip"},
        {"a": [behind, -panel / 2, wing["z"][0]], "b": [behind, panel / 2, wing["z"][0]],
         "text": f"{panel:.0f} mm, each of five panels"},
        {"a": [whole["x"][0], 0, above], "b": [whole["x"][1], 0, above],
         "text": f"{whole['x'][1] - whole['x'][0]:.0f} mm long"},
        {"a": [-80, 0, -r], "b": [-80, 0, r], "text": f"{2 * r:.0f} mm propeller"},
        {"a": [tail["x"][1] + 90, tail["y"][0], tail["z"][1]], "b": [tail["x"][1] + 90, tail["y"][1], tail["z"][1]],
         "text": f"{tail['y'][1] - tail['y'][0]:.0f} mm tail"},
    ]


def labels(c: M.Concept, meshes: dict) -> list:
    """Named points in the 3D view: where the tag points (mm) and what it says."""
    b = c.balance
    panel = c.solar["panel_m"] * 1000
    motor = c.masses["Propulsion"]["motor"]
    joiners, spar, hook, avionics = (V._box(meshes, (n,)) for n in ("wing_joiners", "wing_spar", "launch_hook", "avionics"))
    return [
        {"at": [80, 0, 0], "text": f"Motor, {motor * 1000:.0f} g", "group": "body"},
        {"at": [b["camera_x_m"] * 1000, 0, -M.POD_DEPTH_M * 500 - N.CAMERA_BALL_BELOW_M * 1000],
         "text": "Camera ball", "group": "camera"},
        {"at": [b["battery_x_m"] * 1000, 0, 0], "text": "Battery", "group": "battery"},
        {"at": [sum(avionics["x"]) / 2, 0, avionics["z"][1]], "text": "Avionics", "group": "avionics"},
        {"at": [b["cg_x_m"] * 1000, 0, 0], "text": "Balance point", "group": None, "mark": "cg"},
        {"at": [sum(joiners["x"]) / 2, panel / 2, joiners["z"][0]], "text": "Wing joint", "group": "spar"},
        {"at": [sum(joiners["x"]) / 2, 1.5 * panel, joiners["z"][0]], "text": "Wing joint", "group": "spar"},
        {"at": [spar["x"][0], panel, spar["z"][0]], "text": "Main spar", "group": "spar"},
        {"at": [b["boom_start_m"] * 1000 + 500, 0, M.BOOM_OD_M * 500], "text": "Tail boom", "group": "boom"},
        {"at": [sum(hook["x"]) / 2, 0, hook["z"][0]], "text": "Bungee hook", "group": "hook"},
    ]


def model(c: M.Concept, asm=None) -> dict:
    """Everything the page needs, as plain data."""
    asm = n002_cad.build(c) if asm is None else asm
    d, sol = c.design, c.solar
    names = n002_cad.part_names(asm)
    fill = dict(dihedral=N.TIP_DIHEDRAL_DEG, panel_mm=sol["panel_m"] * 1000, whole=sol["whole"], strips=sol["strips"],
                camera=N.CAMERA_NAME, prop_mm=d.prop_dia_m * 1000, boom_mm=M.BOOM_OD_M * 1000,
                battery_cells=c.cells, ribs=len(M.rib_stations(d)))
    groups = [{"id": gid, "label": label, "note": note.format(**fill), "on": on,
               "parts": [p for p in parts if p in names]}
              for gid, label, note, parts, on in GROUPS if any(p in names for p in parts)]
    grouped = {p for g in groups for p in g["parts"]}
    missing = [n for n in names if n not in grouped]
    if missing:
        raise ValueError(f"CAD parts without a place in the viewer: {missing}")
    meshes = {name: V.mesh(asm.objects[name].obj.val()) for name in names}
    parts = {}
    for name in names:
        colour = n002_cad.COLOURS[name]
        parts[name] = {"colour": list(colour[:3]), "opacity": colour[3] if len(colour) > 3 else 1.0,
                       "see_through": name in SEE_THROUGH, **meshes[name]}
    masses = [{"group": g, "kg": round(sum(p.values()), 4),
               "parts": [{"name": n, "kg": round(kg, 4)} for n, kg in p.items()]}
              for g, p in c.masses.items()]
    return {"name": "N-002", "subtitle": "Multi-day solar observation aircraft, concept model",
            "note": "Unarmed; the only payload is a camera. Concept shapes from the design model, not for manufacture.",
            "generated": datetime.date.today().isoformat(), "commit": V._commit(),
            "unit_mm": V.UNIT_MM, "mass_kg": round(c.mass_kg, 4),
            "facts": [{"title": t, "rows": [{"label": k, "value": v} for k, v in rows]} for t, rows in facts(c)],
            "masses": masses, "dimensions": dimensions(c, meshes), "labels": labels(c, meshes),
            "groups": groups, "parts": parts}


def page() -> str:
    """The shared viewer page with N-002's name in the places the page fixes before the model loads."""
    text = V.TEMPLATE.read_text()
    for old, new in PAGE_TEXT:
        if old not in text:
            raise ValueError(f"viewer template no longer has: {old}")
        text = text.replace(old, new)
    if V.INLINE_MARK not in text:
        raise ValueError("viewer template has lost its model marker")
    return text


def write(outdir: str = "out/n002_viewer", inline: bool = False, asm=None) -> pathlib.Path:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(model(M.concept(), asm), separators=(",", ":"))
    text = page()
    if inline:
        text = text.replace(V.INLINE_MARK, '<script id="model" type="application/json">'
                            + data.replace("</", "<\\/") + "</script>")
    else:
        (out / "model.json").write_text(data)
    path = out / "index.html"
    path.write_text(text)
    return path


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--inline"]
    print(write(*args[:1], inline="--inline" in sys.argv))
