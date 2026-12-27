import json

import pytest

from quav import n001 as N
from quav import n001_cad, n001_viewer as V


@pytest.fixture(scope="module")
def c():
    return N.concept()


@pytest.fixture(scope="module")
def m(c):
    return V.model(c)


def _extent(part, axis):
    values = [v * V.UNIT_MM for v in part["v"][axis::3]]
    return min(values), max(values)


def test_every_cad_part_is_in_the_view_and_can_be_switched(c, m):
    asm = n001_cad.build(c)
    assert set(m["parts"]) == set(n001_cad.part_names(asm))
    switched = [p for g in m["groups"] for p in g["parts"]]
    assert sorted(switched) == sorted(m["parts"])
    for g in ("wing", "spar", "ribs", "solar", "body", "frames", "camera", "tail", "tailparts", "prop", "hook"):
        assert g in {x["id"] for x in m["groups"]}


def test_triangles_are_well_formed_and_match_the_design_size(c, m):
    d = c.design
    for name, part in m["parts"].items():
        assert len(part["v"]) % 3 == 0 and len(part["i"]) % 3 == 0 and part["i"], name
        assert max(part["i"]) < len(part["v"]) // 3, name
    y0, y1 = _extent(m["parts"]["wing_tip_right"], 1)
    assert y0 == pytest.approx(N.joint_y_m(d) * 1000, abs=3)
    assert d.span_m * 500 - 15 < y1 <= d.span_m * 500 + 1      # raised tips shorten the plan view a little
    x0, x1 = _extent(m["parts"]["fuselage"], 0)
    assert x1 - x0 == pytest.approx(d.fuselage_len_m * 1000, abs=2)
    r0, r1 = _extent(m["parts"]["prop_disc"], 2)
    assert r1 - r0 == pytest.approx(d.prop_dia_m * 1000, abs=2)


def test_bungee_hook_sits_under_the_belly_ahead_of_the_balance_point(c, m):
    hook = m["parts"]["launch_hook"]
    x0, x1 = _extent(hook, 0)
    assert (x0 + x1) / 2 == pytest.approx((c.balance["cg_x_m"] - N.HOOK_AHEAD_OF_CG_M) * 1000, abs=0.2)
    assert _extent(hook, 2)[0] < -N.POD_DEPTH_M * 500
    assert any(l["text"] == "Bungee hook" for l in m["labels"])


def test_figures_are_the_design_model_figures(c, m):
    rows = {r["label"]: r["value"] for s in m["facts"] for r in s["rows"]}
    motor = c.masses["Propulsion"]["motor"]
    assert rows["Motor"] == f"{motor * 1000:.0f} g, {c.motor_peak_w:.0f} W at full power"
    assert rows["Climb at full power"].endswith(f"(sized for {N.CLIMB_MS:g})")
    assert float(rows["Climb at full power"].split()[0]) == pytest.approx(N.CLIMB_MS, abs=0.1)
    assert rows["Launch"] == "ground bungee from a cradle"
    assert rows["All-up weight"] == f"{c.mass_kg:.2f} kg"
    assert sum(g["kg"] for g in m["masses"]) == pytest.approx(c.mass_kg, abs=1e-3)
    assert "Unarmed" in m["note"]


def test_wing_structure_is_shown_as_an_estimate_beside_the_assumed_weight(c, m):
    from quav import n001_structure as S
    w = S.wing_structure(c)
    rows = {r["label"]: r["value"] for s in m["facts"] if s["title"] == "Wing structure" for r in s["rows"]}
    assert rows["Wing weight from its parts"].startswith(f"{w['wing_kg']:.2f} kg")
    assert f"{w['assumed_wing_kg']:.2f} kg" in rows["Wing weight from its parts"]
    assert "not checked" in rows["Status"]
    assert all(m["parts"][p]["see_through"] for p in ("wing_centre", "wing_tip_right", "wing_tip_left"))


def test_hand_launch_variant_has_no_hook(c):
    hand = V.model(N.variant(LAUNCH_METHOD="hand"))
    assert "launch_hook" not in hand["parts"]
    assert "hook" not in {g["id"] for g in hand["groups"]}
    assert not any(l["text"] == "Bungee hook" for l in hand["labels"])


def test_page_is_written_with_its_data_beside_it_or_inside_it(tmp_path):
    page = V.write(tmp_path / "split")
    assert json.loads((tmp_path / "split" / "model.json").read_text())["name"] == "N-001"
    assert V.INLINE_MARK in page.read_text()
    one = V.write(tmp_path / "one", inline=True).read_text()
    assert not (tmp_path / "one" / "model.json").exists()
    assert '<script id="model" type="application/json">' in one and V.INLINE_MARK not in one
