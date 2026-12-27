"""N-001: first concept design of the 1 kg-camera solar observation aircraft.

quav.patrol sized this aircraft from fractions (35 % structure, 35 % battery,
65 % of the wing under cells). This module replaces the fractions with a list
of parts: a named camera, a battery made of real cells, solar cells laid out
one by one on the wing, a motor sized by the hand launch, and a balance check.
The wing is still set by the 10 m/s stall speed, so it grows if the parts weigh
more than the fractions said.

An unarmed observation aircraft: the only payload is a camera. Everything here
is model output at sea-level density; nothing has been built or measured.
Values marked "assumed" are judgement, values marked "published" come from the
maker's data sheet (see docs/2026-12-27-n001-concept.md for the links).
"""
import math
from dataclasses import dataclass, replace

from . import patrol as P
from .design import Design
from .drag import GLIDE_SPEED_FACTOR, drag, glide_curve, section_cl_max
from .geometry import NOSE_FRAC, section_points, tail_panel_dims
from .prop import FIGURE_OF_MERIT, noise_dba, rpm_for_thrust, tip_mach
from .quiet_modes import airframe_db_lilley
from .sizing import BATTERY_USABLE, G, RHO

# --- Requirements carried over from the sizing study -------------------------------
STALL_MS = 10.0                # clean stall; the hand-launch limit used for NJ-1 and the study
ASPECT_RATIO = 14.0
TAPER = 0.6

# --- Camera: Trillium HD40-LVV (published) and what it needs around it --------------
CAMERA_NAME = "Trillium HD40-LVV"
CAMERA_KG = 0.750              # published
CAMERA_W = 15.0                # published average; 75 W peak
CAMERA_PEAK_W = 75.0
CAMERA_WIDTH_M = 0.102         # published width x height, 102 x 152 mm
CAMERA_HEIGHT_M = 0.152
CAMERA_LIFT_KG = 0.12          # servo lift that lowers the ball for flight; assumed
CAMERA_STROKE_M = 0.060        # enough to take the whole ball inside the deeper pod
CAMERA_BALL_BELOW_M = 0.056    # ball below the belly when lowered: just over half its height
VIDEO_LINK_KG = 0.10           # digital video and data radio with antenna; assumed
VIDEO_LINK_W = 6.0             # assumed
CAMERA_MOUNT_KG = 0.03         # vibration mount, cable; assumed
PAYLOAD_PARTS = {"camera": CAMERA_KG, "camera lift": CAMERA_LIFT_KG,
                 "video link": VIDEO_LINK_KG, "mount and cable": CAMERA_MOUNT_KG}

# --- Avionics (assumed, typical open autopilot hardware) ---------------------------
AVIONICS_PARTS = {"autopilot": 0.045, "GPS and compass": 0.035, "airspeed probe": 0.015,
                  "command radio": 0.040, "traffic receiver (ADS-B in)": 0.020,
                  "strobe and position lights": 0.035, "power board and regulator": 0.040,
                  "wiring": 0.070}
AVIONICS_W = 10.0              # as in the study

# --- Battery: 6 in series, 5 in parallel, LG INR21700-M58T --------------------------
CELL_NAME = "LG INR21700-M58T"
CELL_WH = 20.3                 # measured at a 0.2C discharge by an independent tester, not by LG
CELL_KG = 0.0708               # same tester, bare cell
CELL_DIA_M, CELL_LEN_M = 0.0214, 0.0705
CELL_MAX_A = 12.5              # seller's continuous rating; long life needs far less
SERIES, PARALLEL = 6, 5
PACK_OVERHEAD = 0.08           # holders, nickel strip, balance board, wrap, leads; assumed
CELL_NOMINAL_V, CELL_EMPTY_V, CELL_FULL_V = 3.6, 3.0, 4.2

# --- Solar array --------------------------------------------------------------------
CELL_SPAN_M = 0.125            # Maxeon Gen III back-contact cell, 125 mm square, cut in strips
CELL_STRIP_M = 0.125 / 3       # each cell cut in three along the span: 125 x 41.7 mm
CELL_GAP_M = 0.0015
CELL_FRONT_FRAC = 0.07         # no cells ahead of this: the skin curves too tightly; assumed
CELL_BACK_FRAC = 0.90          # no cells behind this where there is no control surface; assumed
HINGE_FRAC = 0.78              # aileron hinge line
HINGE_MARGIN_FRAC = 0.02
AILERON_CELL_BACK_FRAC = 0.95  # a strip on the aileron itself must end ahead of this
CENTRE_SPAN_FRAC = 0.40        # centre panel as a share of the span (three-piece wing)
AILERON_SPAN_FRAC = 0.45       # outer share of each tip panel that carries an aileron
ROOT_KEEPOUT_M = 0.075         # wing bolts and hatch over the fuselage
JOINT_KEEPOUT_M = 0.030        # each side of a panel joint
TIP_KEEPOUT_M = 0.060
STRING_VMP_V = 0.62            # published, per cell at 25 C
STRING_VOC_V = 0.73
CELL_W_PER_M2_STC = 3.64 / 0.125**2 * 0.985   # published 3.64 W per cell; 1.5 % lost in cutting, assumed
MPPT_KG_EACH = 0.020           # one boost tracker per wing panel; assumed
TIP_DIHEDRAL_DEG = 6.0

# --- Structure and fittings (assumed area and length weights) -----------------------
WING_KG_PER_M2 = 1.35          # moulded sandwich skins, carbon spar, without cells
WING_JOINER_KG = 0.10          # two carbon joiners, pins, panel connectors
TAIL_KG_PER_M2 = 1.00
POD_KG_PER_M2 = 0.75           # pod shell per square metre of skin, with bulkheads and hatches
BOOM_KG_PER_M = 0.11           # carbon tube
SKID_KG = 0.05
SKID_DEPTH_M = 0.015           # two rails ahead of the camera well
SKID_CDA_M2 = 1.5e-4           # both rails, thin and aligned with the flow; assumed
SERVO_KG, SERVOS = 0.022, 4    # two ailerons, two tail surfaces
LINKAGE_KG = 0.04
HARNESS_KG = 0.12              # power and signal wiring through wing and boom
MARGIN_FRACTION = 0.03         # unallocated growth allowance on everything else

# --- Propulsion -----------------------------------------------------------------------
PROP_DIA_PER_SPAN = P.PROP_DIA_PER_SPAN
MOTOR_MIN_KG = 0.12
# Reference motor, published: T-Motor MN5008 KV170, 128 g, 0.27 ohm, 0.4 A idle at 22 V, 15 A for
# 180 s. Other sizes are scaled from it: peak torque and loss torque with mass, and the motor
# constant (torque per root-watt of copper loss) with mass^0.83, as for a geometrically similar
# motor. The scaling is an assumption; the reference point is the maker's data.
MOTOR_REF_NAME = "T-Motor MN5008 KV170"
MOTOR_REF_KG = 0.128
MOTOR_REF_KT = 60.0 / (2.0 * math.pi * 170.0)                  # N m per A
MOTOR_REF_KM = MOTOR_REF_KT / math.sqrt(0.27)                  # N m per root-watt
MOTOR_REF_PEAK_NM = 15.0 * MOTOR_REF_KT
MOTOR_REF_LOSS_NM = 0.4 * 22.0 / (170.0 * 22.0 * 2.0 * math.pi / 60.0)   # idle power over idle speed
MOTOR_KM_EXPONENT = 0.83
BLADE_LIFT_TO_DRAG = 20.0      # folding blade section at a Reynolds number near 90 000; assumed
PROP_TIP_FACTOR = 0.97         # tip, hub and swirl losses not in the element estimate; assumed
ESC_EFFICIENCY = 0.93          # speed controller at part throttle; assumed
FIXED_CRUISE_EFFICIENCY = None # set to 0.60 to reproduce the first pass (battery to thrust)
MOTOR_KG_PER_KW_PEAK = 0.30    # first-pass motor weight rule, used only with the line above
ESC_KG = 0.04
PROP_KG = 0.09                 # two folding blades, hub and spinner
DRIVE_EFFICIENCY = 0.85        # battery to shaft at full power: controller and motor; assumed
LAUNCH_METHOD = "bungee"       # "hand" reproduces the first two passes
# Ground bungee: a rubber cord staked to the ground, a line, and a ring on the aircraft's hook.
BUNGEE_PULL_N = 250.0          # pull at full stretch; chosen for the release speed
HAND_HOLD_N = 150.0            # most a person can hold back with an aircraft overhead; assumed
BUNGEE_START_HEIGHT_M = 0.3    # the aircraft starts at the low end of the cradle
BUNGEE_ANGLE_DEG = 15.0        # cradle angle
BUNGEE_RAMP_M = 1.5            # folding cradle that carries the aircraft until the wing can
BUNGEE_STRETCH_M = 8.0         # how far the launcher walks back from the slack position
BUNGEE_RUBBER_M = 4.0          # relaxed rubber, so it works at three times its length
BUNGEE_LINE_M = 15.0           # non-stretch line between rubber and aircraft
LATEX_STRESS_PA = 1.25e6       # latex tube at 200 % stretch; assumed
LATEX_DENSITY = 930.0
BUNGEE_OTHER_KG = {"folding cradle, 1.5 m in two halves": 1.60, "foot release and its peg": 0.40,
                   "stake and mallet": 0.60, "line, ring and flag": 0.12, "reel and bag": 0.35}
LAUNCH_HOOK_KG = 0.02          # tow hook on the belly ahead of the balance point
HOOK_AHEAD_OF_CG_M = 0.08      # keeps the pull from pitching the nose up; assumed
RAIL = {"length_m": 2.4, "packed_m": 1.25, "kg": 8.0, "setup_min": 5.0}   # typical small rubber-
                               # powered rail for a 7 kg aircraft; assumed, not a chosen product
LAUNCH_SPEED_MS = 7.0          # speed a person gives a 6 kg aircraft from a running throw; assumed
LAUNCH_ANGLE_DEG = 10.0
LAUNCH_HEIGHT_M = 2.0
LAUNCH_MAX_DROP_M = 0.5        # the aircraft may settle this far below the release height
LAUNCH_CL = 1.05               # lift coefficient held until flying speed (clean stall is 1.2)
LAUNCH_CD0, LAUNCH_OSWALD = 0.020, 0.70   # rough polar for the launch, camera raised; assumed
CLIMB_MS = 3.0                 # full-power climb the motor is sized for (the study used 2)
CLIMB_EFFICIENCY = 0.60        # battery to thrust in the climb, the repository's usual figure

# --- Fuselage proportions ---------------------------------------------------------------
POD_WIDTH_M = 0.15             # 102 mm camera plus lift rails and wall
POD_DEPTH_M = 0.18             # deep enough for the 152 mm camera to retract completely
FUSELAGE_LEN_PER_SPAN = 0.56   # NJ-1 uses 0.52; the longer nose puts the camera between the
                               # folded blade tips and the wing
BOOM_JOINT_FRAC = 0.62         # where the fuselage comes apart for transport, share of length
BLADE_CLEARANCE_M = 0.03       # folded blade tip to the camera
TAIL_ARM_PER_SPAN = P.TAIL_ARM_PER_SPAN
CG_STATIC_MARGIN = 0.12        # centre of gravity this share of the mean chord ahead of the neutral point
TAIL_EFFICIENCY = 0.90
DOWNWASH_GRADIENT = 0.30       # assumed for this aspect ratio and tail position

# --- Landing ------------------------------------------------------------------------------
SKID_FRICTION = 0.4            # belly skid on dry grass or dirt; assumed
APPROACH_FACTOR = 1.2
SPOILERON_GLIDE_RATIO = 9.0    # both ailerons raised 25 degrees; assumed, to be measured
OBSTACLE_M = 15.0

# --- Later experiment, not part of this design ------------------------------------------
ION_PROVISION = {"hardpoints": "two M4 hard points per side under the centre panel spar",
                 "power": "one fused 24 V, 100 W spare output at the wing root",
                 "mass_allowance_kg": 0.30}


@dataclass(frozen=True)
class SolarCell:
    panel: str        # "centre", "right tip" or "left tip"
    x_frac: float     # leading edge of the strip as a share of local chord
    y_m: float        # inner edge, measured along the span from the centreline (signed)
    chord_m: float    # local wing chord used to place it


@dataclass(frozen=True)
class Concept:
    design: Design
    aircraft: P.Aircraft          # the same record the sizing study uses, so its tools apply
    masses: dict                  # group -> {part -> kg}
    cells: tuple                  # SolarCell, ...
    motor_peak_w: float
    launch: dict
    balance: dict

    @property
    def mass_kg(self) -> float:
        return self.aircraft.mass_kg

    @property
    def group_kg(self) -> dict:
        return {g: sum(parts.values()) for g, parts in self.masses.items()}

    @property
    def cell_area_m2(self) -> float:
        return len(self.cells) * CELL_SPAN_M * CELL_STRIP_M


def battery() -> dict:
    cells = SERIES * PARALLEL
    return {"cells": cells, "wh": cells * CELL_WH, "kg": cells * CELL_KG * (1 + PACK_OVERHEAD),
            "nominal_v": SERIES * CELL_NOMINAL_V, "empty_v": SERIES * CELL_EMPTY_V,
            "full_v": SERIES * CELL_FULL_V, "max_a": PARALLEL * CELL_MAX_A,
            "wh_per_kg": CELL_WH / (CELL_KG * (1 + PACK_OVERHEAD))}


# --- Geometry ---------------------------------------------------------------------------
def make_design(area_m2: float, **over) -> Design:
    span = math.sqrt(area_m2 * ASPECT_RATIO)
    base = dict(span_m=span, aspect_ratio=ASPECT_RATIO, taper=TAPER,
                fuselage_len_m=FUSELAGE_LEN_PER_SPAN * span,
                fuselage_dia_m=0.5 * (POD_WIDTH_M + POD_DEPTH_M),   # round body of the same girth
                tail_arm_m=TAIL_ARM_PER_SPAN * span, prop_dia_m=PROP_DIA_PER_SPAN * span,
                payload_mass_kg=sum(PAYLOAD_PARTS.values()),
                payload_power_w=CAMERA_W + VIDEO_LINK_W,
                payload_bay_mm=(150.0, CAMERA_WIDTH_M * 1000 + 10, 110.0),
                battery_wh=battery()["wh"], battery_wh_per_kg=battery()["wh_per_kg"],
                ion_module=False)
    base.update(over)
    return Design(**base)


def chord_at(d: Design, y_m: float) -> float:
    return d.root_chord_m + (d.tip_chord_m - d.root_chord_m) * abs(y_m) / (d.span_m / 2)


def joint_y_m(d: Design) -> float:
    return CENTRE_SPAN_FRAC * d.span_m / 2


def aileron_start_y_m(d: Design) -> float:
    half = d.span_m / 2
    return half - AILERON_SPAN_FRAC * (half - joint_y_m(d))


def cell_layout(d: Design) -> tuple:
    """Place cut cells on the upper surface, one spanwise column at a time.

    Each column is one cell wide (125 mm). It takes as many 41.7 mm strips as fit
    between the front limit and either the rear limit or the aileron hinge, judged
    at the column's outboard edge where the chord is shortest.
    """
    half, joint, ail = d.span_m / 2, joint_y_m(d), aileron_start_y_m(d)
    zones = [("centre", ROOT_KEEPOUT_M, joint - JOINT_KEEPOUT_M),
             ("tip", joint + JOINT_KEEPOUT_M, half - TIP_KEEPOUT_M)]
    pitch_y, pitch_x = CELL_SPAN_M + CELL_GAP_M, CELL_STRIP_M + CELL_GAP_M
    right = []
    for panel, y0, y1 in zones:
        columns = int((y1 - y0 + CELL_GAP_M) / pitch_y)
        start = y0 + 0.5 * ((y1 - y0) - (columns * pitch_y - CELL_GAP_M))   # centred in the zone
        for i in range(columns):
            y_in = start + i * pitch_y
            y_out = y_in + CELL_SPAN_M
            c = chord_at(d, y_out)
            back = HINGE_FRAC - HINGE_MARGIN_FRAC if y_out > ail else CELL_BACK_FRAC
            rows = int(((back - CELL_FRONT_FRAC) * c + CELL_GAP_M) / pitch_x)
            for r in range(rows):
                right.append((panel, CELL_FRONT_FRAC + r * pitch_x / c, y_in, c))
            on_aileron = HINGE_FRAC + HINGE_MARGIN_FRAC
            if y_in >= ail and (AILERON_CELL_BACK_FRAC - on_aileron) * c >= CELL_STRIP_M:
                right.append((panel, on_aileron, y_in, c))     # one strip on the aileron itself
    cells = []
    for panel, xf, y, c in right:
        cells.append(SolarCell("centre" if panel == "centre" else "right tip", xf, y, c))
        cells.append(SolarCell("centre" if panel == "centre" else "left tip", xf,
                               -(y + CELL_SPAN_M), c))
    # Drop strips that no string can use, outermost and rearmost first.
    for panel, wiring in strings(cells).items():
        for _ in range(wiring["unused"]):
            cells.remove(max((c for c in cells if c.panel == panel),
                             key=lambda c: (abs(c.y_m + CELL_SPAN_M / 2), c.x_frac)))
    return tuple(cells)


def strings(cells) -> dict:
    """Cells per wing panel and how they are wired: series strings whose open-circuit
    voltage stays below the empty battery, so a simple boost tracker always works."""
    limit = int(battery()["empty_v"] / STRING_VOC_V)
    out = {}
    for panel in ("centre", "right tip", "left tip"):
        n = sum(1 for c in cells if c.panel == panel)
        # fewest strips left over, then fewest strings
        n_strings = min(range(1, max(1, math.ceil(n / limit)) + 1),
                        key=lambda k: (n - min(limit, n // k) * k, k))
        per = min(limit, n // n_strings)
        out[panel] = {"cells": n, "strings": n_strings, "cells_per_string": per,
                      "unused": n - per * n_strings, "vmp": per * STRING_VMP_V,
                      "voc": per * STRING_VOC_V,
                      "stc_w": per * n_strings * CELL_SPAN_M * CELL_STRIP_M * CELL_W_PER_M2_STC}
    return out


# --- Launch ---------------------------------------------------------------------------------
def thrust_from_shaft_w(dia_m: float, shaft_w: float, v_ms: float) -> float:
    """Invert the momentum-theory power in quav.prop for thrust (bisection)."""
    area = math.pi * dia_m**2 / 4.0

    def power(t):
        vi = 0.5 * (-v_ms + math.sqrt(v_ms**2 + 2.0 * t / (RHO * area)))
        return t * v_ms + t * vi / FIGURE_OF_MERIT
    lo, hi = 0.0, 500.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if power(mid) < shaft_w else (lo, mid)
    return 0.5 * (lo + hi)


def launch(d: Design, mass_kg: float, motor_w: float, v0: float = LAUNCH_SPEED_MS,
           dt: float = 0.005) -> dict:
    """Point-mass hand launch: thrown at v0 and LAUNCH_ANGLE_DEG, wings held at
    LAUNCH_CL (so the aircraft settles while slower than flying speed), full power.
    Returns the lowest height relative to the release and the time to reach
    1.2 x stall. No wind, no gusts, no thrower's error."""
    s, w = d.wing_area_m2, mass_kg * G
    k = 1.0 / (math.pi * d.aspect_ratio * LAUNCH_OSWALD)
    ang = math.radians(LAUNCH_ANGLE_DEG)
    vx, vz, z, t, lowest = v0 * math.cos(ang), v0 * math.sin(ang), 0.0, 0.0, 0.0
    target = 1.2 * STALL_MS
    static = thrust_from_shaft_w(d.prop_dia_m, motor_w * DRIVE_EFFICIENCY, 0.0)
    while t < 20.0:
        v = math.hypot(vx, vz)
        if v >= target:
            break
        q = 0.5 * RHO * v * v
        cl = min(LAUNCH_CL, w / (q * s)) if vz >= 0 else LAUNCH_CL
        lift, dr = q * s * cl, q * s * (LAUNCH_CD0 + k * cl * cl)
        thrust = thrust_from_shaft_w(d.prop_dia_m, motor_w * DRIVE_EFFICIENCY, v)
        ux, uz = vx / v, vz / v
        ax = (thrust * ux - dr * ux - lift * uz) / mass_kg
        az = (thrust * uz - dr * uz + lift * ux - w) / mass_kg
        vx, vz, z, t = vx + ax * dt, vz + az * dt, z + vz * dt, t + dt
        lowest = min(lowest, z)
    return {"lowest_m": lowest, "time_s": t, "reached": math.hypot(vx, vz) >= target,
            "static_thrust_n": static, "thrust_to_weight": static / w, "throw_ms": v0}


def bungee_launch(d: Design, mass_kg: float, pull_n: float | None = None,
                  ramp_m: float | None = None, dt: float = 0.002) -> dict:
    """Point-mass launch from a ground bungee, motor off and blades folded until the line
    goes slack. It rides a cradle of ramp_m at BUNGEE_ANGLE_DEG first; the wing is held at
    LAUNCH_CL until it can carry the weight. Still air."""
    pull = BUNGEE_PULL_N if pull_n is None else pull_n
    ramp = BUNGEE_RAMP_M if ramp_m is None else ramp_m
    run = exit_ms = 0.0
    s, w = d.wing_area_m2, mass_kg * G
    k = 1.0 / (math.pi * d.aspect_ratio * LAUNCH_OSWALD)
    ang = math.radians(BUNGEE_ANGLE_DEG)
    slack = BUNGEE_RUBBER_M + BUNGEE_LINE_M
    stake_x = slack + BUNGEE_STRETCH_M
    x = z = t = lowest = peak = 0.0
    vx, vz = 0.05 * math.cos(ang), 0.05 * math.sin(ang)
    while t < 20.0:
        dx, dz = stake_x - x, -BUNGEE_START_HEIGHT_M - z
        dist = math.hypot(dx, dz)
        stretch = dist - slack
        if stretch <= 0.0:
            break
        tension = pull * stretch / BUNGEE_STRETCH_M
        v = math.hypot(vx, vz)
        q = 0.5 * RHO * v * v
        cl = min(LAUNCH_CL, w / (q * s)) if vz >= 0 else LAUNCH_CL
        lift, dr = q * s * cl, q * s * (LAUNCH_CD0 + k * cl * cl)
        ux, uz = vx / v, vz / v
        ax = (tension * dx / dist - dr * ux - lift * uz) / mass_kg
        az = (tension * dz / dist - dr * uz + lift * ux - w) / mass_kg
        if run < ramp:                 # carried by the ramp: only motion along it
            along = ax * math.cos(ang) + az * math.sin(ang)
            ax, az = along * math.cos(ang), along * math.sin(ang)
            run += v * dt
            exit_ms = v
        peak = max(peak, math.hypot(ax, az + G) / G)
        vx, vz, x, z, t = vx + ax * dt, vz + az * dt, x + vx * dt, z + vz * dt, t + dt
        lowest = min(lowest, z)
    speed = math.hypot(vx, vz)
    return {"release_ms": speed, "margin": speed / STALL_MS - 1.0, "lowest_m": lowest,
            "time_s": t, "distance_m": x, "height_m": z, "peak_g": peak, "pull_n": pull, "ramp_exit_ms": exit_ms,
            "reached": speed >= 1.2 * STALL_MS, "lane_m": stake_x}


def bungee_kit() -> dict:
    """What the crew carries: rubber sized for the pull, line, stake, cradle, release."""
    area = BUNGEE_PULL_N / LATEX_STRESS_PA
    rubber = area * BUNGEE_RUBBER_M * LATEX_DENSITY
    parts = {"latex tube": rubber, **BUNGEE_OTHER_KG}
    return {"parts": parts, "kg": sum(parts.values()), "rubber_area_mm2": area * 1e6,
            "lane_m": BUNGEE_RUBBER_M + BUNGEE_LINE_M + BUNGEE_STRETCH_M,
            "energy_j": 0.5 * BUNGEE_PULL_N * BUNGEE_STRETCH_M}


def rail_launch(d: Design, mass_kg: float, motor_w: float) -> dict:
    """The alternative: a rail that does all the pushing. Leaves the rail at 1.2 times the
    stall speed, then only the motor helps."""
    v = 1.2 * STALL_MS
    ang = math.radians(BUNGEE_ANGLE_DEG)
    accel = v * v / (2.0 * RAIL["length_m"])
    fly = launch(d, mass_kg, motor_w, v0=v)
    return {"exit_ms": v, "margin": v / STALL_MS - 1.0, "g": accel / G,
            "push_n": mass_kg * (accel + G * math.sin(ang)), "drop_m": max(0.0, -fly["lowest_m"])}


def motor_for_launch(d: Design, mass_kg: float, cruise_drag_n: float, v_cruise: float) -> float:
    """Smallest motor (electrical W, in 10 W steps) that both climbs at CLIMB_MS and keeps
    the hand launch within LAUNCH_MAX_DROP_M of the release height."""
    climb_w = (CLIMB_MS * mass_kg * G + cruise_drag_n * v_cruise) / CLIMB_EFFICIENCY
    w = math.ceil(climb_w / 10.0) * 10.0
    while w < 3000.0:
        r = launch(d, mass_kg, w)
        if r["reached"] and r["lowest_m"] >= -LAUNCH_MAX_DROP_M:
            return w
        w += 10.0
    raise ValueError("no motor up to 3 kW makes the hand launch")


# --- Motor and propeller as parts ---------------------------------------------------------
def launch_torque_nm(d: Design, motor_w: float) -> float:
    """Shaft torque at full power standing still, the hardest point for the motor."""
    shaft = motor_w * DRIVE_EFFICIENCY
    rpm = rpm_for_thrust(d.prop_dia_m, thrust_from_shaft_w(d.prop_dia_m, shaft, 0.0), 0.0)
    return shaft / (rpm * 2.0 * math.pi / 60.0)


def motor_kg(d: Design, motor_w: float) -> float:
    """A direct-drive motor is sized by torque, not power: a large slow propeller asks
    for a lot of it at launch."""
    if FIXED_CRUISE_EFFICIENCY is not None:
        return max(MOTOR_MIN_KG, MOTOR_KG_PER_KW_PEAK * motor_w / 1000.0)
    return max(MOTOR_MIN_KG, MOTOR_REF_KG * launch_torque_nm(d, motor_w) / MOTOR_REF_PEAK_NM)


def drive(dia_m: float, thrust_n: float, v_ms: float, motor_mass_kg: float) -> dict:
    """Battery to thrust at one flight point, as propeller x motor x speed controller."""
    rpm = rpm_for_thrust(dia_m, thrust_n, v_ms)
    omega = rpm * 2.0 * math.pi / 60.0
    area = math.pi * dia_m**2 / 4.0
    vi = 0.5 * (-v_ms + math.sqrt(v_ms**2 + 2.0 * thrust_n / (RHO * area)))
    ideal = v_ms / (v_ms + vi)
    phi = math.atan2(v_ms + vi, 0.75 * omega * dia_m / 2.0)        # flow angle at 75 % radius
    element = math.tan(phi) / math.tan(phi + math.atan(1.0 / BLADE_LIFT_TO_DRAG))
    prop_eff = ideal * element * PROP_TIP_FACTOR
    shaft = thrust_n * v_ms / prop_eff
    torque = shaft / omega
    scale = motor_mass_kg / MOTOR_REF_KG
    loss_torque = MOTOR_REF_LOSS_NM * scale
    copper = ((torque + loss_torque) / (MOTOR_REF_KM * scale**MOTOR_KM_EXPONENT)) ** 2
    motor_in = shaft + copper + loss_torque * omega
    total = prop_eff * (shaft / motor_in) * ESC_EFFICIENCY
    return {"rpm": rpm, "torque_nm": torque, "shaft_w": shaft, "prop": prop_eff,
            "motor": shaft / motor_in, "esc": ESC_EFFICIENCY, "total": total,
            "electrical_w": thrust_n * v_ms / total}


def cruise_efficiency(d: Design, drag_n: float, v_ms: float, motor_mass_kg: float) -> float:
    if FIXED_CRUISE_EFFICIENCY is not None:
        return FIXED_CRUISE_EFFICIENCY
    return drive(d.prop_dia_m, drag_n, v_ms, motor_mass_kg)["total"]


def climb_thrust_n(mass_kg: float, drag_n: float, v_ms: float) -> float:
    return drag_n + mass_kg * G * CLIMB_MS / v_ms


def size_motor(d: Design, mass_kg: float, drag_n: float, v_ms: float) -> tuple[float, float]:
    """(full electrical power W, motor kg). Thrown by hand, the motor must do the launch.
    Off a bungee it only has to climb at CLIMB_MS, and is sized by the torque that takes."""
    if LAUNCH_METHOD == "hand":
        w = motor_for_launch(d, mass_kg, drag_n, v_ms)
        return w, motor_kg(d, w)
    thrust = climb_thrust_n(mass_kg, drag_n, v_ms)
    if FIXED_CRUISE_EFFICIENCY is not None:
        w = thrust * v_ms / CLIMB_EFFICIENCY
        return w, max(MOTOR_MIN_KG, MOTOR_KG_PER_KW_PEAK * w / 1000.0)
    torque = drive(d.prop_dia_m, thrust, v_ms, MOTOR_REF_KG)["torque_nm"]   # torque does not depend on the motor
    kg = max(MOTOR_MIN_KG, MOTOR_REF_KG * torque / MOTOR_REF_PEAK_NM)
    return drive(d.prop_dia_m, thrust, v_ms, kg)["electrical_w"], kg


def thrust_at_torque_n(d: Design, v_ms: float, motor_mass_kg: float) -> float:
    """Thrust at speed v with the motor at its rated torque (bisection on quav.n001.drive)."""
    rated = MOTOR_REF_PEAK_NM * motor_mass_kg / MOTOR_REF_KG
    lo, hi = 0.01, 200.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if drive(d.prop_dia_m, mid, v_ms, motor_mass_kg)["torque_nm"] < rated else (lo, mid)
    return 0.5 * (lo + hi)


# --- Mass ---------------------------------------------------------------------------------------
def pod_wetted_m2(d: Design) -> float:
    from .geometry import fuselage_profile
    xs, rs = fuselage_profile(d)
    end = d.boom_start_frac * d.fuselage_len_m
    return sum(math.pi * (r0 + r1) * math.hypot(x1 - x0, r1 - r0)
               for x0, x1, r0, r1 in zip(xs, xs[1:], rs, rs[1:]) if x0 < end)


def mass_parts(d: Design, cells, motor_mass_kg: float) -> dict:
    tail = tail_panel_dims(d)
    cell_area = len(cells) * CELL_SPAN_M * CELL_STRIP_M
    boom_m = (1.0 - d.boom_start_frac) * d.fuselage_len_m + 0.10   # 100 mm socketed into the pod
    groups = {
        "Camera and link": dict(PAYLOAD_PARTS),
        "Battery": {f"{SERIES * PARALLEL} cells": SERIES * PARALLEL * CELL_KG,
                    "pack build": SERIES * PARALLEL * CELL_KG * PACK_OVERHEAD},
        "Structure": {"wing": WING_KG_PER_M2 * d.wing_area_m2, "wing joiners": WING_JOINER_KG,
                      "tail": TAIL_KG_PER_M2 * tail["area_m2"],
                      "fuselage pod": POD_KG_PER_M2 * pod_wetted_m2(d),
                      "tail boom": BOOM_KG_PER_M * boom_m, "skid": SKID_KG,
                      "servos and linkages": SERVOS * SERVO_KG + LINKAGE_KG,
                      "wiring harness": HARNESS_KG},
        "Solar array": {"cells, encapsulated": P.SOLAR_KG_PER_M2 * cell_area,
                        "three trackers": 3 * MPPT_KG_EACH},
        "Propulsion": {"motor": motor_mass_kg,
                       "speed controller": ESC_KG, "folding propeller and spinner": PROP_KG},
        "Avionics": dict(AVIONICS_PARTS),
    }
    if LAUNCH_METHOD != "hand":
        groups["Structure"]["launch hook"] = LAUNCH_HOOK_KG
    subtotal = sum(sum(p.values()) for p in groups.values())
    groups["Growth allowance"] = {"unallocated": MARGIN_FRACTION * subtotal}
    return groups


# --- Balance --------------------------------------------------------------------------------------
def neutral_point_frac(d: Design) -> float:
    """Stick-fixed neutral point as a share of the mean chord behind its leading edge."""
    from .geometry import TAIL_ASPECT as ar_t
    a_w = 2 * math.pi * d.aspect_ratio / (d.aspect_ratio + 2)
    a_t = 2 * math.pi * ar_t / (ar_t + 2)
    from .geometry import TAIL_VOLUME_H
    return 0.25 + TAIL_EFFICIENCY * TAIL_VOLUME_H * (a_t / a_w) * (1 - DOWNWASH_GRADIENT)


def stations(d: Design) -> dict:
    """Where things sit along the fuselage (m from the nose) before the battery is placed."""
    from .cad import layout
    lay = layout(d)
    length = d.fuselage_len_m
    qc = lay["wing_qc_x"] / 1000
    blade = d.prop_dia_m / 2
    camera = blade + 0.02 + BLADE_CLEARANCE_M + CAMERA_WIDTH_M / 2
    return {"length": length, "wing_qc": qc, "tail_qc": lay["tail_qc_x"] / 1000,
            "nose_end": NOSE_FRAC * length, "pod_end": d.pod_end_frac * length,
            "boom_start": d.boom_start_frac * length, "camera": camera,
            "folded_blade_tip": blade + 0.02,
            "wing_le": qc - 0.25 * d.root_chord_m}


def balance(d: Design, groups: dict) -> dict:
    """Place the battery so the centre of gravity sits CG_STATIC_MARGIN ahead of the
    neutral point, and report whether that position is inside the pod and clear of the camera."""
    st = stations(d)
    kg = {g: sum(p.values()) for g, p in groups.items()}
    s = groups["Structure"]
    mac_le = st["wing_qc"] - 0.25 * d.mean_chord_m
    wing_x = mac_le + 0.40 * d.mean_chord_m
    items = {   # name: (kg, x)
        "propeller and spinner": (PROP_KG, 0.02),
        "motor and controller": (kg["Propulsion"] - PROP_KG, 0.08),
        "avionics": (kg["Avionics"], st["nose_end"] + 0.06),
        "camera, lift and link": (kg["Camera and link"], st["camera"]),
        "wing, joiners, cells, trackers": (s["wing"] + s["wing joiners"] + kg["Solar array"]
                                           + 2 * SERVO_KG, wing_x),
        "fuselage pod, skid, harness": (s["fuselage pod"] + s["skid"] + s["wiring harness"]
                                        + s.get("launch hook", 0.0) + LINKAGE_KG, 0.45 * st["boom_start"]),
        "tail boom": (s["tail boom"], 0.5 * (st["boom_start"] + st["length"])),
        "tail and its servos": (s["tail"] + 2 * SERVO_KG, st["tail_qc"]),
        "growth allowance": (kg["Growth allowance"], wing_x),
    }
    total = sum(m for m, _ in items.values()) + kg["Battery"]
    np_frac = neutral_point_frac(d)
    cg_frac = np_frac - CG_STATIC_MARGIN
    cg_x = mac_le + cg_frac * d.mean_chord_m
    battery_x = (cg_x * total - sum(m * x for m, x in items.values())) / kg["Battery"]
    pack_len = battery_pack_dims()["length_m"]
    front, back = battery_x - pack_len / 2, battery_x + pack_len / 2
    cam_front = st["camera"] - CAMERA_WIDTH_M / 2 - 0.01
    cam_back = st["camera"] + CAMERA_WIDTH_M / 2 + 0.01
    from .geometry import fuselage_radius
    full = d.fuselage_dia_m / 2
    girth_at_back = fuselage_radius(back, st["length"], full, d.pod_end_frac, d.boom_start_frac)
    fits = front >= st["nose_end"] + 0.12 and girth_at_back >= 0.92 * full   # pod still near full size
    clear = back <= cam_front or front >= cam_back
    camera_clear = cam_back <= st["wing_le"]    # the lift needs the space above the camera
    items["battery"] = (kg["Battery"], battery_x)
    return {"items": items, "total_kg": total, "cg_x_m": cg_x, "cg_frac": cg_frac,
            "neutral_point_frac": np_frac, "battery_x_m": battery_x,
            "battery_span_m": (front, back), "camera_span_m": (cam_front, cam_back),
            "battery_fits": fits and clear, "camera_clear_of_wing": camera_clear,
            "stations": st}


def battery_pack_dims() -> dict:
    """Cells lie along the fuselage in three layers of ten (rows of 4, 3 and 3), a flat
    brick that fits under the wing's carry-through."""
    layers = 3
    return {"layers": layers, "per_layer": SERIES * PARALLEL // layers,
            "length_m": layers * CELL_LEN_M + 0.02, "width_m": 4 * CELL_DIA_M + 0.004,
            "height_m": CELL_DIA_M * (1 + 2 * math.sin(math.radians(60))) + 0.004}


def level_drag_n(d: Design, mass_kg: float, v_ms: float, prop_folded: bool = False) -> float:
    """Airframe, camera ball and skid rails in level flight."""
    return (P.level_drag_n(d, mass_kg, v_ms, CAMERA_WIDTH_M, prop_folded=prop_folded)
            + 0.5 * RHO * v_ms**2 * SKID_CDA_M2)


# --- Closing the design ------------------------------------------------------------------------------
def concept(tol_kg: float = 1e-4, **design_over) -> Concept:
    """Iterate wing area, cell layout, motor and mass until they agree."""
    mass = 5.0     # start light and walk up: cells and motor come in whole steps, so the
    for _ in range(200):   # loop stops at the first wing that carries its own parts
        area = 2.0 * mass * G / (RHO * STALL_MS**2 * Design.cl_max)
        d = make_design(area, **design_over)
        v = GLIDE_SPEED_FACTOR * STALL_MS
        drag_n = level_drag_n(d, mass, v)
        motor_w, motor_mass = size_motor(d, mass, drag_n, v)
        cells = cell_layout(d)
        groups = mass_parts(d, cells, motor_mass)
        new_mass = sum(sum(p.values()) for p in groups.values())
        if new_mass <= mass + tol_kg:
            break
        mass = new_mass
    else:
        raise ValueError("N-001 mass loop did not converge")
    mass = new_mass            # what the listed parts weigh; the wing was sized for this or a hair more
    drag_n = level_drag_n(d, mass, v)
    d = replace(d, motor_max_w=motor_w)
    bat = battery()
    cell_area = len(cells) * CELL_SPAN_M * CELL_STRIP_M
    propulsion = drag_n * v / cruise_efficiency(d, drag_n, v, motor_mass)
    glide = level_drag_n(d, mass, v, prop_folded=True)
    spec = P.Spec("N-001", d.payload_mass_kg, d.payload_power_w, CAMERA_WIDTH_M,
                  sum(AVIONICS_PARTS.values()), AVIONICS_W, STALL_MS, aspect_ratio=ASPECT_RATIO,
                  battery_fraction=bat["kg"] / mass, battery_wh_per_kg=bat["wh_per_kg"])
    flat = {g: sum(p.values()) for g, p in groups.items()}
    a = P.Aircraft(spec, d, mass, flat, area, v, drag_n, glide, propulsion,
                   propulsion + d.payload_power_w + AVIONICS_W, bat["wh"], motor_w, cell_area)
    start = launch(d, mass, motor_w) if LAUNCH_METHOD == "hand" else bungee_launch(d, mass)
    return Concept(d, a, groups, cells, motor_w, start, balance(d, groups))


# --- Performance --------------------------------------------------------------------------------------
def drag_table(c: Concept, prop_folded: bool = False) -> dict:
    """Drag by source at cruise, with the camera ball as its own line."""
    a = c.aircraft
    parts = dict(drag(c.design, a.mass_kg, a.cruise_ms, prop_folded=prop_folded).parts_n)
    parts["Camera ball"] = 0.5 * RHO * a.cruise_ms**2 * P.turret_cda_m2(CAMERA_WIDTH_M)
    parts["Skid rails"] = 0.5 * RHO * a.cruise_ms**2 * SKID_CDA_M2
    if not prop_folded:
        parts.pop("Stopped propeller")
    return parts


def glide(c: Concept) -> dict:
    a = c.aircraft
    ball = P.turret_cda_m2(CAMERA_WIDTH_M) + SKID_CDA_M2
    best = None
    for v, sink in glide_curve(c.design, a.mass_kg):
        sink += 0.5 * RHO * v**3 * ball / (a.mass_kg * G)
        if best is None or v / sink > best[0]:
            best = (v / sink, v, sink)
    return {"sink_ms": a.glide_sink_ms, "ratio": a.cruise_ms / a.glide_sink_ms,
            "min_per_200m": 200.0 / a.glide_sink_ms / 60.0, "best_ratio": best[0],
            "best_speed_ms": best[1]}


def days(c: Concept) -> dict:
    return {s: P.best_day(c.aircraft, s) for s in P.SEASONS}


def dark_hours(c: Concept) -> float:
    return c.aircraft.battery_hours


def noise(c: Concept, heights=(120.0, 300.0)) -> dict:
    a, d = c.aircraft, c.design
    rpm = rpm_for_thrust(d.prop_dia_m, a.drag_n, a.cruise_ms)
    if "release_ms" in c.launch:      # bungee: full power is the climb
        climb_thrust = climb_thrust_n(a.mass_kg, a.drag_n, a.cruise_ms)
    else:
        climb_thrust = thrust_from_shaft_w(d.prop_dia_m, c.motor_peak_w * DRIVE_EFFICIENCY, a.cruise_ms)
    climb_rpm = rpm_for_thrust(d.prop_dia_m, climb_thrust, a.cruise_ms)
    out = {"cruise_rpm": rpm, "cruise_tip_mach": tip_mach(d.prop_dia_m, rpm, a.cruise_ms),
           "climb_rpm": climb_rpm, "climb_tip_mach": tip_mach(d.prop_dia_m, climb_rpm, a.cruise_ms),
           "heights": {}}
    for h in heights:
        out["heights"][h] = {
            "cruise_dba": noise_dba(d.prop_dia_m, rpm, a.propulsion_w, distance_m=h),
            "climb_dba": noise_dba(d.prop_dia_m, climb_rpm, c.motor_peak_w, distance_m=h),
            "glide_db": airframe_db_lilley(d, a.mass_kg, a.cruise_ms, h)}
    return out


def prop_trade(c: Concept, diameters=(0.50, 0.60, None, 0.80)) -> list:
    """Cruise speed of rotation and noise at 120 m for other propeller diameters, same thrust."""
    a = c.aircraft
    rows = []
    for dia in diameters:
        dia = c.design.prop_dia_m if dia is None else dia
        rpm = rpm_for_thrust(dia, a.drag_n, a.cruise_ms)
        rows.append({"dia_m": dia, "rpm": rpm, "tip_ms": math.pi * dia * rpm / 60.0,
                     "dba_120m": noise_dba(dia, rpm, a.propulsion_w, distance_m=120.0),
                     "chosen": dia == c.design.prop_dia_m})
    return rows


def landing(c: Concept) -> dict:
    a = c.aircraft
    v = APPROACH_FACTOR * STALL_MS
    g = glide(c)
    return {"approach_ms": v, "slide_m": v * v / (2 * SKID_FRICTION * G),
            "clean_over_obstacle_m": OBSTACLE_M * g["best_ratio"],
            "spoileron_over_obstacle_m": OBSTACLE_M * SPOILERON_GLIDE_RATIO,
            "energy_j": 0.5 * a.mass_kg * v * v}


def transport(c: Concept) -> list:
    """Pieces after taking the aircraft apart: (name, length m, width m, kg)."""
    d, s = c.design, c.masses["Structure"]
    joint, half = joint_y_m(d), d.span_m / 2
    wing_kg = s["wing"] + c.group_kg["Solar array"]
    centre_share = (2 * joint * (d.root_chord_m + chord_at(d, joint)) / 2) / d.wing_area_m2
    tail = tail_panel_dims(d)
    st = c.balance["stations"]
    pod_kg = c.mass_kg - wing_kg - s["wing joiners"] - s["tail"] - s["tail boom"]
    return [("Wing centre panel", 2 * joint, d.root_chord_m, wing_kg * centre_share),
            ("Wing tip panel (two)", half - joint, chord_at(d, joint),
             wing_kg * (1 - centre_share) / 2),
            ("Fuselage pod with camera and battery", BOOM_JOINT_FRAC * st["length"],
             POD_DEPTH_M, pod_kg),
            ("Tail cone and boom", (1 - BOOM_JOINT_FRAC) * st["length"] + 0.06, 0.07,
             s["tail boom"]),
            ("Tail panel (two)", tail["length_mm"] / 1000, tail["root_mm"] / 1000, s["tail"] / 2)]


def flap_note() -> float:
    """Clean section maximum lift at the tip Reynolds number, for the stall margin note."""
    return section_cl_max("sd7037", 100000.0)


def study_point() -> P.Aircraft:
    return P.size(P.SPECS["1 kg"])


def day_trace(c: Concept, season: str, step_h: float = 1.0 / 30.0) -> dict:
    """Clock time, array output and battery charge through the best single flight of a season."""
    a = c.aircraft
    best = P.best_day(a, season)
    dec = P.SEASONS[season]
    t = P.sunrise_hour(P.LATITUDE_DEG, dec) + best.launch_after_sunrise_h
    hours, sun, charge = [t], [P.solar_w(a.solar_area_m2, P.LATITUDE_DEG, dec, t)], [a.usable_wh]
    while charge[-1] > 0.0 and len(hours) < 96 / step_h:
        p = P.solar_w(a.solar_area_m2, P.LATITUDE_DEG, dec, t + 0.5 * step_h)
        net = p - a.load_w
        q = min(a.usable_wh, charge[-1] + net * step_h * (P.CHARGE_EFFICIENCY if net > 0 else 1.0))
        t += step_h
        hours.append(t), sun.append(p), charge.append(max(q, 0.0))
    return {"hours": hours, "solar_w": sun, "charge_wh": charge, "day": best}


def variant(**constants) -> Concept:
    """The concept re-closed with some of this module's assumptions changed, then restored."""
    old = {k: globals()[k] for k in constants}
    globals().update(constants)
    try:
        return concept()
    finally:
        globals().update(old)


# The first pass of this design (pull request 7 as first opened), kept so that the second
# pass can be set beside it: round 140 mm pod, 60 % drive efficiency assumed with the motor
# weighed by power, and cells held further from the nose of the wing and the aileron hinge.
FIRST_PASS = dict(LAUNCH_METHOD="hand", CLIMB_MS=P.CLIMB_MS, POD_WIDTH_M=0.14, POD_DEPTH_M=0.14, CAMERA_STROKE_M=0.025, SKID_DEPTH_M=0.040,
                  SKID_CDA_M2=3.0e-4, FIXED_CRUISE_EFFICIENCY=0.60, CELL_FRONT_FRAC=0.10,
                  HINGE_FRAC=0.75, HINGE_MARGIN_FRAC=0.03, AILERON_SPAN_FRAC=0.55)


SECOND_PASS = dict(LAUNCH_METHOD="hand", CLIMB_MS=P.CLIMB_MS)     # everything else as now, but thrown by hand


def first_pass() -> Concept:
    return variant(**FIRST_PASS)


def gentle_climb() -> Concept:
    """The bungee-launched aircraft as first proposed, with the motor sized for 2 m/s."""
    return variant(CLIMB_MS=P.CLIMB_MS)


def second_pass() -> Concept:
    return variant(**SECOND_PASS)


def climb_out(c: Concept) -> dict:
    """Climb after the launch and from a missed landing, motor at its rated torque."""
    a, d = c.aircraft, c.design
    motor = c.masses["Propulsion"]["motor"]
    weight = a.mass_kg * G
    out = {}
    for label, v, brakes in (("after launch, at the release speed", c.launch.get("release_ms", a.cruise_ms), False),
                             ("cruise speed", a.cruise_ms, False),
                             ("missed landing, air brakes in", APPROACH_FACTOR * STALL_MS, False),
                             ("missed landing, air brakes still out", APPROACH_FACTOR * STALL_MS, True)):
        thrust = thrust_at_torque_n(d, v, motor)
        dr = weight / SPOILERON_GLIDE_RATIO if brakes else level_drag_n(d, a.mass_kg, v)
        climb = (thrust - dr) * v / weight
        out[label] = {"speed_ms": v, "thrust_n": thrust, "drag_n": dr, "climb_ms": climb,
                      "electrical_w": drive(d.prop_dia_m, thrust, v, motor)["electrical_w"],
                      "obstacle_m": OBSTACLE_M * v / climb if climb > 0 else math.inf}
    return out


def cruise_drive(c: Concept) -> dict:
    a = c.aircraft
    return drive(c.design.prop_dia_m, a.drag_n, a.cruise_ms, c.masses["Propulsion"]["motor"])
