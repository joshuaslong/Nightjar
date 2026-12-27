import numpy as np
import pytest

from quav import ion_wind, laminar
from quav.design import Design

CHORD = Design().mean_chord_m


@pytest.fixture(scope="module")
def runs():
    return ion_wind.load_runs()


def test_flat_plate_transition_matches_the_textbook_value():
    assert laminar.blasius_check(50.0, 2.0) == pytest.approx(2.8e6, rel=0.08)


def test_march_finds_no_transition_on_a_short_accelerating_surface():
    s = np.linspace(0.0, 0.2, 400)
    ue = 12.0 * (s / 0.2) ** 0.3 + 1e-9
    ue[0] = 0.0
    end, why, n = laminar.march(s, ue, s / 0.2)
    assert (end, why) == (1.0, "trailing edge") and n.max() == 0.0


def test_march_separates_in_a_strong_adverse_gradient():
    s = np.linspace(0.0, 0.2, 800)
    ue = 12.0 * np.where(s < 0.02, s / 0.02, 1.0 - 4.0 * (s - 0.02))
    end, why, _ = laminar.march(s, ue, s / 0.2)
    assert why == "separation" and 0.1 < end < 0.6


def test_a_forward_force_next_to_the_skin_delays_separation(runs):
    clean = next(r for r in runs if r["tag"] == "main" and r["ion"] is None and r["alpha"] == 3)
    wall = dict(clean["wall"])
    base = laminar.analyse(wall, CHORD)["upper"].x_end
    wall["fx"] = [200.0] * len(wall["x"])          # N/m^3 pushing aft along the whole skin
    assert laminar.analyse(wall, CHORD)["upper"].x_end > base + 0.01


def test_clean_wing_separation_agrees_with_xfoil(runs):
    for alpha, x_ref in laminar.XFOIL_SEPARATION.items():
        r = next(r for r in runs if r["tag"] == "main" and r["ion"] is None and r["alpha"] == alpha)
        res = laminar.analyse(r["wall"], CHORD)
        assert res["upper"].ends_by == "separation"
        assert res["upper"].x_end == pytest.approx(x_ref, abs=0.04)
        assert res["lower"].ends_by == "trailing edge"       # XFOIL: laminar to the trailing edge
        assert 0.0 <= res["upper"].x_stagnation < 0.02


def test_ion_wind_barely_moves_the_end_of_laminar_flow(runs):
    for gap, kv in ((0.09, 81e3), (0.15, 115e3)):
        c = laminar.compare(runs, CHORD, gap, kv)
        assert abs(c["upper_end_on"] - c["upper_end_off"]) < 0.03
        assert c["upper_n_on"] < 4.0 and c["lower_n_on"] < 4.0
        assert 0.0 < c["footprint"] < 0.5
        assert 0.0 < c["ue_gain"] < 0.08


def test_footprint_of_a_clean_run_is_zero(runs):
    clean = next(r for r in runs if r["tag"] == "main" and r["ion"] is None)
    assert laminar.footprint(clean["wall"], CHORD) == 0.0


def test_compare_refuses_a_case_without_wall_data(runs):
    with pytest.raises(KeyError):
        laminar.compare(runs, CHORD, 0.15, 42e3)


def test_sd7037_runs_give_the_same_picture(runs):
    from quav.wing_thruster import section_surfaces
    upper, lower = section_surfaces("sd7037", 80)
    thickness = max(u[1] - l[1] for u, l in zip(upper, lower))
    assert thickness == pytest.approx(0.092, abs=0.004)
    for gap, kv in ((0.09, 81e3), (0.15, 115e3)):
        i = ion_wind.interaction(runs, gap, kv, tag="sd7037")
        base = ion_wind.interaction(runs, gap, kv)
        assert 0.02 < i.loss_fraction < base.loss_fraction
        c = laminar.compare(runs, CHORD, gap, kv, tag="sd7037")
        assert abs(c["upper_end_on"] - c["upper_end_off"]) < 0.01
        assert c["upper_why"] == "separation" and c["lower_why"] == "trailing edge"


def test_sd7037_separation_is_within_reach_of_xfoil_but_earlier(runs):
    for alpha, x_ref in laminar.XFOIL_SEPARATION_SD7037.items():
        r = next(r for r in runs if r["tag"] == "sd7037" and r["ion"] is None and r["alpha"] == alpha)
        x = laminar.analyse(r["wall"], CHORD, "sd7037")["upper"].x_end
        assert x_ref - 0.16 < x <= x_ref + 0.02       # documented as the weaker check
