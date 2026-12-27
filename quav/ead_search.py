"""Automated search over EAD thruster geometry and voltage."""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import differential_evolution

from .ead import SPARKOVER_FIELD, EadGeometry, EadResult, ead_performance

BOUNDS = {
    "gap_m": (0.02, 0.12),
    "emitter_radius_m": (2e-5, 2e-4),
    "voltage_v": (1.0e4, 8.0e4),
    "stages": (1, 6),
}
# Published reference points (Xu et al., Nature 2018 and related bench work).
PUBLISHED = {"thrust_per_power_n_per_kw": 6.25, "thrust_density_n_per_m2": 3.0}
PAIR_SPACING_M = 0.1
OBJECTIVES = ("thrust_per_power", "net_thrust_per_kg")
_ORDER = ("gap_m", "emitter_radius_m", "voltage_v", "stages")


@dataclass(frozen=True)
class Point:
    geometry: EadGeometry
    voltage_v: float
    result: EadResult


@dataclass(frozen=True)
class SearchResult(Point):
    objective: str
    score: float
    active_bounds: list[str]
    beats_published: bool
    note: str


def _evaluate(x, span_m: float, v_ms: float) -> Point:
    geo = EadGeometry(float(x[0]), float(x[1]), PAIR_SPACING_M, span_m, int(round(x[3])))
    return Point(geo, float(x[2]), ead_performance(geo, float(x[2]), v_ms))


def _score(r: EadResult, objective: str) -> float:
    """Higher is better. Both objectives use net thrust (thrust minus own drag)."""
    if not r.valid or r.net_thrust_n <= 0:
        return 0.0
    if objective == "thrust_per_power":
        return r.net_thrust_n / r.power_w * 1000.0   # N per kW
    return r.net_thrust_n / r.mass_kg                # N per kg


def optimise(span_m: float, v_ms: float, objective: str) -> SearchResult:
    if objective not in OBJECTIVES:
        raise ValueError(f"objective must be one of {OBJECTIVES}, got {objective!r}")
    bounds = [BOUNDS[k] for k in _ORDER]
    res = differential_evolution(
        lambda x: -_score(_evaluate(x, span_m, v_ms).result, objective),
        bounds, seed=0, integrality=[False, False, False, True],
        tol=1e-8, maxiter=300, polish=False,
    )
    pt = _evaluate(res.x, span_m, v_ms)
    active = []
    for name, value in zip(_ORDER, res.x):
        lo, hi = BOUNDS[name]
        if min(value - lo, hi - value) <= 0.01 * (hi - lo):
            active.append(name)
    if pt.result.field_v_per_m >= 0.99 * SPARKOVER_FIELD:
        active.append("sparkover")
    beats = pt.result.thrust_per_power_n_per_kw > PUBLISHED["thrust_per_power_n_per_kw"]
    note = ("Model output only. " + (
        "Exceeds the published thrust-per-power figure: needs bench verification "
        "before it means anything." if beats else
        "Does not exceed the published thrust-per-power figure."))
    return SearchResult(pt.geometry, pt.voltage_v, pt.result, objective,
                        _score(pt.result, objective), active, beats, note)


def pareto(span_m: float, v_ms: float, n: int = 400) -> list[Point]:
    """Random designs that no other sampled design beats on net thrust, power and mass at once."""
    rng = np.random.default_rng(0)
    lo = np.array([BOUNDS[k][0] for k in _ORDER])
    hi = np.array([BOUNDS[k][1] for k in _ORDER])
    pts = [_evaluate(lo + rng.random(4) * (hi - lo), span_m, v_ms) for _ in range(n)]
    pts = [p for p in pts if p.result.valid and p.result.net_thrust_n > 0]

    def dominates(a: EadResult, b: EadResult) -> bool:
        ge = a.net_thrust_n >= b.net_thrust_n and a.power_w <= b.power_w and a.mass_kg <= b.mass_kg
        gt = a.net_thrust_n > b.net_thrust_n or a.power_w < b.power_w or a.mass_kg < b.mass_kg
        return ge and gt

    front = [p for p in pts if not any(dominates(q.result, p.result) for q in pts)]
    return sorted(front, key=lambda p: p.result.power_w)
