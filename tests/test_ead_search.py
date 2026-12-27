import itertools
import numpy as np
import pytest
from quav.ead import EadGeometry, ead_performance
from quav.ead_search import BOUNDS, PUBLISHED, optimise, pareto


def test_result_is_valid_and_inside_bounds():
    s = optimise(0.8, 8.0, "thrust_per_power")
    assert s.result.valid
    assert BOUNDS["gap_m"][0] <= s.geometry.gap_m <= BOUNDS["gap_m"][1]
    assert BOUNDS["voltage_v"][0] <= s.voltage_v <= BOUNDS["voltage_v"][1]
    assert s.geometry.span_m == 0.8


def test_at_least_as_good_as_a_coarse_grid():
    s = optimise(0.8, 8.0, "thrust_per_power")
    best = 0.0
    for gap, volt in itertools.product(np.linspace(*BOUNDS["gap_m"], 5),
                                       np.linspace(*BOUNDS["voltage_v"], 5)):
        r = ead_performance(EadGeometry(gap, 1e-4, gap + 0.06, 0.8, 2), volt, 8.0)
        if r.valid and r.net_thrust_n > 0:
            best = max(best, r.net_thrust_n / r.power_w)
    assert s.result.net_thrust_n / s.result.power_w >= best


def test_net_thrust_per_kg_result_has_positive_net_thrust():
    s = optimise(0.8, 8.0, "net_thrust_per_kg")
    assert s.result.valid and s.result.net_thrust_n > 0


def test_deterministic():
    a = optimise(0.8, 8.0, "net_thrust_per_kg")
    b = optimise(0.8, 8.0, "net_thrust_per_kg")
    assert a.geometry == b.geometry and a.voltage_v == b.voltage_v


def test_reports_bounds_the_answer_is_pressed_against():
    s = optimise(0.8, 8.0, "thrust_per_power")
    lo, hi = BOUNDS["gap_m"]
    at_gap_bound = min(s.geometry.gap_m - lo, hi - s.geometry.gap_m) <= 0.01 * (hi - lo)
    assert ("gap_m" in s.active_bounds) == at_gap_bound
    assert set(s.active_bounds) <= {"gap_m", "emitter_radius_m", "voltage_v", "stages", "sparkover"}


def test_beating_published_is_flagged_for_bench_verification():
    for objective in ("thrust_per_power", "net_thrust_per_kg"):
        s = optimise(0.8, 8.0, objective)
        beats = s.result.thrust_per_power_n_per_kw > PUBLISHED["thrust_per_power_n_per_kw"]
        assert s.beats_published == beats
        if s.beats_published:
            assert "needs bench verification" in s.note


def test_unknown_objective_raises():
    with pytest.raises(ValueError):
        optimise(0.8, 8.0, "magic")


def test_pareto_points_are_valid_and_non_dominated():
    pts = pareto(0.8, 8.0, n=200)
    assert len(pts) >= 3
    assert all(p.result.valid for p in pts)
    for a, b in itertools.permutations(pts, 2):
        ra, rb = a.result, b.result
        dominates = (ra.net_thrust_n >= rb.net_thrust_n and ra.power_w <= rb.power_w
                     and ra.mass_kg <= rb.mass_kg
                     and (ra.net_thrust_n > rb.net_thrust_n or ra.power_w < rb.power_w
                          or ra.mass_kg < rb.mass_kg))
        assert not dominates
