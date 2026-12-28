import pytest

cq = pytest.importorskip("cadquery")

from quav import n002 as M
from quav import n002_cad as K
from quav import n002_viewer as W
from quav import n001_viewer as V


@pytest.fixture(scope="module")
def c():
    return M.concept()


@pytest.fixture(scope="module")
def asm(c):
    return K.build(c)


@pytest.fixture(scope="module")
def m(c, asm):
    return W.model(c, asm)


def _box(asm, name):
    return asm.objects[name].obj.val().BoundingBox()


def _extent(part, axis):
    values = [v * V.UNIT_MM for v in part["v"][axis::3]]
    return min(values), max(values)


def test_every_part_is_a_valid_solid_with_a_colour(asm):
    names = K.part_names(asm)
    assert set(names) == set(K.COLOURS)
    for name in names:
        assert asm.objects[name].obj.val().isValid(), name


def test_wing_is_five_equal_panels_with_the_outer_pair_raised(c, asm):
    d = c.design
    panel = c.solar["panel_m"] * 1000
    assert 5 * panel == pytest.approx(d.span_m * 1000)
    assert _box(asm, "wing_centre").ylen == pytest.approx(panel, abs=1)
    inner, outer = _box(asm, "wing_inner_right"), _box(asm, "wing_outer_right")
    assert (inner.ymin, inner.ymax) == pytest.approx((panel / 2, 1.5 * panel), abs=1)
    assert outer.ymin == pytest.approx(1.5 * panel, abs=8)
    assert d.span_m * 500 - 15 < outer.ymax <= d.span_m * 500 + 1     # raised panels shorten the plan view a little
    assert outer.zmax > inner.zmax + 100
    left = _box(asm, "wing_outer_left")
    assert (left.ymin, left.zmax) == pytest.approx((-outer.ymax, outer.zmax), abs=1)


def test_solar_cells_match_the_layout_and_lie_on_the_wing(c, asm):
    cells = asm.objects["solar_cells"].obj.val()
    assert len(cells.Solids()) == c.solar["whole"] + c.solar["strips"]
    top = sum(s.Volume() for s in cells.Solids()) / K.CELL_THICKNESS_MM / 1e6
    assert top == pytest.approx(c.solar["area_m2"], rel=0.03)
    box, wing = cells.BoundingBox(), _box(asm, "wing_centre")
    assert wing.xmin < box.xmin and box.xmax < wing.xmax
    assert abs(box.ymax) < c.design.span_m * 500


def test_battery_fills_its_block_and_sits_inside_the_pod_behind_the_camera(c, asm):
    b, pack = c.balance, M.pack_dims(c.cells, c.cell)
    box = _box(asm, "battery")
    assert (box.xmin, box.xmax) == pytest.approx([x * 1000 for x in b["battery_span_m"]], abs=0.5)
    assert box.ylen == pytest.approx(pack["width_m"] * 1000, abs=0.5)
    assert box.zlen == pytest.approx(pack["height_m"] * 1000, abs=0.5)
    assert c.cells % M.CELLS_PER_BLOCK == 0
    assert box.xmin > b["camera_back_m"] * 1000
    # every corner of the block is inside the pod's oval
    half_w, half_d = M.POD_WIDTH_M * 500, M.POD_DEPTH_M * 500
    for z in (box.zmin, box.zmax):
        assert (box.ymax / half_w) ** 2 + (z / half_d) ** 2 < 1


def test_boom_reaches_the_tail_and_structure_stays_inside_the_wing(c, asm):
    tube, tail, hull = _box(asm, "boom_tube"), _box(asm, "tail"), _box(asm, "fuselage")
    assert tube.ylen == pytest.approx(M.BOOM_OD_M * 1000, abs=0.5)
    assert tube.xmin < hull.xmax and tube.xmax == pytest.approx(c.design.fuselage_len_m * 1000, abs=2)
    assert tail.xmax <= tube.xmax + 1
    ribs = asm.objects["wing_ribs"].obj.val()
    assert len(ribs.Solids()) == len(M.rib_stations(c.design))
    assert len(asm.objects["wing_joiners"].obj.val().Solids()) == 8      # four joiners, each half in its own panel
    spar = _box(asm, "wing_spar")
    assert spar.ylen == pytest.approx(_box(asm, "wing_outer_right").ymax * 2, abs=20)


def test_step_file_and_drawing_are_written(c, asm, tmp_path):
    step = tmp_path / "n002.step"
    asm.export(str(step))
    back = cq.importers.importStep(str(step))
    assert back.val().BoundingBox().ylen == pytest.approx(c.design.span_m * 1000, abs=30)
    svg = tmp_path / "n002_three_view.svg"
    K.three_view(asm, c, str(svg))
    text = svg.read_text()
    for word in ("Top view", "Front view", "Side view", "N-002", "Unarmed"):
        assert word in text


def test_viewer_shows_every_part_and_the_design_figures(c, asm, m):
    assert set(m["parts"]) == set(K.part_names(asm))
    assert sorted(p for g in m["groups"] for p in g["parts"]) == sorted(m["parts"])
    for name, part in m["parts"].items():
        assert len(part["v"]) % 3 == 0 and len(part["i"]) % 3 == 0 and part["i"], name
        assert max(part["i"]) < len(part["v"]) // 3, name
    r0, r1 = _extent(m["parts"]["prop_disc"], 2)
    assert r1 - r0 == pytest.approx(c.design.prop_dia_m * 1000, abs=2)
    rows = {r["label"]: r["value"] for s in m["facts"] for r in s["rows"]}
    assert rows["Wingspan"] == f"{c.design.span_m:.2f} m"
    assert rows["All-up weight"].startswith(f"{c.mass_kg:.1f} kg")
    assert sum(g["kg"] for g in m["masses"]) == pytest.approx(c.mass_kg, abs=1e-3)
    assert m["name"] == "N-002" and "camera" in m["note"]


def test_viewer_page_is_named_for_n002(tmp_path, asm):
    page = W.page()
    assert "N-001" not in page.split("<script")[0]
    path = W.write(str(tmp_path), inline=True, asm=asm)
    text = path.read_text()
    assert '<script id="model" type="application/json">' in text and V.INLINE_MARK not in text
