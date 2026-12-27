"""Tests added for findings from the whole-branch review."""
import types
import xml.etree.ElementTree as ET

import pytest

import build
from quav.cad import build_airframe, ion_drop_mm
from quav.design import Design
from quav.ead import COLLECTOR_CHORD_M, EadGeometry, ead_performance
from quav.ead_search import PUBLISHED, NoFeasibleDesign, optimise
from quav.prop import noise_dba, prop_report
from quav.sizing import performance


# 1. ion_module=False is respected everywhere
def test_performance_rejects_ion_penalties_when_module_is_off():
    with pytest.raises(ValueError, match="ion_module"):
        performance(Design(ion_module=False), ion_mass_kg=0.5, ion_drag_n=0.3)


@pytest.fixture(scope="module")
def no_ion_out(tmp_path_factory):
    path = tmp_path_factory.mktemp("no_ion")
    build.main(outdir=path, d=Design(ion_module=False), include_wing=False)
    return path


def test_no_ion_build_reports_clean_aircraft_only(no_ion_out):
    text = (no_ion_out / "sizing.md").read_text()
    assert "Ion module: not fitted" in text
    assert "With ion module" not in text
    assert "switched on at cruise" not in text
    clean = performance(Design(ion_module=False))
    svg = ET.parse(no_ion_out / "three_view.svg").getroot()
    texts = " ".join("".join(t.itertext()) for t in svg.iter("{http://www.w3.org/2000/svg}text"))
    assert f"{clean.mass_kg:.2f} kg" in texts


# 2. CAD and EAD model describe the same module
def test_stage_pitch_must_clear_gap_and_collector():
    with pytest.raises(ValueError, match="pair_spacing"):
        ead_performance(EadGeometry(0.11, 2e-5, 0.10, 0.8, 2), 80e3)


def test_cad_uses_the_models_stage_pitch():
    def xlen(stages):
        geo = EadGeometry(0.05, 2e-5, 0.12, 0.8, stages)
        asm = build_airframe(Design(), geo)
        return asm.objects["ion_module"].obj.val().BoundingBox().xlen
    assert xlen(2) - xlen(1) == pytest.approx(120, abs=1)


def test_emitter_is_further_from_wing_than_from_collector():
    assert ion_drop_mm(0.11) >= 1.2 * 110
    assert ion_drop_mm(0.02) >= 60


def test_ion_module_wider_than_wing_raises():
    geo = EadGeometry(0.05, 2e-5, 0.12, 3.0, 2)
    with pytest.raises(ValueError, match="span"):
        build_airframe(Design(ion_span_m=3.0), geo)


def test_ion_module_running_into_tail_raises():
    geo = EadGeometry(0.11, 2e-5, 0.17, 0.8, 6)
    with pytest.raises(ValueError, match="tail"):
        build_airframe(Design(), geo)


def test_search_results_have_buildable_pitch():
    s = optimise(0.8, 12.0, "net_thrust_per_kg")
    assert s.geometry.pair_spacing_m >= s.geometry.gap_m + COLLECTOR_CHORD_M


# 3. infeasible search says so
def test_optimise_raises_when_no_design_has_positive_net_thrust():
    with pytest.raises(NoFeasibleDesign):
        optimise(0.8, 26.0, "net_thrust_per_kg")


# 4. power comparison is electrical-to-electrical
def test_input_power_includes_converter_loss():
    r = ead_performance(EadGeometry(0.05, 1e-4, 0.1, 0.8, 2), 40e3)
    assert r.input_power_w > r.power_w


def test_cruise_noise_uses_the_sizing_power():
    d = Design(ion_module=False)
    p = performance(d)
    r = prop_report(d, p)
    assert r["cruise_dba_100m"] == pytest.approx(
        noise_dba(d.prop_dia_m, r["cruise_rpm"], p.cruise_power_w))


@pytest.fixture(scope="module")
def default_out(tmp_path_factory):
    path = tmp_path_factory.mktemp("default")
    build.main(outdir=path, include_wing=False)
    return path


def test_sizing_report_hedges_module_mass_and_states_ion_noise(default_out):
    text = (default_out / "sizing.md").read_text()
    assert "not silent" in text            # 5. ion noise statement
    assert "rural night" not in text       # 5. no "inaudible" framing
    assert "unproven" in text              # 4. converter mass caveat
    assert "electrical" in text


# 6. one published figure
def test_single_published_thrust_per_power_figure():
    assert build.MIT["n_per_kw"] == PUBLISHED["thrust_per_power_n_per_kw"]


# 7. prose follows the results; fitted module is optimal for its own stage count
def _fake(active):
    return types.SimpleNamespace(active_bounds=active, objective="x", note="n",
                                 beats_published=False)


def test_findings_text_follows_results():
    assert "Every result" in build.findings_text([_fake(["gap_m"]), _fake(["stages"])])
    mixed = build.findings_text([_fake([]), _fake(["stages"])])
    assert "Every result" not in mixed and "interior" in mixed


def test_density_above_published_is_flagged():
    assert "bench verification" in build.density_note(4.5)
    assert "bench verification" not in build.density_note(2.0)


def test_optimise_can_fix_the_stage_count():
    s = optimise(0.8, 12.0, "net_thrust_per_kg", stages=3)
    assert s.geometry.stages == 3
    assert "stages" not in s.active_bounds
