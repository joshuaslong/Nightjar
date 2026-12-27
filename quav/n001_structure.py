"""N-001 wing structure, first pass: what is inside the wing and what it weighs.

quav.n001 weighs the wing as an area times a figure I chose (WING_KG_PER_M2).
This module lists the parts instead: moulded sandwich skins, a main spar made
of two carbon caps and a shear web, a rear web that carries the aileron hinge,
ribs, and the two joiners where the wing comes apart. The spar caps and the
joiners are sized from one bending load case; everything else is a minimum
gauge or an assumed area weight.

Pure Python, lengths in metres unless a name ends in _mm. quav.n001_cad draws
these parts. The weight found here is set beside the assumed figure and is NOT
yet fed back into the mass of the aircraft.

Estimates from simple beam theory. Nothing has been built, tested or checked by
a structures engineer, and it must be before anything is made from it.
"""
import math

from . import n001 as N
from .geometry import section_points
from .sizing import G

# --- Load case (assumed) ---------------------------------------------------------------
LIMIT_G = 5.0                  # pull-up or gust the wing must take without damage
SAFETY_FACTOR = 1.5            # on top of the limit load, for the ultimate case
TIP_DEFLECTION_LIMIT = 0.05    # tip rise at 1 g, as a share of the half span, caps alone

# --- Materials and gauges (assumed, typical handbook figures) ----------------------------
CARBON_UD_STRESS_PA = 600e6    # design stress for pultruded carbon strip, compression governs
CARBON_UD_MODULUS_PA = 110e9
CARBON_KG_PER_M3 = 1600.0
SKIN_KG_PER_M2 = 0.36          # glass / 1.2 mm foam / glass sandwich with resin and paint, per m2 of skin
SKIN_THICKNESS_M = 0.0015
WEB_KG_PER_M2 = 0.45           # 3 mm foam with carbon at 45 degrees both sides
WEB_THICKNESS_M = 0.003
RIB_KG_PER_M2 = 0.70           # 3 mm light plywood or sandwich plate
RIB_THICKNESS_M = 0.003
REAR_WEB_THICKNESS_M = 0.002
FITTINGS_FRACTION = 0.15       # glue lines, bolt hard points, servo mounts, hinges: share of the parts above

# --- Layout ------------------------------------------------------------------------------
SPAR_FRAC = 0.30               # main spar as a share of chord, near the thickest point of the section
CAP_WIDTH_M = 0.014
CAP_MIN_THICKNESS_M = 0.0006   # one pultruded strip
JOINER_HALF_LENGTH_M = 0.12    # joiner length each side of a panel joint
JOINER_MIN_WIDTH_M = 0.004
RIB_SCALE = 0.96               # ribs are drawn this much smaller than the outer shape, inside the skin


def surfaces(code: str, frac: float) -> tuple[float, float]:
    """Upper and lower surface heights at a chord fraction, per unit chord."""
    out = []
    for pts in section_points(code):
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            if x0 <= frac <= x1:
                out.append(z0 + (z1 - z0) * (frac - x0) / (x1 - x0))
                break
        else:
            raise ValueError(f"chord fraction {frac} is off the section")
    return out[0], out[1]


def section_area_coeff(code: str) -> float:
    """Area enclosed by the section, per chord squared."""
    upper, lower = section_points(code)
    return sum(0.5 * ((u0[1] - l0[1]) + (u1[1] - l1[1])) * (u1[0] - u0[0])
               for u0, u1, l0, l1 in zip(upper, upper[1:], lower, lower[1:]))


def section_perimeter_coeff(code: str) -> float:
    """Length of skin around the section, per chord."""
    return sum(math.hypot(x1 - x0, z1 - z0) for pts in section_points(code)
               for (x0, z0), (x1, z1) in zip(pts, pts[1:]))


def spar_depth_m(d, y_m: float) -> float:
    """Height available to the spar at a span station: skin to skin, inside."""
    up, lo = surfaces(d.wing_section, SPAR_FRAC)
    return (up - lo) * N.chord_at(d, y_m) - 2 * SKIN_THICKNESS_M


def bending_moment_nm(c: N.Concept, y_m: float, load_g: float, n: int = 400) -> float:
    """Wing bending moment at a span station. Lift is spread in proportion to chord; the wing's
    own weight (structure, cells) is taken as carried where it is, so only the rest bends it."""
    d = c.design
    half = d.span_m / 2
    carried = c.mass_kg - c.masses["Structure"]["wing"] - c.group_kg["Solar array"]
    per_area = load_g * G * carried / d.wing_area_m2          # N per m2 of wing
    step = (half - y_m) / n
    return sum(per_area * N.chord_at(d, y_m + (i + 0.5) * step) * (i + 0.5) * step * step for i in range(n))


def _cap_needed_m(c: N.Concept, y_m: float) -> float:
    """Cap thickness that holds the ultimate bending at one station (thin-cap beam)."""
    d = c.design
    moment = bending_moment_nm(c, y_m, LIMIT_G * SAFETY_FACTOR)
    depth = spar_depth_m(d, y_m)
    t = CAP_MIN_THICKNESS_M
    for _ in range(20):            # the arm between the caps shrinks as they thicken
        t = max(CAP_MIN_THICKNESS_M, moment / ((depth - t) * CAP_WIDTH_M * CARBON_UD_STRESS_PA))
    return t


def _interp(stations, y_m: float) -> float:
    for (y0, t0), (y1, t1) in zip(stations, stations[1:]):
        if y0 <= y_m <= y1:
            return t0 + (t1 - t0) * (y_m - y0) / (y1 - y0)
    raise ValueError(f"station {y_m} is off the wing")


def tip_deflection_m(c: N.Concept, caps, load_g: float = 1.0, n: int = 200) -> float:
    """Tip rise under a steady load, from the caps alone (skins ignored, so this is pessimistic)."""
    d = c.design
    half = d.span_m / 2
    step = half / n
    slope = rise = 0.0
    for i in range(n):
        y = (i + 0.5) * step
        t = _interp(caps, y)
        arm = spar_depth_m(d, y) - t
        ei = CARBON_UD_MODULUS_PA * 2 * CAP_WIDTH_M * t * (arm / 2) ** 2
        slope += bending_moment_nm(c, y, load_g, 60) / ei * step
        rise += slope * step
    return rise


def cap_stations(c: N.Concept) -> list:
    """(span station m, cap thickness m) at the centreline, the panel joint and the tip. The caps
    taper in a straight line between these, and cover the need everywhere in between."""
    d = c.design
    half, joint = d.span_m / 2, N.joint_y_m(d)
    caps = [[0.0, _cap_needed_m(c, 0.0)], [joint, _cap_needed_m(c, joint)], [half, CAP_MIN_THICKNESS_M]]
    for a, b in ((0, 1), (1, 2)):          # a straight taper must not dip under the curve of the need
        worst = max(_cap_needed_m(c, y) / _interp(caps, y)
                    for y in (caps[a][0] + (caps[b][0] - caps[a][0]) * k / 12 for k in range(13)))
        if worst > 1.0:
            caps[a][1] *= worst
            caps[b][1] *= worst
    stiff = tip_deflection_m(c, caps) / (TIP_DEFLECTION_LIMIT * half)
    if stiff > 1.0:                        # stiffness governs: thicken everything in proportion
        caps = [[y, t * stiff] for y, t in caps]
    return [(y, t) for y, t in caps]


def rib_stations(d) -> list:
    """Ribs on the right half: (span station of the inner face m, panel, what it is for)."""
    half, joint, ail = d.span_m / 2, N.joint_y_m(d), N.aileron_start_y_m(d)
    t = RIB_THICKNESS_M
    return [(N.ROOT_KEEPOUT_M - t, "centre", "wing bolt rib"),
            (0.5 * (N.ROOT_KEEPOUT_M + joint), "centre", "mid-panel rib"),
            (joint - t, "centre", "joint rib, centre panel"),
            (joint, "tip", "joint rib, tip panel"),
            (ail - t, "tip", "aileron inner rib"),
            (0.5 * (ail + half), "tip", "aileron servo rib"),
            (half - t, "tip", "tip rib")]


def joiner(c: N.Concept, caps) -> dict:
    """Solid carbon bar across a panel joint, on edge beside the shear web, sized in bending."""
    d = c.design
    y = N.joint_y_m(d)
    moment = bending_moment_nm(c, y, LIMIT_G * SAFETY_FACTOR)
    depth = spar_depth_m(d, y + JOINER_HALF_LENGTH_M) - 2 * _interp(caps, y + JOINER_HALF_LENGTH_M) - 0.001
    width = max(JOINER_MIN_WIDTH_M, 6 * moment / (CARBON_UD_STRESS_PA * depth**2))
    kg = CARBON_KG_PER_M3 * width * depth * 2 * JOINER_HALF_LENGTH_M
    return {"width_m": width, "depth_m": depth, "length_m": 2 * JOINER_HALF_LENGTH_M, "kg_each": kg,
            "moment_nm": moment, "stress_pa": 6 * moment / (width * depth**2)}


def wing_structure(c: N.Concept) -> dict:
    """Layout, sizes, checks and weights of the wing's parts."""
    d = c.design
    half, joint, ail = d.span_m / 2, N.joint_y_m(d), N.aileron_start_y_m(d)
    caps = cap_stations(c)
    ribs = rib_stations(d)
    join = joiner(c, caps)
    chord2 = lambda y0, y1: (y1 - y0) * (N.chord_at(d, y0)**2 + N.chord_at(d, y0) * N.chord_at(d, y1)
                                           + N.chord_at(d, y1)**2) / 3     # integral of chord squared
    skin_m2 = section_perimeter_coeff(d.wing_section) * d.wing_area_m2
    cap_m3 = 2 * 2 * CAP_WIDTH_M * sum(0.5 * (t0 + t1) * (y1 - y0) for (y0, t0), (y1, t1) in zip(caps, caps[1:]))
    web_m2 = 2 * sum(0.5 * (spar_depth_m(d, y0) + spar_depth_m(d, y1)) * (y1 - y0)
                     for (y0, _), (y1, _) in zip(caps, caps[1:]))
    up, lo = surfaces(d.wing_section, N.HINGE_FRAC)
    rear_m2 = 2 * (up - lo) * 0.5 * (N.chord_at(d, joint) + N.chord_at(d, half)) * (half - joint)
    rib_m2 = section_area_coeff(d.wing_section) * RIB_SCALE**2 * (
        N.chord_at(d, 0.0)**2 + 2 * sum(N.chord_at(d, y)**2 for y, _, _ in ribs))
    parts = {"skins, moulded sandwich": SKIN_KG_PER_M2 * skin_m2,
             "spar caps, carbon": CARBON_KG_PER_M3 * cap_m3,
             "spar shear web": WEB_KG_PER_M2 * web_m2,
             "rear web at the aileron hinge": WEB_KG_PER_M2 * rear_m2,
             f"{1 + 2 * len(ribs)} ribs": RIB_KG_PER_M2 * rib_m2}
    parts["fittings, glue and hinges"] = FITTINGS_FRACTION * sum(parts.values())
    root = bending_moment_nm(c, 0.0, LIMIT_G * SAFETY_FACTOR)
    arm = spar_depth_m(d, 0.0) - caps[0][1]
    assumed = c.masses["Structure"]["wing"]
    total = sum(parts.values())
    return {"caps": caps, "ribs": ribs, "joiner": join, "parts_kg": parts, "wing_kg": total,
            "joiners_kg": 2 * join["kg_each"], "assumed_wing_kg": assumed,
            "assumed_joiners_kg": c.masses["Structure"]["wing joiners"],
            "difference_kg": total - assumed, "skin_m2": skin_m2,
            "enclosed_volume_m3": section_area_coeff(d.wing_section) * chord2(0.0, half) * 2,
            "root_moment_nm": root, "limit_g": LIMIT_G, "safety_factor": SAFETY_FACTOR,
            "root_cap_stress_pa": root / (arm * CAP_WIDTH_M * caps[0][1]),
            "tip_deflection_1g_m": tip_deflection_m(c, caps),
            "tip_deflection_limit_m": tip_deflection_m(c, caps, LIMIT_G),
            "aileron_start_m": ail, "spar_frac": SPAR_FRAC}
