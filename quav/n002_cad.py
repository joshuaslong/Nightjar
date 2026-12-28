"""N-002 concept geometry (millimetres), its STEP model and its three-view drawing.

Same conventions as quav.cad and quav.n001_cad: x aft from the nose, y right, z up.
Concept-level solids only. The wing is five solid panels with the solar cells as thin
plates on top and the ailerons cut out of the outer two; the spar, ribs and joiners from
quav.n002's wing structure are drawn inside them. The body is a solid with the battery,
avionics and camera volumes cut out, and the carbon tail boom tube drawn inside it.

An unarmed observation aircraft: the only payload is a camera.
"""
import datetime
import math

import cadquery as cq
from cadquery import Compound, Vector

from . import n001 as N
from . import n001_structure as S
from . import n002 as M
from .cad import _fuselage, _section, layout
from .drawing import _dim_h, _dim_v, _project
from .n001_cad import CELL_THICKNESS_MM, _folded_blades, _tail_block, _tail_section, _upper

ROOT = "n002"
AILERON_TIP_GAP_MM = 20.0
COLOURS = {
    "fuselage": (0.80, 0.82, 0.85), "wing_centre": (0.92, 0.92, 0.94),
    "wing_inner_right": (0.92, 0.92, 0.94), "wing_inner_left": (0.92, 0.92, 0.94),
    "wing_outer_right": (0.92, 0.92, 0.94), "wing_outer_left": (0.92, 0.92, 0.94),
    "ailerons": (0.84, 0.86, 0.90), "tail": (0.92, 0.92, 0.94), "ruddervators": (0.84, 0.86, 0.90),
    "solar_cells": (0.08, 0.12, 0.35), "prop_disc": (0.3, 0.3, 0.3, 0.2), "prop_folded": (0.15, 0.15, 0.15),
    "camera": (0.1, 0.1, 0.1), "battery": (0.9, 0.55, 0.1, 0.6), "avionics": (0.2, 0.6, 0.9, 0.6),
    "skid": (0.3, 0.3, 0.3), "launch_hook": (0.8, 0.2, 0.1), "boom_tube": (0.13, 0.14, 0.16),
    "wing_spar": (0.13, 0.14, 0.16), "wing_ribs": (0.80, 0.66, 0.42), "wing_joiners": (0.20, 0.55, 0.50),
}


def _joints(d) -> tuple[float, float, float]:
    """Inner joint, outer joint and tip, mm from the centreline."""
    panel = d.span_m * 1000 / M.PANELS
    return 0.5 * panel, 1.5 * panel, d.span_m * 500


def _strip(d, lay, y0: float, y1: float, scale: float = 1.0) -> cq.Shape:
    """The wing between two span stations; scale shrinks the section about its mid-chord."""
    chord = d.mean_chord_m * 1000
    x = lay["wing_qc_x"] - 0.25 * chord + 0.5 * (1 - scale) * chord
    return cq.Solid.makeLoft([_section(d.wing_section, scale * chord, x, y, lay["wing_z"]) for y in (y0, y1)])


def _tilt(shape: cq.Shape, lay, joint: float, sign: int = 1) -> cq.Shape:
    """Raise an outer-panel shape about its joint; sign -1 for the left wing."""
    z = lay["wing_z"]
    return shape.rotate(Vector(0, sign * joint, z), Vector(1, sign * joint, z), sign * N.TIP_DIHEDRAL_DEG)


def _aileron_block(c: M.Concept, lay, gap: float = 0.0) -> cq.Shape:
    """Everything behind the hinge line over the right aileron's span, before the panel is raised."""
    d = c.design
    chord = d.mean_chord_m * 1000
    y0 = c.solar["aileron_from_m"] * 1000 + gap
    y1 = d.span_m * 500 - AILERON_TIP_GAP_MM - gap
    x0 = lay["wing_qc_x"] + (N.HINGE_FRAC - 0.25) * chord + gap
    return cq.Solid.makeBox(0.75 * chord + 30 - (N.HINGE_FRAC - 0.25) * chord - gap, y1 - y0, 200,
                            Vector(x0, y0, lay["wing_z"] - 100))


def _cells(c: M.Concept, lay) -> cq.Shape:
    """Whole cells and cut strips on the upper surface, both wings, outer panels raised."""
    d = c.design
    chord, span = d.mean_chord_m * 1000, N.CELL_SPAN_M * 1000
    _, outer, _ = _joints(d)
    gap = N.CELL_GAP_M * 1000
    flat, raised = [], []
    for y_m, whole, strips in c.solar["columns"]:
        x = N.CELL_FRONT_FRAC * chord
        for width in [span] * whole + [N.CELL_STRIP_M * 1000] * strips:
            height, slope = _upper(d.wing_section, (x + width / 2) / chord)
            box = cq.Solid.makeBox(width, span, CELL_THICKNESS_MM, Vector(-width / 2, 0, -CELL_THICKNESS_MM / 2))
            box = box.rotate(Vector(0, 0, 0), Vector(0, 1, 0), -math.degrees(math.atan(slope)))
            box = box.translate(Vector(lay["wing_qc_x"] - 0.25 * chord + x + width / 2, y_m * 1000,
                                       lay["wing_z"] + height * chord + CELL_THICKNESS_MM))
            (raised if y_m * 1000 >= outer else flat).append(box)
            x += width + gap
    right = Compound.makeCompound(flat + [_tilt(Compound.makeCompound(raised), lay, outer)])
    return Compound.makeCompound([right, right.mirror("XZ")])


def structure(c: M.Concept, lay) -> dict:
    """Spar caps and web, ribs and the four joiners, from quav.n002's wing structure."""
    d, w = c.design, c.wing
    chord = d.mean_chord_m * 1000
    inner, outer, half = _joints(d)
    up, lo = S.surfaces(d.wing_section, S.SPAR_FRAC)
    skin = S.SKIN_THICKNESS_M * 1000
    top, bottom = up * chord - skin, lo * chord + skin
    x = lay["wing_qc_x"] + (S.SPAR_FRAC - 0.25) * chord
    z = lay["wing_z"]
    cw, ww = M.CAP_WIDTH_M * 500, S.WEB_THICKNESS_M * 500

    def cap_t(y):
        pts = w["caps"]
        for (y0, t0), (y1, t1) in zip(pts, pts[1:]):
            if y0 <= y / 1000 <= y1 + 1e-9:
                return 1000 * (t0 + (t1 - t0) * (y / 1000 - y0) / (y1 - y0))
        return 1000 * pts[-1][1]

    def slab(y0, y1, hx, z_of):
        wires = []
        for y in (y0, y1):
            a, b = z_of(y)
            wires.append(cq.Wire.makePolygon([Vector(x - hx, y, z + a), Vector(x + hx, y, z + a),
                                              Vector(x + hx, y, z + b), Vector(x - hx, y, z + b)], close=True))
        return cq.Solid.makeLoft(wires, ruled=True)

    def run(y0, y1):
        return [slab(y0, y1, cw, lambda y: (top - cap_t(y), top)),
                slab(y0, y1, cw, lambda y: (bottom, bottom + cap_t(y))),
                slab(y0, y1, ww, lambda y: (bottom + cap_t(y), top - cap_t(y)))]
    flat = run(0.0, inner) + run(inner, outer)
    raised = [_tilt(s, lay, outer) for s in run(outer, half)]
    spar = [x_ for s in flat + raised for x_ in (s, s.mirror("XZ"))]

    block = _aileron_block(c, lay)
    t = S.RIB_THICKNESS_M * 1000
    ribs, middle = [], []
    for y_m in M.rib_stations(d):
        y = y_m * 1000
        if y <= -t:
            continue                               # the left wing is the mirror of the right
        rib = _strip(d, lay, y, y + t, S.RIB_SCALE)
        if y < 0:
            middle.append(rib)                     # the one rib on the centre line
        elif y >= outer - 1e-6:
            ribs += [_tilt(s, lay, outer) for s in rib.cut(block).Solids()]
        else:
            ribs.append(rib)
    ribs = middle + [x_ for s in ribs for x_ in (s, s.mirror("XZ"))]

    mid = 0.5 * (top + bottom)
    bars = []
    for j in w["joiners"]:
        y, jw, jd = j["y_m"] * 1000, j["width_m"] * 1000, j["depth_m"] * 1000
        jl = M.JOINER_HALF_LENGTH_M * 1000
        box = lambda y0: cq.Solid.makeBox(jw, jl, jd, Vector(x + ww, y0, z + mid - jd / 2))
        inboard, outboard = box(y - jl), box(y)
        if abs(y - outer) < 1e-6:
            outboard = _tilt(outboard, lay, outer)
        bars += [inboard, outboard, inboard.mirror("XZ"), outboard.mirror("XZ")]
    return {"wing_spar": Compound.makeCompound(spar), "wing_ribs": Compound.makeCompound(ribs),
            "wing_joiners": Compound.makeCompound(bars)}


def tail_parts(c: M.Concept, lay) -> dict:
    """The V-tail with its control surfaces cut out."""
    d, t = c.design, lay["tail"]
    up = lambda sh: sh.rotate(Vector(0, 0, 0), Vector(1, 0, 0), t["dihedral_deg"])
    pair = lambda shapes: Compound.makeCompound([x for sh in shapes for x in (up(sh), up(sh).mirror("XZ"))])
    flat = cq.Solid.makeLoft([_tail_section(d, lay, 0.0), _tail_section(d, lay, t["length_mm"])])
    surface = flat.intersect(_tail_block(d, lay, S.AILERON_GAP_M * 1000))
    return {"tail": pair(flat.cut(_tail_block(d, lay)).Solids()), "ruddervators": pair(surface.Solids())}


def build(c: M.Concept) -> cq.Assembly:
    d, lay, b = c.design, layout(c.design), c.balance
    ry, r = M.POD_WIDTH_M * 500, M.POD_DEPTH_M * 500
    inner, outer, half = _joints(d)
    pack = M.pack_dims(c.cells, c.cell)
    pl, pw, ph = (pack[k] * 1000 for k in ("length_m", "width_m", "height_m"))
    battery = cq.Solid.makeBox(pl, pw, ph, Vector(b["battery_span_m"][0] * 1000, -pw / 2, 30 - ph))
    avionics = cq.Solid.makeBox(100, 80, 45, Vector(200, -40, -10))
    cam_x, cam_r = b["camera_x_m"] * 1000, N.CAMERA_WIDTH_M * 500
    well_top = -r + (N.CAMERA_HEIGHT_M - N.CAMERA_BALL_BELOW_M + N.CAMERA_STROKE_M) * 1000 + 3
    well = (cq.Solid.makeCylinder(cam_r + 5, r + 5 + 20, Vector(cam_x, 0, -r - 5), Vector(0, 0, 1))
            .fuse(cq.Solid.makeCylinder(cam_r * 0.8, well_top - 20, Vector(cam_x, 0, 20), Vector(0, 0, 1))))
    ball_z = -r - N.CAMERA_BALL_BELOW_M * 1000 + cam_r
    camera = Compound.makeCompound([
        cq.Solid.makeSphere(cam_r, Vector(cam_x, 0, ball_z), angleDegrees1=-90, angleDegrees2=90),
        cq.Solid.makeCylinder(cam_r * 0.8, N.CAMERA_HEIGHT_M * 1000 - 2 * cam_r,
                              Vector(cam_x, 0, ball_z + cam_r * 0.6), Vector(0, 0, 1))])
    # The drag sums use a round body of the same girth and a slim boom; here the pod is squeezed
    # to its real oval, and behind it the boom is the carbon tube that carries the tail.
    oval = cq.Matrix([[1, 0, 0, 0], [0, ry / lay["radius"], 0, 0], [0, 0, r / lay["radius"], 0]])
    tube = M.boom(d)
    tube_x0 = b["boom_start_m"] * 1000 - 150
    tube_len = lay["length"] - tube_x0
    ro = M.BOOM_OD_M * 500
    tube_solid = cq.Solid.makeCylinder(ro, tube_len, Vector(tube_x0, 0, 0), Vector(1, 0, 0))
    hull = _fuselage(d, lay).transformGeometry(oval)
    boom_tube = tube_solid.cut(cq.Solid.makeCylinder(ro - tube["wall_m"] * 1000, tube_len, Vector(tube_x0, 0, 0),
                                                     Vector(1, 0, 0)))
    centre_r = _strip(d, lay, 0.0, inner)
    inner_r = _strip(d, lay, inner, outer)
    outer_flat = _strip(d, lay, outer, half)
    outer_r = _tilt(outer_flat.cut(_aileron_block(c, lay)), lay, outer)
    aileron_r = _tilt(outer_flat.intersect(_aileron_block(c, lay, S.AILERON_GAP_M * 1000)), lay, outer)
    wing_centre = Compound.makeCompound([centre_r, centre_r.mirror("XZ")])
    skid_x = cam_x - cam_r - 260
    skid = Compound.makeCompound([cq.Solid.makeBox(250, 8, N.SKID_DEPTH_M * 1000 + 8,
                                                   Vector(skid_x, side * 35 - 4, -r - N.SKID_DEPTH_M * 1000))
                                  for side in (1, -1)])
    hook_x = b["cg_x_m"] * 1000 - N.HOOK_AHEAD_OF_CG_M * 1000
    parts = {
        "fuselage": hull.cut(battery).cut(avionics).cut(well).cut(tube_solid).cut(wing_centre),
        "wing_centre": wing_centre,
        "wing_inner_right": inner_r, "wing_inner_left": inner_r.mirror("XZ"),
        "wing_outer_right": outer_r, "wing_outer_left": outer_r.mirror("XZ"),
        "ailerons": Compound.makeCompound([aileron_r, aileron_r.mirror("XZ")]),
        **tail_parts(c, lay),
        "solar_cells": _cells(c, lay),
        "prop_disc": cq.Solid.makeCylinder(d.prop_dia_m * 500, 4, Vector(-12, 0, 0), Vector(1, 0, 0)),
        "prop_folded": _folded_blades(d, ry),
        "camera": camera, "battery": battery, "avionics": avionics, "skid": skid,
        "launch_hook": cq.Solid.makeBox(30, 6, 22, Vector(hook_x - 15, -3, -r - 14)),
        "boom_tube": boom_tube,
        **structure(c, lay),
    }
    asm = cq.Assembly(name=ROOT)
    for name, shape in parts.items():
        asm.add(cq.Workplane("XY").newObject([shape]), name=name, color=cq.Color(*COLOURS[name]))
    return asm


def part_names(asm: cq.Assembly) -> list[str]:
    return [n for n in asm.objects if n != ROOT]


# --- Drawing -----------------------------------------------------------------------------
PAGE_W, PAGE_H = 1900, 1850
SCALE = 0.185   # pixels per millimetre
ISO = (-0.55, -0.60, 0.58)
VIEWS = {   # name: (view normal toward the viewer, page-right direction, centre x, centre y)
    "Top view": ((0, 0, 1), (0, 1, 0), 950, 470),
    "Front view": ((-1, 0, 0), (0, -1, 0), 950, 1010),   # seen from ahead, so the right wing is on the left
    "Side view": ((0, -1, 0), (1, 0, 0), 500, 1370),
}
OUTLINE = ("fuselage", "wing_centre", "wing_inner_right", "wing_inner_left", "wing_outer_right", "wing_outer_left",
           "ailerons", "tail", "ruddervators", "boom_tube", "prop_disc", "prop_folded", "camera", "skid", "launch_hook")
INSIDE = ("battery", "avionics")


def three_view(asm: cq.Assembly, c: M.Concept, path: str) -> None:
    d, b, sol = c.design, c.balance, c.solar
    shape = lambda name: asm.objects[name].obj.val()
    body = Compound.makeCompound([shape(n) for n in OUTLINE])
    inside = Compound.makeCompound([shape(n) for n in INSIDE])
    cells = shape("solar_cells")
    out, boxes, tfs = [], {}, {}
    for label, (normal, xdir, cx, cy) in VIEWS.items():
        paths, bb = _project(body, normal, xdir)
        mx, my = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
        tf = f'translate({cx},{cy}) scale({SCALE},-{SCALE}) translate({-mx:.3f},{-my:.3f})'
        tfs[label] = (cx, cy, mx, my)
        out.append(f'<g transform="{tf}" class="geo">' + "".join(f'<path d="{p}"/>' for p in paths) + "</g>")
        for cls, comp in [("bay", inside)] + ([("cell", cells)] if label == "Top view" else []):
            more, _ = _project(comp, normal, xdir)
            out.append(f'<g transform="{tf}" class="{cls}">' + "".join(f'<path d="{p}"/>' for p in more) + "</g>")
        w, h = bb.xlen * SCALE, bb.ylen * SCALE
        boxes[label] = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, bb)
        out.append(f'<text x="{cx - w / 2:.1f}" y="{cy - h / 2 - 26:.1f}" class="label">{label}</text>')

    def at(label, u, v):   # model coordinates in a view's plane -> page
        cx, cy, mx, my = tfs[label]
        return cx + SCALE * (u - mx), cy - SCALE * (v - my)

    inner, outer, _ = _joints(d)
    x1, y1, x2, y2, bb = boxes["Front view"]
    out.append(_dim_h(x1, x2, y2 + 34, f"{round(bb.xlen)} span over the raised outer panels"))
    jx1, _ = at("Front view", -outer, 0)
    jx2, _ = at("Front view", outer, 0)
    out.append(_dim_h(jx1, jx2, y2 + 70, f"{round(2 * outer)} flat: three panels of {round(2 * inner)}"))
    x1, y1, x2, y2, bb = boxes["Top view"]
    out.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))
    x1, y1, x2, y2, bb = boxes["Side view"]
    out.append(_dim_h(x1, x2, y2 + 34, f"{round(bb.xlen)}"))
    out.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))

    r = M.POD_DEPTH_M * 500
    notes = [("camera ball, lowered", b["camera_x_m"] * 1000, -r - N.CAMERA_BALL_BELOW_M * 1000, -10, 60),
             ("battery", b["battery_x_m"] * 1000, -r, 130, 70),
             (f"propeller {round(d.prop_dia_m * 1000)}", 0, d.prop_dia_m * 400, 30, -8)]
    for text, x, z, dx, dy in notes:
        px, py = at("Side view", x, z)
        out.append(f'<path d="M{px:.1f},{py:.1f} L{px + dx:.1f},{py + dy:.1f}" class="dim"/>'
                   f'<text x="{px + dx + 4:.1f}" y="{py + dy + (14 if dy > 0 else -4):.1f}" '
                   f'class="dimtext">{text}</text>')
    cgx, cgy = at("Side view", b["cg_x_m"] * 1000, 0)
    out.append(f'<circle cx="{cgx:.1f}" cy="{cgy:.1f}" r="6" class="dim"/>'
               f'<path d="M{cgx - 9:.1f},{cgy:.1f} h18 M{cgx:.1f},{cgy - 9:.1f} v18" class="dim"/>'
               f'<text x="{cgx + 10:.1f}" y="{cgy - 10:.1f}" class="dimtext">CG</text>')

    iso_body, bb = _project(Compound.makeCompound([shape(n) for n in OUTLINE if n != "prop_disc"]),
                            ISO, (0.74, -0.67, 0))
    iso_cells, _ = _project(cells, ISO, (0.74, -0.67, 0))
    s2 = 0.105
    mx, my = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
    tf = f'translate(1400,1560) scale({s2},-{s2}) translate({-mx:.3f},{-my:.3f})'
    out.append(f'<g transform="{tf}" class="geo">' + "".join(f'<path d="{p}"/>' for p in iso_body) + "</g>")
    out.append(f'<g transform="{tf}" class="cell">' + "".join(f'<path d="{p}"/>' for p in iso_cells) + "</g>")

    title = [
        "N-002 multi-day solar observation aircraft: concept three-view",
        f"Date {datetime.date.today().isoformat()}   Dimensions in mm",
        f"All-up mass {c.mass_kg:.2f} kg   Wing area {d.wing_area_m2:.2f} m2   Aspect ratio {d.aspect_ratio:.1f}",
        f"Blue: {sol['whole']} whole solar cells of 125 x 125 mm and {sol['strips']} cut strips, "
        f"{sol['coverage']:.0%} of the wing",
        "Dashed: battery and avionics inside the pod. Circle: centre of gravity.",
        "Wing comes apart at the four joints. Propeller shown as its disc and folded.",
        "Unarmed; camera payload only. Concept geometry, not for manufacture.",
    ]
    tx, ty = 75, 1600
    out.append(f'<rect x="{tx - 15}" y="{ty - 30}" width="760" height="250" class="frame"/>')
    for i, line in enumerate(title):
        out.append(f'<text x="{tx}" y="{ty + i * 26}" class="{"title" if i == 0 else "note"}">{line}</text>')
    bar = 1000 * SCALE
    out.append(f'<path d="M{tx},{ty + 195} h{bar} M{tx},{ty + 189} v12 M{tx + bar},{ty + 189} v12" class="dim"/>'
               f'<text x="{tx + bar + 10}" y="{ty + 200}" class="dimtext">1000 mm</text>')

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}" height="{PAGE_H}" '
           f'viewBox="0 0 {PAGE_W} {PAGE_H}">'
           '<style>.geo path{stroke:#111;stroke-width:1.3;fill:none;vector-effect:non-scaling-stroke}'
           '.cell path{stroke:#1d3f9a;stroke-width:0.7;fill:none;vector-effect:non-scaling-stroke}'
           '.bay path{stroke:#b3541e;stroke-width:1.3;fill:none;stroke-dasharray:6 4;'
           'vector-effect:non-scaling-stroke}'
           '.dim{stroke:#555;stroke-width:1;fill:none}'
           '.frame{stroke:#111;stroke-width:1.2;fill:none}'
           'text{font-family:Helvetica,Arial,sans-serif;fill:#111}'
           '.label{font-size:20px;font-weight:bold}.title{font-size:21px;font-weight:bold}'
           '.note,.dimtext{font-size:15px}</style>'
           f'<rect width="{PAGE_W}" height="{PAGE_H}" fill="#fff"/>'
           f'<rect x="10" y="10" width="{PAGE_W - 20}" height="{PAGE_H - 20}" class="frame"/>'
           + "".join(out) + "</svg>")
    with open(path, "w") as f:
        f.write(svg)
