"""Sizing of an unarmed solar-electric observation aircraft for a given sensor payload.

Scales the NJ-1 layout (pod-and-boom, V-tail, folding tractor propeller) to carry
a stabilized camera of a chosen mass, adds solar cells to the wing, and answers:
how big, how fast, how much power, how long by day, whether it lasts the night,
and how loud the propeller is on the ground.

Drag comes from the component build-up in quav.drag, the propeller and its noise
from quav.prop, the airframe noise from quav.quiet_modes. Everything here is
model output at sea-level density under a clear sky; nothing has been measured.
"""
import math
from dataclasses import dataclass, replace

from .design import Design
from .drag import GLIDE_SPEED_FACTOR, drag
from .prop import noise_dba, rpm_for_thrust
from .quiet_modes import airframe_db_lilley
from .sizing import BATTERY_USABLE, G, PROP_EFFICIENCY, RHO, STRUCTURE_FRACTION

# --- Assumptions -----------------------------------------------------------------
MOTOR_KG_PER_KW = 0.5          # motor and controller; NJ-1 carries 0.18 kg for 350 W
CLIMB_MS = 2.0                 # climb rate the motor is sized for
FUSELAGE_LEN_PER_SPAN = 0.52   # NJ-1 proportions
TAIL_ARM_PER_SPAN = 0.34
PROP_DIA_PER_SPAN = 0.20
MIN_FUSELAGE_DIA_M = 0.13
TURRET_CLEARANCE_M = 0.03      # fuselage is this much wider than the camera ball
TURRET_CD = 0.40               # ball in the open, on its frontal area; assumed
TURRET_EXPOSED = 0.60          # share of the ball's frontal area below the fuselage; assumed

SOLAR_COVERAGE = 0.65          # share of wing area under cells (AtlantikSolar reached 0.78)
SOLAR_EFFICIENCY = 0.20        # 23.7 % cells less encapsulation, curvature, heat, tracker
SOLAR_KG_PER_M2 = 0.59         # encapsulated module, AtlantikSolar paper
SOLAR_TRACKER_KG_PER_KW = 0.5  # maximum-power-point tracker and wiring; assumed
CHARGE_EFFICIENCY = 0.95
SOLAR_CONSTANT = 1353.0
DIFFUSE_FRACTION = 0.10
SEASONS = {"midsummer": 23.44, "equinox": 0.0, "midwinter": -23.44}   # sun's declination, deg
LATITUDE_DEG = 32.0            # US south-west border
LB_PER_KG = 2.20462
FT_PER_M = 3.28084
PART_107_LIMIT_KG = 55.0 / LB_PER_KG


@dataclass(frozen=True)
class Spec:
    """What the aircraft must carry and how it may be launched."""
    name: str
    payload_kg: float
    payload_w: float              # sensor and video link draw; assumed, makers do not publish it
    turret_dia_m: float           # camera ball diameter, from a real product of that mass
    avionics_kg: float
    avionics_w: float
    stall_ms: float               # 10 m/s is the hand or bungee launch limit used for NJ-1
    aspect_ratio: float = 14.0
    battery_fraction: float = 0.35     # NJ-1 carries 38 % of its mass as battery
    battery_wh_per_kg: float = 250.0   # at pack level; AtlantikSolar flew 251 in 2015
    solar: bool = True


SPECS = {
    "1 kg": Spec("1 kg", 1.0, 15.0, 0.100, 0.30, 10.0, 10.0),
    "2 kg": Spec("2 kg", 2.0, 25.0, 0.147, 0.35, 12.0, 10.0),
    "5 kg": Spec("5 kg", 5.0, 50.0, 0.191, 0.60, 20.0, 12.0, aspect_ratio=16.0),
    "12 kg": Spec("12 kg", 12.0, 100.0, 0.260, 1.20, 40.0, 14.0, aspect_ratio=16.0),
}


@dataclass(frozen=True)
class Aircraft:
    spec: Spec
    design: Design
    mass_kg: float
    masses: dict                 # part -> kg, sums to mass_kg
    wing_area_m2: float
    cruise_ms: float
    drag_n: float                # airframe plus camera ball, level, at cruise
    glide_drag_n: float          # the same with the propeller stopped and folded
    propulsion_w: float          # electrical
    load_w: float                # propulsion + payload + avionics
    battery_wh: float
    motor_w: float
    solar_area_m2: float

    @property
    def span_m(self) -> float:
        return self.design.span_m

    @property
    def usable_wh(self) -> float:
        return self.battery_wh * BATTERY_USABLE

    @property
    def battery_hours(self) -> float:
        return self.usable_wh / self.load_w

    @property
    def glide_sink_ms(self) -> float:
        return self.glide_drag_n * self.cruise_ms / (self.mass_kg * G)


def turret_cda_m2(dia_m: float) -> float:
    return TURRET_CD * TURRET_EXPOSED * math.pi * dia_m**2 / 4.0


def _design(spec: Spec, area_m2: float) -> Design:
    span = math.sqrt(area_m2 * spec.aspect_ratio)
    return Design(span_m=span, aspect_ratio=spec.aspect_ratio,
                  fuselage_len_m=FUSELAGE_LEN_PER_SPAN * span,
                  fuselage_dia_m=max(MIN_FUSELAGE_DIA_M, spec.turret_dia_m + TURRET_CLEARANCE_M),
                  tail_arm_m=TAIL_ARM_PER_SPAN * span, prop_dia_m=PROP_DIA_PER_SPAN * span,
                  payload_mass_kg=spec.payload_kg, payload_power_w=spec.payload_w,
                  battery_wh_per_kg=spec.battery_wh_per_kg, ion_module=False)


def level_drag_n(d: Design, mass_kg: float, v_ms: float, turret_dia_m: float,
                 prop_folded: bool = False) -> float:
    q = 0.5 * RHO * v_ms**2
    return drag(d, mass_kg, v_ms, prop_folded=prop_folded).total_n + q * turret_cda_m2(turret_dia_m)


def size(spec: Spec, tol_kg: float = 1e-6) -> Aircraft:
    """Close the mass loop: wing area follows mass through the stall speed, and the
    solar array and motor follow the wing and the mass in turn."""
    left_for_fixed = 1.0 - STRUCTURE_FRACTION - spec.battery_fraction
    if left_for_fixed <= 0.05:
        raise ValueError(f"battery fraction {spec.battery_fraction:.2f} leaves no room for payload")
    mass = 4.0 * spec.payload_kg + 2.0
    for _ in range(200):
        area = 2.0 * mass * G / (RHO * spec.stall_ms**2 * Design.cl_max)
        d = _design(spec, area)
        v = GLIDE_SPEED_FACTOR * spec.stall_ms
        drag_n = level_drag_n(d, mass, v, spec.turret_dia_m)
        motor_w = (CLIMB_MS * mass * G + drag_n * v) / PROP_EFFICIENCY
        solar_area = SOLAR_COVERAGE * area if spec.solar else 0.0
        solar_kg = solar_area * (SOLAR_KG_PER_M2
                                 + SOLAR_TRACKER_KG_PER_KW * SOLAR_EFFICIENCY)   # tracker at 1 kW/m^2
        fixed = {"payload": spec.payload_kg, "avionics": spec.avionics_kg,
                 "motor": MOTOR_KG_PER_KW * motor_w / 1000.0, "solar": solar_kg}
        new_mass = sum(fixed.values()) / left_for_fixed
        if abs(new_mass - mass) < tol_kg:
            break
        mass = new_mass
    else:
        raise ValueError(f"{spec.name}: mass loop did not converge")
    battery_kg = spec.battery_fraction * mass
    masses = {"structure": STRUCTURE_FRACTION * mass, "battery": battery_kg, **fixed}
    propulsion = drag_n * v / PROP_EFFICIENCY
    glide = level_drag_n(d, mass, v, spec.turret_dia_m, prop_folded=True)
    d = replace(d, battery_wh=battery_kg * spec.battery_wh_per_kg, motor_max_w=motor_w)
    return Aircraft(spec, d, mass, masses, area, v, drag_n, glide, propulsion,
                    propulsion + spec.payload_w + spec.avionics_w,
                    battery_kg * spec.battery_wh_per_kg, motor_w, solar_area)


# --- Sun -------------------------------------------------------------------------
def sun_elevation_rad(latitude_deg: float, declination_deg: float, solar_hour: float) -> float:
    lat, dec = math.radians(latitude_deg), math.radians(declination_deg)
    hour_angle = math.radians(15.0 * (solar_hour - 12.0))
    return math.asin(math.sin(lat) * math.sin(dec)
                     + math.cos(lat) * math.cos(dec) * math.cos(hour_angle))


def clear_sky_w_m2(elevation_rad: float) -> float:
    """Sunlight on a level surface under a clear sky at sea level.

    Direct beam 1353 x 0.7^(AM^0.678) (Meinel), air mass from Kasten and Young,
    plus 10 % for diffuse light. No cloud, haze or terrain.
    """
    if elevation_rad <= 0.0:
        return 0.0
    deg = math.degrees(elevation_rad)
    air_mass = 1.0 / (math.sin(elevation_rad) + 0.50572 * (deg + 6.07995) ** -1.6364)
    beam = SOLAR_CONSTANT * 0.7 ** (air_mass**0.678)
    return (1.0 + DIFFUSE_FRACTION) * beam * math.sin(elevation_rad)


def solar_w(area_m2: float, latitude_deg: float, declination_deg: float, solar_hour: float) -> float:
    """Electrical power from a level array after the tracker."""
    elevation = sun_elevation_rad(latitude_deg, declination_deg, solar_hour % 24.0)
    return area_m2 * SOLAR_EFFICIENCY * clear_sky_w_m2(elevation)


def sunrise_hour(latitude_deg: float, declination_deg: float) -> float:
    x = -math.tan(math.radians(latitude_deg)) * math.tan(math.radians(declination_deg))
    return 12.0 - math.degrees(math.acos(max(-1.0, min(1.0, x)))) / 15.0


@dataclass(frozen=True)
class Day:
    season: str
    peak_w: float                 # array output at solar noon
    daily_wh: float               # array output over a clear day
    sun_covers_load_h: float      # hours per day the array alone carries the whole load
    launch_after_sunrise_h: float
    endurance_h: float            # from that launch on a full battery; capped at max_hours
    continuous: bool              # still flying at the cap and not losing charge day on day
    dawn_reserve: float           # lowest usable charge on the second night, share of usable


def fly_day(a: Aircraft, season: str, latitude_deg: float = LATITUDE_DEG,
            launch_after_sunrise_h: float = 0.0, max_hours: float = 96.0,
            step_h: float = 1.0 / 30.0) -> Day:
    """March the battery through clear days from a launch on a full charge."""
    dec = SEASONS[season]
    start = sunrise_hour(latitude_deg, dec) + launch_after_sunrise_h
    steps_per_day = round(24.0 / step_h)
    profile = [solar_w(a.solar_area_m2, latitude_deg, dec, start + (i + 0.5) * step_h)
               for i in range(steps_per_day)]
    daily = sum(profile) * step_h
    covers = sum(1 for p in profile if p >= a.load_w) * step_h
    charge, endurance, lows = a.usable_wh, max_hours, []
    for i in range(round(max_hours / step_h)):
        if i % steps_per_day == 0:
            lows.append(charge)
        net = profile[i % steps_per_day] - a.load_w
        charge += net * step_h * (CHARGE_EFFICIENCY if net > 0 else 1.0)
        charge = min(charge, a.usable_wh)
        lows[-1] = min(lows[-1], charge)
        if charge <= 0.0:
            endurance = (i + 1) * step_h
            break
    flying = endurance >= max_hours
    continuous = flying and lows[-1] >= lows[1] - 1e-6
    reserve = lows[1] / a.usable_wh if len(lows) > 1 and flying else 0.0
    return Day(season, solar_w(a.solar_area_m2, latitude_deg, dec, 12.0), daily, covers,
               launch_after_sunrise_h, endurance, continuous, reserve)


def best_day(a: Aircraft, season: str, latitude_deg: float = LATITUDE_DEG) -> Day:
    """The launch time, in whole hours after sunrise, that gives the longest flight."""
    return max((fly_day(a, season, latitude_deg, float(h)) for h in range(9)),
               key=lambda day: (day.endurance_h, -day.launch_after_sunrise_h))


# --- Noise -----------------------------------------------------------------------
def ground_noise(a: Aircraft, height_m: float) -> dict:
    """Level directly below the aircraft in level cruise. The propeller figure is the
    repository's general-aviation fit, +/-10 dB at this size; motor whine is left out."""
    rpm = rpm_for_thrust(a.design.prop_dia_m, a.drag_n, a.cruise_ms)
    return {"rpm": rpm,
            "prop_dba": noise_dba(a.design.prop_dia_m, rpm, a.propulsion_w, distance_m=height_m),
            "airframe_db": airframe_db_lilley(a.design, a.mass_kg, a.cruise_ms, height_m)}


# --- Checks against aircraft that have flown ---------------------------------------
def atlantiksolar_check() -> dict:
    """AtlantikSolar 2 (ETH Zurich, 2015): 6.93 kg, 5.69 m span, 0.305 m chord, 8.6 m/s.
    Its makers report 35 to 46 W total draw in calm air and 275 W peak from the array
    at 47 N in midsummer. Returns what this module predicts for the same aircraft."""
    span, chord, mass, v = 5.69, 0.305, 6.93, 8.6
    spec = Spec("AtlantikSolar", 0.0, 0.0, 0.0, 0.0, 6.0, 7.4, aspect_ratio=span / chord)
    d = _design(spec, span * chord)
    propulsion = level_drag_n(d, mass, v, 0.0) * v / PROP_EFFICIENCY
    cells_m2 = 88 * 0.125**2
    return {"total_w": propulsion + spec.avionics_w, "reported_w": (35.0, 46.0),
            "peak_solar_w": solar_w(cells_m2, 47.0, 23.44, 12.0), "reported_peak_w": 275.0}


def nj1_solar() -> dict:
    """The NJ-1 on main with cells added to its wing and nothing else changed."""
    from .sizing import AVIONICS_W, mass_breakdown, performance
    d = Design(ion_module=False)
    base = performance(d)
    area = SOLAR_COVERAGE * d.wing_area_m2
    extra = area * (SOLAR_KG_PER_M2 + SOLAR_TRACKER_KG_PER_KW * SOLAR_EFFICIENCY)
    heavy = replace(d, payload_mass_kg=d.payload_mass_kg + extra)   # cells carried like payload
    p = performance(heavy)
    load = p.cruise_power_w + d.payload_power_w + AVIONICS_W
    spec = Spec("NJ-1 + solar", d.payload_mass_kg, d.payload_power_w, 0.0, 0.0, AVIONICS_W,
                p.stall_ms, battery_wh_per_kg=d.battery_wh_per_kg)
    a = Aircraft(spec, heavy, p.mass_kg, mass_breakdown(heavy), d.wing_area_m2, p.cruise_ms,
                 p.cruise_drag_n, p.cruise_drag_n, p.cruise_power_w, load, d.battery_wh,
                 d.motor_max_w, area)
    return {"base": base, "base_load_w": base.cruise_power_w + d.payload_power_w + AVIONICS_W,
            "aircraft": a, "days": {s: best_day(a, s) for s in SEASONS}}
