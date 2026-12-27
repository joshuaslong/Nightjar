"""Ion wind's effect on the wing: how the discharge changes wing drag and lift.

The 2D field solver gives the force the ions put on the air, cell by cell. That
force field is handed to a flow simulation of the wing section (OpenFOAM,
steady RANS, k-omega SST, wall-resolved; see tools/ion_wind_cfd), which is run
with the force on and off. The aircraft feels two things: the electrostatic
reaction on its electrodes (the thrust the field solver already reports) and
the air's pressure and friction on the wing skin. Only the second can change,
so the ion wind's effect is the change in the wing's aerodynamic drag at equal
total lift.

The flow runs need OpenFOAM and take minutes, so their results are stored in
data/ion_wind_runs.json and this module only reads them. Everything here is
per metre of span on the mean-chord section.

One-way coupling: the altered airflow does not feed back on the discharge.
Ions drift at 100 m/s or more and the ion wind changes air speed by well under
1 m/s, so the feedback is small. Not modelled: 3D and tip effects, unsteady
flow, the discharge tripping a laminar boundary layer (both flow states here
are fully turbulent), and any change in stall behaviour.
"""
import json
import math
import pathlib
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt

from .ead import ION_MOBILITY
from .sizing import RHO

DATA = pathlib.Path(__file__).parent / "data" / "ion_wind_runs.json"
CRUISE_CL = 0.71     # section lift coefficient at 1.3 x stall with cl_max 1.2
BASELINE = "main"    # tag of the runs the study uses; other tags are sensitivity checks
CHECK_GAP_M, CHECK_VOLTAGE_V = 0.15, 115e3   # case repeated for the sensitivity checks
# XFOIL 6.99, NACA 4412, Re 142,000, Ncrit 9, at cl 0.71. Tripped at 5 % chord (upper) and
# 10 % (lower); free is natural transition. Run by hand; recorded here as a reference.
XFOIL_CHECK = {"reynolds": 142_000, "cd_tripped": 0.0195, "cd_free": 0.0135}
# The same for SD7037, at cl 0.71.
XFOIL_CHECK_SD7037 = {"reynolds": 142_000, "cd_tripped": 0.0181, "cd_free": 0.0117}
CLEAN_FOR = {"main": "main", "nofill": "main", "h2": "main", "fine": "fine", "lm": "lm",
             "height": "main", "wide": "main", "sd7037": "sd7037"}   # layout variations share the main clean runs


def node_force(phi, rho, h, v_ms, collector=None, mobility=ION_MOBILITY):
    """Force density on the air (N/m^3) at the field solver's grid nodes.

    Uses the solver's own face forces (upwinded charge times potential drop),
    each shared equally by the face's two nodes, so the sum times h^2 equals the
    solver's thrust and vertical force exactly. With a collector mask, nodes
    inside the collector take the value of the nearest air node, so that a body-
    fitted flow mesh, whose cells reach closer to the true surface than the
    staircase the field grid sees, does not see the force fade out at the wall.
    """
    out = []
    for axis in (0, 1):
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[axis], b[axis] = slice(None, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        drop = phi[a] - phi[b]
        speed = mobility * drop / h + (v_ms if axis == 0 else 0.0)
        face = np.where(speed > 0, rho[a], rho[b]) * drop / h
        pad = [(0, 0), (0, 0)]
        pad[axis] = (1, 1)
        face = np.pad(face, pad)
        out.append(0.5 * (face[a] + face[b]))
    if collector is not None:
        nearest = distance_transform_edt(collector, return_distances=False, return_indices=True)
        out = [f[tuple(nearest)] for f in out]
    return out[0], out[1]


def cell_force(field, v_ms, centres, volumes, depth, collector_mask=None,
               thrust_n_per_m=None):
    """Force density (N/m^3) at flow-mesh cell centres, rescaled to conserve thrust.

    field: FieldResult from the field solver. centres: (n, 2) cell centres in the
    section plane; volumes: cell volumes of a mesh `depth` thick. Returns the
    (n, 2) force density and a dict with the totals before rescaling, so the
    size of the correction is visible.
    """
    g = field.grid
    xs, ys = g.x0 + g.h * np.arange(g.nx), g.y0 + g.h * np.arange(g.ny)
    collector = None
    if collector_mask is not None:
        collector = np.asarray(collector_mask(*np.meshgrid(xs, ys, indexing="ij")), dtype=bool)
    fx, fy = node_force(field.phi, field.rho, g.h, v_ms, collector)
    f = np.column_stack([
        RegularGridInterpolator((xs, ys), a, bounds_error=False, fill_value=0.0)(centres)
        for a in (fx, fy)])
    mapped = (f * volumes[:, None]).sum(axis=0) / depth
    target = field.thrust_n_per_m if thrust_n_per_m is None else thrust_n_per_m
    if mapped[0] <= 0:
        raise ValueError("mapped ion force has no thrust; do the mesh and the field grid overlap?")
    scale = target / mapped[0]
    return f * scale, {"mapped_fx": float(mapped[0]), "mapped_fy": float(mapped[1]),
                       "scale": float(scale)}


def load_runs(path=DATA) -> list[dict]:
    return json.loads(pathlib.Path(path).read_text())["runs"]


def _at_lift(runs, cl, key):
    """Value of `key` at lift coefficient cl, linear between the two nearest angles."""
    pts = sorted((r["lift_net"] / r["q"], r[key]) for r in runs)
    if len(pts) < 2:
        raise ValueError("need runs at two or more angles of attack")
    if not pts[0][0] - 0.05 <= cl <= pts[-1][0] + 0.05:
        raise ValueError(f"lift coefficient {cl} is outside the simulated range "
                         f"{pts[0][0]:.2f} to {pts[-1][0]:.2f}")
    hi = next((i for i, p in enumerate(pts) if p[0] >= cl), len(pts) - 1)
    hi = max(hi, 1)
    (c0, y0), (c1, y1) = pts[hi - 1], pts[hi]
    return y0 + (cl - c0) / (c1 - c0) * (y1 - y0)


def _alpha_at_lift(runs, cl):
    pts = sorted((r["lift_net"] / r["q"], r["alpha"]) for r in runs)
    hi = max(next((i for i, p in enumerate(pts) if p[0] >= cl), len(pts) - 1), 1)
    (c0, a0), (c1, a1) = pts[hi - 1], pts[hi]
    return a0 + (cl - c0) / (c1 - c0) * (a1 - a0)


@dataclass(frozen=True)
class Interaction:
    gap_m: float
    voltage_v: float
    thrust_n_per_m: float        # electrostatic thrust, as in the field solver
    clean_drag_n_per_m: float    # wing section drag, discharge off, at the same lift
    drag_delta_n_per_m: float    # extra wing drag with the discharge on, at the same lift
    alpha_delta_deg: float       # change in angle of attack needed to hold that lift
    lift_gain_fraction: float    # lift change at fixed angle of attack, as a fraction
    z_m: float = 0.0             # wire height above the leading-edge line

    @property
    def loss_fraction(self) -> float:
        """Share of the electrostatic thrust lost to extra wing drag."""
        return self.drag_delta_n_per_m / self.thrust_n_per_m


def interaction(runs, gap_m, voltage_v, cl=CRUISE_CL, tag=BASELINE, z_m=0.0) -> Interaction:
    def same(r, t):
        return r["tag"] == t
    clean = [r for r in runs if same(r, CLEAN_FOR[tag]) and r["ion"] is None]
    on = [r for r in runs if same(r, tag) and r["ion"] is not None
          and math.isclose(r["ion"][0], gap_m) and math.isclose(r["ion"][2], voltage_v)
          and math.isclose(r["ion"][1], z_m, abs_tol=1e-9)]
    if not on:
        raise KeyError(f"no flow runs for a {gap_m * 1000:g} mm gap at {voltage_v / 1e3:g} kV")
    drag_clean = _at_lift(clean, cl, "drag_aero")
    alpha_on = _alpha_at_lift(on, cl)
    # lift gain at the angle the powered wing flies at
    pts = sorted((r["alpha"], r["lift_net"] / r["q"]) for r in clean)
    cl_clean_same_alpha = float(np.interp(alpha_on, [p[0] for p in pts], [p[1] for p in pts]))
    return Interaction(gap_m, voltage_v, _at_lift(on, cl, "body_thrust"), drag_clean,
                       _at_lift(on, cl, "drag_aero") - drag_clean,
                       alpha_on - _alpha_at_lift(clean, cl),
                       cl / cl_clean_same_alpha - 1.0, z_m)


def table(runs, cl=CRUISE_CL, tag=BASELINE) -> list[Interaction]:
    keys = sorted({(r["ion"][0], r["ion"][2], r["ion"][1]) for r in runs
                   if r["tag"] == tag and r["ion"] is not None})
    return [interaction(runs, g, v, cl, tag, z) for g, v, z in keys]


def loss_fraction(rows: list[Interaction], gap_m: float, voltage_v: float) -> float:
    """Share of thrust lost to extra wing drag, interpolated in voltage for the nearest
    simulated gap (at the same average field if the gap itself was not simulated)."""
    gaps = sorted({r.gap_m for r in rows})
    if not gaps:
        raise ValueError("no interaction data")
    near = min(gaps, key=lambda g: abs(g - gap_m))
    pts = sorted((r.voltage_v, r.loss_fraction) for r in rows if r.gap_m == near)
    volts = voltage_v * near / gap_m
    return float(np.interp(volts, [p[0] for p in pts], [p[1] for p in pts]))


def with_ion_wind(curve, gap_m: float, rows: list[Interaction]):
    """Thrust curve (voltage, net thrust N/m, discharge power W/m) with the extra wing
    drag taken off the thrust. Power is unchanged."""
    return [(v, t * (1.0 - loss_fraction(rows, gap_m, v)), p) for v, t, p in curve]


def momentum_estimate(thrust_n_per_m: float, v_ms: float, clean_drag_n_per_m: float,
                      jet_height_m: float) -> float:
    """Rough independent check of the extra drag (N/m), from momentum alone.

    The thrust speeds up a layer of air jet_height_m deep by du = T / (rho v H);
    a wing wholly inside that layer sees its dynamic pressure, and so its drag at
    a fixed angle, rise by (1 + du/v)^2 - 1. The jet height is an assumption.
    """
    du = thrust_n_per_m / (RHO * v_ms * jet_height_m)
    return clean_drag_n_per_m * ((1.0 + du / v_ms) ** 2 - 1.0)
