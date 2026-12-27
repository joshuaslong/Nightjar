import xml.etree.ElementTree as ET
import pytest
import build

FILES = ["airframe.step", "airframe_no_ion.step", "three_view.svg", "sizing.md",
         "ead_report.md", "ead_pareto.png", "ead_thrust_vs_voltage.png", "drag_report.md",
         "drag_breakdown.png"]


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    path = tmp_path_factory.mktemp("out")
    build.main(outdir=path, include_wing=False)
    return path


def test_all_outputs_written_and_non_empty(out):
    for name in FILES:
        assert (out / name).stat().st_size > 0, name


def test_sizing_report_states_noise_distance_and_both_configurations(out):
    text = (out / "sizing.md").read_text()
    assert "at 100 m" in text
    assert "Without ion module" in text and "With ion module" in text


def test_ead_report_is_honest_about_mass_power_and_verification(out):
    text = (out / "ead_report.md").read_text()
    assert "converter mass" in text
    assert "bench" in text
    assert "MIT" in text
    assert "bound" in text


def test_drawing_is_valid_svg_with_three_views_and_span_dimension(out):
    root = ET.parse(out / "three_view.svg").getroot()
    texts = ["".join(t.itertext()) for t in root.iter("{http://www.w3.org/2000/svg}text")]
    assert any("2500" in t for t in texts)
    for label in ("Top view", "Front view", "Side view"):
        assert any(label in t for t in texts)
    assert len(list(root.iter("{http://www.w3.org/2000/svg}path"))) > 20


def test_no_ion_step_is_smaller_than_full(out):
    assert (out / "airframe_no_ion.step").stat().st_size < (out / "airframe.step").stat().st_size
