"""Wing-integrated ion thruster: emitter wire ahead of the leading edge, wing skin as collector.

Section coordinates: wing leading edge at (0, 0), x aft, y up. The whole wing
skin is treated as a grounded conductor. Results are per metre of span on the
mean-chord section and are scaled by the exposed span.

Not modelled: the ion wind blowing onto and over the wing (it may add skin
friction or energise the boundary layer), so the aerodynamic polar is the
clean one. That is the largest unknown in every number produced here.
"""
import math
from dataclasses import dataclass

import numpy as np

from .design import Design
from .ead import (CONVERTER_EFFICIENCY, CONVERTER_KG_PER_KW, CONVERTER_MIN_KG, SPARKOVER_FIELD,
                  WIRE_CD)
from .field2d import FieldResult, Grid, Wire, min_gap, simulate
from .shapes import airfoil, circle, union
from .sizing import (AVIONICS_W, BATTERY_USABLE, RHO, level_drag_n, mass_breakdown,
                     stall_speed_ms)

WING_SECTION = "4412"
EMITTER_RADIUS_M = 2.0e-5
MARGIN_M = 0.30                 # clear space around the electrodes; thrust moves ~3 % beyond this
WIRE_KG_PER_M = 0.002           # emitter wire plus standoffs, per metre of span
ION_WIRING_KG = 0.05            # high-voltage leads and insulation
MIN_SPEED_FACTOR = 1.2          # cruise must be at least this multiple of stall speed
REAR_COLLECTOR_RADIUS_M = 0.005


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

    @property
    def usable(self) -> bool:
        """Only converged, non-arcing runs with an active discharge may be reported."""
        return (not self.arcs) and self.converged and bool(self.thrust_n_per_m)

    @property
    def input_power_w_per_m(self) -> float:
        return self.power_w_per_m / CONVERTER_EFFICIENCY


def exposed_span_m(d: Design) -> float:
    return d.span_m - d.fuselage_dia_m


def simulate_wing(d: Design, gap_m: float, z_m: float, voltage_v: float, v_ms: float,
                  h: float = 0.002, rear: tuple[float, float] | None = None) -> WingRun:
    """One leading-edge stage. rear=(s, g) adds a second wire s behind the trailing
    edge with its own rod collector a further g behind that wire."""
    chord = d.mean_chord_m
    mask = airfoil(WING_SECTION, chord, 0.0, 0.0)
    wires = [Wire(-gap_m, z_m, EMITTER_RADIUS_M, voltage_v)]
    x_max = chord
    if rear is not None:
        s, g = rear
        wires.append(Wire(chord + s, 0.0, EMITTER_RADIUS_M, voltage_v))
        centre = chord + s + g + REAR_COLLECTOR_RADIUS_M
        mask = union(mask, circle(centre, 0.0, REAR_COLLECTOR_RADIUS_M))
        x_max = centre + REAR_COLLECTOR_RADIUS_M
    x_min = min(-gap_m, 0.0)
    half_height = MARGIN_M + abs(z_m)
    # snap the box to the grid so the wire sits on a node
    grid = Grid(-math.ceil((MARGIN_M - x_min) / h) * h, math.ceil((x_max + MARGIN_M) / h) * h,
                -math.ceil(half_height / h) * h, math.ceil(half_height / h) * h, h)
    for w in wires:
        if bool(mask(*[np.array([c]) for c in (w.x, w.y)])[0]):
            raise ValueError(f"wire at ({w.x:.3f}, {w.y:.3f}) lies inside a collector")
    gaps = [min_gap(grid, w, mask) for w in wires]
    run = WingRun(gap_m, z_m, voltage_v, v_ms, min(gaps),
                  arcs=min(gaps) > 0 and voltage_v / min(gaps) > SPARKOVER_FIELD)
    if run.arcs:
        return run
    res = simulate(grid, wires, mask, v_ms=v_ms)
    wire_drag = 0.5 * RHO * v_ms**2 * 2 * EMITTER_RADIUS_M * WIRE_CD * len(wires)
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


def ion_system_mass(d: Design, discharge_w: float) -> tuple[float, float]:
    converter = max(CONVERTER_MIN_KG, CONVERTER_KG_PER_KW * discharge_w / 1000.0)
    return converter + WIRE_KG_PER_M * exposed_span_m(d) + ION_WIRING_KG, converter


def ion_cruise(d: Design, curve, v_ms: float) -> IonCruise:
    """Does ion thrust alone hold level flight at v_ms after a boosted launch?

    curve: (voltage, net thrust N per metre, discharge power W per metre) points
    for one electrode layout at v_ms. The motor is removed; converter mass and
    efficiency use the same assumptions as the 1D model.
    """
    span = exposed_span_m(d)
    pts = sorted(curve)

    def state(volts, t_per_m, p_per_m):
        discharge = p_per_m * span
        ion_mass, converter = ion_system_mass(d, discharge)
        mass = mass_breakdown(d, ion_mass_kg=ion_mass, motor_esc_kg=0.0)["total"]
        return {"v": volts, "thrust": t_per_m * span, "drag": level_drag_n(d, mass, v_ms),
                "discharge": discharge, "converter": converter, "mass": mass}

    states = [state(*p) for p in pts]
    stall = stall_speed_ms(d, states[0]["mass"])
    if v_ms < MIN_SPEED_FACTOR * stall:
        raise ValueError(f"{v_ms:.1f} m/s is below {MIN_SPEED_FACTOR} x stall speed "
                         f"({stall:.1f} m/s)")
    margins = [s["thrust"] - s["drag"] for s in states]
    hit = next((i for i, m in enumerate(margins) if m >= 0), None)
    if hit is None:
        best = max(range(len(states)), key=lambda i: margins[i])
        s = states[best]
        return IonCruise(False, v_ms, None, s["thrust"], s["drag"], -margins[best],
                         None, None, None, s["mass"], None)
    if hit == 0:
        s = states[0]
    else:  # interpolate to the voltage where thrust equals drag
        f = -margins[hit - 1] / (margins[hit] - margins[hit - 1])
        s = state(*[a + f * (b - a) for a, b in zip(pts[hit - 1], pts[hit])])
        s["thrust"] = s["drag"]
    input_w = s["discharge"] / CONVERTER_EFFICIENCY
    endurance = d.battery_wh * BATTERY_USABLE / (input_w + d.payload_power_w + AVIONICS_W) * 60.0
    return IonCruise(True, v_ms, s["v"], s["thrust"], s["drag"], 0.0, s["discharge"], input_w,
                     s["converter"], s["mass"], endurance)
