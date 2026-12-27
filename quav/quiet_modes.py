"""Four ways to fly the quiet part of a mission, compared on noise and flight time.

The aircraft here is a hybrid: it keeps the motor and a folding propeller for
transit and also carries the wing-integrated ion thruster. The quiet leg can be
flown with

* the propeller turning slowly (level cruise),
* the propeller stopped, gliding,
* the propeller stopped and ion thrust stretching the glide,
* the propeller stopped and ion thrust holding level flight.

Everything is a concept-level estimate. The three noise sources are modelled
separately and none has been measured on this aircraft:

* Airframe: Lilley's clean-airframe lower bound (Lockard and Lilley, NASA
  TM-2004-213013, eq. 8) with Fink's clean-wing trailing-edge formula as a
  cross-check. Both assume a turbulent boundary layer. At this wing's Reynolds
  number (about 150 000) an untripped laminar layer can whistle; that tone is
  not modelled and needs a trip strip or a test.
* Propeller: the empirical formula already in quav.prop (+/-10 dB).
* Corona: there is no accepted prediction method. A steady discharge exerts a
  steady force and radiates nothing; sound comes from the part of the force
  that fluctuates in the audible band (streamer pulses, supply ripple, a
  vibrating wire). The model takes that fraction as an explicit unknown and
  reports a low, middle and high case.

Ion thrust and power come from the 2D solver in quav.field2d. They are stored
here as a table so this module does not depend on the solver's run time or on
later changes to the wing model; regenerate with ion_curve_from_solver().
"""
import math
from dataclasses import dataclass

from .design import Design
from .ead import CONVERTER_EFFICIENCY, CONVERTER_KG_PER_KW, CONVERTER_MIN_KG
from .prop import SPEED_OF_SOUND, noise_dba, rpm_for_thrust
from .sizing import (AVIONICS_W, BATTERY_USABLE, G, MAX_STALL_MS, MOTOR_ESC_KG, PROP_EFFICIENCY,
                     RHO, level_drag_n, mass_breakdown, stall_speed_ms)

# --- Ion thrust table -------------------------------------------------------
# Wire level with the leading edge, wing skin as collector, 11.9 m/s, 6 mm grid
# (main at 9a1a18c). Columns: voltage (V), net thrust (N per metre of span),
# discharge power (W per metre of span). Thrust changes by under 0.3 % between
# 11.9 and 12.5 m/s, power by about 1 to 2 %.
ION_CURVES = {
    0.090: [(30e3, 0.0632, 5.92), (40e3, 0.1190, 13.31), (50e3, 0.1914, 25.02),
            (60e3, 0.2803, 42.05), (70e3, 0.3857, 65.33), (80e3, 0.5081, 95.95)],
    0.150: [(30e3, 0.0342, 2.46), (40e3, 0.0648, 5.32), (50e3, 0.1043, 9.74),
            (60e3, 0.1525, 16.03), (70e3, 0.2095, 24.51), (80e3, 0.2754, 35.51),
            (100e3, 0.4335, 66.29), (115e3, 0.5750, 98.27), (135e3, 0.7939, 154.72)],
}

# --- Assumptions (not from the existing model) -------------------------------
WIRE_KG_PER_M = 0.002          # same values as quav.wing_thruster, repeated to stay decoupled
ION_WIRING_KG = 0.05
FOLDED_PROP_DRAG_N = 0.03      # stopped folding propeller and spinner; assumed
START_HEIGHT_M = 300.0         # height above ground at the start of the quiet leg
MIN_HEIGHT_M = 100.0           # glide ends here; the level modes fly at this height's start value
CRUISE_SPEED_FACTOR = 1.3      # quiet-leg speed as a multiple of stall speed
NU_AIR = 1.5e-5
LILLEY_K = 5.6e-7              # Lockard and Lilley eq. 8
CORONA_FREQ_HZ = 2000.0        # where a corona hiss would be most audible; assumed
CORONA_FRACTIONS = {"low": 0.001, "mid": 0.01, "high": 0.10}   # unsteady share of thrust
P_REF = 2.0e-5
AMBIENT_DBA = {"quiet rural night": 25.0, "quiet suburb, day": 40.0}


def exposed_span_m(d: Design) -> float:
    return d.span_m - d.fuselage_dia_m


def ion_point(gap_m: float, voltage_v: float) -> tuple[float, float]:
    """(net thrust N/m, discharge power W/m) by linear interpolation in the table."""
    pts = ION_CURVES[gap_m]
    if not pts[0][0] <= voltage_v <= pts[-1][0]:
        raise ValueError(f"{voltage_v / 1e3:.0f} kV is outside the table for the "
                         f"{gap_m * 1000:.0f} mm gap")
    for (v0, t0, p0), (v1, t1, p1) in zip(pts, pts[1:]):
        if voltage_v <= v1:
            f = (voltage_v - v0) / (v1 - v0)
            return t0 + f * (t1 - t0), p0 + f * (p1 - p0)
    raise AssertionError("unreachable")


def voltage_for_thrust(gap_m: float, thrust_n_per_m: float) -> float | None:
    """Voltage giving a thrust, or None when the table (arcing margin) cannot reach it."""
    pts = ION_CURVES[gap_m]
    if thrust_n_per_m <= pts[0][1]:
        return pts[0][0]
    for (v0, t0, _), (v1, t1, _) in zip(pts, pts[1:]):
        if thrust_n_per_m <= t1:
            return v0 + (thrust_n_per_m - t0) / (t1 - t0) * (v1 - v0)
    return None


def hybrid_mass_kg(d: Design, converter_w: float) -> float:
    """All-up mass with motor, propeller and an ion system sized for converter_w of discharge."""
    if converter_w <= 0:
        return mass_breakdown(d)["total"]
    ion = (max(CONVERTER_MIN_KG, CONVERTER_KG_PER_KW * converter_w / 1000.0)
           + WIRE_KG_PER_M * exposed_span_m(d) + ION_WIRING_KG)
    return mass_breakdown(d, ion_mass_kg=ion, motor_esc_kg=MOTOR_ESC_KG)["total"]


# --- Noise -------------------------------------------------------------------
def airframe_db_lilley(d: Design, mass_kg: float, v_ms: float, distance_m: float) -> float:
    """Clean-airframe lower bound, overall level directly below the aircraft.

    I = K W V M^2 / (CL H^2), level = 120 + 10 log10 I. Checked against the
    paper's own example (2e6 N, CL 0.5, 125 m/s, 120 m: 95.4 dB quoted, 94.1 here).
    """
    weight = mass_kg * G
    cl = weight / (0.5 * RHO * v_ms**2 * d.wing_area_m2)
    mach = v_ms / SPEED_OF_SOUND
    intensity = LILLEY_K * weight * v_ms * mach**2 / (cl * distance_m**2)
    return 120.0 + 10.0 * math.log10(intensity)


def airframe_db_fink(d: Design, v_ms: float, distance_m: float) -> float:
    """Fink's clean-wing trailing-edge noise for an aerodynamically clean aircraft.

    OASPL = 50 log10(V / 100 kt) + 10 log10(delta b / h^2) + 101.3, lengths in the
    same unit, delta = 0.37 c Re^-0.2 (flat-plate turbulent boundary layer).
    The constant is quoted from memory of FAA-RD-77-29; it reproduces the
    85.5 dB clean-airframe level in Hardin's 1977 NASA review for a large
    transport to within about 1 dB, and agrees with Lilley's bound here to 4 dB.
    """
    chord = d.mean_chord_m
    delta = 0.37 * chord * (v_ms * chord / NU_AIR) ** -0.2
    knots = v_ms / 0.5144
    return (50.0 * math.log10(knots / 100.0)
            + 10.0 * math.log10(delta * d.span_m / distance_m**2) + 101.3)


def a_weight_db(freq_hz: float) -> float:
    f2 = freq_hz**2
    ra = (12194.0**2 * f2**2) / ((f2 + 20.6**2) * math.sqrt((f2 + 107.7**2) * (f2 + 737.9**2))
                                 * (f2 + 12194.0**2))
    return 20.0 * math.log10(ra) + 2.0


def corona_dba(thrust_n: float, unsteady_fraction: float, distance_m: float,
               freq_hz: float = CORONA_FREQ_HZ) -> float:
    """Sound from the fluctuating part of the ion body force (compact dipole).

    p_rms = f F' / (2 r c) on the force axis. The thrust axis is horizontal, so a
    listener directly below sits near the dipole's quiet direction; this returns
    the loud direction and is therefore the level heard ahead of or behind the
    aircraft at the same distance.
    """
    if thrust_n <= 0:
        return -math.inf
    p = freq_hz * unsteady_fraction * thrust_n / (2.0 * distance_m * SPEED_OF_SOUND)
    return 20.0 * math.log10(p / P_REF) + a_weight_db(freq_hz)


def db_sum(*levels: float) -> float:
    return 10.0 * math.log10(sum(10.0 ** (lv / 10.0) for lv in levels if lv > -math.inf))


def audible_distance_m(level_at_100m: float, ambient_dba: float) -> float:
    """Distance at which the level falls to the ambient (spherical spreading only).

    Air absorption and ground effects are left out, which overstates the distance
    for hiss-like sound; a clear tone can be heard a few dB below the ambient,
    which understates it.
    """
    return 100.0 * 10.0 ** ((level_at_100m - ambient_dba) / 20.0)


# --- Modes -------------------------------------------------------------------
@dataclass(frozen=True)
class Mode:
    name: str
    mass_kg: float
    speed_ms: float
    drag_n: float
    ion_thrust_n: float
    voltage_v: float | None
    sink_ms: float               # 0 in level flight
    battery_w: float             # total draw from the battery in this mode
    airframe_db: float           # at 100 m
    prop_dba: float              # at 100 m, -inf when stopped
    corona_dba: dict             # case -> dBA at 100 m, empty when ion is off
    quiet_min_height: float      # minutes available from START_HEIGHT_M to MIN_HEIGHT_M
    quiet_min_battery: float     # minutes available from a full battery in this mode alone

    def total_dba(self, case: str = "mid") -> float:
        return db_sum(self.airframe_db, self.prop_dba, self.corona_dba.get(case, -math.inf))

    @property
    def quiet_min(self) -> float:
        return min(self.quiet_min_height, self.quiet_min_battery)


def _mode(d: Design, name: str, mass: float, *, prop_on: bool, gap_m: float | None = None,
          voltage_v: float | None = None) -> Mode:
    v = CRUISE_SPEED_FACTOR * stall_speed_ms(d, mass)
    drag = level_drag_n(d, mass, v) + (0.0 if prop_on else FOLDED_PROP_DRAG_N)
    span = exposed_span_m(d)
    base_w = d.payload_power_w + AVIONICS_W
    thrust = power = 0.0
    if voltage_v is not None:
        t, p = ion_point(gap_m, voltage_v)
        thrust, power = t * span, p * span / CONVERTER_EFFICIENCY
    if prop_on:
        prop_w = drag * v / PROP_EFFICIENCY
        sink = 0.0
        prop_level = noise_dba(d.prop_dia_m, rpm_for_thrust(d.prop_dia_m, drag, v), prop_w)
    else:
        prop_w = 0.0
        sink = max(0.0, (drag - thrust) * v / (mass * G))
        prop_level = -math.inf
    battery_w = base_w + prop_w + power
    from_height = math.inf if sink < 1e-9 else (START_HEIGHT_M - MIN_HEIGHT_M) / sink / 60.0
    from_battery = d.battery_wh * BATTERY_USABLE / battery_w * 60.0
    corona = {k: corona_dba(thrust, f, 100.0) for k, f in CORONA_FRACTIONS.items()} if thrust else {}
    return Mode(name, mass, v, drag, thrust, voltage_v, sink, battery_w,
                airframe_db_lilley(d, mass, v, 100.0), prop_level, corona, from_height,
                from_battery)


def level_ion_voltage(d: Design, gap_m: float) -> tuple[float, float] | None:
    """(voltage, mass) at which ion thrust holds the hybrid level, or None if it cannot."""
    span = exposed_span_m(d)
    mass = hybrid_mass_kg(d, 250.0)
    volts = None
    for _ in range(30):   # converter mass, drag and voltage depend on each other
        v = CRUISE_SPEED_FACTOR * stall_speed_ms(d, mass)
        need = (level_drag_n(d, mass, v) + FOLDED_PROP_DRAG_N) / span
        volts = voltage_for_thrust(gap_m, need)
        if volts is None:
            return None
        mass_new = hybrid_mass_kg(d, ion_point(gap_m, volts)[1] * span)
        if abs(mass_new - mass) < 1e-6:
            break
        mass = mass_new
    if stall_speed_ms(d, mass) > MAX_STALL_MS:
        return None
    return volts, mass


def modes(d: Design | None = None, assist_gap_m: float = 0.090,
          assist_voltages=(60e3, 80e3), level_gap_m: float = 0.150) -> list[Mode]:
    """The four quiet-leg options on one hybrid airframe per ion fit."""
    d = d or Design()
    span = exposed_span_m(d)
    top = max(assist_voltages)
    mass_assist = hybrid_mass_kg(d, ion_point(assist_gap_m, top)[1] * span)
    out = [
        _mode(d, "Propeller, slow level cruise", mass_assist, prop_on=True),
        _mode(d, "Glide, propeller stopped", mass_assist, prop_on=False),
    ]
    out += [_mode(d, f"Glide with ion assist, {u / 1e3:.0f} kV", mass_assist, prop_on=False,
                  gap_m=assist_gap_m, voltage_v=u) for u in assist_voltages]
    level = level_ion_voltage(d, level_gap_m)
    if level is not None:
        volts, mass = level
        out.append(_mode(d, f"Ion level flight, {volts / 1e3:.0f} kV", mass, prop_on=False,
                         gap_m=level_gap_m, voltage_v=volts))
    return out


def climb_back(d: Design, mass_kg: float) -> dict:
    """Cost of regaining the glide height on the propeller at full power."""
    v = CRUISE_SPEED_FACTOR * stall_speed_ms(d, mass_kg)
    drag = level_drag_n(d, mass_kg, v)
    rate = (d.motor_max_w * PROP_EFFICIENCY - drag * v) / (mass_kg * G)
    seconds = (START_HEIGHT_M - MIN_HEIGHT_M) / rate
    watts = d.motor_max_w + d.payload_power_w + AVIONICS_W
    thrust = d.motor_max_w * PROP_EFFICIENCY / v
    return {"rate_ms": rate, "seconds": seconds, "wh": watts * seconds / 3600.0,
            "dba_100m": noise_dba(d.prop_dia_m, rpm_for_thrust(d.prop_dia_m, thrust, v),
                                  d.motor_max_w)}


def total_flight_min(d: Design, transit: Mode, quiet: Mode, quiet_minutes: float) -> float:
    """Whole-flight time when quiet_minutes are flown in a level quiet mode, rest on the propeller."""
    wh = d.battery_wh * BATTERY_USABLE - quiet.battery_w * quiet_minutes / 60.0
    if wh < 0:
        raise ValueError("the battery cannot supply that much quiet time")
    return quiet_minutes + wh / transit.battery_w * 60.0


def ion_curve_from_solver(d: Design, gap_m: float, voltages, v_ms: float, h: float = 0.006):
    """Regenerate one ION_CURVES entry from the 2D solver (about 6 s per point)."""
    import dataclasses

    from .wing_thruster import simulate_wing
    base = dataclasses.replace(d, ion_module=False)
    runs = [simulate_wing(base, gap_m, 0.0, float(u), v_ms, h) for u in voltages]
    return [(r.voltage_v, r.net_thrust_n_per_m, r.power_w_per_m) for r in runs if r.usable]
