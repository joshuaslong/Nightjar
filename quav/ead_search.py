"""Automated search over EAD thruster geometry and voltage."""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import differential_evolution

from .ead import (SPARKOVER_FIELD, EadGeometry, EadResult, default_stage_pitch,
                  ead_performance)

BOUNDS = {
    "gap_m": (0.02, 0.12),
    "emitter_radius_m": (2e-5, 2e-4),
    "voltage_v": (1.0e4, 8.0e4),
    "stages": (1, 6),
}
# Approximate reference points for the MIT 2018 ion-plane flight (Xu et al., Nature 2018):
# about 3.2 N gross thrust at about 5 N/kW, thrust density of order 3 N/m2. Quoted from
# memory of the paper; check against the source before citing.
PUBLISHED = {"thrust_n": 3.2, "thrust_per_power_n_per_kw": 5.0, "thrust_density_n_per_m2": 3.0}


class NoFeasibleDesign(ValueError):
    """No design in the search ranges produces positive net thrust."""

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


def _evaluate(x, span_m: float, v_ms: float, stages: int | None = None) -> Point:
    n = int(round(x[3])) if stages is None else stages
    geo = EadGeometry(float(x[0]), float(x[1]), default_stage_pitch(float(x[0])), span_m, n)
    return Point(geo, float(x[2]), ead_performance(geo, float(x[2]), v_ms))


def _score(r: EadResult, objective: str) -> float:
    """Higher is better. Both objectives use net thrust (thrust minus own drag)."""
    if not r.valid or r.net_thrust_n <= 0:
        return 0.0
    if objective == "thrust_per_power":
        return r.net_thrust_n / r.power_w * 1000.0   # N per kW
    return r.net_thrust_n / r.mass_kg                # N per kg


def optimise(span_m: float, v_ms: float, objective: str,
             stages: int | None = None) -> SearchResult:
    """Best design for the objective. Pass stages to fix the stage count.

    Stage spacing is fixed at the minimum buildable pitch plus a clearance, and
    converter mass per kW is a fixed assumption; neither is searched.
    """
    if objective not in OBJECTIVES:
        raise ValueError(f"objective must be one of {OBJECTIVES}, got {objective!r}")
    names = _ORDER if stages is None else _ORDER[:3]
    bounds = [BOUNDS[k] for k in names]
    pad = (lambda x: x) if stages is None else (lambda x: [*x, stages])
    res = differential_evolution(
        lambda x: -_score(_evaluate(pad(x), span_m, v_ms, stages).result, objective),
        bounds, seed=0, integrality=[False, False, False, True][:len(names)],
        tol=1e-8, maxiter=300, polish=False,
    )
    pt = _evaluate(pad(res.x), span_m, v_ms, stages)
    if _score(pt.result, objective) <= 0:
        raise NoFeasibleDesign(
            f"no design in the search ranges has positive net thrust at {v_ms:.1f} m/s")
    active = []
    for name, value in zip(names, res.x):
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
