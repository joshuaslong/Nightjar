"""N-001 concept geometry (millimetres) and its three-view drawing.

Same conventions as quav.cad: x aft from the nose, y right, z up. Concept-level
solids only. The fuselage is a solid body with the battery, avionics and camera
volumes cut out; the wing is three solid panels with the solar cells as thin
plates on top, with the ailerons cut out of the tip panels. The internal parts
from quav.n001_structure (wing spar, ribs and joiners; body frames, camera bay,
battery tray and boom tube; tail spars, ribs and mount) are drawn as their own parts inside those solids.
"""
import datetime
import math

import cadquery as cq
from cadquery import Compound, Vector

from . import n001 as N
from . import n001_structure as S
from .cad import _fuselage, _section, layout
from .drawing import _dim_h, _dim_v, _project
from .geometry import section_points

ROOT = "n001"
CELL_THICKNESS_MM = 0.6
COLOURS = {
    "fuselage": (0.80, 0.82, 0.85), "wing_centre": (0.92, 0.92, 0.94),
    "wing_tip_right": (0.92, 0.92, 0.94), "wing_tip_left": (0.92, 0.92, 0.94),
    "tail": (0.92, 0.92, 0.94), "solar_cells": (0.08, 0.12, 0.35),
    "prop_disc": (0.3, 0.3, 0.3, 0.2), "prop_folded": (0.15, 0.15, 0.15),
    "camera": (0.1, 0.1, 0.1), "battery": (0.9, 0.55, 0.1, 0.6),
    "avionics": (0.2, 0.6, 0.9, 0.6), "skid": (0.3, 0.3, 0.3), "launch_hook": (0.8, 0.2, 0.1),
    "ailerons": (0.84, 0.86, 0.90), "body_frames": (0.80, 0.66, 0.42), "camera_bay": (0.55, 0.62, 0.68),
    "battery_tray": (0.62, 0.52, 0.34), "boom_tube": (0.13, 0.14, 0.16),
    "ruddervators": (0.84, 0.86, 0.90), "tail_structure": (0.30, 0.33, 0.38),
    "wing_spar": (0.13, 0.14, 0.16), "wing_ribs": (0.80, 0.66, 0.42), "wing_joiners": (0.20, 0.55, 0.50),
}


def _upper(code: str, frac: float) -> tuple[float, float]:
    """Height and slope of the upper surface at a chord fraction, per unit chord."""
    upper, _ = section_points(code)
    for (x0, z0), (x1, z1) in zip(upper, upper[1:]):
        if x0 <= frac <= x1:
            slope = (z1 - z0) / (x1 - x0)
            return z0 + slope * (frac - x0), slope
    raise ValueError(f"chord fraction {frac} is off the section")


def _wing_strip(d, lay, y0: float, y1: float) -> cq.Shape:
    c0, c1 = N.chord_at(d, y0 / 1000) * 1000, N.chord_at(d, y1 / 1000) * 1000
    qc, z = lay["wing_qc_x"], lay["wing_z"]
    return cq.Solid.makeLoft([_section(d.wing_section, c0, qc - 0.25 * c0, y0, z),
                              _section(d.wing_section, c1, qc - 0.25 * c1, y1, z)])


def _tilt(shape: cq.Shape, lay, joint_mm: float) -> cq.Shape:
    """Rotate an outer-panel shape up about the panel joint."""
    z = lay["wing_z"]
    return shape.rotate(Vector(0, joint_mm, z), Vector(1, joint_mm, z), N.TIP_DIHEDRAL_DEG)


def _cells(c: N.Concept, lay) -> tuple[cq.Shape, cq.Shape]:
    """Cell plates on the right half, split into (centre panel, tip panel)."""
    d = c.design
    joint = N.joint_y_m(d) * 1000
    strip, span = N.CELL_STRIP_M * 1000, N.CELL_SPAN_M * 1000
    centre, tip = [], []
    for cell in c.cells:
        if cell.y_m < 0:
            continue
        chord = cell.chord_m * 1000
        frac_mid = cell.x_frac + 0.5 * strip / chord
        height, slope = _upper(d.wing_section, frac_mid)
        x_mid = lay["wing_qc_x"] - 0.25 * chord + frac_mid * chord
        z_mid = lay["wing_z"] + height * chord + CELL_THICKNESS_MM
        box = cq.Solid.makeBox(strip, span, CELL_THICKNESS_MM,
                               Vector(-strip / 2, 0, -CELL_THICKNESS_MM / 2))
        box = box.rotate(Vector(0, 0, 0), Vector(0, 1, 0), -math.degrees(math.atan(slope)))
        box = box.translate(Vector(x_mid, cell.y_m * 1000, z_mid))
        (centre if cell.panel == "centre" else tip).append(box)
    return Compound.makeCompound(centre), _tilt(Compound.makeCompound(tip), lay, joint)


def _slab(d, lay, frac: float, y0: float, y1: float, half_x0: float, half_x1: float,
          z_of) -> cq.Shape:
    """A strip running along the span at a chord fraction. z_of(y_mm) gives its (bottom, top)
    relative to the chord line; half_x is half its width along the chord at each end."""
    wires = []
    for y, hx in ((y0, half_x0), (y1, half_x1)):
        chord = N.chord_at(d, y / 1000) * 1000
        x = lay["wing_qc_x"] + (frac - 0.25) * chord
        lo, hi = z_of(y)
        z = lay["wing_z"]
        wires.append(cq.Wire.makePolygon([Vector(x - hx, y, z + lo), Vector(x + hx, y, z + lo),
                                          Vector(x + hx, y, z + hi), Vector(x - hx, y, z + hi)], close=True))
    return cq.Solid.makeLoft(wires, ruled=True)


def _aileron_block(d, lay, gap: float = 0.0) -> cq.Shape:
    """Everything behind the hinge line over the aileron's span on the right wing, before the
    tip is tilted. With a gap it is that much smaller all round: the aileron itself."""
    y0 = N.aileron_start_y_m(d) * 1000 + gap
    y1 = d.span_m * 500 - S.AILERON_TIP_GAP_M * 1000 - gap
    pts = []
    for y in (y0, y1):
        chord = N.chord_at(d, y / 1000) * 1000
        pts.append((lay["wing_qc_x"] + (N.HINGE_FRAC - 0.25) * chord + gap, y))
    for y in (y1, y0):
        pts.append((lay["wing_qc_x"] + 0.75 * N.chord_at(d, y / 1000) * 1000 + 30, y))
    return cq.Workplane("XY").workplane(offset=lay["wing_z"] - 100).polyline(pts).close().extrude(200).val()


def _rib(d, lay, y: float) -> cq.Shape:
    """A rib: the wing section a little smaller than the skin, one rib thickness along the span."""
    k, t = S.RIB_SCALE, S.RIB_THICKNESS_M * 1000
    wires = []
    for yy in (y, y + t):
        chord = N.chord_at(d, yy / 1000) * 1000
        wires.append(_section(d.wing_section, k * chord, lay["wing_qc_x"] - 0.25 * chord + 0.5 * (1 - k) * chord,
                              yy, lay["wing_z"]))
    return cq.Solid.makeLoft(wires)


def structure(c: N.Concept, lay) -> dict:
    """The wing's internal parts from quav.n001_structure, both halves: spar caps and webs,
    ribs, and the joiners at the two panel joints."""
    d = c.design
    w = S.wing_structure(c)
    joint, half = N.joint_y_m(d) * 1000, d.span_m * 500
    skin = S.SKIN_THICKNESS_M * 1000
    cap_t = lambda y: S._interp(w["caps"], y / 1000) * 1000

    def faces(frac):       # inside faces of the skins at a chord fraction, relative to the chord line
        up, lo = S.surfaces(d.wing_section, frac)
        return lambda y: (lo * N.chord_at(d, y / 1000) * 1000 + skin, up * N.chord_at(d, y / 1000) * 1000 - skin)

    inner = faces(S.SPAR_FRAC)
    top = lambda y: (inner(y)[1] - cap_t(y), inner(y)[1])
    bottom = lambda y: (inner(y)[0], inner(y)[0] + cap_t(y))
    web = lambda y: (inner(y)[0] + cap_t(y), inner(y)[1] - cap_t(y))
    cw, ww = S.CAP_WIDTH_M * 500, S.WEB_THICKNESS_M * 500
    spar_c = [_slab(d, lay, S.SPAR_FRAC, 0.0, joint, hx, hx, z) for z, hx in ((top, cw), (bottom, cw), (web, ww))]
    spar_t = [_slab(d, lay, S.SPAR_FRAC, joint, half, hx, hx, z) for z, hx in ((top, cw), (bottom, cw), (web, ww))]
    rw = S.REAR_WEB_THICKNESS_M * 500
    spar_t.append(_slab(d, lay, S.REAR_WEB_FRAC, joint, half, rw, rw, faces(S.REAR_WEB_FRAC)))
    ribs_c = [_rib(d, lay, y * 1000) for y, panel, _ in w["ribs"] if panel == "centre"]
    block = _aileron_block(d, lay)             # ribs stop at the hinge line where there is an aileron
    ribs_t = [x for y, panel, _ in w["ribs"] if panel == "tip" for x in _rib(d, lay, y * 1000).cut(block).Solids()]
    j = w["joiner"]
    jl, jw, jd = j["length_m"] * 500, j["width_m"] * 1000, j["depth_m"] * 1000
    mid = lambda y: 0.5 * (web(y)[0] + web(y)[1])
    bar = lambda y0, y1: _slab(d, lay, S.SPAR_FRAC, y0, y1, jw / 2, jw / 2,
                               lambda y: (mid(joint) - jd / 2, mid(joint) + jd / 2)
                               ).translate(Vector(ww + jw / 2, 0, 0))      # beside the web, behind it
    join_c, join_t = bar(joint - jl, joint), _tilt(bar(joint, joint + jl), lay, joint)
    both = lambda flat, tilted: Compound.makeCompound(
        [x for sh in flat for x in (sh, sh.mirror("XZ"))]
        + [x for sh in tilted for x in (_tilt(sh, lay, joint), _tilt(sh, lay, joint).mirror("XZ"))])
    centre_rib = _rib(d, lay, -S.RIB_THICKNESS_M * 500)
    return {"wing_spar": both(spar_c, spar_t),
            "wing_ribs": Compound.makeCompound([centre_rib, both(ribs_c, ribs_t)]),
            "wing_joiners": Compound.makeCompound([join_c, join_c.mirror("XZ"), join_t, join_t.mirror("XZ")])}


def body_structure(c: N.Concept, lay, hull: cq.Shape, wing_centre: cq.Shape, well_top_z: float) -> dict:
    """The body's internal parts from quav.n001_structure: frames, the camera well and its lift
    deck, the battery tray and the tail boom tube. hull is the body's outer shape, uncut."""
    d = c.design
    b = S.body_structure(c)
    t = S.FRAME_THICKNESS_M * 1000
    frames = []
    for x, _, hole in b["frames"]:
        a, h = (v * 1000 * S.FRAME_SCALE for v in S.frame_axes_m(d, x))
        plate = cq.Workplane("YZ", origin=(x * 1000, 0, 0)).ellipse(a, h)
        plate = plate.circle(hole * 1000) if hole else plate.ellipse(a * S.FRAME_HOLE, h * S.FRAME_HOLE)
        frames += plate.extrude(t).val().cut(wing_centre).Solids()
    r = N.POD_DEPTH_M * 500
    cam_x, cam_r = c.balance["stations"]["camera"] * 1000, N.CAMERA_WIDTH_M * 500
    ri, ro = b["well_radius_m"] * 1000, (b["well_radius_m"] + S.WELL_WALL_M) * 1000
    wall = cq.Workplane("XY").workplane(offset=-r).center(cam_x, 0).circle(ro).circle(ri).extrude(r + 20).val()
    deck = (cq.Workplane("XY").workplane(offset=20 - S.WELL_WALL_M * 1000).center(cam_x, 0)
            .circle(ro).circle(cam_r * 0.8).extrude(S.WELL_WALL_M * 1000).val())
    pack = N.battery_pack_dims()
    tl, tw = (v * 1000 for v in b["tray_m"])
    x0 = c.balance["battery_span_m"][0] * 1000 - S.TRAY_MARGIN_M * 1000
    tt = S.TRAY_THICKNESS_M * 1000
    tray = cq.Solid.makeBox(tl, tw, tt, Vector(x0, -tw / 2, 20 - pack["height_m"] * 1000 - tt))
    tube = b["boom"]
    ro_t = tube["od_m"] * 500
    boom = (cq.Workplane("YZ", origin=(tube["start_m"] * 1000, 0, 0)).circle(ro_t)
            .circle(ro_t - tube["wall_m"] * 1000).extrude(tube["length_m"] * 1000).val())
    return {"body_frames": Compound.makeCompound(frames),
            "camera_bay": Compound.makeCompound(wall.intersect(hull).Solids() + deck.Solids()),
            "battery_tray": tray, "boom_tube": boom}


def _tail_section(d, lay, y: float, scale: float = 1.0) -> cq.Wire:
    """Tail section at a distance along a flat panel, optionally shrunk about its mid-chord."""
    t = lay["tail"]
    chord = S.tail_chord_m(t, y / 1000) * 1000
    return _section(d.tail_section, scale * chord, lay["tail_qc_x"] - 0.25 * chord + 0.5 * (1 - scale) * chord, y, 0.0)


def _tail_block(d, lay, gap: float = 0.0) -> cq.Shape:
    """Everything behind the hinge line of a flat tail panel over the control surface's span."""
    t = lay["tail"]
    y0 = S.TAIL_SURFACE_INSET_M[0] * 1000 + gap
    y1 = t["length_mm"] - S.TAIL_SURFACE_INSET_M[1] * 1000 - gap
    chord = lambda y: S.tail_chord_m(t, y / 1000) * 1000
    pts = [(lay["tail_qc_x"] + (S.TAIL_HINGE_FRAC - 0.25) * chord(y) + gap, y) for y in (y0, y1)]
    pts += [(lay["tail_qc_x"] + 0.75 * chord(y) + 30, y) for y in (y1, y0)]
    return cq.Workplane("XY").workplane(offset=-100).polyline(pts).close().extrude(200).val()


def tail_parts(c: N.Concept, lay) -> dict:
    """The V-tail with its control surfaces cut out, and what is inside it: a carbon spar tube
    and two ribs in each panel, and the mount that clamps them to the boom."""
    d, t = c.design, lay["tail"]
    s = S.tail_structure(c)
    length = t["length_mm"]
    up = lambda sh: sh.rotate(Vector(0, 0, 0), Vector(1, 0, 0), t["dihedral_deg"])
    pair = lambda shapes: Compound.makeCompound([x for sh in shapes for x in (up(sh), up(sh).mirror("XZ"))])
    flat = cq.Solid.makeLoft([_tail_section(d, lay, 0.0), _tail_section(d, lay, length)])
    block = _tail_block(d, lay)
    surface = flat.intersect(_tail_block(d, lay, S.AILERON_GAP_M * 1000))
    zu, zl = S.surfaces(d.tail_section, S.TAIL_SPAR_FRAC)

    def spar_at(y):
        chord = S.tail_chord_m(t, y / 1000) * 1000
        return Vector(lay["tail_qc_x"] + (S.TAIL_SPAR_FRAC - 0.25) * chord, y, 0.5 * (zu + zl) * chord)
    a, b = spar_at(0.0), spar_at(length - 2.0)
    spar = cq.Solid.makeCylinder(s["spar"]["od_m"] * 500, (b - a).Length, a, b - a)
    ribs = []
    for y, _ in s["ribs"]:
        y, th = y * 1000, S.TAIL_RIB_THICKNESS_M * 1000
        rib = cq.Solid.makeLoft([_tail_section(d, lay, y, S.RIB_SCALE), _tail_section(d, lay, y + th, S.RIB_SCALE)])
        ribs += rib.cut(block).Solids()
    f0, f1 = S.TAIL_MOUNT_FRACS
    x0 = lay["tail_qc_x"] + (f0 - 0.25) * t["root_mm"]
    mount = (cq.Workplane("YZ", origin=(x0, 0, 0)).circle(S.TAIL_MOUNT_OD_M * 500).circle(S.BOOM_OD_M * 500)
             .extrude((f1 - f0) * t["root_mm"]).val())
    return {"tail": pair(flat.cut(block).Solids()), "ruddervators": pair(surface.Solids()),
            "tail_structure": Compound.makeCompound([pair([spar] + ribs), mount])}


def _folded_blades(d, r: float) -> cq.Shape:
    """Two blades folded back along the nose, one each side."""
    length = d.prop_dia_m * 500
    blades = [cq.Solid.makeBox(length - 25, 4, 38, Vector(35, side * (r + 4) - 2, -19))
              for side in (1, -1)]
    return Compound.makeCompound(blades)


def build(c: N.Concept) -> cq.Assembly:
    d, lay = c.design, layout(c.design)
    st = c.balance["stations"]
    ry, r = N.POD_WIDTH_M * 500, N.POD_DEPTH_M * 500     # half width; half depth, used as r below
    joint, half = N.joint_y_m(d) * 1000, d.span_m * 500
    pack = N.battery_pack_dims()
    b0 = c.balance["battery_span_m"][0] * 1000
    bw, bh = pack["width_m"] * 1000, pack["height_m"] * 1000
    battery = cq.Solid.makeBox(pack["length_m"] * 1000, bw, bh, Vector(b0, -bw / 2, 20 - bh))
    av_x = st["nose_end"] * 1000 + 10
    avionics = cq.Solid.makeBox(100, 80, 45, Vector(av_x, -40, -10))
    cam_x, cam_r = st["camera"] * 1000, N.CAMERA_WIDTH_M * 500
    well_top = -r + (N.CAMERA_HEIGHT_M - N.CAMERA_BALL_BELOW_M + N.CAMERA_STROKE_M) * 1000 + 3
    well = (cq.Solid.makeCylinder(cam_r + 5, r + 5 + 20, Vector(cam_x, 0, -r - 5), Vector(0, 0, 1))
            .fuse(cq.Solid.makeCylinder(cam_r * 0.8, well_top - 20, Vector(cam_x, 0, 20), Vector(0, 0, 1))))
    ball_z = -r - N.CAMERA_BALL_BELOW_M * 1000 + cam_r
    camera = Compound.makeCompound([
        cq.Solid.makeSphere(cam_r, Vector(cam_x, 0, ball_z), angleDegrees1=-90, angleDegrees2=90),
        cq.Solid.makeCylinder(cam_r * 0.8, N.CAMERA_HEIGHT_M * 1000 - 2 * cam_r,
                              Vector(cam_x, 0, ball_z + cam_r * 0.6), Vector(0, 0, 1))])
    # The drag and mass sums use a round body of the same girth; here it is squeezed to the
    # real oval. The tail boom is squeezed with it, which is harmless at this level.
    oval = cq.Matrix([[1, 0, 0, 0], [0, ry / lay["radius"], 0, 0], [0, 0, r / lay["radius"], 0]])
    hull = _fuselage(d, lay).transformGeometry(oval)
    fuselage = hull.cut(battery).cut(avionics).cut(well)
    centre_r = _wing_strip(d, lay, 0.0, joint)
    tip_flat = _wing_strip(d, lay, joint, half)
    tip_r = _tilt(tip_flat.cut(_aileron_block(d, lay)), lay, joint)
    aileron_r = _tilt(tip_flat.intersect(_aileron_block(d, lay, S.AILERON_GAP_M * 1000)), lay, joint)
    cells_centre, cells_tip = _cells(c, lay)
    skid_x = cam_x - cam_r - 260
    skid = Compound.makeCompound([cq.Solid.makeBox(250, 8, N.SKID_DEPTH_M * 1000 + 8, Vector(skid_x, side * 35 - 4,
                                                                              -r - N.SKID_DEPTH_M * 1000))
                                  for side in (1, -1)])
    parts = {
        "fuselage": fuselage,
        "wing_centre": Compound.makeCompound([centre_r, centre_r.mirror("XZ")]),
        "wing_tip_right": tip_r,
        "wing_tip_left": tip_r.mirror("XZ"),
        "ailerons": Compound.makeCompound([aileron_r, aileron_r.mirror("XZ")]),
        **tail_parts(c, lay),
        "solar_cells": Compound.makeCompound([cells_centre, cells_centre.mirror("XZ"),
                                              cells_tip, cells_tip.mirror("XZ")]),
        "prop_disc": cq.Solid.makeCylinder(d.prop_dia_m * 500, 4, Vector(-12, 0, 0), Vector(1, 0, 0)),
        "prop_folded": _folded_blades(d, ry),
        "camera": camera,
        "battery": battery,
        "avionics": avionics,
        "skid": skid,
    }
    if "release_ms" in c.launch:       # bungee-launched: open hook for the ring, ahead of the balance point
        hook_x = c.balance["cg_x_m"] * 1000 - N.HOOK_AHEAD_OF_CG_M * 1000
        parts["launch_hook"] = cq.Solid.makeBox(30, 6, 22, Vector(hook_x - 15, -3, -r - 14))
    parts.update(structure(c, lay))
    parts.update(body_structure(c, lay, hull, parts["wing_centre"], well_top))
    asm = cq.Assembly(name=ROOT)
    for name, shape in parts.items():
        asm.add(cq.Workplane("XY").newObject([shape]), name=name, color=cq.Color(*COLOURS[name]))
    return asm


def part_names(asm: cq.Assembly) -> list[str]:
    return [n for n in asm.objects if n != ROOT]


# --- Drawing -----------------------------------------------------------------------------
PAGE_W, PAGE_H = 1800, 2310
SCALE = 0.44   # pixels per millimetre
ISO = (-0.55, -0.60, 0.58)
VIEWS = {   # name: (view normal toward the viewer, page-right direction, centre x, centre y)
    "Top view": ((0, 0, 1), (0, 1, 0), 900, 510),
    "Front view": ((-1, 0, 0), (0, 1, 0), 900, 1160),
    "Side view": ((0, -1, 0), (1, 0, 0), 480, 1650),
}
OUTLINE = ("fuselage", "wing_centre", "wing_tip_right", "wing_tip_left", "ailerons", "tail", "ruddervators", "prop_disc",
           "prop_folded", "camera", "skid", "launch_hook")
INSIDE = ("battery", "avionics")


def three_view(asm: cq.Assembly, c: N.Concept, path: str) -> None:
    d = c.design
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
        extra = [("bay", inside)] + ([("cell", cells)] if label == "Top view" else [])
        for cls, comp in extra:
            more, _ = _project(comp, normal, xdir)
            out.append(f'<g transform="{tf}" class="{cls}">' + "".join(f'<path d="{p}"/>' for p in more) + "</g>")
        w, h = bb.xlen * SCALE, bb.ylen * SCALE
        boxes[label] = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, bb)
        out.append(f'<text x="{cx - w / 2:.1f}" y="{cy - h / 2 - 26:.1f}" class="label">{label}</text>')

    def at(label, u, v):   # model coordinates in a view's plane -> page
        cx, cy, mx, my = tfs[label]
        return cx + SCALE * (u - mx), cy - SCALE * (v - my)

    x1, y1, x2, y2, bb = boxes["Front view"]
    out.append(_dim_h(x1, x2, y2 + 34, f"{round(bb.xlen)} span over the raised tips"))
    joint = N.joint_y_m(d) * 1000
    jx1, _ = at("Front view", -joint, 0)
    jx2, _ = at("Front view", joint, 0)
    out.append(_dim_h(jx1, jx2, y2 + 70, f"{round(2 * joint)} centre panel"))
    x1, y1, x2, y2, bb = boxes["Top view"]
    out.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))
    x1, y1, x2, y2, bb = boxes["Side view"]
    out.append(_dim_h(x1, x2, y2 + 34, f"{round(bb.xlen)}"))
    out.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))

    st = c.balance["stations"]
    r = N.POD_DEPTH_M * 500
    notes = [("camera ball, lowered", st["camera"] * 1000, -r - N.CAMERA_BALL_BELOW_M * 1000, 0, 78),
             ("battery", c.balance["battery_x_m"] * 1000, -r, 70, 110),
             ("folded blades", 200, 19, 50, -60),
             (f"propeller {round(d.prop_dia_m * 1000)}", 0, d.prop_dia_m * 400, 30, 12)]
    for text, x, z, dx, dy in notes:
        px, py = at("Side view", x, z)
        out.append(f'<path d="M{px:.1f},{py:.1f} L{px + dx:.1f},{py + dy:.1f}" class="dim"/>'
                   f'<text x="{px + dx + 4:.1f}" y="{py + dy + (14 if dy > 0 else -4):.1f}" '
                   f'class="dimtext">{text}</text>')
    cgx, cgy = at("Side view", c.balance["cg_x_m"] * 1000, 0)
    out.append(f'<circle cx="{cgx:.1f}" cy="{cgy:.1f}" r="6" class="dim"/>'
               f'<path d="M{cgx - 9:.1f},{cgy:.1f} h18 M{cgx:.1f},{cgy - 9:.1f} v18" class="dim"/>'
               f'<text x="{cgx + 10:.1f}" y="{cgy - 10:.1f}" class="dimtext">CG</text>')

    # pictorial view
    iso_body, bb = _project(Compound.makeCompound([shape(n) for n in OUTLINE if n != "prop_disc"]),
                            ISO, (0.74, -0.67, 0))
    iso_cells, _ = _project(cells, ISO, (0.74, -0.67, 0))
    s2 = 0.30
    mx, my = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
    tf = f'translate(1340,1690) scale({s2},-{s2}) translate({-mx:.3f},{-my:.3f})'
    out.append(f'<g transform="{tf}" class="geo">' + "".join(f'<path d="{p}"/>' for p in iso_body) + "</g>")
    out.append(f'<g transform="{tf}" class="cell">' + "".join(f'<path d="{p}"/>' for p in iso_cells) + "</g>")

    wires = N.strings(c.cells)
    title = [
        "N-001 solar observation aircraft: concept three-view",
        f"Date {datetime.date.today().isoformat()}   Dimensions in mm",
        f"All-up mass {c.mass_kg:.2f} kg   Wing area {d.wing_area_m2:.3f} m2   Aspect ratio {d.aspect_ratio:g}",
        f"Blue: {len(c.cells)} solar cell strips of 125 x {N.CELL_STRIP_M * 1000:.1f} mm "
        f"({wires['centre']['cells']} centre, {wires['right tip']['cells']} each tip)",
        "Dashed: battery and avionics inside the pod. Circle: centre of gravity.",
        "Wing comes apart at the two joints. Propeller shown as its disc and folded.",
        "Unarmed; camera payload only. Concept geometry, not for manufacture.",
    ]
    tx, ty = 75, 2040
    out.append(f'<rect x="{tx - 15}" y="{ty - 30}" width="700" height="250" class="frame"/>')
    for i, line in enumerate(title):
        out.append(f'<text x="{tx}" y="{ty + i * 26}" class="{"title" if i == 0 else "note"}">{line}</text>')
    bar = 500 * SCALE
    out.append(f'<path d="M{tx},{ty + 195} h{bar} M{tx},{ty + 189} v12 M{tx + bar},{ty + 189} v12" class="dim"/>'
               f'<text x="{tx + bar + 10}" y="{ty + 200}" class="dimtext">500 mm</text>')

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}" height="{PAGE_H}" '
           f'viewBox="0 0 {PAGE_W} {PAGE_H}">'
           '<style>.geo path{stroke:#111;stroke-width:1.5;fill:none;vector-effect:non-scaling-stroke}'
           '.cell path{stroke:#1d3f9a;stroke-width:0.8;fill:none;vector-effect:non-scaling-stroke}'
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
