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


def test_ailerons_are_cut_from_the_tip_panels_behind_the_hinge(c):
    d = c.design
    asm = n001_cad.build(c)
    lay = n001_cad.layout(d)
    whole = n001_cad._wing_strip(d, lay, N.joint_y_m(d) * 1000, d.span_m * 500).Volume()
    tip = asm.objects["wing_tip_right"].obj.val().Volume()
    ailerons = asm.objects["ailerons"].obj.val()
    assert len(ailerons.Solids()) == 2
    assert 0 < ailerons.Volume() / 2 < whole - tip          # the gap around it is left open
    assert whole - tip < 1.15 * ailerons.Volume() / 2
    bb = ailerons.BoundingBox()
    assert bb.ymax < d.span_m * 500 - S.AILERON_TIP_GAP_M * 1000 + 1
    assert bb.ymax - bb.ymin > 2 * N.aileron_start_y_m(d) * 1000


def test_body_parts_sit_inside_the_body_and_clear_of_what_it_carries(c):
    d = c.design
    asm = n001_cad.build(c)
    shape = lambda n: asm.objects[n].obj.val()
    lay = n001_cad.layout(d)
    oval = n001_cad.cq.Matrix([[1, 0, 0, 0], [0, N.POD_WIDTH_M * 500 / lay["radius"], 0, 0],
                               [0, 0, N.POD_DEPTH_M * 500 / lay["radius"], 0]])
    hull = n001_cad._fuselage(d, lay).transformGeometry(oval)
    for name in ("body_frames", "camera_bay", "battery_tray", "boom_tube"):
        for s in shape(name).Solids():
            assert s.intersect(hull).Volume() >= 0.99 * s.Volume(), name
    for name in ("battery", "avionics", "camera", "wing_centre"):
        for s in shape("body_frames").Solids():
            assert s.intersect(shape(name)).Volume() < 1.0, name
    assert shape("battery_tray").intersect(shape("body_frames")).Volume() < 1.0
    assert shape("battery_tray").BoundingBox().zmax <= shape("battery").BoundingBox().zmin + 1e-6


def test_frames_stand_where_the_loads_come_in(c):
    b = S.body_structure(c)
    names = [n for _, n, _ in b["frames"]]
    xs = [x for x, _, _ in b["frames"]]
    assert xs == sorted(xs)
    for word in ("motor", "camera bay, front", "camera bay, rear", "bungee hook", "rear wing bolts", "boom socket"):
        assert any(word in n for n in names), word
    hook = c.balance["cg_x_m"] - N.HOOK_AHEAD_OF_CG_M
    x = next(x for x, n, _ in b["frames"] if "hook" in n)
    assert abs(x - hook) < 0.03


def test_boom_tube_holds_the_tail_load_and_weighs_about_what_was_assumed(c):
    b = S.body_structure(c)
    tube = b["boom"]
    assert tube["stress_pa"] <= S.CARBON_UD_STRESS_PA and tube["wall_m"] >= S.BOOM_MIN_WALL_M
    assert tube["kg"] == pytest.approx(b["assumed_boom_kg"], rel=0.25)
    assert sum(b["parts_kg"].values()) == pytest.approx(b["pod_kg"])
    assert 0.5 * b["assumed_pod_kg"] < b["pod_kg"] < 1.5 * b["assumed_pod_kg"]
    assert c.masses["Structure"]["fuselage pod"] == pytest.approx(b["assumed_pod_kg"])


def test_tail_spar_fits_inside_the_panel_and_holds_the_tail_load(c):
    t = S.tail_structure(c)
    sp = t["spar"]
    assert sp["od_m"] <= sp["room_m"]
    assert sp["stress_pa"] <= S.CARBON_UD_STRESS_PA and sp["wall_m"] >= S.TAIL_SPAR_MIN_WALL_M
    assert 2 * t["panel_load_n"] == pytest.approx(S.boom(c)["tail_load_n"])
    assert sum(t["parts_kg"].values()) == pytest.approx(t["tail_kg"])
    assert 0.5 * t["assumed_tail_kg"] < t["tail_kg"] < 1.5 * t["assumed_tail_kg"]


def test_tail_keeps_its_outer_shape_with_the_control_surfaces_cut_out(c):
    from quav import cad
    d = c.design
    asm = n001_cad.build(c)
    shape = lambda n: asm.objects[n].obj.val()
    lay = n001_cad.layout(d)
    t = lay["tail"]
    old = cad._panel(d.tail_section, t["root_mm"], t["tip_mm"], t["length_mm"], lay["tail_qc_x"], 0.0,
                     t["dihedral_deg"])
    fixed, moving = shape("tail").Volume() / 2, shape("ruddervators").Volume() / 2
    # the kernel's volumes of these thin lofted shapes wander by about a percent
    assert fixed + moving == pytest.approx(old.Volume(), rel=0.02)
    assert 0.10 < moving / old.Volume() < 0.16
    assert shape("tail").intersect(old).Volume() == pytest.approx(fixed, rel=0.02)
    panels = (old, old.mirror("XZ"))
    inside = [s for s in shape("tail_structure").Solids() if s.BoundingBox().ymax > 20 or s.BoundingBox().ymin < -20]
    assert len(inside) == 6                                   # a spar and two ribs each side
    for s in inside:
        assert max(s.intersect(p).Volume() for p in panels) >= 0.99 * s.Volume()
    assert shape("tail_structure").intersect(shape("ruddervators")).Volume() < 1.0


def test_summary_carries_the_counted_weights_to_the_aircraft_and_its_balance(c):
    sm = S.summary(c)
    assert sm["change_kg"] == pytest.approx(sm["counted_kg"] - sm["assumed_kg"])
    assert sm["mass_kg"] == pytest.approx(c.mass_kg + (1 + N.MARGIN_FRACTION) * sm["change_kg"])
    assert {r["group"] for r in sm["rows"]} == {"Wing", "Wing joiners", "Body", "Tail boom", "Tail"}
    # with nothing changed the balance is the design's own
    assert sm["static_margin"] - N.CG_STATIC_MARGIN == pytest.approx(
        -sm["cg_shift_m"] / c.design.mean_chord_m, abs=1e-9)
    assert abs(sm["cg_shift_m"]) < 0.02 and abs(sm["battery_shift_m"]) < 0.05
    assert c.mass_kg == pytest.approx(sm["design_mass_kg"])
