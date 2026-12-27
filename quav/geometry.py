"""Outer-shape helpers shared by the drag build-up, the 3D model and the reports.

Pure Python (no CadQuery), lengths in metres unless a name ends in _mm.
"""
import json
import math
import pathlib
from functools import lru_cache

from .design import Design
from .shapes import naca4

TAIL_VOLUME_H = 0.50
TAIL_VOLUME_V = 0.03
TAIL_TAPER = 0.65
TAIL_ASPECT = 3.0          # per panel
NOSE_FRAC = 0.09           # nose length as a share of fuselage length
SECTION_DATA = pathlib.Path(__file__).parent / "data" / "section_polars.json"


@lru_cache(maxsize=1)
def section_data() -> dict:
    return json.loads(SECTION_DATA.read_text())


def section_points(name: str) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Upper and lower surface of a section on a unit chord, leading edge first.

    Four-digit NACA sections are generated; the others come from the stored
    coordinates (trailing edge closed).
    """
    code = name.lower().removeprefix("naca")
    if code.isdigit() and len(code) == 4:
        return naca4(code)
    try:
        c = section_data()["sections"][name]["coordinates"]
    except KeyError:
        raise ValueError(f"no coordinates stored for section {name!r}") from None
    return list(zip(c["x"], c["upper"])), list(zip(c["x"], c["lower"]))


def section_thickness(name: str) -> float:
    upper, lower = section_points(name)
    return max(u[1] - l[1] for u, l in zip(upper, lower))


def fuselage_radius(x: float, length: float, radius: float, pod_end_frac: float = 0.42,
                    boom_start_frac: float = 0.62) -> float:
    """Pod-and-boom profile: rounded nose, constant pod, cosine taper, slim boom."""
    nose, pod_end, boom_start = NOSE_FRAC * length, pod_end_frac * length, boom_start_frac * length
    boom_r, end_r = 0.22 * radius, 0.15 * radius
    if x < nose:
        return radius * math.sqrt(max(0.0, 1 - ((nose - x) / nose) ** 2))
    if x < pod_end:
        return radius
    if x < boom_start:
        f = (x - pod_end) / (boom_start - pod_end)
        return boom_r + (radius - boom_r) * 0.5 * (1 + math.cos(math.pi * f))
    return boom_r + (end_r - boom_r) * (x - boom_start) / (length - boom_start)


def fuselage_profile(d: Design, n: int = 600) -> tuple[list[float], list[float]]:
    """Stations along the fuselage and the radius at each (m)."""
    xs = [d.fuselage_len_m * i / n for i in range(n + 1)]
    return xs, [fuselage_radius(x, d.fuselage_len_m, d.fuselage_dia_m / 2, d.pod_end_frac,
                                d.boom_start_frac) for x in xs]


def taper_max_angle_deg(d: Design) -> float:
    """Steepest slope of the pod-to-boom taper, measured from the flight direction."""
    xs, rs = fuselage_profile(d)
    start = d.pod_end_frac * d.fuselage_len_m
    return max(math.degrees(math.atan2(r0 - r1, x1 - x0))
               for x0, x1, r0, r1 in zip(xs, xs[1:], rs, rs[1:]) if x0 >= start)


def tail_panel_dims(d: Design) -> dict:
    """V-tail sized from horizontal and vertical tail volume coefficients."""
    s_h = TAIL_VOLUME_H * d.wing_area_m2 * d.mean_chord_m / d.tail_arm_m
    s_v = TAIL_VOLUME_V * d.wing_area_m2 * d.span_m / d.tail_arm_m
    panel_area = (s_h + s_v) / 2.0
    length = math.sqrt(panel_area * TAIL_ASPECT)
    mean = panel_area / length
    root = 2 * mean / (1 + TAIL_TAPER)
    return {"dihedral_deg": math.degrees(math.atan(math.sqrt(s_v / s_h))),
            "length_mm": length * 1000, "root_mm": root * 1000,
            "tip_mm": root * TAIL_TAPER * 1000, "area_m2": 2 * panel_area}
