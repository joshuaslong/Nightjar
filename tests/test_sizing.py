import dataclasses
import pytest
from quav.design import Design
from quav.sizing import DesignDoesNotClose, mass_breakdown, performance

RHO = 1.225
G = 9.80665


def test_default_closes_on_propeller_alone():
    p = performance(Design(ion_module=False))
    assert 2.5 <= p.mass_kg <= 3.5
    assert p.stall_ms < 10
    assert p.best_ld > 15
    assert p.endurance_min > 60
    assert p.climb_ms >= 1.5


def test_mass_breakdown_sums_and_structure_fraction():
    m = mass_breakdown(Design(), ion_mass_kg=0.3)
    parts = sum(v for k, v in m.items() if k != "total")
    assert parts == pytest.approx(m["total"])
    assert m["structure"] == pytest.approx(0.35 * m["total"])
    assert m["ion"] == 0.3


def test_lift_equals_weight_at_cruise():
    d = Design(ion_module=False)
    p = performance(d)
    cl = 2 * p.mass_kg * G / (RHO * p.cruise_ms**2 * d.wing_area_m2)
    assert 0.3 < cl < d.cl_max
    assert p.cruise_ms >= 1.2 * p.stall_ms


def test_overweight_raises_naming_mass():
    with pytest.raises(DesignDoesNotClose, match="mass"):
        performance(Design(payload_mass_kg=3.0))


def test_tiny_wing_raises_naming_stall():
    with pytest.raises(DesignDoesNotClose, match="stall"):
        performance(dataclasses.replace(Design(), span_m=1.2))


def test_weak_motor_raises_naming_climb():
    with pytest.raises(DesignDoesNotClose, match="climb"):
        performance(dataclasses.replace(Design(), motor_max_w=40.0))


def test_ion_module_costs_endurance():
    d = Design()
    clean = performance(d)
    loaded = performance(d, ion_mass_kg=0.3, ion_drag_n=0.5)
    assert loaded.endurance_min < clean.endurance_min
    assert loaded.mass_kg > clean.mass_kg
