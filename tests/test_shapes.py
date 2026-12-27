import numpy as np
import pytest
from quav.shapes import airfoil, circle, half_plane_x, outside_circle


def test_circle_membership():
    m = circle(0.1, 0.0, 0.02)
    assert m(np.array([0.1, 0.119, 0.13]), np.array([0.0, 0.0, 0.0])).tolist() == [True, True, False]


def test_outside_circle_is_the_complement():
    m = outside_circle(0.0, 0.0, 0.05)
    assert m(np.array([0.0, 0.06]), np.array([0.0, 0.0])).tolist() == [False, True]


def test_half_plane():
    m = half_plane_x(0.05)
    assert m(np.array([0.04, 0.05, 0.2]), np.zeros(3)).tolist() == [False, True, True]


def test_airfoil_area_and_extent():
    h = 0.0005
    x, y = np.meshgrid(np.arange(-0.02, 0.22, h), np.arange(-0.05, 0.05, h), indexing="ij")
    m = airfoil("4412", 0.18, 0.0, 0.0)(x, y)
    assert m.sum() * h * h == pytest.approx(0.685 * 0.12 * 0.18**2, rel=0.04)
    assert x[m].min() >= 0.0 and x[m].max() <= 0.18
    assert m.shape == x.shape


def test_leading_and_trailing_edge_points_count_as_wing_whatever_the_rounding():
    m = airfoil("4412", 0.18, 0.0, 0.0)
    for eps in (0.0, 1e-17, -1e-17, 3e-16, -3e-16):
        assert m(np.array([eps]), np.array([0.0]))[0]
        assert m(np.array([eps]), np.array([eps]))[0]
    assert not m(np.array([-1e-6]), np.array([0.0]))[0]
