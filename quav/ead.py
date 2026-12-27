"""One-dimensional model of an electroaerodynamic (ion-wind) thruster.

Each stage is one thin emitter wire and one airfoil collector of length
span_m, separated by gap_m. The model is the textbook corona picture:

* Corona starts at the onset voltage V0 (Peek's law for a thin wire).
* Current per unit length follows Townsend's law, i = C e0 mu V (V - V0) / d^2.
* Force on the air equals charge times field: thrust per unit length = i d / mu,
  so thrust-to-power at rest is 1 / (mu E).
* In flight the ions are swept along with the air, raising current and power
  for the same thrust: thrust-to-power = 1 / (mu E + v).

It ignores electrode shape details, humidity, altitude and stage-to-stage
field interaction beyond a fixed loss factor, so treat it as a screening
tool. Anything it suggests needs a bench test.
"""
import math
from dataclasses import dataclass

EPS0 = 8.854e-12
ION_MOBILITY = 2.0e-4          # m^2/(V s), positive ions in air
TOWNSEND_C = 0.9
SPARKOVER_FIELD = 1.0e6        # V/m average; non-uniform gaps arc well below 3 MV/m
STAGE_LOSS = 0.85              # each extra stage adds 85 % of the one before
ELECTRODE_KG_PER_M = 0.02
CONVERTER_KG_PER_KW = 0.9      # MIT 2018 converter was about 1.15 kW/kg
CONVERTER_MIN_KG = 0.1
CONVERTER_EFFICIENCY = 0.85    # assumed; small high-voltage converters vary widely
COLLECTOR_CHORD_M = 0.030
STAGE_CLEARANCE_M = 0.030      # collector trailing edge to next emitter
COLLECTOR_CD = 0.04            # thin airfoil at low Reynolds number
WIRE_CD = 1.0
RHO = 1.225


@dataclass(frozen=True)
class EadGeometry:
    gap_m: float
    emitter_radius_m: float
    pair_spacing_m: float  # stage pitch: emitter-to-emitter distance along the flow
    span_m: float
    stages: int


@dataclass(frozen=True)
class EadResult:
    thrust_n: float
    power_w: float
    thrust_per_power_n_per_kw: float
    current_a: float
    mass_kg: float
    drag_n: float
    field_v_per_m: float
    valid: bool
    reason: str

    @property
    def net_thrust_n(self) -> float:
        return self.thrust_n - self.drag_n

    @property
    def input_power_w(self) -> float:
        """Electrical power drawn from the battery, including converter loss."""
        return self.power_w / CONVERTER_EFFICIENCY


def min_stage_pitch(gap_m: float) -> float:
    return gap_m + COLLECTOR_CHORD_M


def default_stage_pitch(gap_m: float) -> float:
    return min_stage_pitch(gap_m) + STAGE_CLEARANCE_M


def peek_field(radius_m: float) -> float:
    """Surface field at which a thin wire in air starts corona (Peek's law, SI units)."""
    return 3.0e6 * (1.0 + 0.0301 / math.sqrt(radius_m))


def onset_voltage(g: EadGeometry) -> float:
    r = g.emitter_radius_m
    return peek_field(r) * r * math.log(g.gap_m / r)


def stage_factor(stages: int) -> float:
    return sum(STAGE_LOSS**k for k in range(stages))


def _drag(g: EadGeometry, v_ms: float) -> float:
    q = 0.5 * RHO * v_ms**2
    length = g.span_m * g.stages
    return q * length * (COLLECTOR_CHORD_M * COLLECTOR_CD + 2 * g.emitter_radius_m * WIRE_CD)


def ead_performance(g: EadGeometry, voltage_v: float, v_ms: float = 0.0,
                    mobility: float = ION_MOBILITY) -> EadResult:
    if g.gap_m <= 0 or g.emitter_radius_m <= 0 or g.span_m <= 0 or g.stages < 1:
        raise ValueError(f"non-physical geometry: {g}")
    if g.emitter_radius_m >= g.gap_m:
        raise ValueError("emitter radius must be much smaller than the gap")
    if g.stages > 1 and g.pair_spacing_m < min_stage_pitch(g.gap_m) - 1e-9:
        raise ValueError(
            f"pair_spacing_m {g.pair_spacing_m:.3f} m is shorter than gap plus collector "
            f"chord ({min_stage_pitch(g.gap_m):.3f} m): stages would overlap")

    field = voltage_v / g.gap_m
    drag = _drag(g, v_ms)
    idle_mass = ELECTRODE_KG_PER_M * g.span_m * g.stages + CONVERTER_MIN_KG

    def off(reason: str) -> EadResult:
        return EadResult(0.0, 0.0, 0.0, 0.0, idle_mass, drag, field, False, reason)

    v0 = onset_voltage(g)
    if voltage_v <= v0:
        return off(f"below corona onset ({v0 / 1e3:.1f} kV)")
    if field > SPARKOVER_FIELD:
        return off(f"breakdown: average field {field / 1e6:.2f} MV/m exceeds "
                   f"{SPARKOVER_FIELD / 1e6:.1f} MV/m")

    i_static = TOWNSEND_C * EPS0 * mobility * voltage_v * (voltage_v - v0) / g.gap_m**2
    thrust_per_m = i_static * g.gap_m / mobility
    thrust = thrust_per_m * g.span_m * stage_factor(g.stages)
    drift = mobility * field
    current = i_static * (1.0 + v_ms / drift) * g.span_m * g.stages
    power = current * voltage_v
    mass = (ELECTRODE_KG_PER_M * g.span_m * g.stages
            + max(CONVERTER_MIN_KG, CONVERTER_KG_PER_KW * power / 1000.0))
    return EadResult(thrust, power, thrust / power * 1000.0, current, mass, drag,
                     field, True, "ok")
