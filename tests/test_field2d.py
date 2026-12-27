import math
import numpy as np
import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from quav.ead import EadGeometry, ead_performance, peek_field
from quav.field2d import EPS0, Grid, Wire, laplace_line_charges, min_gap, simulate
from quav.shapes import circle, half_plane_x, outside_circle

MU = 2.0e-4
A = 1e-4  # wire radius


def test_wire_to_plane_line_charge_matches_analytic():
    d = 0.05
    grid = Grid(-0.35, 0.05, -0.4, 0.4, 0.0025)
    lam = laplace_line_charges(grid, [Wire(0.0, 0.0, A, 10e3)], half_plane_x(d))[0]
    assert lam == pytest.approx(2 * math.pi * EPS0 * 10e3 / math.log(2 * d / A), rel=0.05)


def _coax_exact_current(v, a, big_r):
    ec = peek_field(a)

    def volts(i):
        k = i / (2 * math.pi * EPS0 * MU)
        return quad(lambda r: math.sqrt((a * ec) ** 2 + k * (r * r - a * a)) / r, a, big_r,
                    limit=200)[0]
    return brentq(lambda i: volts(i) - v, 0.0, 1.0, xtol=1e-12)


@pytest.fixture(scope="module")
def coax():
    grid = Grid(-0.056, 0.056, -0.056, 0.056, 0.001)
    return simulate(grid, [Wire(0.0, 0.0, A, 20e3)], outside_circle(0.0, 0.0, 0.05))


def test_coaxial_corona_current_matches_exact_solution(coax):
    assert coax.converged
    assert coax.currents_a_per_m[0] == pytest.approx(_coax_exact_current(20e3, A, 0.05), rel=0.05)


def test_coaxial_case_has_no_net_force_and_collects_everything(coax):
    scale = coax.currents_a_per_m[0] * 0.05 / MU
    assert abs(coax.thrust_n_per_m) < 0.02 * scale
    assert abs(coax.lift_n_per_m) < 0.02 * scale
    assert coax.collected_fraction == pytest.approx(1.0, abs=0.01)
    assert coax.power_w_per_m == pytest.approx(20e3 * coax.currents_a_per_m[0])


def test_below_onset_gives_zeros_not_nan():
    grid = Grid(-0.056, 0.056, -0.056, 0.056, 0.002)
    r = simulate(grid, [Wire(0.0, 0.0, A, 2e3)], outside_circle(0.0, 0.0, 0.05))
    assert r.converged and r.in_corona == [False]
    assert r.currents_a_per_m == [0.0]
    assert r.thrust_n_per_m == 0.0 and r.power_w_per_m == 0.0
    assert np.isfinite(r.phi).all() and (r.rho == 0).all()


def _wire_cylinder(h, v_ms=0.0, volts=30e3):
    grid = Grid(-0.06, 0.12, -0.08, 0.08, h)
    return simulate(grid, [Wire(0.0, 0.0, A, volts)], circle(0.056, 0.0, 0.006), v_ms=v_ms)


@pytest.fixture(scope="module")
def thruster():
    return _wire_cylinder(0.001)


def test_thrust_equals_current_times_travel_over_mobility(thruster):
    i = thruster.currents_a_per_m[0]
    assert thruster.converged and i > 0
    assert i * 0.040 / MU < thruster.thrust_n_per_m < i * 0.064 / MU


def test_thruster_agrees_with_1d_model_within_a_factor_of_two(thruster):
    one_d = ead_performance(EadGeometry(0.05, A, 0.1, 1.0, 1), 30e3)
    assert 0.5 < thruster.thrust_n_per_m / one_d.thrust_n < 2.0


def test_grid_refinement_changes_current_by_less_than_ten_percent(thruster):
    coarse = _wire_cylinder(0.002)
    assert coarse.currents_a_per_m[0] == pytest.approx(thruster.currents_a_per_m[0], rel=0.10)


def test_free_stream_lowers_thrust_per_power_and_blows_some_ions_away():
    still = _wire_cylinder(0.002)
    moving = _wire_cylinder(0.002, v_ms=12.0)
    assert moving.converged
    assert (moving.thrust_n_per_m / moving.power_w_per_m
            < still.thrust_n_per_m / still.power_w_per_m)
    assert 0.0 < moving.collected_fraction <= 1.0


def test_wire_inside_collector_raises():
    grid = Grid(-0.06, 0.12, -0.08, 0.08, 0.002)
    with pytest.raises(ValueError, match="collector"):
        simulate(grid, [Wire(0.056, 0.0, A, 30e3)], circle(0.056, 0.0, 0.006))


def test_wire_outside_grid_raises():
    grid = Grid(-0.06, 0.12, -0.08, 0.08, 0.002)
    with pytest.raises(ValueError, match="grid"):
        simulate(grid, [Wire(0.5, 0.0, A, 30e3)], circle(0.056, 0.0, 0.006))


def test_min_gap_is_distance_to_nearest_collector_surface():
    grid = Grid(-0.06, 0.12, -0.08, 0.08, 0.001)
    assert min_gap(grid, Wire(0.0, 0.0, A, 1.0), circle(0.056, 0.0, 0.006)) == pytest.approx(
        0.05, abs=0.0015)


def test_strongly_driven_thin_wire_converges_without_oscillating():
    # 20 um wire at ~15x onset used to bounce between two states forever
    grid = Grid(-0.2, 0.3, -0.12, 0.12, 0.004)
    r = simulate(grid, [Wire(-0.08, 0.0, 2e-5, 60e3)], circle(0.02, 0.0, 0.02), v_ms=11.6)
    assert r.converged and r.iterations < 100
