"""N-002: first concept design of the multi-day solar aircraft for the 1 kg camera.

quav.perpetual sized this aircraft from rules fitted to AtlantikSolar: a structure
weight from one data point, 80 % of the wing under cells, a 350 Wh/kg battery pack,
60 % from battery to thrust, 23 W for camera and avionics. This module replaces the
rules with a list of parts, as quav.n001 did for the daytime aircraft: N-001's camera
bay and avionics, a battery of named silicon-anode cells, whole solar cells counted
onto a five-panel wing, a wing structure counted from its parts, and a motor and
propeller worked out as parts. It then asks the study's question again: does a day
of sun still pay back the night?

The energy balance is quav.perpetual's, unchanged, so the two can be set side by side.

An unarmed observation aircraft: the only payload is a camera. Everything here is
model output at sea-level density; nothing has been built or measured. Values marked
"assumed" are judgement, values marked "published" come from a maker's data sheet.
"""
import math
from dataclasses import dataclass
from functools import lru_cache

from . import n001 as N
from . import n001_structure as S
from . import patrol as P
from . import perpetual as Q
from . import perpetual_data as D
from .design import Design
from .drag import SectionStalled, drag
from .geometry import tail_panel_dims
from .prop import noise_dba, rpm_for_thrust
from .quiet_modes import airframe_db_lilley
from .sizing import G, RHO

# --- Requirements carried over from the multi-day study --------------------------------
REQUIREMENT = D.COMFORT            # equinox with an aged battery, and a hazy midsummer day
MAX_STALL_MS = 9.0                 # the study's limit
SPEED_OVER_STALL = Q.SPEED_OVER_STALL
REAL_POWER = D.REAL_POWER          # 15 % on propulsion for real air, from AtlantikSolar's flight
PART_107_KG = P.PART_107_LIMIT_KG  # 55 lb
CHORD_M = 0.61                     # constant chord: four rows of whole 125 mm cells between the limits
STUDY_ASPECT_RATIO = 16.0
TAPER = 1.0

# --- Camera and avionics: N-001's, unchanged ---------------------------------------------
PAYLOAD_PARTS = dict(N.PAYLOAD_PARTS)
PAYLOAD_W = N.CAMERA_W + N.VIDEO_LINK_W
AVIONICS_PARTS = dict(N.AVIONICS_PARTS)
AVIONICS_W = N.AVIONICS_W

# --- Battery: Amprius SiCore SA504 pouch cells (published, catalogue of Q4 2026) ---------
CELL_NAME = "Amprius SiCore SA504"
CELL_WH = 37.57                    # typical at a C/5 discharge
CELL_KG = 0.0973
CELL_MM = (125.4, 42.2, 8.25)
CELL_WH_PER_KG = 390.0             # as printed, with packaging
CELL_CYCLES = 500                  # 1C charge and discharge, full depth, to 80 % of new
SERIES = 6                         # 18 to 25.2 V, the same bus as N-001
PACK_OVERHEAD = 0.15               # tabs, bus bars, frames, compression, balance board, case; assumed
# The alternative carried through for comparison: N-001's cell.
ORDINARY = {"name": N.CELL_NAME, "wh": N.CELL_WH, "kg": N.CELL_KG, "overhead": N.PACK_OVERHEAD}
SILICON = {"name": CELL_NAME, "wh": CELL_WH, "kg": CELL_KG, "overhead": PACK_OVERHEAD}

# --- Solar array: whole Maxeon cells, with cut strips filling the last of the chord -------
PANELS = 5                         # wing panels, all the same length
AILERON_SPAN_FRAC = 0.60           # outer share of each outer panel that carries an aileron
SOLAR_EFFICIENCY = P.SOLAR_EFFICIENCY          # sunlight on the cells to power at the battery
SOLAR_KG_PER_M2 = P.SOLAR_KG_PER_M2
COVERAGE_FORCED = None             # set to a share of the wing to override the cell count (what-if only)
AILERONS = True                    # False: roll by rudder and dihedral, cells to the rear limit everywhere
TRACKER_KG_PER_KW = Q.TRACKER_KG_PER_KW        # one tracker per wing panel

# --- Structure (assumed gauges; the spar is sized from one load case) ---------------------
LIMIT_G = 4.0                      # gust or pull-up the wing takes without damage; assumed
SAFETY_FACTOR = S.SAFETY_FACTOR
CAP_WIDTH_M = 0.030
CAP_MIN_THICKNESS_M = S.CAP_MIN_THICKNESS_M
TIP_DEFLECTION_LIMIT = 0.06        # tip rise at 1 g as a share of the half span
RIB_PITCH_M = 0.15
DBOX_FRAC = 0.30                   # the nose skin runs back to the spar
FILM_KG_PER_M2 = 0.06              # covering film behind the spar on the lower surface
TRAILING_EDGE_KG_PER_M = 0.02
JOINER_HALF_LENGTH_M = 0.15
TAIL_KG_PER_M2 = 0.65              # ribbed like the wing; N-001's moulded tail is 1.0
POD_KG_PER_M2 = 0.85               # N-001's body counted from its parts came to 0.84
BOOM_OD_M = 0.045
BOOM_MIN_WALL_M = 0.0008
DIVE_MS = 20.0                     # fastest speed the tail load is taken at; assumed
SERVO_KG, SERVOS = 0.040, 4
LINKAGE_KG = 0.08
HARNESS_KG_PER_M_SPAN = Q.WIRING_KG_PER_M_SPAN  # AtlantikSolar weighed 0.63 kg on 5.69 m
SKID_KG = 0.10
LAUNCH_HOOK_KG = 0.03
MARGIN_FRACTION = N.MARGIN_FRACTION

# --- Propulsion ------------------------------------------------------------------------------
PROP_DIA_M = 0.80
PROP_KG = 0.14                     # two folding blades, hub and spinner; assumed
ESC_KG = 0.06
CLIMB_MS = 2.0                     # full-power climb the motor is sized for

# --- Fuselage --------------------------------------------------------------------------------
POD_WIDTH_M, POD_DEPTH_M = N.POD_WIDTH_M, N.POD_DEPTH_M
WING_QC_START_M = 0.80             # wing quarter chord behind the nose, before the balance moves it
BATTERY_BEHIND_CAMERA_M = 0.03     # the wing is placed so the battery sits this far behind the camera bay
TAIL_ARM_PER_SPAN = 0.30
POD_TAPER_M = 0.70                 # length of the pod-to-boom taper, for a slope under 9 degrees
CG_STATIC_MARGIN = N.CG_STATIC_MARGIN
CELLS_PER_BLOCK = 26               # pouch cells on edge, two high and thirteen across the pod
BLOCK_LEN_M = 0.135

# --- Launch and landing ------------------------------------------------------------------------
BUNGEE_PULL_N = 400.0
BUNGEE_RAMP_M = 2.0
APPROACH_FACTOR = 1.2


@dataclass(frozen=True)
class Concept:
    design: Design
    aircraft: Q.Aircraft           # the record the multi-day study's tools work on
    masses: dict                   # group -> {part -> kg}
    solar: dict
    wing: dict
    drive: dict                    # battery to thrust in cruise
    motor_peak_w: float
    balance: dict
    cells: int
    cell: dict
    build: str

    @property
    def mass_kg(self) -> float:
        return self.aircraft.mass_kg

    @property
    def group_kg(self) -> dict:
        return {g: sum(parts.values()) for g, parts in self.masses.items()}


# --- Geometry ---------------------------------------------------------------------------------
def wing_qc_x(d: Design) -> float:
    """Wing quarter chord behind the nose, as quav.cad lays the aircraft out."""
    return d.fuselage_len_m - d.tail_arm_m - 0.75 * tail_panel_dims(d)["root_mm"] / 1000


def make_design(span_m: float, chord_m: float = CHORD_M, wing_qc_m: float = WING_QC_START_M) -> Design:
    chord, aspect_ratio = chord_m, span_m / chord_m
    base = Design(span_m=span_m, aspect_ratio=aspect_ratio, taper=TAPER, tail_arm_m=TAIL_ARM_PER_SPAN * span_m,
                  fuselage_dia_m=0.5 * (POD_WIDTH_M + POD_DEPTH_M), ion_module=False)
    tail_root = tail_panel_dims(base)["root_mm"] / 1000
    length = wing_qc_m + base.tail_arm_m + 0.75 * tail_root
    pod_end = wing_qc_m + 0.75 * chord + 0.10
    return Design(span_m=span_m, aspect_ratio=aspect_ratio, taper=TAPER, fuselage_len_m=length,
                  fuselage_dia_m=base.fuselage_dia_m, tail_arm_m=base.tail_arm_m, prop_dia_m=PROP_DIA_M,
                  payload_mass_kg=sum(PAYLOAD_PARTS.values()), payload_power_w=PAYLOAD_W,
                  pod_end_frac=pod_end / length, boom_start_frac=(pod_end + POD_TAPER_M) / length,
                  ion_module=False)


def solar_layout(d: Design) -> dict:
    """Count cells onto the upper surface. Each 125 mm column takes as many whole cells as
    fit between the front limit and the rear limit or aileron hinge, then cut strips
    (a third of a cell) in what is left."""
    chord, half = d.mean_chord_m, d.span_m / 2
    panel = d.span_m / PANELS
    aileron_from = half - AILERON_SPAN_FRAC * panel
    pitch = N.CELL_SPAN_M + N.CELL_GAP_M
    strip_pitch = N.CELL_STRIP_M + N.CELL_GAP_M
    zones = [(N.ROOT_KEEPOUT_M, panel / 2 - N.JOINT_KEEPOUT_M),
             (panel / 2 + N.JOINT_KEEPOUT_M, 1.5 * panel - N.JOINT_KEEPOUT_M),
             (1.5 * panel + N.JOINT_KEEPOUT_M, half - N.TIP_KEEPOUT_M)]
    whole = strips = 0
    columns = []                    # (inner edge m, whole cells, strips) on the right half
    for y0, y1 in zones:
        n = int((y1 - y0 + N.CELL_GAP_M) / pitch)
        start = y0 + 0.5 * ((y1 - y0) - (n * pitch - N.CELL_GAP_M))
        for i in range(n):
            y = start + i * pitch
            hinged = AILERONS and y + N.CELL_SPAN_M > aileron_from
            back = N.HINGE_FRAC - N.HINGE_MARGIN_FRAC if hinged else N.CELL_BACK_FRAC
            room = (back - N.CELL_FRONT_FRAC) * chord + N.CELL_GAP_M
            w = int(room / pitch)
            s = int((room - w * pitch) / strip_pitch)
            columns.append((y, w, s))
            whole += 2 * w
            strips += 2 * s
    area = whole * N.CELL_SPAN_M**2 + strips * N.CELL_SPAN_M * N.CELL_STRIP_M
    if COVERAGE_FORCED is not None:
        area = COVERAGE_FORCED * d.wing_area_m2
    return {"whole": whole, "strips": strips, "area_m2": area, "coverage": area / d.wing_area_m2,
            "columns": columns, "panel_m": panel, "aileron_from_m": aileron_from,
            "stc_w": area * N.CELL_W_PER_M2_STC, "kg": SOLAR_KG_PER_M2 * area,
            "trackers_kg": TRACKER_KG_PER_KW * area * SOLAR_EFFICIENCY}


# --- Wing structure ---------------------------------------------------------------------------
def wing_structure(d: Design, carried_kg: float, build: str = "ribbed") -> dict:
    """Parts of the wing and their weight. carried_kg is everything the wing lifts that is
    not spread along it: all-up weight less the wing, its cells and wiring.

    "ribbed" is the light way such aircraft are built (AtlantikSolar): a sandwich skin round
    the nose back to the spar, ribs behind it, film underneath, and the solar laminate
    closing the top. "moulded" is N-001's wing: sandwich skins all over."""
    span, chord, half = d.span_m, d.mean_chord_m, d.span_m / 2
    up, lo = S.surfaces(d.wing_section, S.SPAR_FRAC)
    depth = (up - lo) * chord - 2 * S.SKIN_THICKNESS_M
    line_n = (LIMIT_G * SAFETY_FACTOR) * G * carried_kg / span      # N per m of span, ultimate

    def cap(y):                    # thickness that holds the ultimate bending at station y
        moment = line_n * (half - y) ** 2 / 2
        t = CAP_MIN_THICKNESS_M
        for _ in range(6):
            t = max(CAP_MIN_THICKNESS_M, moment / ((depth - t) * CAP_WIDTH_M * S.CARBON_UD_STRESS_PA))
        return t
    n = 60
    ys = [(i + 0.5) * half / n for i in range(n)]
    caps = [cap(y) for y in ys]

    def tip_rise(scale):
        slope = rise = 0.0
        for y, t in zip(ys, caps):
            t *= scale
            ei = S.CARBON_UD_MODULUS_PA * 2 * CAP_WIDTH_M * t * ((depth - t) / 2) ** 2
            slope += (G * carried_kg / span) * (half - y) ** 2 / 2 / ei * half / n
            rise += slope * half / n
        return rise
    stiff = max(1.0, tip_rise(1.0) / (TIP_DEFLECTION_LIMIT * half))    # stiffness governs if over 1
    caps = [t * stiff for t in caps]
    cap_kg = S.CARBON_KG_PER_M3 * 2 * 2 * CAP_WIDTH_M * sum(caps) * half / n
    web_kg = S.WEB_KG_PER_M2 * depth * span
    perimeter = S.section_perimeter_coeff(d.wing_section)
    rib_each = S.RIB_KG_PER_M2 * S.section_area_coeff(d.wing_section) * chord**2
    if build == "moulded":
        parts = {"skins, moulded sandwich": S.SKIN_KG_PER_M2 * perimeter * d.wing_area_m2,
                 f"{4 * PANELS} ribs": 4 * PANELS * rib_each}
    else:
        ribs = len(rib_stations(d))
        nose = sum(math.hypot(x1 - x0, z1 - z0) for pts in S.section_points(d.wing_section)
                   for (x0, z0), (x1, z1) in zip(pts, pts[1:]) if x1 <= DBOX_FRAC)
        parts = {"nose skin back to the spar, sandwich": S.SKIN_KG_PER_M2 * nose * d.wing_area_m2,
                 f"{ribs} ribs": ribs * rib_each,
                 "film under the wing behind the spar": FILM_KG_PER_M2 * (1 - DBOX_FRAC) * d.wing_area_m2,
                 "trailing edge": TRAILING_EDGE_KG_PER_M * span}
    parts["spar caps, carbon"] = cap_kg
    parts["spar shear web"] = web_kg
    parts["rear web at the aileron hinge"] = S.WEB_KG_PER_M2 * 0.4 * depth * 2 * AILERON_SPAN_FRAC * span / PANELS
    parts["fittings, glue and hinges"] = S.FITTINGS_FRACTION * sum(parts.values())
    joiners = []
    for k in (0.5, 1.5):           # two joints on each side
        y = k * span / PANELS
        moment = line_n * (half - y) ** 2 / 2
        room = depth - 2 * cap(y) * stiff - 0.001
        width = max(S.JOINER_MIN_WIDTH_M, 6 * moment / (S.CARBON_UD_STRESS_PA * room**2))
        joiners.append({"y_m": y, "moment_nm": moment, "width_m": width, "depth_m": room,
                        "kg": S.CARBON_KG_PER_M3 * width * room * 2 * JOINER_HALF_LENGTH_M})
    root = line_n * half**2 / 2
    return {"parts_kg": parts, "wing_kg": sum(parts.values()), "joiners": joiners,
            "joiners_kg": 2 * sum(j["kg"] for j in joiners), "root_moment_nm": root,
            "root_cap_m": caps[0], "spar_depth_m": depth,
            "caps": [(0.0, caps[0])] + [(ys[i], caps[i]) for i in range(5, n, 6)] + [(half, CAP_MIN_THICKNESS_M * stiff)], "stiffness_governs": stiff > 1.0,
            "tip_rise_1g_m": tip_rise(1.0),
            "kg_per_m2": sum(parts.values()) / d.wing_area_m2, "carried_kg": carried_kg}


def rib_stations(d: Design) -> list:
    """Span stations (m, signed) of the inner face of every rib: one at each end of each of the
    five panels and the rest spaced evenly between, no further apart than RIB_PITCH_M."""
    panel = d.span_m / PANELS
    bays = math.ceil(panel / RIB_PITCH_M)
    t = S.RIB_THICKNESS_M
    out = []
    for k in range(PANELS):
        y0 = -d.span_m / 2 + k * panel
        out += [y0 + i * (panel - t) / bays for i in range(bays + 1)]
    return out


def pack_dims(cells: int, cell: dict) -> dict:
    """Outside size of the battery in the pod (m): blocks of pouch cells on edge."""
    across = CELLS_PER_BLOCK // 2
    return {"length_m": pack_length_m(cells, cell), "width_m": across * (CELL_MM[2] + 0.5) / 1000,
            "height_m": 2 * CELL_MM[1] / 1000}


def boom(d: Design) -> dict:
    tail = tail_panel_dims(d)
    load = 0.5 * RHO * DIVE_MS**2 * tail["area_m2"] * S.TAIL_CL_MAX * SAFETY_FACTOR
    start = d.boom_start_frac * d.fuselage_len_m
    moment = load * (wing_qc_x(d) + d.tail_arm_m - start)
    r = BOOM_OD_M / 2
    wall = max(BOOM_MIN_WALL_M, moment / (math.pi * r**2 * S.CARBON_UD_STRESS_PA))
    length = d.fuselage_len_m - start + 0.15
    return {"wall_m": wall, "length_m": length, "moment_nm": moment,
            "kg": S.CARBON_KG_PER_M3 * math.pi * (BOOM_OD_M - wall) * wall * length}


# --- Propulsion ---------------------------------------------------------------------------------
def level_drag_n(d: Design, mass_kg: float, v_ms: float, prop_folded: bool = False) -> float:
    return (P.level_drag_n(d, mass_kg, v_ms, N.CAMERA_WIDTH_M, prop_folded=prop_folded)
            + 0.5 * RHO * v_ms**2 * N.SKID_CDA_M2)


def size_motor(mass_kg: float, drag_n: float, v_ms: float) -> tuple[float, float]:
    """(full electrical power W, motor kg) for a steady CLIMB_MS climb, sized by torque."""
    thrust = drag_n + mass_kg * G * CLIMB_MS / v_ms
    torque = N.drive(PROP_DIA_M, thrust, v_ms, N.MOTOR_REF_KG)["torque_nm"]
    kg = max(N.MOTOR_MIN_KG, N.MOTOR_REF_KG * torque / N.MOTOR_REF_PEAK_NM)
    return N.drive(PROP_DIA_M, thrust, v_ms, kg)["electrical_w"], kg


# --- Mass ---------------------------------------------------------------------------------------
def mass_parts(d: Design, mass_kg: float, cells: int, cell: dict, solar: dict, motor_kg: float,
               build: str) -> tuple[dict, dict]:
    tail = tail_panel_dims(d)
    harness = HARNESS_KG_PER_M_SPAN * d.span_m
    wing = wing_structure(d, mass_kg, build)        # first guess: the wing carries everything
    for _ in range(4):
        spread = wing["wing_kg"] + wing["joiners_kg"] + solar["kg"] + solar["trackers_kg"] + 0.7 * harness
        wing = wing_structure(d, mass_kg - spread, build)
    groups = {
        "Camera and link": dict(PAYLOAD_PARTS),
        "Battery": {f"{cells} cells": cells * cell["kg"], "pack build": cells * cell["kg"] * cell["overhead"]},
        "Structure": {"wing": wing["wing_kg"], "four wing joiners": wing["joiners_kg"],
                      "tail": TAIL_KG_PER_M2 * tail["area_m2"],
                      "fuselage pod": POD_KG_PER_M2 * N.pod_wetted_m2(d),
                      "tail boom": boom(d)["kg"], "skid": SKID_KG,
                      "servos and linkages": SERVOS * SERVO_KG + LINKAGE_KG,
                      "wiring harness": harness, "launch hook": LAUNCH_HOOK_KG},
        "Solar array": {"cells, encapsulated": solar["kg"], f"{PANELS} trackers": solar["trackers_kg"]},
        "Propulsion": {"motor": motor_kg, "speed controller": ESC_KG, "folding propeller and spinner": PROP_KG},
        "Avionics": dict(AVIONICS_PARTS),
    }
    subtotal = sum(sum(p.values()) for p in groups.values())
    groups["Growth allowance"] = {"unallocated": MARGIN_FRACTION * subtotal}
    return groups, wing


def pack_length_m(cells: int, cell: dict) -> float:
    if cell is SILICON or cell["name"] == CELL_NAME:
        return math.ceil(cells / CELLS_PER_BLOCK) * BLOCK_LEN_M
    return math.ceil(cells / 30) * (N.CELL_LEN_M + 0.007)      # 21700 cells standing in rows of 30


def balance(d: Design, groups: dict, cells: int, cell: dict) -> dict:
    """Place the battery so the centre of gravity sits CG_STATIC_MARGIN ahead of the neutral
    point, and report whether that place is inside the pod behind the camera."""
    kg = {g: sum(p.values()) for g, p in groups.items()}
    s = groups["Structure"]
    chord, length = d.mean_chord_m, d.fuselage_len_m
    qc = wing_qc_x(d)
    le = qc - 0.25 * chord
    wing_x = le + 0.40 * chord
    camera = PROP_DIA_M / 2 + 0.02 + N.BLADE_CLEARANCE_M + N.CAMERA_WIDTH_M / 2
    boom_start = d.boom_start_frac * length
    items = {
        "propeller and spinner": (PROP_KG, 0.02),
        "motor and controller": (kg["Propulsion"] - PROP_KG, 0.09),
        "avionics": (kg["Avionics"], 0.25),
        "camera, lift and link": (kg["Camera and link"], camera),
        "wing, joiners, cells, trackers, wiring": (s["wing"] + s["four wing joiners"] + kg["Solar array"]
                                                   + 2 * SERVO_KG + 0.7 * s["wiring harness"], wing_x),
        "fuselage pod, skid, harness": (s["fuselage pod"] + s["skid"] + 0.3 * s["wiring harness"]
                                        + s["launch hook"] + LINKAGE_KG, 0.45 * boom_start),
        "tail boom": (s["tail boom"], 0.5 * (boom_start + length)),
        "tail and its servos": (s["tail"] + 2 * SERVO_KG, qc + d.tail_arm_m),
        "growth allowance": (kg["Growth allowance"], wing_x),
    }
    total = sum(m for m, _ in items.values()) + kg["Battery"]
    np_frac = N.neutral_point_frac(d)
    cg_x = le + (np_frac - CG_STATIC_MARGIN) * chord
    battery_x = (cg_x * total - sum(m * x for m, x in items.values())) / kg["Battery"]
    pack = pack_length_m(cells, cell)
    front, back = battery_x - pack / 2, battery_x + pack / 2
    cam_back = camera + N.CAMERA_WIDTH_M / 2 + 0.01
    items["battery"] = (kg["Battery"], battery_x)
    return {"items": items, "total_kg": total, "cg_x_m": cg_x, "cg_frac": np_frac - CG_STATIC_MARGIN,
            "neutral_point_frac": np_frac, "battery_x_m": battery_x, "battery_span_m": (front, back),
            "pack_length_m": pack, "camera_x_m": camera, "camera_back_m": cam_back, "wing_le_m": le,
            "pod_end_m": d.pod_end_frac * length, "boom_start_m": boom_start,
            "battery_fits": front >= cam_back and back <= d.pod_end_frac * length + 0.05,
            "camera_clear_of_wing": cam_back <= le, "wing_qc_m": qc,
            "battery_gap_m": front - cam_back}


# --- Closing the design ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def close(span_m: float, cells: int, build: str = "ribbed", cell_key: str = "silicon",
          chord_m: float = CHORD_M) -> Concept | None:
    """Weigh the aircraft with a given wing and battery. None if the wing cannot carry it
    at the cruise lift coefficient."""
    cell = SILICON if cell_key == "silicon" else ORDINARY
    qc, mass = WING_QC_START_M, 2.0 * cells * cell["kg"]
    try:
        for _ in range(8):             # move the wing until the battery sits just behind the camera
            d = make_design(span_m, chord_m, qc)
            solar = solar_layout(d)
            for _ in range(100):
                stall = math.sqrt(2.0 * mass * G / (RHO * d.wing_area_m2 * Q.CL_MAX))
                v = SPEED_OVER_STALL * stall
                drag_n = level_drag_n(d, mass, v)
                motor_w, motor_kg = size_motor(mass, drag_n, v)
                groups, wing = mass_parts(d, mass, cells, cell, solar, motor_kg, build)
                new = sum(sum(p.values()) for p in groups.values())
                if abs(new - mass) < 1e-4:
                    break
                mass = new
            else:
                return None
            bal = balance(d, groups, cells, cell)
            off = BATTERY_BEHIND_CAMERA_M - bal["battery_gap_m"]
            if abs(off) < 0.002:
                break
            qc += 0.8 * off
        drive = N.drive(PROP_DIA_M, drag_n, v, motor_kg)
        glide = level_drag_n(d, mass, v, prop_folded=True)
    except SectionStalled:
        return None
    flat = {g: sum(p.values()) for g, p in groups.items()}
    propulsion = drive["electrical_w"]
    qc = Q.Concept("N-002", sum(PAYLOAD_PARTS.values()), PAYLOAD_W, N.CAMERA_WIDTH_M, span_m, d.aspect_ratio,
                   flat["Battery"], coverage=solar["coverage"], avionics_w=AVIONICS_W,
                   avionics_kg=sum(AVIONICS_PARTS.values()))
    a = Q.Aircraft(qc, mass, flat, d.wing_area_m2, stall, v, propulsion, propulsion + PAYLOAD_W + AVIONICS_W,
                   glide * v / (mass * G), cells * cell["wh"], solar["area_m2"], SOLAR_EFFICIENCY)
    return Concept(d, a, groups, solar, wing, drive, motor_w, bal, cells, cell, build)


def meets(c: Concept, req: Q.Requirement = REQUIREMENT) -> bool:
    return all(Q.stays_up(c.aircraft, cond, req.dawn_reserve, req.recharge) for cond in req.conditions)


def margins(c: Concept, req: Q.Requirement = REQUIREMENT) -> list:
    """For each day the requirement names: charge left at dawn and sun collected over night draw."""
    return [Q.day_night(c.aircraft, cond, step_h=0.1) for cond in req.conditions]


SPANS = tuple(6.0 + 0.25 * i for i in range(29))        # 6 to 13 m


@lru_cache(maxsize=None)
def lightest(build: str = "ribbed", cell_key: str = "silicon", req_key: str = "comfortable",
             max_kg: float = PART_107_KG) -> Concept | None:
    """Lightest aircraft over span and battery size that meets a requirement of the study."""
    req = D.REQUIREMENTS[req_key]
    best = None
    for span in SPANS:
        for cells in range(SERIES * 4, SERIES * 60, SERIES):
            c = close(span, cells, build, cell_key)
            if c is None or c.aircraft.stall_ms > MAX_STALL_MS or c.mass_kg > max_kg:
                break
            if meets(c, req):
                if best is None or c.mass_kg < best.mass_kg:
                    best = c
                break
    return best


# --- Performance ---------------------------------------------------------------------------------
def drag_table(c: Concept) -> dict:
    a = c.aircraft
    parts = dict(drag(c.design, a.mass_kg, a.cruise_ms).parts_n)
    parts.pop("Stopped propeller")
    q = 0.5 * RHO * a.cruise_ms**2
    parts["Camera ball"] = q * P.turret_cda_m2(N.CAMERA_WIDTH_M)
    parts["Skid rails"] = q * N.SKID_CDA_M2
    return parts


def at_speed(c: Concept, v_ms: float, day=D.MIDSUMMER, latitude=D.LATITUDE) -> dict:
    """Held at an airspeed day and night: draw, hours on the battery alone, and whether a clear
    day still pays the night back."""
    a = c.aircraft
    dr = level_drag_n(c.design, a.mass_kg, v_ms)
    prop = N.drive(PROP_DIA_M, dr, v_ms, c.masses["Propulsion"]["motor"])["electrical_w"]
    load = prop * REAL_POWER + a.hotel_w
    r = Q.day_night(a, Q.Conditions(latitude, day, extra_power=REAL_POWER * prop / a.propulsion_w))
    return {"v": v_ms, "load_w": load, "battery_h": a.battery_wh / load, "continuous": r.continuous,
            "reserve": r.dawn_reserve}


def noise(c: Concept, height_m: float = 120.0) -> dict:
    a = c.aircraft
    drag_n = level_drag_n(c.design, a.mass_kg, a.cruise_ms)
    rpm = rpm_for_thrust(PROP_DIA_M, drag_n, a.cruise_ms)
    climb = drag_n + a.mass_kg * G * CLIMB_MS / a.cruise_ms
    climb_rpm = rpm_for_thrust(PROP_DIA_M, climb, a.cruise_ms)
    return {"cruise_rpm": rpm, "tip_ms": math.pi * PROP_DIA_M * rpm / 60.0,
            "cruise_dba": noise_dba(PROP_DIA_M, rpm, a.propulsion_w, distance_m=height_m),
            "climb_dba": noise_dba(PROP_DIA_M, climb_rpm, c.motor_peak_w, distance_m=height_m),
            "glide_db": airframe_db_lilley(c.design, a.mass_kg, a.cruise_ms, height_m)}


def launch(c: Concept, pull_n: float = BUNGEE_PULL_N, ramp_m: float = BUNGEE_RAMP_M) -> dict:
    """Ground bungee, as N-001's, with a stronger rubber and a longer cradle."""
    r = N.bungee_launch(c.design, c.mass_kg, pull_n=pull_n, ramp_m=ramp_m)
    r["margin"] = r["release_ms"] / c.aircraft.stall_ms - 1.0
    r["exit_margin"] = r["ramp_exit_ms"] / c.aircraft.stall_ms - 1.0
    return r


def landing(c: Concept) -> dict:
    a = c.aircraft
    v = APPROACH_FACTOR * a.stall_ms
    return {"approach_ms": v, "slide_m": v * v / (2 * N.SKID_FRICTION * G),
            "glide_ratio": a.cruise_ms / a.sink_ms,
            "clean_over_obstacle_m": N.OBSTACLE_M * a.cruise_ms / a.sink_ms,
            "brakes_over_obstacle_m": N.OBSTACLE_M * N.SPOILERON_GLIDE_RATIO,
            "energy_j": 0.5 * a.mass_kg * v * v}


def transport(c: Concept) -> list:
    """Pieces after taking the aircraft apart: (name, length m, width m, kg)."""
    d, s = c.design, c.masses["Structure"]
    tail = tail_panel_dims(d)
    panel = (s["wing"] + c.group_kg["Solar array"]) / PANELS
    joint = c.balance["pod_end_m"] + 0.5 * POD_TAPER_M
    rest = c.mass_kg - PANELS * panel - s["four wing joiners"] - s["tail"] - s["tail boom"]
    return [(f"Wing panel ({PANELS})", d.span_m / PANELS, d.mean_chord_m, panel),
            ("Fuselage pod with camera and battery", joint, POD_DEPTH_M, rest),
            ("Tail boom", d.fuselage_len_m - joint, 0.07, s["tail boom"]),
            ("Tail panel (two)", tail["length_mm"] / 1000, tail["root_mm"] / 1000, s["tail"] / 2)]


def study_aircraft() -> Q.Aircraft:
    return D.comfortable()


def as_studied(build: str = "ribbed") -> Concept:
    """The study's wing and battery energy, weighed from parts."""
    a = study_aircraft()
    cells = SERIES * round(a.battery_wh / CELL_WH / SERIES)
    return close(a.span_m, cells, build, chord_m=a.span_m / STUDY_ASPECT_RATIO)


# --- Season ---------------------------------------------------------------------------------------
def season(a: Q.Aircraft, latitude: float = D.LATITUDE, aged: bool = False, reserve: float = 0.10):
    """(first day, last day, days) of the year it stays up under a clear sky with a tenth of the
    battery left at dawn. Found by bisection each side of midsummer, where quav.perpetual_data's
    window() tries every day; the two agree where the season is one unbroken run."""
    kw = D.AGED if aged else {}

    def up(day):
        return Q.stays_up(a, Q.Conditions(latitude, day, extra_power=REAL_POWER, **kw), reserve)
    if not up(D.MIDSUMMER):
        return None

    def edge(outside):
        inside = D.MIDSUMMER
        if up(outside):
            return outside
        while abs(outside - inside) > 1:
            mid = (inside + outside) // 2
            inside, outside = (mid, outside) if up(mid) else (inside, mid)
        return inside
    first, last = edge(1), edge(355)
    return first, last, last - first + 1


CHORDS = (0.51, CHORD_M)           # three rows of whole cells and a strip, or four rows
SEARCH_SPANS = tuple(7.0 + 0.125 * i for i in range(37))     # 7 to 11.5 m


@lru_cache(maxsize=None)
def longest_season(max_kg: float, build: str = "ribbed", cell_key: str = "silicon") -> Concept | None:
    """The wing and battery under a weight limit that stay up the most days a year at 32 N
    once the battery has aged."""
    best = None
    for chord in CHORDS:
        for span in SEARCH_SPANS:
            for cells in range(SERIES * 6, SERIES * 40, SERIES):
                c = close(span, cells, build, cell_key, chord)
                if c is None or c.aircraft.stall_ms > MAX_STALL_MS or c.mass_kg > max_kg:
                    break
                s = season(c.aircraft, aged=True)
                key = (s[2] if s else 0, -c.mass_kg)
                if best is None or key > best[0]:
                    best = (key, c)
    return best[1] if best else None


# --- The design, and what else was looked at ---------------------------------------------------------
DESIGN_LB = 45.0
LB = P.LB_PER_KG


def concept() -> Concept:
    """N-002: the longest season that fits in 45 lb."""
    return longest_season(DESIGN_LB / LB)


def _with(constants: dict, fn):
    old = {k: globals()[k] for k in constants}
    globals().update(constants)
    close.cache_clear()
    try:
        return fn()
    finally:
        globals().update(old)
        close.cache_clear()


def variant(c: Concept, build: str | None = None, cell_key: str | None = None, **constants) -> dict:
    """The same wing and battery re-weighed with some assumptions changed: the aircraft and
    its season new and aged."""
    key = cell_key or ("silicon" if c.cell["name"] == CELL_NAME else "ordinary")
    cells = c.cells if cell_key is None else SERIES * round(c.group_kg["Battery"] / (
        ORDINARY["kg"] * (1 + ORDINARY["overhead"])) / SERIES)       # the same weight of battery

    def run():
        v = close(c.design.span_m, cells, build or c.build, key, c.design.mean_chord_m)
        return {"concept": v, "new": season(v.aircraft), "aged": season(v.aircraft, aged=True)}
    return _with(constants, run)


LEVERS = (
    ("Cells on 80 % of the wing, as the study assumed", {"COVERAGE_FORCED": 0.80}),
    ("No ailerons: roll by rudder and dihedral, cells right across the outer panels", {"AILERONS": False}),
    ("Camera, link and avionics at the study's 23 W in place of 31 W", {"PAYLOAD_W": 15.0, "AVIONICS_W": 8.0}),
    ("No allowance for real air (the 15 % on propulsion power)", {"REAL_POWER": 1.0}),
    ("Gallium arsenide cells: 24.5 % to the battery, 0.35 kg per m2 (assumed)",
     {"SOLAR_EFFICIENCY": Q.GALLIUM.efficiency * Q.SOLAR_CHAIN, "SOLAR_KG_PER_M2": Q.GALLIUM.kg_per_m2}),
    ("No growth allowance", {"MARGIN_FRACTION": 0.0}),
)
