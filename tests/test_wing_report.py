import pytest
import build
from quav.design import Design


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    out = tmp_path_factory.mktemp("wing")
    result = build.wing_study(out, Design(), h=0.004)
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
        assert cruise.closes == (cruise.shortfall_n == 0.0)
    text = (study[0] / "wing_ion_report.md").read_text()
    assert "Holds cruise" in text


def test_lighter_variants_are_reported(study):
    out, result = study
    assert {"150 Wh battery", "200 g payload", "Both"} <= set(result["variants"])
    for c in result["variants"].values():
        assert c.mass_kg < result["cruise"].mass_kg
    assert "What would make it close" in (out / "wing_ion_report.md").read_text()
