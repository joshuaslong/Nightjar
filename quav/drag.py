"""Where the airframe's drag comes from: a component build-up at low Reynolds number.

quav.sizing flies the aircraft on a parabolic polar with two numbers, cd0 and
the Oswald factor. This module works those two numbers out from the shape, so
that a change to the shape (wing section, taper, fuselage lines, tail, joints)
shows up as a change in drag, and so that the drag can be listed by source.

Everything here is a concept-level estimate; nothing has been measured on this
aircraft. What each part rests on:

* Wing and tail sections: drag tables in quav/data/section_polars.json, from
  NeuralFoil (a surrogate for XFOIL), free transition at Ncrit 9. Its NACA 4412
  value at Re 140 000 and cl 0.7 (0.0135) matches the hand-run XFOIL case
  recorded in quav.ion_wind. XFOIL-class methods are known to be optimistic
  near stall and for long laminar bubbles below Re of about 100 000.
* Lift along the span, and the induced drag: Prandtl lifting line, untwisted
  wing, rigid, no fuselage.
* Fuselage: flat-plate turbulent skin friction (Prandtl-Schlichting) on the
  wetted area with Hoerner's form factor for a streamlined body. Turbulent from
  the nose, because a tractor propeller and its folded blades sit there.
* Pod-to-boom taper: a separation screen, not a prediction. Where the taper is
  steeper than TAPER_LIMIT_DEG the flow is taken as separated and charged
  Hoerner's base drag. Quoted from memory of Hoerner, "Fluid-Dynamic Drag",
  ch. 3; verify before citing.
* Wing-fuselage and tail-boom joints: Hoerner's junction drag, also from
  memory (ch. 8); fillets are assumed to remove 90 % of it.
* Excrescences (hinge gaps, control horns, pushrods, hatch seams, pitot): a
  stated share of the skin drag, Design.excrescence_fraction. An assumption.
* Stopped propeller: the folded-blade drag already assumed in quav.quiet_modes.

Not modelled: trim drag, propeller slipstream on the fuselage and wing root,
wing twist and flexing, gusts, surface waviness, payload apertures.
"""
import bisect
import dataclasses
import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .design import Design
from .geometry import (fuselage_profile, section_data, section_thickness, tail_panel_dims,
                       taper_max_angle_deg)
from .sizing import BATTERY_USABLE, AVIONICS_W, G, PROP_EFFICIENCY, RHO, mass_breakdown, stall_speed_ms

NU_AIR = 1.5e-5
TAPER_LIMIT_DEG = 12.0         # steepest afterbody slope taken as attached; assumed
FILLET_REMAINING = 0.10        # share of junction drag left with fillets; assumed
TAIL_CL = 0.10                 # small trim load on the tail sections; assumed
FOLDED_PROP_CDA_M2 = 3.5e-4    # 0.03 N at 11.8 m/s, the value assumed in quav.quiet_modes
GLIDE_SPEED_FACTOR = 1.3       # glide and cruise speed as a multiple of stall, as elsewhere
SLOW_GLIDE_FACTOR = 1.15       # the slowest glide considered; thin margin, calm air only
STRIPS = 24                    # spanwise strips per half wing

# The aircraft on main before the low-drag changes, for before/after comparison.
BASELINE = Design(ion_module=False, taper=0.6, tail_arm_m=0.85, cd0=0.022, oswald=0.85,
                  wing_section="naca4412", tail_section="naca0009", pod_end_frac=0.42,
                  boom_start_frac=0.62, junction_fillets=False, excrescence_fraction=0.10)


class SectionStalled(ValueError):
    """A section is asked for more lift than its table holds at that Reynolds number."""


# --- Section tables ------------------------------------------------------------
def _bracket(grid, value):
    i = min(max(bisect.bisect_right(grid, value) - 1, 0), len(grid) - 2)
    return i, (value - grid[i]) / (grid[i + 1] - grid[i])


def _table(section: str, variant: str) -> dict:
    try:
        return section_data()["sections"][section][variant]
    except KeyError:
        raise ValueError(f"no {variant!r} drag table for section {section!r}") from None


def section_cl_max(section: str, reynolds: float, variant: str = "free") -> float:
    data = section_data()
    logs = [math.log(r) for r in data["reynolds"]]
    i, f = _bracket(logs, min(max(math.log(reynolds), logs[0]), logs[-1]))
    t = _table(section, variant)["cl_max"]
    return t[i] + f * (t[i + 1] - t[i])


def section_cd(section: str, reynolds: float, cl: float, variant: str = "free") -> float:
    """Profile drag coefficient, interpolated in log Reynolds number and lift coefficient.

    Reynolds numbers outside the table are held at its ends (40 000 and 500 000).
    """
    data = section_data()
    logs = [math.log(r) for r in data["reynolds"]]
    i, f = _bracket(logs, min(max(math.log(reynolds), logs[0]), logs[-1]))
    cls = data["cl"]
    if not cls[0] <= cl <= cls[-1]:
        raise SectionStalled(f"{section}: cl {cl:.2f} is outside the table")
    j, g = _bracket(cls, cl)
    rows = _table(section, variant)["cd"]
    corners = [rows[i][j], rows[i][j + 1], rows[i + 1][j], rows[i + 1][j + 1]]
    if any(c is None for c in corners):
        raise SectionStalled(f"{section}: cl {cl:.2f} is beyond the stall at Re {reynolds:.0f}")
    low = corners[0] + g * (corners[1] - corners[0])
    high = corners[2] + g * (corners[3] - corners[2])
    return low + f * (high - low)


# --- Wing ----------------------------------------------------------------------
def _chord(d: Design, y: float) -> float:
    return d.root_chord_m + (d.tip_chord_m - d.root_chord_m) * abs(y) / (d.span_m / 2)


@lru_cache(maxsize=64)
def _lifting_line(aspect_ratio: float, taper: float, terms: int = 40):
    """Untwisted tapered wing: span efficiency and the shape of the lift distribution.

    Returns (e, fn) where fn(eta) is the local lift coefficient divided by the
    wing lift coefficient at eta = y / (b / 2). Lifting-line theory, section
    lift slope 2 pi, odd sine terms collocated over the half span.
    """
    theta = (np.arange(terms) + 0.5) * (math.pi / 2) / terms
    n = 2 * np.arange(terms) + 1
    c_over_b = 2.0 / (aspect_ratio * (1 + taper)) * (1 - (1 - taper) * np.cos(theta))
    mu = c_over_b * 2 * math.pi / 4.0
    lhs = np.sin(np.outer(theta, n)) * (np.sin(theta)[:, None] + n[None, :] * mu[:, None])
    a = np.linalg.solve(lhs, mu * np.sin(theta))        # per radian of angle of attack
    e = float(a[0] ** 2 / np.sum(n * a**2))
    cl_wing = math.pi * aspect_ratio * a[0]

    def ratio(eta: float) -> float:
        th = math.acos(min(max(eta, 0.0), 1.0))
        c = 2.0 / (aspect_ratio * (1 + taper)) * (1 - (1 - taper) * math.cos(th))
        return float(4.0 * np.sum(a * np.sin(n * th)) / c / cl_wing)
    return e, ratio


def span_efficiency(d: Design) -> float:
    return _lifting_line(d.aspect_ratio, d.taper)[0]


def wing_strips(d: Design, cl_wing: float, v_ms: float) -> list[dict]:
    """Half-wing strips outside the fuselage: position, chord, Reynolds number, local cl."""
    ratio = _lifting_line(d.aspect_ratio, d.taper)[1]
    y0, y1 = d.fuselage_dia_m / 2, d.span_m / 2
    out = []
    for i in range(STRIPS):
        y = y0 + (i + 0.5) * (y1 - y0) / STRIPS
        c = _chord(d, y)
        out.append({"y": y, "dy": (y1 - y0) / STRIPS, "chord": c, "reynolds": v_ms * c / NU_AIR,
                    "cl": cl_wing * ratio(y / y1)})
    return out


def _wing_profile_cda(d: Design, cl_wing: float, v_ms: float, variant: str) -> float:
    return 2.0 * sum(section_cd(d.wing_section, s["reynolds"], s["cl"], variant) * s["chord"] * s["dy"]
                     for s in wing_strips(d, cl_wing, v_ms))


# --- Fuselage ------------------------------------------------------------------
def _cf_turbulent(reynolds: float) -> float:
    return 0.455 / math.log10(reynolds) ** 2.58


def _cf_laminar_local(reynolds_x: float) -> float:
    return 0.664 / math.sqrt(reynolds_x)


def fuselage_cda(d: Design, v_ms: float, laminar_to_m: float = 0.0) -> dict:
    """Drag areas (m^2) of the fuselage: skin friction with form factor, and taper separation.

    laminar_to_m is a what-if for a clean nose (no tractor propeller): the skin
    ahead of that station is charged laminar friction instead.
    """
    xs, rs = fuselage_profile(d)
    length = d.fuselage_len_m
    boom_x = d.boom_start_frac * length
    cf = _cf_turbulent(v_ms * length / NU_AIR)
    pod_fineness = boom_x / d.fuselage_dia_m
    form = 1.0 + 1.5 / pod_fineness**1.5 + 7.0 / pod_fineness**3
    friction = wetted = 0.0
    sep_in = sep_out = None
    for x0, x1, r0, r1 in zip(xs, xs[1:], rs, rs[1:]):
        area = math.pi * (r0 + r1) * math.hypot(x1 - x0, r1 - r0)
        wetted += area
        mid = 0.5 * (x0 + x1)
        local = _cf_laminar_local(v_ms * max(mid, 5e-3) / NU_AIR) if mid < laminar_to_m else cf
        friction += local * area * (form if mid < boom_x else 1.0)
        steep = math.degrees(math.atan2(r0 - r1, x1 - x0)) > TAPER_LIMIT_DEG
        if steep and x0 >= d.pod_end_frac * length:
            sep_in = r0 if sep_in is None else sep_in
            sep_out = r1
    separation = 0.0
    if sep_in is not None:
        base = math.pi * (sep_in**2 - sep_out**2)
        separation = base * 0.029 / math.sqrt(friction / base)     # Hoerner base drag
    return {"friction": friction, "separation": separation, "wetted_m2": wetted,
            "taper_deg": taper_max_angle_deg(d)}


def _junction_cda(thickness_ratio: float, chord: float, count: int, fillets: bool) -> float:
    """Hoerner: drag of a wing meeting a wall, coefficient 17 (t/c)^2 - 0.05 on thickness squared."""
    t = thickness_ratio * chord
    cda = count * max(0.0, 17.0 * thickness_ratio**2 - 0.05) * t * t
    return cda * (FILLET_REMAINING if fillets else 1.0)


# --- Whole aircraft ------------------------------------------------------------
PARTS = ["Wing skin and pressure (profile)", "Wing lift (induced)", "Fuselage skin",
         "Fuselage taper separation", "Tail", "Joints", "Gaps and fittings",
         "Stopped propeller"]


@dataclass(frozen=True)
class Drag:
    speed_ms: float
    cl: float
    parts_n: dict          # name -> newtons, in PARTS order
    total_n: float

    def share(self, name: str) -> float:
        return self.parts_n[name] / self.total_n


def drag(d: Design, mass_kg: float, v_ms: float, *, prop_folded: bool = False,
         wing_variant: str = "free", laminar_nose_m: float = 0.0) -> Drag:
    """Drag by source in steady flight at v_ms (level, or a shallow glide)."""
    q = 0.5 * RHO * v_ms**2
    s = d.wing_area_m2
    cl = mass_kg * G / (q * s)
    wing = _wing_profile_cda(d, cl, v_ms, wing_variant)
    induced = s * cl**2 / (math.pi * d.aspect_ratio * span_efficiency(d))
    fus = fuselage_cda(d, v_ms, laminar_nose_m)
    tail = tail_panel_dims(d)
    tail_chord = tail["area_m2"] / (2 * tail["length_mm"] / 1000)
    tail_cda = section_cd(d.tail_section, v_ms * tail_chord / NU_AIR, TAIL_CL) * tail["area_m2"]
    joints = (_junction_cda(section_thickness(d.wing_section), _chord(d, d.fuselage_dia_m / 2), 2,
                            d.junction_fillets)
              + _junction_cda(section_thickness(d.tail_section), tail["root_mm"] / 1000, 2,
                              d.junction_fillets))
    fittings = d.excrescence_fraction * (wing + fus["friction"] + tail_cda)
    values = [wing, induced, fus["friction"], fus["separation"], tail_cda, joints, fittings,
              FOLDED_PROP_CDA_M2 if prop_folded else 0.0]
    parts = {name: q * v for name, v in zip(PARTS, values)}
    return Drag(v_ms, cl, parts, sum(parts.values()))


def clean_mass_kg(d: Design) -> float:
    """All-up mass on the propeller alone, no ion equipment."""
    return mass_breakdown(d)["total"]


def fit_parabolic(d: Design, cl_range=(0.45, 1.0), points: int = 12) -> tuple[float, float]:
    """(cd0, Oswald factor) of the parabola closest to the build-up over the flying range.

    These are the two numbers Design carries for quav.sizing and the other
    modules. The Oswald factor comes out well below the lifting-line span
    efficiency because the sections' own drag rises with lift.
    """
    mass = clean_mass_kg(d)
    cls = np.linspace(*cl_range, points)
    cds = []
    for cl in cls:
        v = math.sqrt(2 * mass * G / (RHO * d.wing_area_m2 * cl))
        cds.append(drag(d, mass, v).total_n / (0.5 * RHO * v * v * d.wing_area_m2))
    k, cd0 = np.polyfit(cls**2, cds, 1)
    return float(cd0), float(1.0 / (math.pi * d.aspect_ratio * k))


def _sink(d: Design, mass: float, v: float, **kw) -> float:
    return drag(d, mass, v, prop_folded=True, **kw).total_n * v / (mass * G)


def glide_curve(d: Design, mass_kg: float | None = None, v_max_factor: float = 2.2,
                step_ms: float = 0.1, **kw) -> list[tuple[float, float]]:
    """(speed, sink rate) with the propeller folded, from SLOW_GLIDE_FACTOR x stall upward."""
    mass = clean_mass_kg(d) if mass_kg is None else mass_kg
    stall = stall_speed_ms(d, mass)
    out, v = [], SLOW_GLIDE_FACTOR * stall
    while v <= v_max_factor * stall:
        try:
            out.append((v, _sink(d, mass, v, **kw)))
        except SectionStalled:
            pass
        v += step_ms
    return out


@dataclass(frozen=True)
class Summary:
    mass_kg: float
    stall_ms: float
    speed_ms: float              # cruise and standard glide speed, GLIDE_SPEED_FACTOR x stall
    cruise: Drag                 # level, propeller running
    cruise_power_w: float        # electrical, propulsion only
    endurance_min: float
    prop_rpm: float
    prop_dba_100m: float
    glide: Drag                  # same speed, propeller folded
    glide_sink_ms: float
    glide_ratio: float
    glide_min_per_200m: float
    glide_airframe_db_100m: float
    slow_speed_ms: float         # speed of least sink at or above SLOW_GLIDE_FACTOR x stall
    slow_sink_ms: float
    slow_min_per_200m: float
    slow_airframe_db_100m: float
    best_glide_ratio: float
    best_glide_speed_ms: float
    cd0: float
    oswald: float


def summary(d: Design) -> Summary:
    """Glide time, sink rate, powered endurance and noise for one design, from the build-up."""
    from .prop import noise_dba, rpm_for_thrust
    from .quiet_modes import airframe_db_lilley
    mass = clean_mass_kg(d)
    stall = stall_speed_ms(d, mass)
    v = GLIDE_SPEED_FACTOR * stall
    cruise = drag(d, mass, v)
    power = cruise.total_n * v / PROP_EFFICIENCY
    endurance = d.battery_wh * BATTERY_USABLE / (power + d.payload_power_w + AVIONICS_W) * 60.0
    rpm = rpm_for_thrust(d.prop_dia_m, cruise.total_n, v)
    glide = drag(d, mass, v, prop_folded=True)
    sink = glide.total_n * v / (mass * G)
    curve = glide_curve(d, mass)
    slow_v, slow_sink = min(curve, key=lambda p: p[1])
    best_v, best_sink = max(curve, key=lambda p: p[0] / p[1])
    cd0, oswald = fit_parabolic(d)
    return Summary(mass, stall, v, cruise, power, endurance, rpm,
                   noise_dba(d.prop_dia_m, rpm, power), glide, sink, v / sink, 200.0 / sink / 60.0,
                   airframe_db_lilley(d, mass, v, 100.0), slow_v, slow_sink,
                   200.0 / slow_sink / 60.0, airframe_db_lilley(d, mass, slow_v, 100.0),
                   best_v / best_sink, best_v, cd0, oswald)


def steps(before: Design, after: Design) -> list[tuple[str, Design]]:
    """The change from one design to the other, applied one item at a time in a fixed order."""
    groups = [("Wing section", ("wing_section",)),
              ("Wing taper", ("taper",)),
              ("Longer pod-to-boom taper", ("pod_end_frac", "boom_start_frac")),
              ("Tail section and arm", ("tail_section", "tail_arm_m", "fuselage_len_m")),
              ("Filleted joints", ("junction_fillets",)),
              ("Sealed gaps, internal linkages", ("excrescence_fraction",))]
    out, current = [], before
    for label, fields in groups:
        changes = {f: getattr(after, f) for f in fields if getattr(after, f) != getattr(current, f)}
        if changes:
            current = dataclasses.replace(current, **changes)
            out.append((label, current))
    return out
