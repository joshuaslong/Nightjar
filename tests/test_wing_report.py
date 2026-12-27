import pytest
import build
from quav.design import Design


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    out = tmp_path_factory.mktemp("wing")
    result = build.wing_study(out, Design(), h=0.006, margin_m=0.3)
    return out, result


def test_outputs_exist(study):
    out, _ = study
    for name in ("wing_ion_report.md", "wing_field.png", "wing_sweep.png"):
        assert (out / name).stat().st_size > 0


def test_report_states_validation_convergence_and_verdict(study):
    out, result = study
    text = (out / "wing_ion_report.md").read_text()
    assert "Validation" in text and "coaxial" in text
    assert "converged" in text
    assert "collected" in text
    assert "not modelled" in text                       # airflow coupling caveat
    assert "boosted launch" in text
    verdict = "closes" if result["cruise"].closes else "does not close"
    assert f"Ion-only cruise {verdict}" in text
    capped = "closes" if result["cruise_capped"].closes else "does not close"
    assert f"Within 80 kV it {capped}" in text
    assert "Propeller aircraft" in text


def test_only_usable_runs_feed_the_verdict(study):
    _, result = study
    assert result["runs"] and all(r.usable for r in result["runs"])
    assert result["validation"]["coax_ratio"] == pytest.approx(1.0, abs=0.05)
    assert result["validation"]["plane_ratio"] == pytest.approx(1.0, abs=0.05)


def test_rear_stage_is_compared_with_leading_edge_only(study):
    _, result = study
    assert "rear" in result and len(result["rear"]) >= 1
    text = (study[0] / "wing_ion_report.md").read_text()
    assert "Trailing stage" in text


def test_rear_stage_rows_carry_their_own_cruise_verdict(study):
    _, result = study
    for _, run, cruise in result["rear_cruise"]:
        assert run.usable
        assert cruise.closes == (cruise.shortfall_n == 0.0 and not cruise.too_heavy)
    text = (study[0] / "wing_ion_report.md").read_text()
    assert "Holds cruise" in text


def test_lighter_variants_are_reported(study):
    out, result = study
    assert {"150 Wh battery", "200 g payload", "Both"} <= set(result["variants"])
    for c in result["variants"].values():
        assert c.mass_kg < result["cruise"].mass_kg
    assert "What would make it close" in (out / "wing_ion_report.md").read_text()


def test_numerical_sensitivities_are_measured_not_asserted(study):
    out, result = study
    sens = result["sensitivity"]
    text = (out / "wing_ion_report.md").read_text()
    assert f"{abs(sens['grid_pct']):.1f} %" in text
    assert f"{abs(sens['box_pct']):.1f} %" in text
    assert result["validation"]["coax_wing_regime_ratio"] == pytest.approx(1.0, abs=0.08)


def test_curves_run_to_the_arcing_margin_not_a_voltage_cap(study):
    _, result = study
    assert max(r.voltage_v for r in result["runs"]) > 80e3
    for r in result["runs"]:
        assert r.voltage_v / r.min_gap_m <= 0.9 * 1.0e6 * 1.001


def test_study_refuses_a_grid_that_cannot_place_the_leading_edge_exactly(tmp_path):
    with pytest.raises(ValueError, match="multiple"):
        build.wing_study(tmp_path, Design(), h=0.004, margin_m=0.3)


def test_ion_wind_is_reported_and_only_makes_closure_harder(study):
    out, result = study
    text = (out / "wing_ion_report.md").read_text()
    assert "Ion wind on the wing" in text and "How far to trust it" in text
    assert "Model output, not a measurement" in text
    clean, wind = result["cruise"], result["cruise_wind"]
    if clean.closes and wind.closes:
        assert wind.voltage_v > clean.voltage_v
        assert wind.endurance_min < clean.endurance_min
    assert wind.closes <= clean.closes
    capped, wind_capped = result["cruise_capped"], result["cruise_wind_capped"]
    if not capped.closes:
        assert not wind_capped.closes and wind_capped.shortfall_n > capped.shortfall_n


def test_disturbance_section_reports_layouts_and_smooth_flow(study):
    text = (study[0] / "wing_ion_report.md").read_text()
    assert "Reducing the disturbance" in text and "Smooth flow" in text
    assert "Gap is the lever" in text
    assert "not a model result" in text          # the literature-based judgement is labelled


def test_current_wing_section_is_reported(study):
    text = (study[0] / "wing_ion_report.md").read_text()
    assert "On the current wing section (SD7037)" in text
    assert "the worst case, not a prediction" in text
