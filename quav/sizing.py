"""Mass build-up and point performance from a parabolic drag polar."""
import math
from dataclasses import dataclass

from .design import Design

RHO = 1.225  # sea-level air density, kg/m^3
G = 9.80665
STRUCTURE_FRACTION = 0.35
MOTOR_ESC_KG = 0.18
AVIONICS_KG = 0.15
AVIONICS_W = 5.0
PROP_EFFICIENCY = 0.60
BATTERY_USABLE = 0.85
MAX_STALL_MS = 10.0  # hand / bungee launch limit
MIN_CLIMB_MS = 1.5
MAX_MASS_KG = 3.5


class DesignDoesNotClose(ValueError):
    """The aircraft cannot fly as specified; the message names the failing margin."""


@dataclass(frozen=True)
class Performance:
    mass_kg: float
    stall_ms: float
    cruise_ms: float
    best_ld: float
    cruise_power_w: float  # electrical, propulsion only
    endurance_min: float
    climb_ms: float
    cruise_drag_n: float


def mass_breakdown(d: Design, ion_mass_kg: float = 0.0) -> dict[str, float]:
    fixed = {
        "battery": d.battery_wh / d.battery_wh_per_kg,
        "motor_esc": MOTOR_ESC_KG,
        "avionics": AVIONICS_KG,
        "payload": d.payload_mass_kg,
        "ion": ion_mass_kg,
    }
    total = sum(fixed.values()) / (1.0 - STRUCTURE_FRACTION)
    return {"structure": STRUCTURE_FRACTION * total, **fixed, "total": total}


def performance(d: Design, ion_mass_kg: float = 0.0, ion_drag_n: float = 0.0) -> Performance:
    if not d.ion_module and (ion_mass_kg or ion_drag_n):
        raise ValueError("ion mass/drag given but Design.ion_module is False")
    mass = mass_breakdown(d, ion_mass_kg)["total"]
    if mass > MAX_MASS_KG:
        raise DesignDoesNotClose(f"mass {mass:.2f} kg exceeds the {MAX_MASS_KG} kg limit")
    weight = mass * G
    s = d.wing_area_m2
    k = 1.0 / (math.pi * d.aspect_ratio * d.oswald)

    stall = math.sqrt(2 * weight / (RHO * s * d.cl_max))
    if stall > MAX_STALL_MS:
        raise DesignDoesNotClose(
            f"stall speed {stall:.1f} m/s exceeds the {MAX_STALL_MS} m/s launch limit"
        )

    cl_min_power = math.sqrt(3 * d.cd0 / k)
    v_min_power = math.sqrt(2 * weight / (RHO * s * cl_min_power))
    cruise = max(1.15 * v_min_power, 1.3 * stall)

    q = 0.5 * RHO * cruise**2
    cl = weight / (q * s)
    drag = q * s * (d.cd0 + k * cl**2) + ion_drag_n
    cruise_power = drag * cruise / PROP_EFFICIENCY

    climb = (d.motor_max_w * PROP_EFFICIENCY - drag * cruise) / weight
    if climb < MIN_CLIMB_MS:
        raise DesignDoesNotClose(
            f"climb rate {climb:.2f} m/s is below the {MIN_CLIMB_MS} m/s minimum "
            f"(motor {d.motor_max_w:.0f} W)"
        )

    total_power = cruise_power + d.payload_power_w + AVIONICS_W
    endurance_min = d.battery_wh * BATTERY_USABLE / total_power * 60.0
    best_ld = 1.0 / (2.0 * math.sqrt(d.cd0 * k))
    return Performance(mass, stall, cruise, best_ld, cruise_power, endurance_min, climb, drag)
