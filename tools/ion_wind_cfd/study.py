"""Run the ion-wind flow study and write quav/data/ion_wind_runs.json.

    python tools/ion_wind_cfd/study.py [work_dir]

About 60 runs of 2 to 4 minutes each, four at a time. Finished runs are cached
in the work directory, so an interrupted study resumes.
"""
import json
import pathlib
import sys
from multiprocessing import Pool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from quav.design import Design                                    # noqa: E402
from quav.ion_wind import DATA                                    # noqa: E402
from quav.sizing import mass_breakdown, stall_speed_ms            # noqa: E402
from quav.wing_thruster import ion_system_mass, max_voltage       # noqa: E402
from tools.ion_wind_cfd.cfd import run                            # noqa: E402

D = Design(ion_module=False)
# same cruise speed as build.wing_study: 1.3 x stall of the motorless aircraft
V = 1.3 * stall_speed_ms(D, mass_breakdown(D, ion_mass_kg=ion_system_mass(D, 250.0)[0],
                                           motor_esc_kg=0.0)["total"])
ALPHAS_CLEAN = (2, 3, 4, 5)
ALPHAS_ON = (3, 4)
VOLTS = {0.06: (40, 54), 0.09: (50, 65, 81), 0.12: (70, 90, 108), 0.15: (80, 100, 115, 135)}
WIDE = ((0.21, 150), (0.27, 185))   # wider than the study's gaps, similar thrust
# The field solver's iteration does not settle on the 3 mm grid for these two layouts
# (gap, wire height); they use a 5 mm grid. The 2 mm against 3 mm check shows the grid
# moves the result by about 0.1 % of thrust.
COARSE_FIELD = {(0.15, 0.03), (0.21, 0.0)}
NEW_SECTION = "sd7037"
CHECK = (0.15, 115)   # operating point used for the sensitivity checks


def jobs():
    out = [dict(tag="main", alpha=a) for a in ALPHAS_CLEAN]
    out += [dict(tag="main", alpha=a, ion=(g, 0.0, kv * 1e3))
            for g, kvs in VOLTS.items() for kv in kvs for a in ALPHAS_ON]
    ion = (CHECK[0], 0.0, CHECK[1] * 1e3)
    for a in ALPHAS_ON:
        out += [dict(tag="fine", alpha=a, refine=1.5), dict(tag="fine", alpha=a, refine=1.5, ion=ion),
                dict(tag="nofill", alpha=a, ion=ion, fill=False),
                dict(tag="h2", alpha=a, ion=ion, field_h=0.002),
                dict(tag="lm", alpha=a, model="kOmegaSSTLM", iters=3000),
                dict(tag="lm", alpha=a, model="kOmegaSSTLM", iters=3000, ion=ion)]
    # layout variations: wire above and below the leading-edge line, and wider gaps
    for a in ALPHAS_ON:
        out += [dict(tag="height", alpha=a, ion=(g, z, kv * 1e3), **coarse(g, z))
                for g, kv in ((0.15, 115), (0.09, 81)) for z in (-0.03, 0.03)]
        out += [dict(tag="wide", alpha=a, ion=(g, 0.0, kv * 1e3), **coarse(g, 0.0)) for g, kv in WIDE]
    # the airframe's current wing section, for the layouts at the top of two gaps
    out += [dict(tag=NEW_SECTION, alpha=a, section=NEW_SECTION) for a in ALPHAS_CLEAN]
    out += [dict(tag=NEW_SECTION, alpha=a, section=NEW_SECTION, ion=(g, 0.0, kv * 1e3))
            for g, kv in ((0.09, 81), (0.15, 115)) for a in ALPHAS_ON]
    for j in out:
        assert j.get("ion") is None or j["ion"][2] <= max_voltage(j["ion"][0]) * 1.0001
    return out


def coarse(gap, z):
    return {"field_h": 0.005} if (gap, z) in COARSE_FIELD else {}


def name(j):
    ion = j.get("ion")
    return f"{j['tag']}_" + (f"g{ion[0] * 1000:.0f}_z{ion[1] * 1000:+.0f}_v{ion[2] / 1e3:.0f}" if ion else "clean") \
        + f"_a{j['alpha']:g}"


def one(args):
    work, j = args
    case = work / name(j)
    done = case / "result.json"
    if done.exists():
        return json.loads(done.read_text())
    kw = {("alpha_deg" if k == "alpha" else k): v for k, v in j.items() if k != "tag"}
    try:
        res = {"tag": j["tag"], **run(case, v_ms=V, d=D, **kw)}
    except Exception as e:   # one failed run must not lose the rest
        return {"tag": j["tag"], "name": name(j), "error": repr(e)}
    done.write_text(json.dumps(res))
    return res


if __name__ == "__main__":
    work = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "out/ion_wind_cfd").resolve()
    work.mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        results = pool.map(one, [(work, j) for j in jobs()], chunksize=1)
    failed = [r for r in results if "error" in r]
    for r in failed:
        print("FAILED", r["name"], r["error"])
    good = [r for r in results if "error" not in r]
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps({"speed_ms": V, "failed": [r["name"] for r in failed],
                                "runs": good}, indent=1))
    print(f"{len(good)} runs written to {DATA}, {len(failed)} failed")
