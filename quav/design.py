"""Single source of truth for every dimension and mass of the aircraft."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Design:
    # Wing
    span_m: float = 2.5
    aspect_ratio: float = 14.0
    taper: float = 0.6
    # Fuselage and tail
    fuselage_len_m: float = 1.3
    fuselage_dia_m: float = 0.13
    tail_arm_m: float = 0.85
    # Payload: an empty volume with a mass and power allowance only
    payload_mass_kg: float = 0.4
    payload_power_w: float = 15.0
    payload_bay_mm: tuple[float, float, float] = (180.0, 90.0, 80.0)
    # Energy and propulsion
    battery_wh: float = 200.0
    battery_wh_per_kg: float = 200.0
    prop_dia_m: float = 0.50
    motor_max_w: float = 350.0
    # Ion-thrust (EAD) test module
    ion_module: bool = True
    ion_span_m: float = 0.8
    ion_stages: int = 2
    # Aerodynamics
    cl_max: float = 1.2
    cd0: float = 0.0136    # parabolic fit to the build-up in quav.drag; see fit_parabolic()
    oswald: float = 0.678  # same fit: includes the section's own drag rise with lift
    # Outer shape as the drag build-up sees it (quav.drag)
    wing_section: str = "sd7037"
    tail_section: str = "ht14"
    pod_end_frac: float = 0.42     # where the pod starts to taper, share of fuselage length
    boom_start_frac: float = 0.80  # where the taper has reached the boom
    junction_fillets: bool = True
    excrescence_fraction: float = 0.05  # gaps, horns, pushrods, seams, pitot: share of skin drag

    @property
    def wing_area_m2(self) -> float:
        return self.span_m**2 / self.aspect_ratio

    @property
    def mean_chord_m(self) -> float:
        return self.span_m / self.aspect_ratio

    @property
    def root_chord_m(self) -> float:
        return 2.0 * self.mean_chord_m / (1.0 + self.taper)

    @property
    def tip_chord_m(self) -> float:
        return self.root_chord_m * self.taper
