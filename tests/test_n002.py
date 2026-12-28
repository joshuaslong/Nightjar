import math

import pytest

from quav import n002 as M
from quav import perpetual as Q
from quav import perpetual_data as D
from quav.sizing import G, RHO

SPAN, CELLS, CHORD = 9.0, 78, 0.51      # the design the search lands on; closed directly to keep the tests quick


@pytest.fixture(scope="module")
def c():
    return M.close(SPAN, CELLS, chord_m=CHORD)


def test_parts_sum_to_the_all_up_mass(c):
    assert sum(sum(p.values()) for p in c.masses.values()) == pytest.approx(c.mass_kg, abs=2e-4)
    assert sum(c.aircraft.masses.values()) == pytest.approx(c.mass_kg, abs=2e-4)


def test_it_is_the_45_lb_aircraft_and_under_the_small_drone_limit(c):
    assert c.mass_kg <= M.DESIGN_LB / M.LB
    assert c.mass_kg > 0.95 * M.DESIGN_LB / M.LB
    assert c.mass_kg < M.PART_107_KG


def test_stall_and_cruise_follow_the_wing(c):
    a = c.aircraft
    stall = math.sqrt(2 * c.mass_kg * G / (RHO * a.wing_area_m2 * Q.CL_MAX))
    assert a.stall_ms == pytest.approx(stall, rel=1e-3)
    assert a.stall_ms <= M.MAX_STALL_MS
    assert a.cruise_ms == pytest.approx(M.SPEED_OVER_STALL * stall, rel=1e-3)


def test_battery_is_whole_strings_of_the_named_cell(c):
    assert c.cells % M.SERIES == 0
    assert c.aircraft.battery_wh == pytest.approx(c.cells * M.CELL_WH)
    assert M.CELL_WH / M.CELL_KG == pytest.approx(M.CELL_WH_PER_KG, rel=0.02)
    pack = c.aircraft.battery_wh / c.group_kg["Battery"]
    assert pack == pytest.approx(M.CELL_WH_PER_KG / (1 + M.PACK_OVERHEAD), rel=0.02)


def test_cells_fit_on_the_wing_and_cover_less_than_the_study_assumed(c):
    s = c.solar
    assert s["area_m2"] == pytest.approx(s["whole"] * 0.125**2 + s["strips"] * 0.125**2 / 3)
    assert 0.55 < s["coverage"] < 0.80
    chord = c.design.mean_chord_m
    for y, whole, strips in s["columns"]:
        used = whole * 0.1265 + strips * (0.125 / 3 + 0.0015)
        assert used <= (0.90 - 0.07) * chord + 0.0016
        assert y + 0.125 <= c.design.span_m / 2
    outer = [col for col in s["columns"] if col[0] + 0.125 > s["aileron_from_m"]]
    inner = [col for col in s["columns"] if col[0] + 0.125 <= s["aileron_from_m"]]
    assert max(w for _, w, _ in outer) < max(w for _, w, _ in inner)     # the ailerons cost a row


def test_wing_structure_is_light_but_not_lighter_than_atlantiksolar(c):
    w = c.wing
    assert sum(w["parts_kg"].values()) == pytest.approx(w["wing_kg"])
    assert 0.5 < w["kg_per_m2"] < 1.0
    whole = c.group_kg["Structure"] / c.aircraft.wing_area_m2
    assert whole > Q.AS_STRUCTURE_KG / (Q.AS_SPAN_M * Q.AS_CHORD_M)
    moulded = M.close(SPAN, CELLS, "moulded", chord_m=CHORD)
    assert moulded.wing["wing_kg"] > 1.3 * w["wing_kg"]


def test_spar_holds_the_ultimate_load(c):
    w = c.wing
    arm = w["spar_depth_m"] - w["root_cap_m"]
    stress = w["root_moment_nm"] / (arm * M.CAP_WIDTH_M * w["root_cap_m"])
    assert stress <= M.S.CARBON_UD_STRESS_PA * 1.001
    assert w["tip_rise_1g_m"] <= M.TIP_DEFLECTION_LIMIT * c.design.span_m / 2 * 1.01


def test_battery_sits_in_the_pod_behind_the_camera_and_the_aircraft_balances(c):
    b = c.balance
    assert b["battery_fits"] and b["camera_clear_of_wing"]
    total = sum(m for m, _ in b["items"].values())
    assert total == pytest.approx(c.mass_kg, abs=2e-4)
    cg = sum(m * x for m, x in b["items"].values()) / total
    assert cg == pytest.approx(b["cg_x_m"], abs=1e-6)
    assert b["neutral_point_frac"] - b["cg_frac"] == pytest.approx(M.CG_STATIC_MARGIN)


def test_drive_is_close_to_the_sixty_percent_the_study_assumed(c):
    assert 0.5 < c.drive["total"] < 0.7
    assert c.aircraft.propulsion_w == pytest.approx(c.drive["electrical_w"])
    assert c.motor_peak_w > 3 * c.aircraft.propulsion_w


def test_it_flies_through_a_clear_midsummer_night_but_not_midwinter(c):
    a = c.aircraft
    summer = Q.day_night(a, D.clear())
    assert summer.continuous and summer.dawn_reserve > 0.25
    assert not Q.day_night(a, D.clear(day=355)).continuous


def test_season_agrees_with_the_study_tool_and_is_shorter_than_the_study_promised(c):
    a = c.aircraft
    for aged in (False, True):
        s = M.season(a, aged=aged)
        assert s == D.window(a, D.LATITUDE, **(D.AGED if aged else {}))
    study = M.study_aircraft()
    assert M.season(a)[2] < M.season(study)[2]
    assert M.season(a, aged=True)[2] < M.season(a)[2]


def test_it_falls_short_of_the_study_requirement_at_this_weight(c):
    assert not M.meets(c)
    assert M.meets(c, D.BARE)


def test_levers_move_the_season_the_right_way(c):
    base = M.season(c.aircraft)[2]
    less_power = M.variant(c, PAYLOAD_W=15.0, AVIONICS_W=8.0)
    assert less_power["new"][2] > base
    assert M.variant(c, build="moulded")["new"][2] < base
    assert M.variant(c, cell_key="ordinary")["aged"] is None
    assert M.PAYLOAD_W == 21.0 and M.close(SPAN, CELLS, chord_m=CHORD).mass_kg == pytest.approx(c.mass_kg)


def test_bungee_launch_releases_above_the_stall(c):
    la = M.launch(c)
    assert la["margin"] > 0.2 and la["lowest_m"] >= -0.05 and la["peak_g"] < 4.0


def test_wind_costs_power(c):
    slow, fast = M.at_speed(c, 9.0), M.at_speed(c, 18.0)
    assert fast["load_w"] > 1.5 * slow["load_w"]
    assert slow["continuous"] and not fast["continuous"]


def test_report_names_the_design_and_its_limits(c):
    from quav import n002_report as R
    assert R._season((80, 265, 186)) == "21 Mar to 22 Sep (186 days)"
    assert "N-002" in R.mass_table(c, M.study_aircraft()) or "All-up" in R.mass_table(c, M.study_aircraft())
    assert "18 m/s" in R.wind_table(c)


def test_the_search_lands_on_the_design_these_tests_close():
    c = M.concept()
    assert (c.design.span_m, c.cells, c.design.mean_chord_m) == (SPAN, CELLS, CHORD)
