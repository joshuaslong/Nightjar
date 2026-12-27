import dataclasses
import cadquery as cq
import pytest
from quav.cad import build_airframe, export_step, part_names
from quav.design import Design
from quav.ead import EadGeometry

ION = EadGeometry(gap_m=0.10, emitter_radius_m=2e-5, pair_spacing_m=0.16, span_m=0.8, stages=2)


@pytest.fixture(scope="module")
def airframe():
    return build_airframe(Design(), ION)


def _bbox(asm):
    return asm.toCompound().BoundingBox()


def test_span_matches_design(airframe):
    assert _bbox(airframe).ylen == pytest.approx(2500, rel=0.02)


def test_length_matches_design(airframe):
    d = Design()
    assert _bbox(airframe).xlen == pytest.approx(d.fuselage_len_m * 1000, rel=0.05)


def test_span_tracks_design_change():
    asm = build_airframe(dataclasses.replace(Design(), span_m=3.0, ion_module=False), None)
    assert _bbox(asm).ylen == pytest.approx(3000, rel=0.02)


def test_expected_parts_present(airframe):
    assert set(part_names(airframe)) == {
        "fuselage", "wing_left", "wing_right", "tail", "prop_disc", "payload_bay", "ion_module"}


def test_ion_module_absent_when_disabled():
    asm = build_airframe(Design(ion_module=False), ION)
    assert "ion_module" not in part_names(asm)
    asm = build_airframe(Design(), None)
    assert "ion_module" not in part_names(asm)


def test_payload_bay_is_an_empty_volume_of_the_stated_size(airframe):
    d = Design()
    want = d.payload_bay_mm[0] * d.payload_bay_mm[1] * d.payload_bay_mm[2]
    bay = airframe.objects["payload_bay"].obj.val()
    assert bay.Volume() >= 0.95 * want
    fus = airframe.objects["fuselage"].obj.val()
    # the bay is cut out of the fuselage, so the two do not overlap
    assert fus.intersect(bay).Volume() < 1.0


def test_ion_module_fits_within_its_span(airframe):
    ion = airframe.objects["ion_module"].obj.val().BoundingBox()
    wing = airframe.objects["wing_right"].obj.val().BoundingBox()
    assert ion.ymax < wing.ymax and ion.zmax <= wing.zmax


def test_step_round_trip(airframe, tmp_path):
    path = tmp_path / "a.step"
    export_step(airframe, str(path))
    assert path.stat().st_size > 10_000
    back = cq.importers.importStep(str(path))
    assert back.val().BoundingBox().ylen == pytest.approx(2500, rel=0.02)
