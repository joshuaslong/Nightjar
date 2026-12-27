"""N-001 structure, first pass: what is inside the wing and the body, and what it weighs.

quav.n001 weighs the wing as an area times a figure I chose (WING_KG_PER_M2).
This module lists the parts instead: moulded sandwich skins, a main spar made
of two carbon caps and a shear web, a rear web that carries the aileron hinge,
ribs, and the two joiners where the wing comes apart. The spar caps and the
joiners are sized from one bending load case; everything else is a minimum
gauge or an assumed area weight. The body gets the same treatment: a moulded
shell, plywood frames, the camera bay, a battery tray and the carbon tail boom.

Pure Python, lengths in metres unless a name ends in _mm. quav.n001_cad draws
these parts. The weight found here is set beside the assumed figure and is NOT
yet fed back into the mass of the aircraft.

Estimates from simple beam theory. Nothing has been built, tested or checked by
a structures engineer, and it must be before anything is made from it.
"""
import math

from . import n001 as N
from .geometry import fuselage_radius, section_points, tail_panel_dims
from .sizing import G, RHO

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
AILERON_TIP_GAP_M = 0.020      # the aileron stops this far short of the wing tip
AILERON_GAP_M = 0.001          # clearance drawn around each aileron
REAR_WEB_FRAC = N.HINGE_FRAC - 0.012   # rear web just ahead of the hinge line

# --- Body (assumed gauges and area weights) ------------------------------------------------
POD_SHELL_KG_PER_M2 = 0.48     # moulded glass and carbon shell with paint, per m2 of skin
FRAME_KG_PER_M2 = 1.5          # 3 mm aircraft plywood, lightened
FRAME_THICKNESS_M = 0.003
FRAME_SCALE = 0.95             # frames are drawn this much smaller than the outer shape
FRAME_HOLE = 0.55              # opening in each frame for wiring, as a share of its size
WELL_KG_PER_M2 = 0.50          # camera well wall and lift deck, glass laminate
WELL_WALL_M = 0.002
TRAY_KG_PER_M2 = 0.90          # battery tray, 2 mm sandwich plate with strap slots
TRAY_THICKNESS_M = 0.002
TRAY_MARGIN_M = 0.005
BOOM_OD_M = 0.022              # carbon tube; fits inside the drawn tail boom at its thin end
BOOM_MIN_WALL_M = 0.001
BOOM_SOCKET_M = 0.10           # the tube runs this far forward into the tail cone, as quav.n001 assumes
DIVE_MS = 25.0                 # fastest speed the tail load is taken at; assumed, nearly twice cruise
TAIL_CL_MAX = 1.0              # most the tail can lift per unit area; assumed

# --- Tail (assumed gauges and area weights) --------------------------------------------------
TAIL_SKIN_KG_PER_M2 = 0.28     # lighter sandwich than the wing, per m2 of skin
TAIL_SKIN_THICKNESS_M = 0.0008
TAIL_SPAR_FRAC = 0.30
TAIL_SPAR_OD_M = 0.007         # carbon tube in each panel; it plugs into the mount on the boom
TAIL_SPAR_MIN_WALL_M = 0.0008
TAIL_HINGE_FRAC = 0.65         # control surface is the rear 35 % of each tail panel
TAIL_SURFACE_INSET_M = (0.030, 0.010)   # control surface stops this far from the root and the tip
TAIL_RIB_THICKNESS_M = 0.002
TAIL_RIB_INSET_M = 0.022       # root rib stands clear of the boom mount
TAIL_MOUNT_KG = 0.018          # moulded saddle that clamps the boom and takes both spar tubes; assumed
TAIL_MOUNT_OD_M = 0.030
TAIL_MOUNT_FRACS = (0.10, 0.55)   # the mount runs between these shares of the tail's root chord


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
    up, lo = surfaces(d.wing_section, REAR_WEB_FRAC)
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


# --- Body ------------------------------------------------------------------------------------
def frame_axes_m(d, x_m: float) -> tuple[float, float]:
    """Half width and half depth of the body's outer shape at a station."""
    full = d.fuselage_dia_m / 2
    rho = fuselage_radius(x_m, d.fuselage_len_m, full, d.pod_end_frac, d.boom_start_frac)
    return rho * N.POD_WIDTH_M / 2 / full, rho * N.POD_DEPTH_M / 2 / full


def frame_stations(c: N.Concept) -> list:
    """Frames along the body: (front face m from the nose, what it is for, hole radius m or None
    for the usual opening)."""
    st, t = c.balance["stations"], FRAME_THICKNESS_M
    well = N.CAMERA_WIDTH_M / 2 + 0.005 + WELL_WALL_M        # outside of the camera well
    front, back = c.balance["battery_span_m"]
    hook = c.balance["cg_x_m"] - N.HOOK_AHEAD_OF_CG_M
    joint = N.BOOM_JOINT_FRAC * st["length"]
    out = [(0.12, "motor mount", None),
           (st["camera"] - well - 0.002 - t, "camera bay, front", None),
           (st["camera"] + well + 0.002, "camera bay, rear", None),
           (min(hook, front - TRAY_MARGIN_M - 0.002 - t), "front wing bolts and bungee hook", None),
           (back + TRAY_MARGIN_M + 0.002, "rear wing bolts", None),
           (joint - t, "transport joint, pod side", None),
           (joint, "transport joint, tail side", None),
           (st["boom_start"] - BOOM_SOCKET_M, "boom socket", BOOM_OD_M / 2)]
    if "release_ms" not in c.launch:
        out[3] = (out[3][0], "front wing bolts", None)
    return out


def boom(c: N.Concept) -> dict:
    """Carbon tube from the tail cone to the tail, sized by the tail's load in bending."""
    d, st = c.design, c.balance["stations"]
    load = 0.5 * RHO * DIVE_MS**2 * tail_panel_dims(d)["area_m2"] * TAIL_CL_MAX * SAFETY_FACTOR
    moment = load * (st["tail_qc"] - st["boom_start"])
    r = BOOM_OD_M / 2
    wall = max(BOOM_MIN_WALL_M, moment / (math.pi * r**2 * CARBON_UD_STRESS_PA))
    length = st["length"] - st["boom_start"] + BOOM_SOCKET_M
    return {"od_m": BOOM_OD_M, "wall_m": wall, "length_m": length, "start_m": st["boom_start"] - BOOM_SOCKET_M,
            "tail_load_n": load, "moment_nm": moment, "stress_pa": moment / (math.pi * r**2 * wall),
            "kg": CARBON_KG_PER_M3 * math.pi * (BOOM_OD_M - wall) * wall * length}


def body_structure(c: N.Concept) -> dict:
    """Layout, sizes and weights of the body's parts."""
    d = c.design
    frames = frame_stations(c)
    area = 0.0
    for x, _, hole in frames:
        a, b = frame_axes_m(d, x)
        whole = math.pi * a * b * FRAME_SCALE**2
        area += whole - (math.pi * hole**2 if hole else whole * FRAME_HOLE**2)
    well_r = N.CAMERA_WIDTH_M / 2 + 0.005
    well_h = N.CAMERA_HEIGHT_M - N.CAMERA_BALL_BELOW_M + N.CAMERA_STROKE_M + 0.003
    well_m2 = 2 * math.pi * well_r * well_h + math.pi * (well_r + WELL_WALL_M)**2
    pack = N.battery_pack_dims()
    tray_m2 = (pack["length_m"] + 2 * TRAY_MARGIN_M) * (pack["width_m"] + 2 * TRAY_MARGIN_M)
    tube = boom(c)
    parts = {"shell, moulded": POD_SHELL_KG_PER_M2 * N.pod_wetted_m2(d),
             f"{len(frames)} plywood frames": FRAME_KG_PER_M2 * area,
             "camera well and lift deck": WELL_KG_PER_M2 * well_m2,
             "battery tray": TRAY_KG_PER_M2 * tray_m2}
    parts["fittings, glue and hatches"] = FITTINGS_FRACTION * sum(parts.values())
    s = c.masses["Structure"]
    return {"frames": frames, "boom": tube, "parts_kg": parts, "pod_kg": sum(parts.values()),
            "assumed_pod_kg": s["fuselage pod"], "assumed_boom_kg": s["tail boom"],
            "well_radius_m": well_r, "well_height_m": well_h,
            "tray_m": (pack["length_m"] + 2 * TRAY_MARGIN_M, pack["width_m"] + 2 * TRAY_MARGIN_M)}


# --- Tail ------------------------------------------------------------------------------------
def tail_chord_m(t: dict, y_m: float) -> float:
    """Chord of a tail panel at a distance along it from the root."""
    return (t["root_mm"] + (t["tip_mm"] - t["root_mm"]) * y_m * 1000 / t["length_mm"]) / 1000


def tail_structure(c: N.Concept) -> dict:
    """Layout, sizes and weights of the two tail panels and their mount on the boom."""
    d = c.design
    t = tail_panel_dims(d)
    length = t["length_mm"] / 1000
    load = boom(c)["tail_load_n"] / 2                         # per panel, safety factor included
    arm = length * (1 + 2 * TAIL_TAPER_OF(t)) / (3 * (1 + TAIL_TAPER_OF(t)))
    moment = load * arm
    r = TAIL_SPAR_OD_M / 2
    wall = max(TAIL_SPAR_MIN_WALL_M, moment / (math.pi * r**2 * CARBON_UD_STRESS_PA))
    up, lo = surfaces(d.tail_section, TAIL_SPAR_FRAC)
    room = (up - lo) * t["tip_mm"] / 1000 - 2 * TAIL_SKIN_THICKNESS_M     # tightest at the tip
    ribs = [(TAIL_RIB_INSET_M, "root rib"), (length - TAIL_RIB_THICKNESS_M, "tip rib")]
    rib_m2 = section_area_coeff(d.tail_section) * RIB_SCALE**2 * 2 * sum(tail_chord_m(t, y)**2 for y, _ in ribs)
    spar_kg = CARBON_KG_PER_M3 * math.pi * (TAIL_SPAR_OD_M - wall) * wall * length
    parts = {"skins, moulded sandwich": TAIL_SKIN_KG_PER_M2 * section_perimeter_coeff(d.tail_section) * t["area_m2"],
             "two spar tubes, carbon": 2 * spar_kg,
             f"{2 * len(ribs)} ribs": RIB_KG_PER_M2 * rib_m2 * TAIL_RIB_THICKNESS_M / RIB_THICKNESS_M,
             "mount on the boom": TAIL_MOUNT_KG}
    parts["hinges, horns and glue"] = FITTINGS_FRACTION * sum(parts.values())
    return {"dims": t, "ribs": ribs, "parts_kg": parts, "tail_kg": sum(parts.values()),
            "assumed_tail_kg": c.masses["Structure"]["tail"], "panel_load_n": load, "moment_nm": moment,
            "spar": {"od_m": TAIL_SPAR_OD_M, "wall_m": wall, "room_m": room,
                     "stress_pa": moment / (math.pi * r**2 * wall), "kg_each": spar_kg}}


def TAIL_TAPER_OF(t: dict) -> float:
    return t["tip_mm"] / t["root_mm"]


# --- The whole airframe ------------------------------------------------------------------------
def summary(c: N.Concept) -> dict:
    """Every structural group counted from its parts, set beside the assumed weight, and what
    the difference would do to the aircraft's weight and balance if it were carried through.
    The battery stays where it is and the wing is not resized."""
    w, b, t = wing_structure(c), body_structure(c), tail_structure(c)
    rows = [("Wing", w["wing_kg"], w["assumed_wing_kg"], "wing, joiners, cells, trackers"),
            ("Wing joiners", w["joiners_kg"], w["assumed_joiners_kg"], "wing, joiners, cells, trackers"),
            ("Body", b["pod_kg"], b["assumed_pod_kg"], "fuselage pod, skid, harness"),
            ("Tail boom", b["boom"]["kg"], b["assumed_boom_kg"], "tail boom"),
            ("Tail", t["tail_kg"], t["assumed_tail_kg"], "tail and its servos")]
    items = {k: list(v) for k, v in c.balance["items"].items()}
    for _, counted, assumed, item in rows:
        items[item][0] += counted - assumed
    change = sum(counted - assumed for _, counted, assumed, _ in rows)
    items["growth allowance"][0] += N.MARGIN_FRACTION * change
    total = sum(m for m, _ in items.values())
    cg = sum(m * x for m, x in items.values()) / total
    d, st = c.design, c.balance["stations"]
    mac_le = st["wing_qc"] - 0.25 * d.mean_chord_m
    margin = c.balance["neutral_point_frac"] - (cg - mac_le) / d.mean_chord_m
    # where the battery would have to sit to put the balance point back
    others = sum(m * x for k, (m, x) in items.items() if k != "battery")
    battery_x = (c.balance["cg_x_m"] * total - others) / items["battery"][0]
    return {"rows": [{"group": g, "counted_kg": a, "assumed_kg": b_} for g, a, b_, _ in rows],
            "counted_kg": sum(a for _, a, _, _ in rows), "assumed_kg": sum(b_ for _, _, b_, _ in rows),
            "change_kg": change, "mass_kg": total, "design_mass_kg": c.mass_kg,
            "cg_x_m": cg, "cg_shift_m": cg - c.balance["cg_x_m"],
            "static_margin": margin, "design_static_margin": N.CG_STATIC_MARGIN,
            "battery_shift_m": battery_x - c.balance["battery_x_m"]}
