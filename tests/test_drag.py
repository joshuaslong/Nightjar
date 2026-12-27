import dataclasses
import math

import pytest

from quav.design import Design
from quav.drag import (BASELINE, PARTS, SectionStalled, clean_mass_kg, drag, fit_parabolic,
                       fuselage_cda, glide_curve, section_cd, section_cl_max, span_efficiency,
                       steps, summary, wing_strips)
from quav.drag_report import headline_rows, options, report
from quav.geometry import section_points, section_thickness, taper_max_angle_deg
from quav.ion_wind import XFOIL_CHECK
from quav.sizing import G, RHO, performance

D = Design(ion_module=False)


def test_section_table_matches_the_recorded_xfoil_case():
    cd = section_cd("naca4412", XFOIL_CHECK["reynolds"], 0.71)
    assert cd == pytest.approx(XFOIL_CHECK["cd_free"], rel=0.05)


def test_section_drag_falls_with_reynolds_number_and_stall_is_refused():
    assert section_cd("sd7037", 200e3, 0.7) < section_cd("sd7037", 100e3, 0.7)
    assert section_cd("sd7037", 20e3, 0.5) == section_cd("sd7037", 40e3, 0.5)   # held at the end
    with pytest.raises(SectionStalled):
        section_cd("sd7037", 100e3, section_cl_max("sd7037", 100e3) + 0.1)
    with pytest.raises(ValueError, match="no 'free' drag table"):
        section_cd("nonesuch", 100e3, 0.5)


def test_stored_sections_are_closed_and_have_the_stated_thickness():
    for name, t in (("sd7037", 0.092), ("ht14", 0.075), ("naca4412", 0.12)):
        upper, lower = section_points(name)
        assert upper[0] == lower[0] == (0.0, 0.0)
        assert upper[-1] == pytest.approx((1.0, 0.0)) and lower[-1] == pytest.approx((1.0, 0.0))
        assert section_thickness(name) == pytest.approx(t, abs=0.003)


def test_lifting_line_span_efficiency():
    # An untwisted wing of taper near 0.4 is close to elliptic; a rectangular one is not.
    best = span_efficiency(dataclasses.replace(D, aspect_ratio=6.0, taper=0.4))
    rect = span_efficiency(dataclasses.replace(D, aspect_ratio=6.0, taper=1.0))
    assert 0.98 < best <= 1.0
    assert 0.93 < rect < 0.97          # Glauert: about 0.95 at aspect ratio 6
    assert span_efficiency(D) < best


def test_strip_lift_adds_up_to_the_wing_lift():
    cl, v = 0.7, 11.6
    strips = wing_strips(D, cl, v)
    outside = 2 * sum(s["cl"] * s["chord"] * s["dy"] for s in strips)
    assert 0.90 * cl * D.wing_area_m2 < outside < cl * D.wing_area_m2   # the rest is over the pod
    assert strips[0]["reynolds"] > strips[-1]["reynolds"]


def test_parts_add_up_and_lift_equals_weight():
    mass = clean_mass_kg(D)
    r = drag(D, mass, 11.6)
    assert list(r.parts_n) == PARTS
    assert sum(r.parts_n.values()) == pytest.approx(r.total_n)
    assert r.cl * 0.5 * RHO * 11.6**2 * D.wing_area_m2 == pytest.approx(mass * G)
    assert r.parts_n["Stopped propeller"] == 0.0
    folded = drag(D, mass, 11.6, prop_folded=True)
    assert folded.total_n - r.total_n == pytest.approx(0.03, abs=0.005)


def test_steep_taper_is_charged_separation_and_the_new_one_is_not():
    assert taper_max_angle_deg(BASELINE) > 12 > taper_max_angle_deg(D)
    assert fuselage_cda(BASELINE, 11.6)["separation"] > 0
    assert fuselage_cda(D, 11.6)["separation"] == 0
    assert fuselage_cda(D, 11.6)["wetted_m2"] > fuselage_cda(BASELINE, 11.6)["wetted_m2"]
    assert fuselage_cda(D, 11.6, laminar_to_m=0.3)["friction"] < fuselage_cda(D, 11.6)["friction"]


def test_baseline_build_up_agrees_with_the_polar_it_replaces():
    old = performance(BASELINE)
    s = summary(BASELINE)
    assert s.cruise.total_n == pytest.approx(old.cruise_drag_n, rel=0.08)
    assert s.endurance_min == pytest.approx(old.endurance_min, rel=0.05)


def test_design_polar_is_the_fit_to_the_build_up():
    cd0, oswald = fit_parabolic(D)
    assert D.cd0 == pytest.approx(cd0, abs=3e-4)
    assert D.oswald == pytest.approx(oswald, abs=0.01)
    assert performance(D).cruise_drag_n == pytest.approx(summary(D).cruise.total_n, rel=0.03)


def test_new_design_beats_the_baseline_on_every_headline_figure():
    b, a = summary(BASELINE), summary(D)
    assert a.mass_kg == pytest.approx(b.mass_kg) and a.speed_ms == pytest.approx(b.speed_ms)
    assert a.cruise.total_n < 0.90 * b.cruise.total_n
    assert a.endurance_min > b.endurance_min + 10
    assert a.glide_sink_ms < 0.90 * b.glide_sink_ms
    assert a.glide_min_per_200m > b.glide_min_per_200m + 0.5
    assert a.prop_dba_100m < b.prop_dba_100m
    assert a.slow_sink_ms < a.glide_sink_ms and a.slow_speed_ms < a.speed_ms
    assert a.glide_airframe_db_100m == pytest.approx(b.glide_airframe_db_100m)
    assert a.cruise.parts_n["Wing lift (induced)"] == pytest.approx(
        b.cruise.parts_n["Wing lift (induced)"])


def test_steps_walk_from_baseline_to_design_and_each_one_lowers_drag():
    walk = steps(BASELINE, D)
    assert dataclasses.replace(walk[-1][1], cd0=D.cd0, oswald=D.oswald) == D
    last = summary(BASELINE).cruise.total_n
    for label, design in walk:
        now = summary(design).cruise.total_n
        assert now < last, label
        last = now


def test_glide_curve_has_a_minimum_inside_the_range():
    curve = glide_curve(D)
    sinks = [s for _, s in curve]
    assert curve[0][0] == pytest.approx(1.15 * summary(D).stall_ms)
    assert min(sinks) < sinks[-1] and all(math.isfinite(s) for s in sinks)


def test_report_states_what_it_is_and_what_it_rests_on():
    text = report(D)
    for phrase in ("Model output, not measurements", "Before and after", "Looked at and left out",
                   "from memory", "SD7037", "not a calculated result", "Not modelled"):
        assert phrase in text, phrase
    assert len(headline_rows(summary(BASELINE), summary(D))) == 10
    assert len(options(D)) == 7
