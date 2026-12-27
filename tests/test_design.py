import dataclasses
import pytest
from quav.design import Design


def test_wing_area_follows_span_and_aspect_ratio():
    assert Design().wing_area_m2 == pytest.approx(2.5**2 / 14)


def test_taper_chords_average_to_mean_chord():
    d = Design()
    assert d.root_chord_m * (1 + 0.6) / 2 == pytest.approx(d.mean_chord_m)
    assert d.tip_chord_m == pytest.approx(d.root_chord_m * 0.6)


def test_area_grows_with_span():
    d = dataclasses.replace(Design(), span_m=3.0)
    assert d.wing_area_m2 == pytest.approx(9.0 / 14)


def test_design_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        Design().span_m = 1.0
