"""Parametric concept geometry (millimetres). x aft from the nose, y right, z up.

Concept-level solids only: the fuselage is a solid body with the payload
volume cut out, not a shelled structure.
"""
import math

import cadquery as cq
from cadquery import Vector

from .design import Design
from .ead import COLLECTOR_CHORD_M, EadGeometry

ROOT = "quiet_uav"
WING_DIHEDRAL_DEG = 2.0
TAIL_VOLUME_H = 0.50
TAIL_VOLUME_V = 0.03
TAIL_TAPER = 0.65
TAIL_ASPECT = 3.0          # per panel
ION_DROP_MIN_MM = 60.0     # least clearance between wing underside and electrodes
ION_INBOARD_MM = 200.0
EMITTER_DRAWN_DIA_MM = 1.0  # real wire is far thinner; drawn at 1 mm to be visible
COLOURS = {
    "fuselage": (0.80, 0.82, 0.85), "wing_left": (0.92, 0.92, 0.94),
    "wing_right": (0.92, 0.92, 0.94), "tail": (0.92, 0.92, 0.94),
    "prop_disc": (0.3, 0.3, 0.3, 0.25), "payload_bay": (0.2, 0.6, 0.9, 0.35),
    "ion_module": (0.85, 0.45, 0.1),
}


def naca4(code: str, n: int = 40) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Upper and lower surface points of a closed-trailing-edge NACA 4-digit section, unit chord."""
    m, p, t = int(code[0]) / 100.0, int(code[1]) / 10.0, int(code[2:]) / 100.0
    upper, lower = [], []
    for i in range(n + 1):
        x = 0.5 * (1.0 - math.cos(math.pi * i / n))
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x**2
                      + 0.2843 * x**3 - 0.1036 * x**4)
        if m == 0:
            yc, slope = 0.0, 0.0
        elif x < p:
            yc, slope = m / p**2 * (2 * p * x - x * x), 2 * m / p**2 * (p - x)
        else:
            yc = m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x * x)
            slope = 2 * m / (1 - p) ** 2 * (p - x)
        th = math.atan(slope)
        upper.append((x - yt * math.sin(th), yc + yt * math.cos(th)))
        lower.append((x + yt * math.sin(th), yc - yt * math.cos(th)))
    upper[0] = lower[0] = (0.0, 0.0)
    upper[-1] = lower[-1] = (1.0, 0.0)
    return upper, lower


def _section(code: str, chord: float, x_le: float, y: float, z: float) -> cq.Wire:
    upper, lower = naca4(code)
    to3d = lambda pts: [Vector(x_le + px * chord, y, z + pz * chord) for px, pz in pts]
    return cq.Wire.assembleEdges([cq.Edge.makeSpline(to3d(upper)),
                                  cq.Edge.makeSpline(to3d(lower))])


def _panel(code: str, root_chord: float, tip_chord: float, length: float,
           x_qc: float, z: float, dihedral_deg: float) -> cq.Shape:
    """Tapered surface along +y with a straight quarter-chord line, then tilted up."""
    root = _section(code, root_chord, x_qc - 0.25 * root_chord, 0.0, z)
    tip = _section(code, tip_chord, x_qc - 0.25 * tip_chord, length, z)
    solid = cq.Solid.makeLoft([root, tip])
    return solid.rotate(Vector(0, 0, z), Vector(1, 0, z), dihedral_deg)


def fuselage_radius(x: float, length: float, radius: float) -> float:
    """Pod-and-boom profile: rounded nose, constant pod, cosine taper, slim boom."""
    nose, pod_end, boom_start = 0.09 * length, 0.42 * length, 0.62 * length
    boom_r, end_r = 0.22 * radius, 0.15 * radius
    if x < nose:
        return radius * math.sqrt(max(0.0, 1 - ((nose - x) / nose) ** 2))
    if x < pod_end:
        return radius
    if x < boom_start:
        f = (x - pod_end) / (boom_start - pod_end)
        return boom_r + (radius - boom_r) * 0.5 * (1 + math.cos(math.pi * f))
    return boom_r + (end_r - boom_r) * (x - boom_start) / (length - boom_start)


def tail_panel_dims(d: Design) -> dict:
    """V-tail sized from horizontal and vertical tail volume coefficients."""
    s_h = TAIL_VOLUME_H * d.wing_area_m2 * d.mean_chord_m / d.tail_arm_m
    s_v = TAIL_VOLUME_V * d.wing_area_m2 * d.span_m / d.tail_arm_m
    panel_area = (s_h + s_v) / 2.0
    length = math.sqrt(panel_area * TAIL_ASPECT)
    mean = panel_area / length
    root = 2 * mean / (1 + TAIL_TAPER)
    return {"dihedral_deg": math.degrees(math.atan(math.sqrt(s_v / s_h))),
            "length_mm": length * 1000, "root_mm": root * 1000,
            "tip_mm": root * TAIL_TAPER * 1000, "area_m2": 2 * panel_area}


def layout(d: Design) -> dict:
    tail = tail_panel_dims(d)
    length = d.fuselage_len_m * 1000
    wing_qc = length - d.tail_arm_m * 1000 - 0.75 * tail["root_mm"]
    return {"length": length, "radius": d.fuselage_dia_m * 500, "wing_qc_x": wing_qc,
            "wing_z": 0.6 * d.fuselage_dia_m * 500, "tail_qc_x": wing_qc + d.tail_arm_m * 1000,
            "tail": tail}


def _fuselage(d: Design, lay: dict) -> cq.Shape:
    n = 80
    pts = [(lay["length"] * i / n, fuselage_radius(lay["length"] * i / n, lay["length"],
                                                    lay["radius"])) for i in range(1, n + 1)]
    profile = (cq.Workplane("XY").moveTo(0, 0).spline(pts, includeCurrent=True)
               .lineTo(lay["length"], 0).close())
    return profile.revolve(360, (0, 0, 0), (1, 0, 0)).val()


def _payload_bay(d: Design, lay: dict) -> cq.Shape:
    lx, ly, lz = d.payload_bay_mm
    if math.hypot(ly / 2, lz / 2) > lay["radius"]:
        raise ValueError(f"payload bay {ly:.0f} x {lz:.0f} mm does not fit inside a "
                         f"{2 * lay['radius']:.0f} mm fuselage")
    return cq.Solid.makeBox(lx, ly, lz, Vector(lay["wing_qc_x"] - lx / 2, -ly / 2, -lz / 2))


def ion_drop_mm(gap_m: float) -> float:
    """Electrode drop below the wing: 1.2 gaps, so the collector is the nearest conductor.

    Geometric rule only; arcing to the airframe is not modelled.
    """
    return max(ION_DROP_MIN_MM, 1.2 * gap_m * 1000)


def _ion_module(d: Design, ion: EadGeometry, lay: dict) -> cq.Shape:
    gap = ion.gap_m * 1000
    chord = COLLECTOR_CHORD_M * 1000
    half = d.ion_span_m * 1000 / 2
    pitch = ion.pair_spacing_m * 1000
    drop = ion_drop_mm(ion.gap_m)
    x0 = lay["wing_qc_x"] - 0.25 * d.root_chord_m * 1000
    z = lay["wing_z"] - drop
    x_end = x0 + (ion.stages - 1) * pitch + gap + chord
    if ION_INBOARD_MM + half > d.span_m * 500:
        raise ValueError(f"ion module ({d.ion_span_m} m) does not fit within the "
                         f"{d.span_m} m wing span")
    tail_le = lay["tail_qc_x"] - 0.25 * lay["tail"]["root_mm"]
    if x_end + 10 > tail_le:
        raise ValueError(f"ion module is {x_end - x0:.0f} mm long and runs into the tail; "
                         "reduce stages or gap")
    parts = []
    for side in (1, -1):
        y_in = side * ION_INBOARD_MM
        y_lo = min(y_in, y_in + side * half)
        for k in range(ion.stages):
            xe = x0 + k * pitch
            parts.append(cq.Solid.makeCylinder(EMITTER_DRAWN_DIA_MM / 2, half,
                                               Vector(xe, y_lo, z), Vector(0, 1, 0)))
            parts.append(cq.Solid.makeLoft([_section("0012", chord, xe + gap, y_lo, z),
                                            _section("0012", chord, xe + gap, y_lo + half, z)]))
        for y in (y_lo, y_lo + half):  # pylon plates hanging from the wing
            parts.append(cq.Solid.makeBox(x_end - x0 + 20, 3, drop + 10,
                                          Vector(x0 - 10, y - 1.5, z - 10)))
    return cq.Compound.makeCompound(parts)


def build_airframe(d: Design, ion: EadGeometry | None) -> cq.Assembly:
    lay = layout(d)
    half_span = d.span_m * 500
    bay = _payload_bay(d, lay)
    fuselage = _fuselage(d, lay).cut(bay)
    wing_r = _panel("4412", d.root_chord_m * 1000, d.tip_chord_m * 1000, half_span,
                    lay["wing_qc_x"], lay["wing_z"], WING_DIHEDRAL_DEG)
    t = lay["tail"]
    tail_r = _panel("0009", t["root_mm"], t["tip_mm"], t["length_mm"],
                    lay["tail_qc_x"], 0.0, t["dihedral_deg"])
    prop = cq.Solid.makeCylinder(d.prop_dia_m * 500, 4, Vector(-12, 0, 0), Vector(1, 0, 0))
    parts = {
        "fuselage": fuselage,
        "wing_right": wing_r,
        "wing_left": wing_r.mirror("XZ"),
        "tail": cq.Compound.makeCompound([tail_r, tail_r.mirror("XZ")]),
        "prop_disc": prop,
        "payload_bay": bay,
    }
    if d.ion_module and ion is not None:
        parts["ion_module"] = _ion_module(d, ion, lay)
    asm = cq.Assembly(name=ROOT)
    for name, shape in parts.items():
        asm.add(cq.Workplane("XY").newObject([shape]), name=name, color=cq.Color(*COLOURS[name]))
    return asm


def part_names(asm: cq.Assembly) -> list[str]:
    return [n for n in asm.objects if n != ROOT]


def export_step(asm: cq.Assembly, path: str) -> None:
    asm.export(path)
