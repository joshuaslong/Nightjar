from quav import n002 as M
from quav import n002_verify as V


def test_a_25_ft_wing_loses_most_of_the_season():
    base = M.season(M.concept().aircraft, aged=True)
    c = V.span_limited()
    assert c.design.span_m <= V.PART_108_SPAN_M + 1e-9
    assert c.mass_kg * M.LB <= 55.0
    aged = M.season(c.aircraft, aged=True)
    assert aged is not None and aged[2] < 0.7 * base[2]


def test_minimum_capacity_keeps_the_weight_and_shortens_the_aged_season():
    base = M.concept()
    c = V.minimum_capacity()
    assert abs(c.mass_kg - base.mass_kg) < 1e-6
    assert c.aircraft.battery_wh < base.aircraft.battery_wh
    assert M.season(c.aircraft, aged=True)[2] <= M.season(base.aircraft, aged=True)[2]
    assert M.SILICON["wh"] == M.CELL_WH          # the model's own cell is put back afterwards
