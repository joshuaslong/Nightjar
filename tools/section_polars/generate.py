"""Regenerate quav/data/section_polars.json: python -m tools.section_polars.generate

Needs two packages that the rest of the repository does not: neuralfoil (a
neural-network surrogate trained on XFOIL) and aerosandbox (for the UIUC
section coordinates). The table is committed so that quav itself, the tests and
build.py run without them.

Free transition is XFOIL's e^N method at Ncrit 9 (a clean wind tunnel or calm
air). "tone_trip" forces transition on the lower surface at 75 % chord, which
is where a trip strip would go to stop the laminar boundary layer whistling.
Flapped variants deflect a plain flap hinged at 75 % chord.
"""
import json
import pathlib
import warnings

import numpy as np

OUT = pathlib.Path(__file__).resolve().parents[2] / "quav" / "data" / "section_polars.json"
REYNOLDS = [40e3, 60e3, 80e3, 100e3, 130e3, 160e3, 200e3, 260e3, 350e3, 500e3]
CL_GRID = [round(-0.3 + 0.05 * i, 2) for i in range(39)]       # -0.3 .. 1.6
ALPHAS = np.linspace(-8.0, 16.0, 97)
NCRIT = 9.0
WING = ["naca4412", "sd7037", "sd7032", "sa7038"]
TAIL = ["naca0009", "ht14", "ht12"]
FLAPS_DEG = {"sd7037": [-2.0, 3.0, 6.0], "sd7032": [-2.0, 3.0, 6.0]}
FLAP_HINGE = 0.75
N_COORD = 40


def _polar(nf, af, re, **kw):
    r = nf.get_aero_from_airfoil(af, alpha=ALPHAS, Re=re, n_crit=NCRIT, model_size="xlarge", **kw)
    cl, cd = np.asarray(r["CL"]), np.asarray(r["CD"])
    lo, hi = int(np.argmin(cl)), int(np.argmax(cl))
    cds = [float(np.interp(c, cl[lo:hi + 1], cd[lo:hi + 1])) if cl[lo] <= c <= cl[hi] else None
           for c in CL_GRID]
    return {"cl_max": round(float(cl[hi]), 4), "cd": [None if c is None else round(c, 5) for c in cds]}


def _table(nf, af, **kw):
    rows = [_polar(nf, af, re, **kw) for re in REYNOLDS]
    return {"cl_max": [r["cl_max"] for r in rows], "cd": [r["cd"] for r in rows]}


def _coordinates(af):
    """Upper and lower surface at cosine-spaced stations, trailing edge closed at (1, 0)."""
    x = 0.5 * (1.0 - np.cos(np.pi * np.arange(N_COORD + 1) / N_COORD))
    up, lo = af.upper_coordinates()[::-1], af.lower_coordinates()
    yu, yl = np.interp(x, up[:, 0], up[:, 1]), np.interp(x, lo[:, 0], lo[:, 1])
    gap_u, gap_l = yu[-1], yl[-1]
    yu, yl = yu - gap_u * x, yl - gap_l * x      # shear the open trailing edge shut
    yu[0] = yl[0] = 0.0
    return {"x": [round(float(v), 5) for v in x], "upper": [round(float(v), 5) for v in yu],
            "lower": [round(float(v), 5) for v in yl]}


def main():
    import aerosandbox as asb
    import neuralfoil as nf
    warnings.filterwarnings("ignore")
    out = {"source": f"NeuralFoil {nf.__version__} xlarge, Ncrit {NCRIT:g}; coordinates from the "
                     "UIUC airfoil database via AeroSandbox",
           "reynolds": REYNOLDS, "cl": CL_GRID, "flap_hinge": FLAP_HINGE, "sections": {}}
    for name in WING + TAIL:
        af = asb.Airfoil(name)
        entry = {"thickness": round(float(af.max_thickness()), 4), "coordinates": _coordinates(af),
                 "free": _table(nf, af)}
        if name in WING:
            entry["tone_trip"] = _table(nf, af, xtr_lower=0.75)
        for deg in FLAPS_DEG.get(name, []):
            flapped = af.add_control_surface(deflection=deg, hinge_point_x=FLAP_HINGE)
            entry[f"flap{deg:+g}"] = _table(nf, flapped)
        out["sections"][name] = entry
        print(name, "done")
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print("wrote", OUT, OUT.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
