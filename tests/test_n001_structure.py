import pytest

from quav import n001 as N
from quav import n001_cad
from quav import n001_structure as S


@pytest.fixture(scope="module")
def c():
    return N.concept()


@pytest.fixture(scope="module")
def w(c):
    return S.wing_structure(c)


def test_bending_moment_falls_to_nothing_at_the_tip_and_matches_a_hand_sum(c):
    d = c.design
    half = d.span_m / 2
    assert S.bending_moment_nm(c, half, 1.0) == pytest.approx(0.0, abs=1e-9)
    carried = c.mass_kg - c.masses["Structure"]["wing"] - c.group_kg["Solar array"]
    # trapezoid of lift: centroid of a tapered half wing from the root
    centroid = half * (1 + 2 * d.taper) / (3 * (1 + d.taper))
    assert S.bending_moment_nm(c, 0.0, 1.0) == pytest.approx(0.5 * carried * 9.81 * centroid, rel=2e-3)


def test_caps_hold_the_ultimate_load_everywhere_and_are_never_under_gauge(c, w):
    d = c.design
    for k in range(41):
        y = d.span_m / 2 * k / 40
        t = S._interp(w["caps"], y)
        assert t >= S.CAP_MIN_THICKNESS_M - 1e-12
        moment = S.bending_moment_nm(c, y, S.LIMIT_G * S.SAFETY_FACTOR)
        stress = moment / ((S.spar_depth_m(d, y) - t) * S.CAP_WIDTH_M * t)
        assert stress <= S.CARBON_UD_STRESS_PA * (1 + 1e-6), y


def test_tip_does_not_rise_more_than_the_limit_in_level_flight(c, w):
    assert 0 < w["tip_deflection_1g_m"] <= S.TIP_DEFLECTION_LIMIT * c.design.span_m / 2 * (1 + 1e-9)


def test_joiner_fits_inside_the_spar_and_holds_the_joint_moment(c, w):
    j, d = w["joiner"], c.design
    assert j["stress_pa"] <= S.CARBON_UD_STRESS_PA
    assert j["depth_m"] < S.spar_depth_m(d, N.joint_y_m(d) + S.JOINER_HALF_LENGTH_M)
    assert j["moment_nm"] == pytest.approx(S.bending_moment_nm(c, N.joint_y_m(d), S.LIMIT_G * S.SAFETY_FACTOR))


def test_weights_add_up_and_are_set_beside_the_assumed_figure_not_fed_back(c, w):
    assert sum(w["parts_kg"].values()) == pytest.approx(w["wing_kg"])
    assert w["assumed_wing_kg"] == pytest.approx(N.WING_KG_PER_M2 * c.design.wing_area_m2)
    assert w["difference_kg"] == pytest.approx(w["wing_kg"] - w["assumed_wing_kg"])
    assert 0.5 * w["assumed_wing_kg"] < w["wing_kg"] < 1.5 * w["assumed_wing_kg"]
    assert c.masses["Structure"]["wing"] == pytest.approx(w["assumed_wing_kg"])


def test_ribs_stand_at_the_bolts_the_joints_the_aileron_and_the_tip(c, w):
    d = c.design
    ys = [y for y, _, _ in w["ribs"]]
    assert ys == sorted(ys) and 0 < ys[0] and ys[-1] + S.RIB_THICKNESS_M <= d.span_m / 2 + 1e-9
    joint = N.joint_y_m(d)
    assert any(abs(y + S.RIB_THICKNESS_M - joint) < 1e-9 for y, p, _ in w["ribs"] if p == "centre")
    assert any(abs(y - joint) < 1e-9 for y, p, _ in w["ribs"] if p == "tip")


def test_drawn_structure_sits_inside_the_wing_and_matches_the_sums(c, w):
    asm = n001_cad.build(c)
    shape = lambda n: asm.objects[n].obj.val()
    wing = [s for n in ("wing_centre", "wing_tip_right", "wing_tip_left") for s in shape(n).Solids()]
    for name in ("wing_spar", "wing_ribs", "wing_joiners"):
        total = inside = 0.0
        for s in shape(name).Solids():
            total += s.Volume()
            inside += sum(s.intersect(p).Volume() for p in wing)
        assert inside >= 0.995 * total, name
    assert shape("wing_joiners").Volume() * 1e-9 * S.CARBON_KG_PER_M3 == pytest.approx(w["joiners_kg"], rel=0.01)
    assert len(shape("wing_ribs").Solids()) == 1 + 2 * len(w["ribs"])
