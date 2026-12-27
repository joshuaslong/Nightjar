"""Wing-integrated ion thruster: emitter wire ahead of the leading edge, wing skin as collector.

Section coordinates: wing leading edge at (0, 0), x aft, y up. The whole wing
skin is treated as a grounded conductor. Results are per metre of span on the
mean-chord section and are scaled by the exposed span.

The thrust and drag here use the clean aerodynamic polar. What the ion wind
does to the wing's own drag and lift is handled separately in ion_wind.py,
from flow simulations, and applied to the thrust curve by build.wing_study.
"""
import math
from dataclasses import dataclass

import numpy as np

from .design import Design
from .ead import (CONVERTER_EFFICIENCY, CONVERTER_KG_PER_KW, CONVERTER_MIN_KG, SPARKOVER_FIELD,
                  WIRE_CD)
from .field2d import FieldResult, Grid, Wire, simulate
from .geometry import section_points
from .shapes import circle, naca4, polygon_mask, union
from .sizing import (AVIONICS_W, BATTERY_USABLE, RHO, level_drag_n, mass_breakdown,
                     stall_speed_ms)

WING_SECTION = "4412"
EMITTER_RADIUS_M = 2.0e-5
MARGIN_M = 0.90                 # clear space around the electrodes; see the box-size check in the report
WIRE_KG_PER_M = 0.002           # emitter wire plus standoffs, per metre of span
ION_WIRING_KG = 0.05            # high-voltage leads and insulation
MIN_SPEED_FACTOR = 1.2          # cruise must be at least this multiple of stall speed
REAR_COLLECTOR_RADIUS_M = 0.005
REAR_COLLECTOR_CD = 1.0         # bare rod; a streamlined collector might reach about 0.1
REAR_COLLECTOR_KG_PER_M = 0.02
ARC_MARGIN = 0.9                # operate at no more than this fraction of the arcing screen


@dataclass
class WingRun:
    gap_m: float
    z_m: float
    voltage_v: float
    v_ms: float
    min_gap_m: float
    arcs: bool
    converged: bool = False
    thrust_n_per_m: float | None = None
    net_thrust_n_per_m: float | None = None
    lift_n_per_m: float | None = None
    power_w_per_m: float | None = None
    collected_fraction: float | None = None
    currents_a_per_m: list[float] | None = None
    field: FieldResult | None = None
    extra_mass_kg_per_m: float = 0.0   # rear wire and collector, when fitted

    @property
    def usable(self) -> bool:
        """Only converged, non-arcing runs with an active discharge may be reported."""
        return (not self.arcs) and self.converged and bool(self.thrust_n_per_m)

    @property
    def input_power_w_per_m(self) -> float:
        return self.power_w_per_m / CONVERTER_EFFICIENCY


def exposed_span_m(d: Design) -> float:
    return d.span_m - d.fuselage_dia_m


def section_surfaces(section: str, n: int = 80):
    """Upper and lower surface points of a section on a unit chord, n intervals each,
    cosine-spaced. Four-digit NACA codes are generated; named sections (for example
    "sd7037") come from the stored coordinates, interpolated in the cosine variable so the
    leading edge stays round."""
    code = section.lower().removeprefix("naca")
    if code.isdigit() and len(code) == 4:
        return naca4(code, n)
    from scipy.interpolate import PchipInterpolator
    upper, lower = section_points(section)
    theta = lambda pts: np.arccos(np.clip(1.0 - 2.0 * np.array([p[0] for p in pts]), -1.0, 1.0))
    t = np.pi * np.arange(n + 1) / n
    x = 0.5 * (1.0 - np.cos(t))
    out = []
    for pts in (upper, lower):
        y = PchipInterpolator(theta(pts), [p[1] for p in pts])(t)
        y[0] = y[-1] = 0.0
        out.append(list(zip(x.tolist(), y.tolist())))
    return out[0], out[1]


def section_mask(section: str, chord: float):
    return polygon_mask(*section_surfaces(section, 80), chord, 0.0, 0.0)


def _distance_to_wing(chord: float, x: float, y: float, section: str = WING_SECTION) -> float:
    """Shortest distance from a point to the wing surface (dense polygon approximation)."""
    upper, lower = section_surfaces(section, 200)
    pts = np.array(upper + lower) * chord
    return float(np.hypot(pts[:, 0] - x, pts[:, 1] - y).min())


def max_voltage(gap_m: float) -> float:
    """Highest operating voltage for a gap: ARC_MARGIN of the arcing screen."""
    return ARC_MARGIN * SPARKOVER_FIELD * gap_m


def simulate_wing(d: Design, gap_m: float, z_m: float, voltage_v: float, v_ms: float,
                  h: float = 0.002, rear: tuple[float, float] | None = None,
                  margin_m: float = MARGIN_M, section: str = WING_SECTION) -> WingRun:
    """One leading-edge stage. rear=(s, g) adds a second wire s behind the trailing
    edge with its own rod collector a further g behind that wire."""
    chord = d.mean_chord_m
    mask = section_mask(section, chord)
    wires = [Wire(-gap_m, z_m, EMITTER_RADIUS_M, voltage_v)]
    x_max = chord
    if rear is not None:
        s, g = rear
        wires.append(Wire(chord + s, 0.0, EMITTER_RADIUS_M, voltage_v))
        centre = chord + s + g + REAR_COLLECTOR_RADIUS_M
        mask = union(mask, circle(centre, 0.0, REAR_COLLECTOR_RADIUS_M))
        x_max = centre + REAR_COLLECTOR_RADIUS_M
    for w in wires:
        if bool(mask(np.array([w.x]), np.array([w.y]))[0]):
            raise ValueError(f"wire at ({w.x:.3f}, {w.y:.3f}) lies inside a collector")
    # Box edges are whole cells away from the leading-edge wire, so it sits on a node.
    cells = math.ceil(margin_m / h)
    grid = Grid(-gap_m - cells * h, -gap_m + math.ceil((x_max + gap_m + margin_m) / h) * h,
                z_m - cells * h, z_m + cells * h, h)
    gaps = [_distance_to_wing(chord, w.x, w.y, section) for w in wires]
    if rear is not None:
        gaps.append(rear[1])   # rear wire to its own collector
    run = WingRun(gap_m, z_m, voltage_v, v_ms, min(gaps),
                  arcs=voltage_v / max(min(gaps), 1e-9) > SPARKOVER_FIELD)
    if run.arcs:
        return run
    res = simulate(grid, wires, mask, v_ms=v_ms)
    q = 0.5 * RHO * v_ms**2
    wire_drag = q * 2 * EMITTER_RADIUS_M * WIRE_CD * len(wires)
    if rear is not None:   # the added collector rod sits in the free stream
        wire_drag += q * 2 * REAR_COLLECTOR_RADIUS_M * REAR_COLLECTOR_CD
        run.extra_mass_kg_per_m = WIRE_KG_PER_M + REAR_COLLECTOR_KG_PER_M
    run.converged = res.converged
    run.thrust_n_per_m = res.thrust_n_per_m
    run.net_thrust_n_per_m = res.thrust_n_per_m - wire_drag
    run.lift_n_per_m = res.lift_n_per_m
    run.power_w_per_m = res.power_w_per_m
    run.collected_fraction = res.collected_fraction
    run.currents_a_per_m = res.currents_a_per_m
    run.field = res
    return run


def sweep(d: Design, v_ms: float, gaps, zs, voltages, h: float = 0.002) -> list[WingRun]:
    """All usable (converged, non-arcing, discharging) runs over the given ranges."""
    runs = [simulate_wing(d, g, z, v, v_ms, h) for g in gaps for z in zs for v in voltages]
    return [r for r in runs if r.usable]


@dataclass(frozen=True)
class IonCruise:
    closes: bool
    speed_ms: float
    voltage_v: float | None
    thrust_n: float
    drag_n: float
    shortfall_n: float
    discharge_power_w: float | None
    input_power_w: float | None
    converter_kg: float | None
    mass_kg: float
    endurance_min: float | None
    too_heavy: bool = False   # enough thrust exists only at a mass that cannot fly this slowly


def ion_system_mass(d: Design, discharge_w: float,
                    extra_kg_per_m: float = 0.0) -> tuple[float, float]:
    converter = max(CONVERTER_MIN_KG, CONVERTER_KG_PER_KW * discharge_w / 1000.0)
    electrodes = (WIRE_KG_PER_M + extra_kg_per_m) * exposed_span_m(d)
    return converter + electrodes + ION_WIRING_KG, converter


def ion_cruise(d: Design, curve, v_ms: float, extra_kg_per_m: float = 0.0) -> IonCruise:
    """Does ion thrust alone hold level flight at v_ms after a boosted launch?

    curve: (voltage, net thrust N per metre, discharge power W per metre) points
    for one electrode layout at v_ms. The motor is removed; converter mass and
    efficiency use the same assumptions as the 1D model.
    """
    span = exposed_span_m(d)
    pts = sorted(curve)

    def state(volts, t_per_m, p_per_m):
        discharge = p_per_m * span
        ion_mass, converter = ion_system_mass(d, discharge, extra_kg_per_m)
        mass = mass_breakdown(d, ion_mass_kg=ion_mass, motor_esc_kg=0.0)["total"]
        return {"v": volts, "thrust": t_per_m * span, "drag": level_drag_n(d, mass, v_ms),
                "discharge": discharge, "converter": converter, "mass": mass}

    states = [state(*p) for p in pts]

    def flyable(st):   # heavier converters raise the stall speed
        return v_ms >= MIN_SPEED_FACTOR * stall_speed_ms(d, st["mass"])

    lightest = mass_breakdown(d, ion_mass_kg=ion_system_mass(d, 0.0, extra_kg_per_m)[0],
                              motor_esc_kg=0.0)["total"]
    if v_ms < MIN_SPEED_FACTOR * stall_speed_ms(d, lightest):
        raise ValueError(f"{v_ms:.1f} m/s is below {MIN_SPEED_FACTOR} x stall speed "
                         f"({stall_speed_ms(d, lightest):.1f} m/s)")
    margins = [st["thrust"] - st["drag"] for st in states]
    hit = next((i for i, m in enumerate(margins) if m >= 0), None)
    s = None
    if hit == 0:
        s = states[0]
    elif hit is not None:   # interpolate to the voltage where thrust equals drag
        f = -margins[hit - 1] / (margins[hit] - margins[hit - 1])
        s = state(*[a + f * (b - a) for a, b in zip(pts[hit - 1], pts[hit])])
        s["thrust"] = s["drag"]
    if s is not None and not flyable(s):
        # thrust suffices only with a converter so heavy the aircraft stalls at this speed
        return IonCruise(False, v_ms, None, s["thrust"], s["drag"], math.inf,
                         None, None, None, s["mass"], None, too_heavy=True)
    if s is None:
        best = max(range(len(states)), key=lambda i: margins[i])
        st = states[best]
        return IonCruise(False, v_ms, None, st["thrust"], st["drag"], -margins[best],
                         None, None, None, st["mass"], None)
    input_w = s["discharge"] / CONVERTER_EFFICIENCY
    endurance = d.battery_wh * BATTERY_USABLE / (input_w + d.payload_power_w + AVIONICS_W) * 60.0
    return IonCruise(True, v_ms, s["v"], s["thrust"], s["drag"], 0.0, s["discharge"], input_w,
                     s["converter"], s["mass"], endurance)
