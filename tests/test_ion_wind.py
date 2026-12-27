import numpy as np
import pytest

from quav import ion_wind
from quav.design import Design
from quav.shapes import airfoil
from quav.wing_thruster import WING_SECTION, simulate_wing

D = Design(ion_module=False)
V = 11.9


@pytest.fixture(scope="module")
def wing():
    return simulate_wing(D, gap_m=0.09, z_m=0.0, voltage_v=65e3, v_ms=V, h=0.006, margin_m=0.3)


@pytest.fixture(scope="module")
def runs():
    return ion_wind.load_runs()


@pytest.fixture(scope="module")
def rows(runs):
    return ion_wind.table(runs)


def test_node_force_sums_to_the_solver_forces(wing):
    f = wing.field
    fx, fy = ion_wind.node_force(f.phi, f.rho, f.grid.h, V)
    assert fx.sum() * f.grid.h**2 == pytest.approx(f.thrust_n_per_m, rel=1e-9)
    assert fy.sum() * f.grid.h**2 == pytest.approx(f.lift_n_per_m, rel=1e-6, abs=1e-9)


def test_filling_the_collector_changes_only_collector_nodes(wing):
    f = wing.field
    x, y = f.grid.mesh()
    inside = airfoil(WING_SECTION, D.mean_chord_m, 0.0, 0.0)(x, y)
    plain = ion_wind.node_force(f.phi, f.rho, f.grid.h, V)[0]
    filled = ion_wind.node_force(f.phi, f.rho, f.grid.h, V, inside)[0]
    assert np.array_equal(plain[~inside], filled[~inside])
    assert np.abs(filled[inside]).max() > 0


def test_mapping_onto_a_flow_mesh_conserves_thrust(wing):
    f, g = wing.field, wing.field.grid
    step = g.h / 3     # a uniform mesh finer than the field grid, wing cells removed
    xs = np.arange(g.x0 + step / 2, g.x1, step)
    ys = np.arange(g.y0 + step / 2, g.y1, step)
    x, y = np.meshgrid(xs, ys, indexing="ij")
    mask = airfoil(WING_SECTION, D.mean_chord_m, 0.0, 0.0)
    air = ~mask(x, y)
    centres = np.column_stack([x[air], y[air]])
    volumes = np.full(len(centres), step * step * 0.01)
    force, info = ion_wind.cell_force(f, V, centres, volumes, 0.01, mask)
    assert (force[:, 0] * volumes).sum() / 0.01 == pytest.approx(f.thrust_n_per_m, rel=1e-9)
    assert info["scale"] == pytest.approx(1.0, abs=0.05)   # the correction is small


def test_mapping_refuses_a_mesh_that_misses_the_discharge(wing):
    far = np.array([[50.0, 50.0], [51.0, 50.0]])
    with pytest.raises(ValueError, match="overlap"):
        ion_wind.cell_force(wing.field, V, far, np.ones(2), 0.01)


def test_stored_runs_cover_every_gap_in_the_study_and_none_failed(runs, rows):
    import build
    import json
    assert json.loads(ion_wind.DATA.read_text())["failed"] == []
    assert {r.gap_m for r in rows} == set(build.WING_GAPS)
    clean = [r for r in runs if r["tag"] == "main" and r["ion"] is None]
    assert len(clean) >= 3
    assert all(r["unsteadiness"] < 1e-3 * abs(r["drag_aero"]) for r in runs if r["tag"] == "main")


def test_stored_force_mapping_corrections_are_small(runs):
    for r in runs:
        if r["ion"] is not None and r["fill"]:
            assert r["scale"] == pytest.approx(1.0, abs=0.03)


def test_clean_wing_drag_agrees_with_xfoil_tripped(runs):
    clean = [r for r in runs if r["tag"] == "main" and r["ion"] is None]
    cd = ion_wind._at_lift(clean, ion_wind.CRUISE_CL, "drag_aero") / clean[0]["q"]
    assert cd == pytest.approx(ion_wind.XFOIL_CHECK["cd_tripped"], rel=0.10)


def test_ion_wind_costs_a_small_share_of_thrust(rows):
    for r in rows:
        assert 0.0 < r.loss_fraction < 0.15
        assert r.lift_gain_fraction > 0
        assert r.alpha_delta_deg < 0


def test_loss_interpolates_within_a_gap_and_clamps_outside(rows):
    known = [r.loss_fraction for r in rows if r.gap_m == 0.15]
    lo = ion_wind.loss_fraction(rows, 0.15, 80e3)
    hi = ion_wind.loss_fraction(rows, 0.15, 135e3)
    assert min(known) <= ion_wind.loss_fraction(rows, 0.15, 107.5e3) <= max(known)
    assert ion_wind.loss_fraction(rows, 0.15, 10e3) == pytest.approx(lo)       # clamped below
    assert ion_wind.loss_fraction(rows, 0.15, 500e3) == pytest.approx(hi)      # and above


def test_a_wider_gap_loses_a_smaller_share(rows):
    by_gap = {g: max(r.loss_fraction for r in rows if r.gap_m == g) for g in {r.gap_m for r in rows}}
    shares = [by_gap[g] for g in sorted(by_gap)]
    assert shares == sorted(shares, reverse=True)


def test_curve_loses_thrust_but_not_power(rows):
    curve = [(80e3, 0.28, 35.0), (115e3, 0.58, 98.0)]
    out = ion_wind.with_ion_wind(curve, 0.15, rows)
    for (v0, t0, p0), (v1, t1, p1) in zip(curve, out):
        assert v1 == v0 and p1 == p0 and 0.85 * t0 < t1 < t0


def test_numerical_variations_do_not_change_the_picture(runs):
    base = ion_wind.interaction(runs, ion_wind.CHECK_GAP_M, ion_wind.CHECK_VOLTAGE_V)
    for tag in ("fine", "h2", "nofill"):
        other = ion_wind.interaction(runs, ion_wind.CHECK_GAP_M, ion_wind.CHECK_VOLTAGE_V, tag=tag)
        assert abs(other.loss_fraction - base.loss_fraction) < 0.03


def test_unknown_case_and_out_of_range_lift_are_refused(runs):
    with pytest.raises(KeyError):
        ion_wind.interaction(runs, 0.15, 42e3)
    with pytest.raises(ValueError, match="outside"):
        ion_wind.interaction(runs, 0.15, 115e3, cl=1.4)


def test_momentum_estimate_scales_with_thrust():
    one = ion_wind.momentum_estimate(0.5, 12.0, 0.3, 0.2)
    two = ion_wind.momentum_estimate(1.0, 12.0, 0.3, 0.2)
    assert 0 < one < two < 0.3


def test_layout_variations_are_stored_and_wider_gaps_lose_less(runs, rows):
    wide = ion_wind.table(runs, tag="wide")
    height = ion_wind.table(runs, tag="height")
    assert len(wide) >= 2 and {r.z_m for r in height} == {-0.03, 0.03}
    main_150 = max(r.loss_fraction for r in rows if r.gap_m == 0.15)
    assert all(r.loss_fraction < main_150 for r in wide)
