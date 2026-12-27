import math
import xml.etree.ElementTree as ET

import pytest

from quav import n001 as N
from quav import patrol as P
from quav.design import Design
from quav.sizing import G, RHO


@pytest.fixture(scope="module")
def c():
    return N.concept()


def test_parts_sum_to_the_all_up_mass_and_the_wing_holds_the_stall_speed(c):
    assert sum(sum(p.values()) for p in c.masses.values()) == pytest.approx(c.mass_kg, abs=1e-9)
    stall = math.sqrt(2 * c.mass_kg * G / (RHO * c.aircraft.wing_area_m2 * c.design.cl_max))
    assert N.STALL_MS - 0.02 <= stall <= N.STALL_MS + 1e-3


def test_payload_is_the_one_kilogram_camera_class_of_the_study(c):
    assert sum(N.PAYLOAD_PARTS.values()) == pytest.approx(P.SPECS["1 kg"].payload_kg)
    assert c.design.payload_power_w >= N.CAMERA_W


def test_growth_allowance_is_carried(c):
    rest = c.mass_kg - c.group_kg["Growth allowance"]
    assert c.group_kg["Growth allowance"] == pytest.approx(N.MARGIN_FRACTION * rest)


def test_cells_stay_on_the_wing_clear_of_joints_hinges_and_each_other(c):
    d = c.design
    half, joint, ail = d.span_m / 2, N.joint_y_m(d), N.aileron_start_y_m(d)
    seen = set()
    for cell in c.cells:
        y_in, y_out = sorted((abs(cell.y_m), abs(cell.y_m + N.CELL_SPAN_M)))
        back = cell.x_frac + N.CELL_STRIP_M / cell.chord_m
        assert cell.x_frac >= N.CELL_FRONT_FRAC - 1e-9
        assert back <= (N.HINGE_FRAC - N.HINGE_MARGIN_FRAC if y_out > ail else N.CELL_BACK_FRAC) + 1e-9
        assert y_in >= N.ROOT_KEEPOUT_M - 1e-9 and y_out <= half - N.TIP_KEEPOUT_M + 1e-9
        assert y_out <= joint - N.JOINT_KEEPOUT_M + 1e-9 or y_in >= joint + N.JOINT_KEEPOUT_M - 1e-9
        assert cell.chord_m <= N.chord_at(d, y_in) + 1e-9      # placed on the shorter chord
        key = (round(cell.y_m, 4), round(cell.x_frac, 4))
        assert key not in seen
        seen.add(key)
    assert len(c.cells) % 2 == 0
    assert 0.40 < c.cell_area_m2 / c.aircraft.wing_area_m2 < P.SOLAR_COVERAGE


def test_strings_stay_below_the_empty_battery_voltage(c):
    wires = N.strings(c.cells)
    assert sum(w["cells"] for w in wires.values()) == len(c.cells)
    assert wires["right tip"] == wires["left tip"]
    for w in wires.values():
        assert w["voc"] < N.battery()["empty_v"]
        assert w["unused"] == 0


def test_battery_is_thirty_real_cells_within_their_current_rating(c):
    b = N.battery()
    assert b["cells"] == 30 and b["wh"] == pytest.approx(609.0)
    assert c.motor_peak_w / b["empty_v"] < b["max_a"]
    assert c.aircraft.battery_wh == b["wh"]
    pack = N.battery_pack_dims()
    assert math.hypot(pack["width_m"], pack["height_m"]) < c.design.fuselage_dia_m


def test_hand_launch_closes_at_the_assumed_throw_and_fails_on_a_weak_one(c):
    assert c.launch["reached"] and c.launch["lowest_m"] >= -N.LAUNCH_MAX_DROP_M
    weak = N.launch(c.design, c.mass_kg, c.motor_peak_w, v0=5.0)
    strong = N.launch(c.design, c.mass_kg, c.motor_peak_w, v0=9.0)
    assert weak["lowest_m"] < -N.LAUNCH_HEIGHT_M < c.launch["lowest_m"] <= strong["lowest_m"]
    climb = (c.motor_peak_w * 0.6 - c.aircraft.drag_n * c.aircraft.cruise_ms) / (c.mass_kg * G)
    assert climb >= N.CLIMB_MS


def test_thrust_inversion_matches_the_propeller_power_model():
    from quav.prop import shaft_power_w
    t = N.thrust_from_shaft_w(0.7, 300.0, 8.0)
    assert shaft_power_w(0.7, t, 8.0) == pytest.approx(300.0, rel=1e-6)


def test_layout_balances_with_camera_clear_of_blades_and_wing(c):
    b, st = c.balance, c.balance["stations"]
    assert b["battery_fits"] and b["camera_clear_of_wing"]
    assert b["camera_span_m"][0] >= st["folded_blade_tip"] + N.BLADE_CLEARANCE_M - 0.011
    moment = sum(kg * x for kg, x in b["items"].values())
    assert moment / b["total_kg"] == pytest.approx(b["cg_x_m"], abs=1e-9)
    assert b["total_kg"] == pytest.approx(c.mass_kg, abs=1e-6)
    assert b["neutral_point_frac"] - b["cg_frac"] == pytest.approx(N.CG_STATIC_MARGIN)
    assert 0.25 < b["cg_frac"] < 0.40


def test_endurance_follows_the_seasons_and_sits_below_the_study(c):
    days = N.days(c)
    study = N.study_point()
    hours = [days[s].endurance_h for s in ("midsummer", "equinox", "midwinter")]
    assert hours == sorted(hours, reverse=True)
    assert hours[2] > N.dark_hours(c) > 5.0
    assert 12.0 < hours[0] < P.best_day(study, "midsummer").endurance_h
    assert c.mass_kg > study.mass_kg and c.aircraft.load_w > study.load_w


def test_drag_table_sums_to_the_cruise_drag_and_glide_is_better_than_twenty(c):
    assert sum(N.drag_table(c).values()) == pytest.approx(c.aircraft.drag_n, rel=1e-9)
    g = N.glide(c)
    assert g["best_ratio"] >= g["ratio"] > 20.0


def test_bigger_propeller_is_slower_and_quieter_in_the_model(c):
    rows = N.prop_trade(c)
    assert [r["rpm"] for r in rows] == sorted((r["rpm"] for r in rows), reverse=True)
    assert [r["dba_120m"] for r in rows] == sorted((r["dba_120m"] for r in rows), reverse=True)
    assert sum(r["chosen"] for r in rows) == 1
    n = N.noise(c)
    assert n["cruise_tip_mach"] < 0.2
    assert n["heights"][120.0]["glide_db"] < n["heights"][120.0]["cruise_dba"] < n["heights"][120.0]["climb_dba"]


def test_longest_transport_piece_is_the_wing_centre_panel(c):
    pieces = N.transport(c)
    longest = max(pieces, key=lambda p: p[1])
    assert longest[0] == "Wing centre panel" and longest[1] < 1.5
    total = sum(kg * (2 if "(two)" in name else 1) for name, _, _, kg in pieces)
    assert total == pytest.approx(c.mass_kg - c.masses["Structure"]["wing joiners"], rel=1e-6)


def test_variant_restores_the_assumptions(c):
    before = N.PROP_EFFICIENCY
    better = N.variant(PROP_EFFICIENCY=0.70)
    assert N.PROP_EFFICIENCY == before
    assert better.aircraft.load_w < c.aircraft.load_w
    assert N.concept().mass_kg == pytest.approx(c.mass_kg)


def test_nj1_design_defaults_are_untouched():
    d = Design()
    assert (d.span_m, d.fuselage_len_m, d.fuselage_dia_m, d.prop_dia_m) == (2.5, 1.3, 0.13, 0.50)
    assert P.FUSELAGE_LEN_PER_SPAN == 0.52


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    from quav.n001_report import write
    path = tmp_path_factory.mktemp("n001")
    write(str(path))
    return path


def test_report_model_and_drawing_are_written(out):
    for name in ("n001_report.md", "n001.step", "n001_three_view.svg", "n001_day.png"):
        assert (out / name).stat().st_size > 0, name
    text = (out / "n001_report.md").read_text()
    for phrase in ("unarmed", "Nothing here has been built or measured", "Sizing study",
                   "least certain", "Assumptions to check"):
        assert phrase in text
    assert "nan" not in text.lower().split() and "{" not in text


def test_drawing_has_three_views_cells_and_the_span(out, c):
    root = ET.parse(out / "n001_three_view.svg").getroot()
    ns = "{http://www.w3.org/2000/svg}"
    texts = ["".join(t.itertext()) for t in root.iter(ns + "text")]
    for label in ("Top view", "Front view", "Side view"):
        assert any(label in t for t in texts)
    assert any(f"{len(c.cells)} solar cell strips" in t for t in texts)
    cell_groups = [g for g in root.iter(ns + "g") if g.get("class") == "cell"]
    assert sum(len(list(g)) for g in cell_groups) >= len(c.cells)


def test_model_has_every_named_part(c):
    from quav import n001_cad
    names = n001_cad.part_names(n001_cad.build(c))
    assert set(names) == set(n001_cad.COLOURS)
