"""Tests for findings from the review of the 2D field simulation."""
import math

import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from quav.design import Design
from quav.ead import peek_field
from quav.field2d import EPS0, Grid, Wire, simulate
from quav.shapes import circle, outside_circle
from quav.sizing import RHO
from quav.wing_thruster import (REAR_COLLECTOR_RADIUS_M, ion_cruise, simulate_wing)

MU = 2.0e-4
D = Design(ion_module=False)
BOX = Grid(-0.06, 0.12, -0.08, 0.08, 0.002)
ROD = circle(0.056, 0.0, 0.006)


def _coax_exact(v, a, big_r):
    ec = peek_field(a)

    def volts(i):
        k = i / (2 * math.pi * EPS0 * MU)
        return quad(lambda r: math.sqrt((a * ec) ** 2 + k * (r * r - a * a)) / r, a, big_r,
                    limit=400)[0]
    return brentq(lambda i: volts(i) - v, 0.0, 10.0, xtol=1e-13)


# I2: converged must mean self-consistent
def test_default_tolerance_agrees_with_a_very_tight_one():
    grid = Grid(-0.2, 0.3, -0.12, 0.12, 0.004)
    args = (grid, [Wire(-0.08, 0.0, 2e-5, 60e3)], circle(0.02, 0.0, 0.02))
    loose = simulate(*args, v_ms=11.6)
    tight = simulate(*args, v_ms=11.6, tol=1e-7, max_iter=5000)
    assert loose.converged and tight.converged
    assert loose.thrust_n_per_m == pytest.approx(tight.thrust_n_per_m, rel=2e-3)
    assert loose.currents_a_per_m[0] == pytest.approx(tight.currents_a_per_m[0], rel=2e-3)


# I3: a wire shut off by its neighbour's space charge becomes a passive conductor
def test_wire_suppressed_by_neighbour_is_treated_as_passive():
    r = simulate(BOX, [Wire(0.0, 0.0, 1e-4, 30e3), Wire(-0.02, 0.0, 1e-4, 30e3)], ROD)
    assert r.converged
    assert r.in_corona == [True, False]
    assert r.currents_a_per_m[1] == 0.0
    assert r.currents_a_per_m[0] == pytest.approx(2.37e-4, rel=0.03)


# I4: a non-emitting wire in the ion stream collects ions and they are counted
def test_non_emitting_wire_collects_ions_and_current_is_conserved():
    r = simulate(BOX, [Wire(0.0, 0.0, 1e-4, 30e3), Wire(0.02, 0.0, 1e-4, 12e3)], ROD)
    assert r.converged
    assert r.collected_fraction + r.escaped_fraction == pytest.approx(1.0, abs=0.01)
    assert r.rho.max() < 1.0
    # ions landing on the 12 kV wire give back part of the power
    assert r.power_w_per_m < 30e3 * r.currents_a_per_m[0]


def test_free_stream_escape_is_accounted_for():
    r = simulate(BOX, [Wire(0.0, 0.0, 1e-4, 30e3)], ROD, v_ms=40.0)
    assert r.converged
    assert r.escaped_fraction > 0.0
    assert r.collected_fraction + r.escaped_fraction == pytest.approx(1.0, abs=1e-6)


# I6: validate in the regime the wing study actually runs in (20 um wire, ~15x onset)
@pytest.mark.parametrize("h, tol", [(0.002, 0.06), (0.004, 0.08)])
def test_coaxial_current_in_the_wing_operating_regime(h, tol):
    big_r = 0.09
    n = math.ceil((big_r + 0.006) / h) * h
    r = simulate(Grid(-n, n, -n, n, h), [Wire(0.0, 0.0, 2e-5, 80e3)],
                 outside_circle(0.0, 0.0, big_r))
    assert r.converged
    assert r.currents_a_per_m[0] == pytest.approx(_coax_exact(80e3, 2e-5, big_r), rel=tol)


# I5: closure must not be declared for an aircraft too heavy to fly at that speed
def test_closure_refused_when_converter_mass_pushes_the_aircraft_below_safe_speed():
    c = ion_cruise(D, [(20e3, 0.05, 10.0), (60e3, 6.0, 3000.0)], v_ms=11.6)
    assert not c.closes


# arcing screen uses the true distance to the wing, not to grid nodes inside it
def test_arcing_distance_is_measured_to_the_wing_surface():
    r = simulate_wing(D, 0.09, 0.0, 60e3, 11.6, h=0.004)
    assert r.min_gap_m == pytest.approx(0.09, abs=0.001)
    close = simulate_wing(D, 0.001, 0.0, 3e3, 11.6, h=0.004)
    assert close.arcs and not close.usable


# I1: the rear stage pays for the drag of the collector it adds
def test_rear_stage_is_charged_for_its_collector_drag():
    v = 11.6
    r = simulate_wing(D, 0.09, 0.0, 60e3, v, h=0.004, rear=(0.18, 0.09))
    rod_drag = 0.5 * RHO * v**2 * 2 * REAR_COLLECTOR_RADIUS_M * 1.0
    assert r.usable
    assert r.thrust_n_per_m - r.net_thrust_n_per_m >= rod_drag
    assert r.extra_mass_kg_per_m > 0


def test_too_heavy_closure_is_labelled_not_raised():
    c = ion_cruise(D, [(60e3, 6.0, 3000.0)], v_ms=11.6)
    assert not c.closes and c.too_heavy
