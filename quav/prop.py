"""Propeller operating point and a rough far-field noise estimate."""
import math

from .design import Design
from .sizing import PROP_EFFICIENCY, RHO, Performance

SPEED_OF_SOUND = 343.0
FIGURE_OF_MERIT = 0.65
CT_STATIC = 0.11   # static thrust coefficient of a coarse-pitch folding propeller
J_ZERO_THRUST = 1.0  # advance ratio at which thrust falls to zero (pitch/diameter ~ 1)
NOISE_DISTANCE_M = 100.0


def tip_mach(dia_m: float, rpm: float, v_ms: float = 0.0) -> float:
    return math.hypot(math.pi * dia_m * rpm / 60.0, v_ms) / SPEED_OF_SOUND


def thrust_n(dia_m: float, rpm: float, v_ms: float, rho: float = RHO) -> float:
    """Thrust from a linear thrust-coefficient curve, CT = CT0 (1 - J / J0)."""
    n = rpm / 60.0
    if n <= 0:
        return 0.0
    j = v_ms / (n * dia_m)
    return max(0.0, CT_STATIC * (1.0 - j / J_ZERO_THRUST)) * rho * n**2 * dia_m**4


def rpm_for_thrust(dia_m: float, thrust: float, v_ms: float, rho: float = RHO) -> float:
    """Invert thrust_n: positive root of the quadratic in revolutions per second."""
    a = CT_STATIC * rho * dia_m**4
    b = CT_STATIC * rho * dia_m**3 * v_ms / J_ZERO_THRUST
    n = (b + math.sqrt(b * b + 4.0 * a * thrust)) / (2.0 * a)
    return n * 60.0


def shaft_power_w(dia_m: float, thrust: float, v_ms: float, rho: float = RHO) -> float:
    """Momentum-theory power: useful power plus induced loss over a figure of merit."""
    area = math.pi * dia_m**2 / 4.0
    v_induced = 0.5 * (-v_ms + math.sqrt(v_ms**2 + 2.0 * thrust / (rho * area)))
    return thrust * v_ms + thrust * v_induced / FIGURE_OF_MERIT


def noise_dba(dia_m: float, rpm: float, power_w: float, blades: int = 2,
              distance_m: float = NOISE_DISTANCE_M) -> float:
    """Indicative A-weighted level at distance_m.

    Empirical general-aviation propeller formula (as given in Ruijgrok,
    "Elements of Aviation Acoustics"; power in kW, lengths in m):
        L = 83.4 + 15.3 log10(P) - 20 log10(D) + 38.5 Mt - 3 (B - 2) - 20 log10(r)
    It was fitted to engines of tens to hundreds of kW, so using it at tens of
    watts is a large extrapolation: treat results as +/-10 dB and as a way to
    compare designs, not as a prediction. Excludes motor and airframe noise.
    """
    mt = tip_mach(dia_m, rpm)
    return (83.4 + 15.3 * math.log10(max(power_w, 1e-3) / 1000.0)
            - 20.0 * math.log10(dia_m) + 38.5 * mt - 3.0 * (blades - 2)
            - 20.0 * math.log10(distance_m))


def prop_report(d: Design, p: Performance) -> dict:
    cruise_thrust = p.cruise_drag_n
    climb_thrust = d.motor_max_w * PROP_EFFICIENCY / p.cruise_ms
    cruise_rpm = rpm_for_thrust(d.prop_dia_m, cruise_thrust, p.cruise_ms)
    climb_rpm = rpm_for_thrust(d.prop_dia_m, climb_thrust, p.cruise_ms)
    return {
        "cruise_rpm": cruise_rpm,
        "climb_rpm": climb_rpm,
        "cruise_tip_mach": tip_mach(d.prop_dia_m, cruise_rpm, p.cruise_ms),
        "climb_tip_mach": tip_mach(d.prop_dia_m, climb_rpm, p.cruise_ms),
        "cruise_dba_100m": noise_dba(d.prop_dia_m, cruise_rpm,
                                     shaft_power_w(d.prop_dia_m, cruise_thrust, p.cruise_ms)),
        "climb_dba_100m": noise_dba(d.prop_dia_m, climb_rpm, d.motor_max_w),
        "noise_distance_m": NOISE_DISTANCE_M,
    }
