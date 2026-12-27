"""Electrode shapes as masks: mask(X, Y) -> boolean array, True inside the conductor."""
import math

import numpy as np
from matplotlib.path import Path


def naca4(code: str, n: int = 40) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Upper and lower surface points of a closed-trailing-edge NACA 4-digit section, unit chord."""
    m, p, t = int(code[0]) / 100.0, int(code[1]) / 10.0, int(code[2:]) / 100.0
    upper, lower = [], []
    for i in range(n + 1):
        x = 0.5 * (1.0 - math.cos(math.pi * i / n))
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x**2
                      + 0.2843 * x**3 - 0.1036 * x**4)
        if m == 0:
            yc, slope = 0.0, 0.0
        elif x < p:
            yc, slope = m / p**2 * (2 * p * x - x * x), 2 * m / p**2 * (p - x)
        else:
            yc = m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x * x)
            slope = 2 * m / (1 - p) ** 2 * (p - x)
        th = math.atan(slope)
        upper.append((x - yt * math.sin(th), yc + yt * math.cos(th)))
        lower.append((x + yt * math.sin(th), yc - yt * math.cos(th)))
    upper[0] = lower[0] = (0.0, 0.0)
    upper[-1] = lower[-1] = (1.0, 0.0)
    return upper, lower


def circle(cx: float, cy: float, r: float):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def outside_circle(cx: float, cy: float, r: float):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 >= r * r


def half_plane_x(x_min: float):
    return lambda x, y: x >= x_min - 1e-12


def polygon_mask(upper, lower, chord: float, x_le: float, z_le: float):
    """Mask of a closed section given as upper and lower surface points on a unit chord."""
    pts = [(x_le + px * chord, z_le + pz * chord) for px, pz in list(upper) + list(lower)[-2:0:-1]]
    path = Path(pts)

    nose = np.array([x_le, z_le])
    snap = 1e-9 * chord

    def mask(x, y):
        flat = np.column_stack([np.ravel(x), np.ravel(y)])
        inside = path.contains_points(flat)
        # A grid node that lands exactly on the leading-edge point sits on the polygon
        # boundary, where rounding would otherwise decide membership at random and move
        # the effective electrode gap by a whole cell.
        inside |= np.hypot(*(flat - nose).T) <= snap
        return inside.reshape(np.shape(x))
    return mask


def airfoil(code: str, chord: float, x_le: float, z_le: float):
    return polygon_mask(*naca4(code, 80), chord, x_le, z_le)


def union(*masks):
    def mask(x, y):
        out = masks[0](x, y)
        for m in masks[1:]:
            out = out | m(x, y)
        return out
    return mask
