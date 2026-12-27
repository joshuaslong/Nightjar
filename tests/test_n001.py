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
        if cell.x_frac >= N.HINGE_FRAC:      # a strip on the aileron itself
            assert y_in >= ail - 1e-9 and back <= N.AILERON_CELL_BACK_FRAC + 1e-9
        else:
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
    assert pack["width_m"] < N.POD_WIDTH_M - 0.02 and pack["height_m"] < N.POD_DEPTH_M / 2


def test_hand_launch_of_the_second_pass_closes_at_the_assumed_throw_and_fails_on_a_weak_one():
    c = N.second_pass()
    assert c.launch["reached"] and c.launch["lowest_m"] >= -N.LAUNCH_MAX_DROP_M
    weak = N.launch(c.design, c.mass_kg, c.motor_peak_w, v0=5.0)
    strong = N.launch(c.design, c.mass_kg, c.motor_peak_w, v0=9.0)
    assert weak["lowest_m"] < -N.LAUNCH_HEIGHT_M < c.launch["lowest_m"] <= strong["lowest_m"]


def test_bungee_launch_leaves_with_a_wide_speed_margin_and_loses_no_height(c):
    b = c.launch
    assert b["release_ms"] > 1.3 * N.STALL_MS and b["lowest_m"] >= -1e-9 and b["height_m"] > 0
    assert b["peak_g"] < 5.0
    weak = N.bungee_launch(c.design, c.mass_kg, pull_n=0.8 * N.BUNGEE_PULL_N)
    assert 1.2 * N.STALL_MS < weak["release_ms"] < b["release_ms"]
    # energy check: the aircraft cannot leave with more than the rubber stored
    assert 0.5 * c.mass_kg * b["release_ms"] ** 2 < N.bungee_kit()["energy_j"]


def test_bungee_held_by_hand_drops_to_the_ground_and_the_rail_has_the_smaller_margin(c):
    held = N.bungee_launch(c.design, c.mass_kg, pull_n=N.HAND_HOLD_N, ramp_m=0.0)
    assert held["lowest_m"] < -1.5
    rail = N.rail_launch(c.design, c.mass_kg, c.motor_peak_w)
    assert rail["margin"] < c.launch["margin"]
    kit = N.bungee_kit()
    assert kit["kg"] == pytest.approx(sum(kit["parts"].values())) and kit["kg"] < N.RAIL["kg"]


def test_motor_is_sized_for_the_climb_and_recovers_from_a_missed_landing(c):
    a = c.aircraft
    climbs = N.climb_out(c)
    assert climbs["cruise speed"]["climb_ms"] == pytest.approx(N.CLIMB_MS, abs=0.02)
    assert climbs["cruise speed"]["electrical_w"] == pytest.approx(c.motor_peak_w, rel=0.01)
    assert climbs["missed landing, air brakes still out"]["climb_ms"] > 0.8
    assert climbs["missed landing, air brakes in"]["climb_ms"] > 1.5
    thrust = N.thrust_at_torque_n(c.design, a.cruise_ms, c.masses["Propulsion"]["motor"])
    assert thrust == pytest.approx(N.climb_thrust_n(c.mass_kg, a.drag_n, a.cruise_ms), rel=0.01)
    gentle = N.gentle_climb()
    assert N.CLIMB_MS == 3.0 and gentle.masses["Propulsion"]["motor"] < c.masses["Propulsion"]["motor"]
    assert gentle.mass_kg == pytest.approx(6.80, abs=0.01) and gentle.motor_peak_w == pytest.approx(324, abs=1)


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


def test_camera_retracts_completely_into_the_deeper_pod(c):
    assert N.CAMERA_STROKE_M > N.CAMERA_BALL_BELOW_M
    top_when_raised = N.CAMERA_HEIGHT_M - N.CAMERA_BALL_BELOW_M + N.CAMERA_STROKE_M
    assert top_when_raised < N.POD_DEPTH_M - 0.005
    assert N.POD_WIDTH_M > N.CAMERA_WIDTH_M + 0.03
    assert c.design.fuselage_dia_m == pytest.approx((N.POD_WIDTH_M + N.POD_DEPTH_M) / 2)


def test_drive_chain_multiplies_out_and_reproduces_the_reference_motor(c):
    dr = N.cruise_drive(c)
    assert dr["total"] == pytest.approx(dr["prop"] * dr["motor"] * dr["esc"])
    assert dr["electrical_w"] == pytest.approx(c.aircraft.propulsion_w)
    assert 0.5 < dr["total"] < 0.7 and dr["prop"] < 0.9
    # The reference motor at its published idle point: all of its input is the idle loss.
    idle_w = N.MOTOR_REF_LOSS_NM * 170.0 * 22.0 * 2 * math.pi / 60.0
    assert idle_w == pytest.approx(0.4 * 22.0)
    assert N.MOTOR_REF_PEAK_NM == pytest.approx(0.84, abs=0.01)


def test_hand_launch_motor_is_sized_by_launch_torque():
    c = N.second_pass()
    torque = N.launch_torque_nm(c.design, c.motor_peak_w)
    motor = c.masses["Propulsion"]["motor"]
    assert motor == pytest.approx(N.MOTOR_REF_KG * torque / N.MOTOR_REF_PEAK_NM)
    small = N.variant(LAUNCH_METHOD="hand", PROP_DIA_PER_SPAN=0.5 / c.design.span_m)
    assert small.masses["Propulsion"]["motor"] < motor


def test_first_pass_is_reproduced_and_the_second_pass_is_set_beside_it(c):
    first = N.first_pass()
    assert first.mass_kg == pytest.approx(6.63, abs=0.01)
    assert len(first.cells) == 84 and first.motor_peak_w == 540.0
    assert N.days(first)["midsummer"].endurance_h == pytest.approx(14.0, abs=0.05)
    assert N.FIXED_CRUISE_EFFICIENCY is None and N.POD_DEPTH_M == 0.18
    second = N.second_pass()
    assert second.mass_kg == pytest.approx(6.98, abs=0.01) and second.motor_peak_w == 570.0
    assert len(second.cells) > len(first.cells) and second.mass_kg > first.mass_kg
    assert c.mass_kg < second.mass_kg and c.motor_peak_w < second.motor_peak_w
    assert c.masses["Propulsion"]["motor"] < second.masses["Propulsion"]["motor"]
    assert N.days(c)["midsummer"].endurance_h >= N.days(second)["midsummer"].endurance_h
    assert N.LAUNCH_METHOD == "bungee"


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
    before = N.BLADE_LIFT_TO_DRAG
    better = N.variant(BLADE_LIFT_TO_DRAG=30.0)
    assert N.BLADE_LIFT_TO_DRAG == before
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
                   "least certain", "Assumptions to check", "First pass", "Second pass"):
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
