"""Sizing of an unarmed solar aircraft that stays up through the night, day after day.

quav.patrol sizes a daytime aircraft from shares of weight (35 % structure, a chosen
battery share). That is the wrong tool for night flight: the answer turns on how light
the wing can be built and how much of the weight can be battery, which shares of
weight fix in advance. This module weighs the aircraft part by part instead, with the
structure calibrated on AtlantikSolar (ETH Zurich, 81 hours in 2015), and asks one
question of each candidate: on a given day at a given latitude, does the sun put back
by day what the night took out, and how much is left in the battery at dawn?

Drag comes from quav.drag through quav.patrol, the sun from quav.patrol. Everything is
model output at sea-level density. Nothing here has been built or measured.
"""
import math
from dataclasses import dataclass, replace

from . import patrol as P
from .sizing import G, PROP_EFFICIENCY, RHO

# --- AtlantikSolar as flown, Oettershagen et al., J. Field Robotics, tables 1, 2 and 4 ---
AS_MASS_KG = 6.93
AS_SPAN_M = 5.69
AS_CHORD_M = 0.305
AS_STRUCTURE_KG = 1.52
AS_BATTERY_KG = 2.92
AS_BATTERY_WH = 733.0
AS_CELLS_M2 = 88 * 0.125**2
AS_AVIONICS_W = 6.0
AS_LATITUDE_DEG = 47.6
AS_FLIGHT_DAY = 196              # 15 July
AS_MIN_CHARGE = (0.35, 0.43)     # lowest state of charge on the three nights, reported
AS_FULL_AT_SOLAR_HOUR = 11.9     # mean time the battery was full again, reported

# --- Structure (assumed split, calibrated to AtlantikSolar's 1.52 kg) ---------------------
SHELL_KG_PER_M2 = 0.52           # skins, ribs, tail and pod per m2 of wing: 60 % of the 1.52 kg
AS_SPAR_KG = 0.61                # the other 40 %: spar caps, webs and joiners
STRUCTURE_FACTOR_RESEARCH = 1.0  # a hand-built record aircraft, flown gently in fair weather
STRUCTURE_FACTOR_PRODUCT = 1.3   # assumed: gust margin, hatches, repairable skins, landing skid

# --- Fixed equipment (assumed unless noted) ------------------------------------------------
AVIONICS_KG = 0.60               # AtlantikSolar: 0.59 kg
WIRING_KG_PER_M_SPAN = 0.11      # AtlantikSolar: 0.63 kg of cables and fittings on 5.69 m
PROPULSION_KG_PER_KG = 0.04      # motor, gearbox, propeller; AtlantikSolar: 0.28 kg on 6.93 kg
AVIONICS_W = 8.0                 # autopilot, GPS, telemetry and lights; AtlantikSolar drew 6 W
CL_MAX = 1.2                     # as quav.design; AtlantikSolar's 7.4 m/s stall implies 1.18
SPEED_OVER_STALL = 1.16          # AtlantikSolar cruised at 8.6 m/s on a 7.4 m/s stall
CHARGE_EFFICIENCY = 0.95
CLIMB_EFFICIENCY = 0.50          # battery to height when climbing on spare sun; assumed
SOLAR_CHAIN = 0.20 / 0.237       # module rating to power at the battery, as quav.patrol
TRACKER_KG_PER_KW = 0.5

# --- Technology choices ---------------------------------------------------------------------
@dataclass(frozen=True)
class Cells:
    name: str
    efficiency: float            # module, at standard test conditions
    kg_per_m2: float             # encapsulated, on the wing
    usd_per_w: float             # rough, unverified


@dataclass(frozen=True)
class Battery:
    name: str
    wh_per_kg: float             # at pack level, new
    cycles_to_80pct: int         # rough, unverified
    usd_per_kwh: float           # rough, unverified


SILICON = Cells("silicon (SunPower type)", 0.237, 0.59, 5.0)          # AtlantikSolar, measured
GALLIUM = Cells("thin-film gallium arsenide", 0.29, 0.35, 100.0)      # assumed from makers' claims
LI_ION = Battery("lithium-ion 21700", 250.0, 500, 400.0)              # AtlantikSolar flew 251
SILICON_ANODE = Battery("silicon-anode lithium-ion", 350.0, 250, 2000.0)  # 435 Wh/kg cells less pack


@dataclass(frozen=True)
class Concept:
    """One candidate aircraft: what it carries and the three things the designer chooses."""
    name: str
    payload_kg: float
    payload_w: float
    turret_dia_m: float
    span_m: float
    aspect_ratio: float
    battery_kg: float
    cells: Cells = SILICON
    battery: Battery = LI_ION
    coverage: float = 0.80               # share of wing area under cells; AtlantikSolar 0.79
    structure_factor: float = STRUCTURE_FACTOR_PRODUCT
    avionics_w: float = AVIONICS_W
    avionics_kg: float = AVIONICS_KG
    speed_over_stall: float = SPEED_OVER_STALL


@dataclass(frozen=True)
class Aircraft:
    concept: Concept
    mass_kg: float
    masses: dict                 # part -> kg, sums to mass_kg
    wing_area_m2: float
    stall_ms: float
    cruise_ms: float
    propulsion_w: float          # electrical, level flight in still air
    load_w: float                # propulsion + payload + avionics
    sink_ms: float               # gliding with the propeller folded
    battery_wh: float            # new
    solar_area_m2: float
    solar_efficiency: float      # sunlight on the cells to power at the battery

    @property
    def span_m(self) -> float:
        return self.concept.span_m

    @property
    def hotel_w(self) -> float:
        return self.load_w - self.propulsion_w


def structure_kg(span_m: float, area_m2: float, mass_kg: float, factor: float) -> float:
    """Shell by wing area; spar by bending moment over spar depth times span.

    The spar term is AtlantikSolar's scaled by (mass x span^2 / chord): root bending
    moment goes as mass x span, cap area as moment / depth, cap mass as area x span.
    """
    chord = area_m2 / span_m
    spar = AS_SPAR_KG * (mass_kg / AS_MASS_KG) * (span_m / AS_SPAN_M) ** 2 / (chord / AS_CHORD_M)
    return factor * (SHELL_KG_PER_M2 * area_m2 + spar)


def _spec(c: Concept) -> P.Spec:
    return P.Spec(c.name, c.payload_kg, c.payload_w, c.turret_dia_m, c.avionics_kg, c.avionics_w,
                  0.0, aspect_ratio=c.aspect_ratio)


def level_power_w(c: Concept, mass_kg: float, v_ms: float) -> float:
    d = P._design(_spec(c), c.span_m**2 / c.aspect_ratio)
    return P.level_drag_n(d, mass_kg, v_ms, c.turret_dia_m) * v_ms / PROP_EFFICIENCY


def build(c: Concept) -> Aircraft:
    """Weigh the aircraft part by part and find its level-flight power."""
    area = c.span_m**2 / c.aspect_ratio
    solar_area = c.coverage * area
    solar_eff = c.cells.efficiency * SOLAR_CHAIN
    fixed = {"payload": c.payload_kg, "avionics": c.avionics_kg,
             "wiring": WIRING_KG_PER_M_SPAN * c.span_m,
             "solar": solar_area * (c.cells.kg_per_m2 + TRACKER_KG_PER_KW * solar_eff),
             "battery": c.battery_kg}
    mass = 2.0 * sum(fixed.values())
    for _ in range(200):
        new = (sum(fixed.values()) + structure_kg(c.span_m, area, mass, c.structure_factor)
               + PROPULSION_KG_PER_KG * mass)
        if abs(new - mass) < 1e-7:
            break
        mass = new
    else:
        raise ValueError(f"{c.name}: mass loop did not converge")
    masses = {"structure": structure_kg(c.span_m, area, mass, c.structure_factor),
              "propulsion": PROPULSION_KG_PER_KG * mass, **fixed}
    stall = math.sqrt(2.0 * mass * G / (RHO * area * CL_MAX))
    v = c.speed_over_stall * stall
    d = P._design(_spec(c), area)
    propulsion = level_power_w(c, mass, v)
    glide = P.level_drag_n(d, mass, v, c.turret_dia_m, prop_folded=True)
    return Aircraft(c, mass, masses, area, stall, v, propulsion,
                    propulsion + c.payload_w + c.avionics_w, glide * v / (mass * G),
                    c.battery_kg * c.battery.wh_per_kg, solar_area, solar_eff)


# --- The day ----------------------------------------------------------------------------
def declination_deg(day_of_year: float) -> float:
    return 23.44 * math.sin(2.0 * math.pi * (284.0 + day_of_year) / 365.0)


@dataclass(frozen=True)
class Conditions:
    latitude_deg: float = 32.0
    day_of_year: float = 172.0       # 21 June
    clearness: float = 1.0           # share of clear-sky sunlight reaching the wing
    battery_health: float = 1.0      # share of new capacity left
    cell_health: float = 1.0         # share of new array output left
    extra_power: float = 1.0         # multiplier on propulsion: wind, turns, sinking air
    height_stored_m: float = 0.0     # climbed on spare afternoon sun and glided off after dusk


@dataclass(frozen=True)
class DayNight:
    solar_wh: float               # collected over the day at the battery
    used_wh: float                # consumed in 24 hours
    night_wh: float               # drawn from the battery between the evening and morning crossovers
    night_h: float                # hours the battery carries part or all of the load
    surplus_wh: float             # spare sun by day, after charging losses and any climb
    dawn_reserve: float           # share of the NEW battery's capacity left at the lowest point
    recharge: float               # surplus / night draw; 1.0 or more means the day pays the night back
    full_at_solar_hour: float     # when the battery is full again; nan if it never is
    continuous: bool
    glide_h: float                # night hours flown on stored height

    @property
    def spare_hours(self) -> float:
        """Hours the dawn reserve would last at the night draw (the paper's excess time)."""
        return self.dawn_reserve_wh / self._night_w if self._night_w else 0.0

    dawn_reserve_wh: float = 0.0
    _night_w: float = 0.0


def day_night(a: Aircraft, c: Conditions = Conditions(), step_h: float = 1.0 / 60.0) -> DayNight:
    """One repeating day: energy drawn overnight against energy put back by day."""
    dec = declination_deg(c.day_of_year)
    eff = a.solar_efficiency * c.cell_health * c.clearness
    load = a.propulsion_w * c.extra_power + a.hotel_w
    n = round(24.0 / step_h)
    hours = [(i + 0.5) * step_h for i in range(n)]
    sun = [a.solar_area_m2 * eff * P.clear_sky_w_m2(P.sun_elevation_rad(c.latitude_deg, dec, h))
           for h in hours]
    capacity = a.battery_wh * c.battery_health
    night_wh = sum(load - s for s in sun if s < load) * step_h
    night_h = sum(1 for s in sun if s < load) * step_h
    surplus = sum(s - load for s in sun if s >= load) * step_h * CHARGE_EFFICIENCY
    glide_h = 0.0
    if c.height_stored_m > 0.0:
        climb_wh = a.mass_kg * G * c.height_stored_m / 3600.0 / CLIMB_EFFICIENCY
        if surplus - climb_wh > night_wh * 0.5:        # only climb on sun that is truly spare
            surplus -= climb_wh
            glide_h = min(c.height_stored_m / a.sink_ms / 3600.0, night_h)
            night_wh -= a.propulsion_w * c.extra_power * glide_h
    reserve_wh = capacity - night_wh
    continuous = reserve_wh > 0.0 and surplus >= night_wh
    full_at = float("nan")
    if continuous:
        charge = reserve_wh
        for h, s in zip(hours, sun):
            if s >= load:
                charge += (s - load) * step_h * CHARGE_EFFICIENCY
                if charge >= capacity:
                    full_at = h
                    break
    return DayNight(sum(sun) * step_h, load * 24.0, night_wh, night_h, surplus,
                    reserve_wh / a.battery_wh, surplus / night_wh if night_wh > 0 else math.inf,
                    full_at, continuous, glide_h, reserve_wh,
                    night_wh / night_h if night_h else 0.0)


def stays_up(a: Aircraft, c: Conditions, reserve: float = 0.0, recharge: float = 1.0) -> bool:
    r = day_night(a, c, step_h=0.1)
    return r.continuous and r.dawn_reserve >= reserve and r.recharge >= recharge


def survive_h(a: Aircraft, days: list, step_h: float = 0.05) -> float:
    """Hours flown through a run of days, each with its own Conditions, starting at
    solar noon on a full battery. Returns the hours until the battery is empty, or the
    whole run (24 h per entry) if it never is."""
    capacity = a.battery_wh * days[0].battery_health
    charge, t = capacity, 0.0
    for c in days:
        dec = declination_deg(c.day_of_year)
        eff = a.solar_efficiency * c.cell_health * c.clearness
        load = a.propulsion_w * c.extra_power + a.hotel_w
        for i in range(round(24.0 / step_h)):
            hour = (12.0 + (i + 0.5) * step_h) % 24.0
            sun = a.solar_area_m2 * eff * P.clear_sky_w_m2(
                P.sun_elevation_rad(c.latitude_deg, dec, hour))
            net = sun - load
            charge = min(capacity, charge + net * step_h * (CHARGE_EFFICIENCY if net > 0 else 1.0))
            t += step_h
            if charge <= 0.0:
                return t
    return t


# --- Finding the smallest aircraft that meets a requirement -------------------------------
@dataclass(frozen=True)
class Requirement:
    """The day the aircraft must fly through, and what must be left over."""
    name: str
    conditions: tuple             # every Conditions it must stay up in
    dawn_reserve: float           # share of new battery capacity left at dawn
    recharge: float               # sun collected over night draw


def smallest(base: Concept, req: Requirement, spans=None, ratios=(14.0, 16.0, 18.5, 21.0),
             max_stall_ms: float = 9.0, min_stall_ms: float = 0.0) -> Aircraft | None:
    """Lightest aircraft over a grid of span, aspect ratio and battery weight."""
    spans = spans or [3.0 + 0.25 * i for i in range(45)]
    best = None
    for span in spans:
        for ar in ratios:
            found, kg = None, 0.4
            while kg <= 40.0:                         # lightest battery that passes
                a = build(replace(base, span_m=span, aspect_ratio=ar, battery_kg=kg))
                if a.stall_ms > max_stall_ms:
                    break                             # more battery only stalls faster
                if a.stall_ms >= min_stall_ms and all(
                        stays_up(a, c, req.dawn_reserve, req.recharge) for c in req.conditions):
                    found = a
                    break
                kg += max(0.05, 0.02 * kg)
            if found and (best is None or found.mass_kg < best.mass_kg):
                best = found
    return best


# --- Checks -------------------------------------------------------------------------------
def atlantiksolar() -> Aircraft:
    """AtlantikSolar as flown: no payload, 2.92 kg of battery, research-grade structure."""
    c = Concept("AtlantikSolar", 0.0, 0.0, 0.0, AS_SPAN_M, AS_SPAN_M / AS_CHORD_M, AS_BATTERY_KG,
                coverage=AS_CELLS_M2 / (AS_SPAN_M * AS_CHORD_M), battery=replace(LI_ION, wh_per_kg=251.0),
                structure_factor=STRUCTURE_FACTOR_RESEARCH, avionics_w=AS_AVIONICS_W,
                avionics_kg=0.59)
    return build(c)


def altitude_worth() -> dict:
    """What a metre of height is worth beside a kilogram of battery."""
    wh_per_kg_km = G * 1000.0 / 3600.0                       # potential energy, per kg per km
    battery_thrust_wh_per_kg = LI_ION.wh_per_kg * PROP_EFFICIENCY
    return {"height_wh_per_kg_km": wh_per_kg_km,
            "battery_share_per_km": wh_per_kg_km / battery_thrust_wh_per_kg}
