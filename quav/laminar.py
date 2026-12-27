"""Where smooth (laminar) flow ends on the wing, with and without the ion wind.

A laminar boundary-layer march along each wing surface, driven by the surface
pressure from the flow simulation and the ion force next to the skin:

* Thwaites' method for the momentum thickness and shape factor, with the ion
  force added to the pressure gradient. Inside a thin boundary layer a
  tangential volume force acts exactly like an extra pressure gradient, so the
  "edge speed" used here satisfies  ue due/ds = (-dp/ds + f_tangent) / rho.
* The e^N envelope method (Drela's correlations, as in XFOIL) for the growth
  of instability waves; smooth flow is taken to end where N reaches n_crit.
* The march stops at laminar separation (Thwaites' criterion). On a section at
  this Reynolds number the upper surface separates before N reaches n_crit:
  a separation bubble forms and the flow goes turbulent inside it. XFOIL puts
  the bubble on the clean wing from about 40 % to 65 % chord. The march is not
  valid inside the bubble, so the measure reported is where attached laminar
  flow ends, and how far instability waves have grown by then.

This covers the steady part only: how the ion wind's change to pressures and
its push on the boundary layer move natural transition. It cannot say whether
unsteadiness in the discharge itself (current pulses, streamers) trips the
flow. That is a question for a wind tunnel.
"""
import math
from dataclasses import dataclass

import numpy as np

from .sizing import RHO
from .wing_thruster import section_surfaces

NU = 1.5e-5           # kinematic viscosity of air, m^2/s
N_CRIT = 9.0          # quiet free air; XFOIL's default
LAMBDA_SEPARATION = -0.09


# XFOIL 6.99, NACA 4412, Re 142,000, Ncrit 9: start of laminar separation on the upper
# surface (first negative skin friction), by angle of attack. Run by hand; a reference.
XFOIL_SEPARATION = {3: 0.408, 4: 0.392}
# The same for SD7037 (stored coordinates, 80 panels a side resampled by XFOIL).
XFOIL_SEPARATION_SD7037 = {3: 0.448, 4: 0.377}


@dataclass(frozen=True)
class SurfaceResult:
    x_stagnation: float          # chordwise position of the stagnation point, fraction of chord
    x_end: float                 # where attached laminar flow ends (1.0 = the trailing edge)
    ends_by: str                 # "separation", "transition" or "trailing edge"
    n_end: float                 # instability growth factor N reached by then
    x: np.ndarray                # march stations, fraction of chord
    n: np.ndarray                # N at each station (zero past x_end)
    ue: np.ndarray               # effective edge speed, m/s


def _shape_factor(lam):
    lam = np.clip(lam, LAMBDA_SEPARATION, 0.1)
    return np.where(lam >= 0, 2.61 - 3.75 * lam + 5.24 * lam**2, 2.088 + 0.0731 / (lam + 0.14))


def _growth(h, re_theta, theta):
    """dN/ds from Drela's envelope fit to the Orr-Sommerfeld results."""
    hm = 1.0 / (h - 1.0)
    re_crit = 10 ** ((1.415 * hm - 0.489) * math.tanh(20 * hm - 12.9) + 3.295 * hm + 0.44)
    if re_theta < re_crit:
        return 0.0
    dn_dre = 0.01 * math.sqrt((2.4 * h - 3.7 + 2.5 * math.tanh(1.5 * h - 4.65)) ** 2 + 0.25)
    ell = (6.54 * h - 14.07) / h**2
    m = (0.058 * (h - 4.0) ** 2 / (h - 1.0) - 0.068) / ell
    return dn_dre * 0.5 * (m + 1.0) * ell / theta


def march(s, ue, x_over_c, nu=NU, n_crit=N_CRIT) -> tuple[float, str, np.ndarray]:
    """Laminar march along one surface from the stagnation point (s = 0, ue = 0).

    Returns (x/c where attached laminar flow ends, why, N at each station).
    """
    due = np.gradient(ue, s)
    integral = np.concatenate([[0.0], np.cumsum(0.5 * (ue[1:] ** 5 + ue[:-1] ** 5) * np.diff(s))])
    theta2 = np.empty_like(s)
    theta2[1:] = 0.45 * nu * integral[1:] / ue[1:] ** 6
    theta2[0] = 0.075 * nu / max(due[0], 1e-9)          # stagnation-point limit
    lam = theta2 * due / nu
    h = _shape_factor(lam)
    theta = np.sqrt(theta2)
    n = np.zeros_like(s)
    for i in range(1, len(s)):
        if lam[i] <= LAMBDA_SEPARATION and x_over_c[i] > 0.02:
            f = (LAMBDA_SEPARATION - lam[i - 1]) / (lam[i] - lam[i - 1]) if lam[i - 1] > LAMBDA_SEPARATION else 0.0
            return float(x_over_c[i - 1] + f * (x_over_c[i] - x_over_c[i - 1])), "separation", n
        rate = _growth(float(h[i]), float(ue[i] * theta[i] / nu), float(theta[i]))
        n[i] = n[i - 1] + rate * (s[i] - s[i - 1])
        if n[i] >= n_crit:
            f = (n_crit - n[i - 1]) / (n[i] - n[i - 1])
            return float(x_over_c[i - 1] + f * (x_over_c[i] - x_over_c[i - 1])), "transition", n
    return 1.0, "trailing edge", n


def analyse(wall: dict, chord: float, section: str = "4412", nu=NU,
            n_crit=N_CRIT) -> dict[str, SurfaceResult]:
    """Transition on the upper and lower surface from one flow run's wall data.

    wall: {"x", "y", "p", "fx", "fy"} at the wing's wall faces (m, Pa gauge, N/m^3),
    as stored with each run in ion_wind_runs.json.
    """
    x, y, p = (np.asarray(wall[k], float) for k in ("x", "y", "p"))
    fx, fy = np.asarray(wall["fx"], float), np.asarray(wall["fy"], float)
    xc = np.clip(x / chord, 0.0, 1.0)
    up, lo = section_surfaces(section, 200)
    mid = 0.5 * (np.array([q[1] for q in up]) + np.array([q[1] for q in lo]))
    camber = np.interp(xc, [q[0] for q in up], mid) * chord
    upper = y > camber
    # one contour: trailing edge along the lower surface to the nose, back along the upper
    order = np.concatenate([np.where(~upper)[0][np.argsort(-x[~upper])],
                            np.where(upper)[0][np.argsort(x[upper])]])
    x, y, p, fx, fy = x[order], y[order], p[order], fx[order], fy[order]
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    tx, ty = np.gradient(x, s), np.gradient(y, s)
    nose = np.abs(x) < 0.15 * chord
    stag = int(np.where(nose)[0][np.argmax(p[nose])])
    out = {}
    for name, idx, sign in (("upper", np.arange(stag, len(s)), 1.0),
                            ("lower", np.arange(stag, -1, -1), -1.0)):
        ds = np.abs(s[idx] - s[stag])
        f_t = sign * (fx[idx] * tx[idx] + fy[idx] * ty[idx])
        work = np.concatenate([[0.0], np.cumsum(0.5 * (f_t[1:] + f_t[:-1]) * np.diff(ds))])
        ue = np.sqrt(np.maximum(2.0 * (p[stag] - p[idx] + work) / RHO, 0.0))
        keep = np.concatenate([[True], ue[1:] > 0])
        ds, ue, xs = ds[keep], ue[keep], x[idx][keep] / chord
        end, why, n = march(ds, ue, xs, nu, n_crit)
        out[name] = SurfaceResult(float(x[stag] / chord), end, why, float(n.max()), xs, n, ue)
    return out


def blasius_check(v_ms: float, length_m: float, nu=NU, n_crit=N_CRIT) -> float:
    """Transition Reynolds number on a flat plate from this march (reference: about 2.8e6
    for N = 9). Used by the tests to check the method against a known case."""
    s = np.linspace(0.0, length_m, 4000)[1:]
    theta = 0.664 * np.sqrt(nu * s / v_ms)
    n, prev = 0.0, 0.0
    for si, th in zip(s, theta):
        n += _growth(2.591, v_ms * th / nu, th) * (si - prev)
        prev = si
        if n >= n_crit:
            return v_ms * si / nu
    return math.inf


def footprint(wall: dict, chord: float, share: float = 0.9) -> float:
    """Fraction of chord, measured back from the nose, that holds `share` of the ion force
    acting next to the skin: how far aft the discharge reaches along the wing surface."""
    x = np.asarray(wall["x"], float) / chord
    f = np.hypot(np.asarray(wall["fx"], float), np.asarray(wall["fy"], float))
    if f.sum() <= 0:
        return 0.0
    order = np.argsort(x)
    # faces are close to evenly spaced along the surface away from the nose; weight by spacing in x
    width = np.gradient(x[order])
    cum = np.cumsum(f[order] * np.abs(width))
    return float(x[order][np.searchsorted(cum, share * cum[-1])])


def compare(runs, chord: float, gap_m: float, voltage_v: float, z_m: float = 0.0,
            tag: str = "main", clean_tag: str | None = None) -> dict:
    """Discharge on against off at the same angles of attack, averaged over those angles."""
    from .ion_wind import CLEAN_FOR
    clean_tag = clean_tag or CLEAN_FOR[tag]
    def pick(r):
        return (r["tag"] == tag and r["ion"] is not None and math.isclose(r["ion"][0], gap_m)
                and math.isclose(r["ion"][2], voltage_v)
                and math.isclose(r["ion"][1], z_m, abs_tol=1e-9))
    on = {r["alpha"]: r for r in runs if pick(r) and "wall" in r}
    off = {r["alpha"]: r for r in runs
           if r["tag"] == clean_tag and r["ion"] is None and "wall" in r and r["alpha"] in on}
    if not on or set(on) != set(off):
        raise KeyError(f"no wall data for a {gap_m * 1000:g} mm gap at {voltage_v / 1e3:g} kV")
    a_on = [analyse(on[a]["wall"], chord, on[a].get("section", "4412")) for a in sorted(on)]
    a_off = [analyse(off[a]["wall"], chord, off[a].get("section", "4412")) for a in sorted(on)]

    def mean(results, surface, attr):
        return float(np.mean([getattr(r[surface], attr) for r in results]))
    return {"upper_end_off": mean(a_off, "upper", "x_end"), "upper_end_on": mean(a_on, "upper", "x_end"),
            "upper_n_off": mean(a_off, "upper", "n_end"), "upper_n_on": mean(a_on, "upper", "n_end"),
            "lower_end_off": mean(a_off, "lower", "x_end"), "lower_end_on": mean(a_on, "lower", "x_end"),
            "lower_n_off": mean(a_off, "lower", "n_end"), "lower_n_on": mean(a_on, "lower", "n_end"),
            "upper_why": a_on[0]["upper"].ends_by, "lower_why": a_on[0]["lower"].ends_by,
            "footprint": float(np.mean([footprint(on[a]["wall"], chord) for a in on])),
            "ue_gain": float(np.mean([o["upper"].ue.max() / f["upper"].ue.max() - 1
                                      for o, f in zip(a_on, a_off)]))}
