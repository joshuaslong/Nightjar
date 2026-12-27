"""Regenerate every output: python build.py"""
import dataclasses
import math
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from quav.cad import build_airframe, export_step, ion_drop_mm, tail_panel_dims
from quav.design import Design
from quav import drag_report
from quav.drawing import three_view
from quav.ead import (CONVERTER_EFFICIENCY, CONVERTER_KG_PER_KW, CONVERTER_MIN_KG,
                      ION_MOBILITY, SPARKOVER_FIELD, EadGeometry, default_stage_pitch,
                      ead_performance, onset_voltage, peek_field)
from quav.ead_search import BOUNDS, PUBLISHED, optimise, pareto
from quav.prop import prop_report
from quav import ion_wind, laminar
from quav.field2d import EPS0, Grid, Wire, laplace_line_charges, simulate
from quav.shapes import airfoil, half_plane_x, outside_circle
from quav.sizing import (G, PROP_EFFICIENCY, level_drag_n, mass_breakdown, performance,
                         stall_speed_ms)
from quav.wing_thruster import (EMITTER_RADIUS_M, WING_SECTION, exposed_span_m, ion_cruise,
                                ion_system_mass, max_voltage, simulate_wing)

ION_MOUNT_KG = 0.10  # pylons, wiring and insulation, on top of electrodes and converter
MIT = {"geometry": EadGeometry(0.05, 1e-4, 0.1, 6.0, 4), "voltage_v": 40e3, "v_ms": 4.8,
       "thrust_n": PUBLISHED["thrust_n"], "n_per_kw": PUBLISHED["thrust_per_power_n_per_kw"]}


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def findings_text(results) -> str:
    """What the search found, worded from the results themselves."""
    interior = [s for s in results if not s.active_bounds]
    if not interior:
        return (
            "Every result sits against at least one search bound. In this model there is no "
            "hidden sweet spot: a wider gap, a thinner wire and a higher voltage are always "
            "better until something outside the model stops you (the space available under "
            "the wing, wire strength, arcing, and converter mass at high voltage). So the "
            "search did not produce a breakthrough; it shows that the simple physics is "
            "monotonic and that real gains have to come from things this model does not "
            "contain.")
    names = ", ".join(s.objective.replace("_", " ") for s in interior)
    return (f"The search found an interior optimum (not pressed against any search bound) "
            f"for: {names}. That is a model prediction worth a bench test, not a result. "
            "Any other results sit against a search bound.")


def density_note(density_n_per_m2: float) -> str:
    ref = PUBLISHED["thrust_density_n_per_m2"]
    text = f"{density_n_per_m2:.1f} N/m2 (published values are of order {ref:g})"
    if density_n_per_m2 > ref:
        text += "; above published values, needs bench verification"
    return text


def _sizing_report(d, clean, loaded, ion, ion_mass, prop) -> str:
    fitted = loaded is not None
    masses_c = mass_breakdown(d, 0.0)
    masses_l = mass_breakdown(d, ion_mass) if fitted else masses_c
    cols = ["Without ion module", "With ion module"] if fitted else ["Value"]
    pick = (lambda a, b: (a, b)) if fitted else (lambda a, b: (a,))
    shown = loaded or clean
    tail = tail_panel_dims(d)
    perf_rows = [
        ("All-up mass (kg)", *pick(f"{clean.mass_kg:.2f}", f"{shown.mass_kg:.2f}")),
        ("Stall speed (m/s)", *pick(f"{clean.stall_ms:.1f}", f"{shown.stall_ms:.1f}")),
        ("Cruise speed (m/s)", *pick(f"{clean.cruise_ms:.1f}", f"{shown.cruise_ms:.1f}")),
        ("Cruise drag (N)", *pick(f"{clean.cruise_drag_n:.2f}", f"{shown.cruise_drag_n:.2f}")),
        ("Cruise propulsion power, electrical (W)",
         *pick(f"{clean.cruise_power_w:.0f}", f"{shown.cruise_power_w:.0f}")),
        ("Endurance (min)", *pick(f"{clean.endurance_min:.0f}", f"{shown.endurance_min:.0f}")),
        ("Full-power climb (m/s)", *pick(f"{clean.climb_ms:.1f}", f"{shown.climb_ms:.1f}")),
        ("Best glide ratio", *pick(f"{clean.best_ld:.1f}", f"{clean.best_ld:.1f} (wing only)")),
    ]
    if fitted:
        prop_w = max(ion.net_thrust_n, 1e-9) * loaded.cruise_ms / PROP_EFFICIENCY
        converter_g = max(CONVERTER_MIN_KG, CONVERTER_KG_PER_KW * ion.power_w / 1000) * 1000
        perf_note = ("\"With ion module\" means the module is fitted but switched off: the "
                     "aircraft carries its weight and drag and flies on the propeller.")
        ion_sections = [
            "## Ion module switched on at cruise",
            _table(["Quantity", "Value"], [
                ("Net ion thrust (thrust minus its own drag)", f"{ion.net_thrust_n:.2f} N"),
                ("Share of cruise drag it covers",
                 f"{100 * ion.net_thrust_n / loaded.cruise_drag_n:.0f} %"),
                ("Electrical power it draws, incl. converter loss", f"{ion.input_power_w:.0f} W"),
                ("Propeller electrical power for the same thrust", f"{prop_w:.0f} W"),
                ("Module mass incl. converter and mounting", f"{ion_mass:.2f} kg"),
            ]),
            f"The module mass assumes a converter of only {converter_g:.0f} g, scaled from a "
            "larger, lower-voltage unit. That is unproven at this voltage and size; a real "
            "converter may be several times heavier.",
            "On this aircraft the propeller delivers thrust for roughly "
            f"{ion.input_power_w / prop_w:.0f} times less electrical power than the ion "
            "module. The module is on the aircraft as an experiment, not as propulsion.",
            "Ion-module noise is not modelled. Corona discharge hisses and crackles, so the "
            "module is not silent; how it compares with the propeller has to be measured.",
        ]
    else:
        perf_note = "Propeller-only aircraft."
        ion_sections = ["## Ion module", "Ion module: not fitted in this configuration."]
    return "\n\n".join([
        "# Sizing summary",
        "Concept-level estimates from a parabolic drag polar at sea level. The glide ratio and "
        "endurance assume a clean airframe (zero-lift drag coefficient "
        f"{d.cd0}); a first prototype will do worse.",
        "## Geometry",
        _table(["Item", "Value"], [
            ("Wing span", f"{d.span_m * 1000:.0f} mm"),
            ("Wing area", f"{d.wing_area_m2:.3f} m2"),
            ("Aspect ratio", f"{d.aspect_ratio:g}"),
            ("Root / tip chord", f"{d.root_chord_m * 1000:.0f} / {d.tip_chord_m * 1000:.0f} mm"),
            ("Fuselage length / diameter",
             f"{d.fuselage_len_m * 1000:.0f} / {d.fuselage_dia_m * 1000:.0f} mm"),
            ("V-tail", f"{tail['area_m2']:.3f} m2 total, {tail['dihedral_deg']:.0f} deg from horizontal"),
            ("Propeller", f"{d.prop_dia_m * 1000:.0f} mm folding tractor, 2 blades"),
            ("Payload allowance", f"{d.payload_mass_kg} kg, {d.payload_power_w:g} W, empty bay "
             + " x ".join(f"{v:g}" for v in d.payload_bay_mm) + " mm"),
        ]),
        "## Mass (kg)",
        _table(["Item", *cols],
               [(k, *pick(f"{masses_c[k]:.2f}", f"{masses_l[k]:.2f}")) for k in masses_c
                if fitted or k != "ion"]),
        "## Performance",
        perf_note,
        _table(["Quantity", *cols], perf_rows),
        "## Propeller and noise",
        "Noise figures are for the propeller only, at 100 m, from an empirical formula "
        "extrapolated roughly a thousand-fold below the engine sizes it was fitted to. Motor "
        "and airframe noise are excluded. Treat them as +/-10 dB and use them to compare "
        "designs, not to predict whether the aircraft can be heard.",
        _table(["Quantity", "Cruise", "Full-power climb"], [
            ("Propeller speed (rpm)", f"{prop['cruise_rpm']:.0f}", f"{prop['climb_rpm']:.0f}"),
            ("Tip Mach number", f"{prop['cruise_tip_mach']:.2f}", f"{prop['climb_tip_mach']:.2f}"),
            ("Estimated level at 100 m (dBA)", f"{prop['cruise_dba_100m']:.0f}",
             f"{prop['climb_dba_100m']:.0f}"),
        ]),
        "The motor can also be stopped and the propeller folded for a glide with no "
        f"propulsion noise: from 100 m height the clean aircraft glides roughly "
        f"{clean.best_ld * 0.1:.1f} km in still air.",
        *ion_sections,
    ]) + "\n"


def _ead_report(d, v, results, fitted) -> str:
    chosen, chosen_result = fitted.geometry, fitted.result
    mit = ead_performance(MIT["geometry"], MIT["voltage_v"], MIT["v_ms"])
    rows = []
    for s in results:
        r, g = s.result, s.geometry
        rows.append((s.objective.replace("_", " "), f"{g.gap_m * 1000:.0f}",
                     f"{g.emitter_radius_m * 1e6:.0f}", g.stages, f"{s.voltage_v / 1e3:.0f}",
                     f"{r.thrust_n:.2f}", f"{r.net_thrust_n:.2f}", f"{r.power_w:.0f}",
                     f"{r.mass_kg:.2f}", f"{r.thrust_per_power_n_per_kw:.1f}",
                     ", ".join(s.active_bounds) or "none"))
    area = chosen.span_m * chosen.pair_spacing_m * chosen.stages
    return "\n\n".join([
        "# Ion-thrust (EAD) model and search",
        "## What the model is",
        "A one-dimensional corona-discharge model: Peek's law for the voltage at which the "
        "wire starts to ionise air, Townsend's law for current, and thrust equal to current "
        "times gap divided by ion mobility. Thrust per unit power at rest is 1 / (mobility x "
        "field), and falls further in flight because the airflow adds to the ion current. "
        f"Mass counts electrodes plus converter mass at {CONVERTER_KG_PER_KW} kg per kW "
        f"(floor {CONVERTER_MIN_KG} kg), and input power assumes a converter efficiency of "
        f"{CONVERTER_EFFICIENCY:.0%}; both are assumptions and are not searched. Stage "
        "spacing is fixed at gap plus collector chord plus 30 mm. "
        f"Designs whose average field exceeds {SPARKOVER_FIELD / 1e6:.1f} MV/m are rejected as "
        "likely to arc. It ignores electrode shape, humidity, altitude and detailed "
        "stage-to-stage interaction.",
        "## Check against the MIT 2018 flight",
        _table(["Quantity", "Model", "Published (approx.)"], [
            ("Thrust (N)", f"{mit.thrust_n:.1f}", MIT["thrust_n"]),
            ("Thrust per power (N/kW)", f"{mit.thrust_per_power_n_per_kw:.1f}", MIT["n_per_kw"]),
        ]),
        "The electrode layout of the MIT aircraft is approximated (24 m of emitter/collector "
        "pairs at a 50 mm gap, 40 kV) and the published figures are quoted approximately, so "
        "this shows the model is in the right range, not that it is calibrated.",
        f"## Search results for a {d.ion_span_m} m module at {v:.1f} m/s",
        _table(["Objective", "Gap (mm)", "Wire radius (um)", "Stages", "kV", "Thrust (N)",
                "Net thrust (N)", "Discharge power (W)", "Mass (kg)", "N/kW",
                "At a search bound"], rows),
        "Search ranges: gap " + " to ".join(f"{b * 1000:.0f}" for b in BOUNDS["gap_m"])
        + " mm, wire radius " + " to ".join(f"{b * 1e6:.0f}" for b in BOUNDS["emitter_radius_m"])
        + " um, voltage " + " to ".join(f"{b / 1e3:.0f}" for b in BOUNDS["voltage_v"])
        + " kV, stages " + " to ".join(str(b) for b in BOUNDS["stages"]) + ".",
        "## What the search found",
        findings_text(results),
        "The published reference used throughout is about "
        f"{PUBLISHED['thrust_per_power_n_per_kw']:g} N/kW gross thrust per discharge power "
        "(MIT 2018 flight, approximate). A model result above it reflects a lower field "
        "strength, which the formula rewards and which comes with less thrust for the size. "
        + " ".join(f"{s.objective.replace('_', ' ')}: {s.note}" for s in results),
        f"## Module sized for the aircraft ({chosen.stages} stages, best net thrust per kg)",
        _table(["Quantity", "Value"], [
            ("Gap / stage pitch / voltage", f"{chosen.gap_m * 1000:.0f} mm / "
             f"{chosen.pair_spacing_m * 1000:.0f} mm / {fitted.voltage_v / 1e3:.0f} kV"),
            ("Corona onset voltage", f"{onset_voltage(chosen) / 1e3:.1f} kV"),
            ("Thrust / net thrust", f"{chosen_result.thrust_n:.2f} / {chosen_result.net_thrust_n:.2f} N"),
            ("Discharge power / input power", f"{chosen_result.power_w:.0f} / "
             f"{chosen_result.input_power_w:.0f} W"),
            ("Thrust per plan area", density_note(chosen_result.thrust_n / area)),
            ("Drop below wing", f"{ion_drop_mm(chosen.gap_m):.0f} mm (1.2 gaps; arcing to the "
             "airframe is not modelled)"),
            ("Electrode and converter mass", f"{chosen_result.mass_kg:.2f} kg (converter mass "
             "is the weakest assumption)"),
        ]),
        "## Where a real advance could come from",
        "- Electrode shapes and multi-stage layouts need a 2D or 3D field and flow simulation; "
        "that is the natural next modelling step and the place automated search is most "
        "likely to find something non-obvious.\n"
        "- Lighter high-voltage converters: converter mass is a large share of the module.\n"
        "- Other ionisation methods (for example dielectric-barrier discharge) that decouple "
        "ion production from the accelerating field.\n"
        "- A bench rig (thrust stand, high-voltage supply, current and sound measurement) to "
        "replace the model's assumed constants with measured ones.",
    ]) + "\n"


def _plots(out, d, v):
    pts = pareto(d.ion_span_m, v)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sc = ax.scatter([p.result.power_w for p in pts], [p.result.net_thrust_n for p in pts],
                    c=[p.result.mass_kg for p in pts], cmap="viridis", s=28)
    fig.colorbar(sc, label="Module mass (kg)")
    ax.set_xlabel("Discharge power (W)")
    ax.set_ylabel("Net thrust (N)")
    ax.set_title(f"Best trade-offs, {d.ion_span_m} m module at {v:.1f} m/s")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "ead_pareto.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    volts = np.linspace(5e3, 80e3, 200)
    for gap in (0.04, 0.06, 0.08, 0.11):
        geo = EadGeometry(gap, 2e-5, default_stage_pitch(gap), d.ion_span_m, d.ion_stages)
        res = [ead_performance(geo, u, v) for u in volts]
        ax.plot(volts / 1e3, [r.net_thrust_n if r.valid else np.nan for r in res],
                label=f"{gap * 1000:.0f} mm gap")
    ax.axhline(0, color="#888", lw=0.8)
    ax.set_xlabel("Voltage (kV)")
    ax.set_ylabel("Net thrust (N)")
    ax.set_title(f"Net thrust vs voltage at {v:.1f} m/s (lines end where arcing is likely)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "ead_thrust_vs_voltage.png", dpi=150)
    plt.close(fig)


WING_GAPS = (0.06, 0.09, 0.12, 0.15)
WING_HEIGHTS = (-0.03, 0.0, 0.03)
PRACTICAL_MAX_V = 80e3     # a chosen limit for insulation and converter size, not a model limit
VOLTAGE_START, VOLTAGE_STEP = 30e3, 10e3
REAR_OFFSETS = (0.14, 0.18, 0.24)


def _coax_ratio(a, big_r, volts, h):
    """Simulated corona current over the exact coaxial solution."""
    n = math.ceil((big_r + 3 * h) / h) * h
    sim = simulate(Grid(-n, n, -n, n, h), [Wire(0, 0, a, volts)], outside_circle(0, 0, big_r))
    if not sim.converged:
        raise RuntimeError("validation case did not converge")
    ec = peek_field(a)

    def v_of(i):
        k = i / (2 * math.pi * EPS0 * ION_MOBILITY)
        return quad(lambda r: math.sqrt((a * ec) ** 2 + k * (r * r - a * a)) / r, a, big_r,
                    limit=400)[0]
    return sim.currents_a_per_m[0] / brentq(lambda i: v_of(i) - volts, 0.0, 10.0, xtol=1e-13)


def _validation() -> dict:
    """Re-run the analytic checks so the report shows them next to the results."""
    a, d = 1e-4, 0.05
    lam = laplace_line_charges(Grid(-0.35, 0.05, -0.4, 0.4, 0.0025), [Wire(0, 0, a, 10e3)],
                               half_plane_x(d))[0]
    return {"coax_ratio": _coax_ratio(a, 0.05, 20e3, 0.001),
            "coax_wing_regime_ratio": _coax_ratio(EMITTER_RADIUS_M, 0.09, 80e3, 0.001),
            "plane_ratio": lam / (2 * math.pi * EPS0 * 10e3 / math.log(2 * d / a))}


def _field_plot(path, d, run):
    f = run.field
    x, y = f.grid.mesh()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    rho = np.where(f.rho > 0, f.rho, np.nan)
    pc = ax.pcolormesh(x * 1000, y * 1000, np.log10(rho), cmap="magma", shading="auto",
                       vmin=np.nanmax(np.log10(rho)) - 3)
    fig.colorbar(pc, label="log10 charge density (C/m3)")
    ax.contour(x * 1000, y * 1000, f.phi / 1000, levels=12, colors="white", linewidths=0.6)
    wing = airfoil(WING_SECTION, d.mean_chord_m, 0.0, 0.0)(x, y)
    ax.contourf(x * 1000, y * 1000, wing, levels=[0.5, 1.5], colors=["#9aa3ad"])
    ax.plot([-run.gap_m * 1000], [run.z_m * 1000], "o", color="cyan", ms=5)
    ax.set_aspect("equal")
    ax.set_facecolor("black")
    ax.set_xlim(-run.gap_m * 1000 - 110, d.mean_chord_m * 1000 + 130)
    ax.set_ylim(-150, 150)
    ax.set_xlabel("x, aft (mm)")
    ax.set_ylabel("y, up (mm)")
    ax.set_title(f"Wire {run.gap_m * 1000:.0f} mm ahead of the leading edge, "
                 f"{run.voltage_v / 1e3:.0f} kV, {run.v_ms:.1f} m/s (white: equipotentials)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _sweep_plot(path, curves, need_per_m, v):
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for gap, runs in curves.items():
        if runs:
            ax.plot([r.voltage_v / 1e3 for r in runs], [r.net_thrust_n_per_m for r in runs],
                    "o-", label=f"{gap * 1000:.0f} mm gap")
    ax.axhline(need_per_m, color="#c0392b", ls="--", lw=1)
    ax.axvline(PRACTICAL_MAX_V / 1e3, color="#555", ls=":", lw=1)
    lo = ax.get_xlim()[0]
    ax.text(lo + 1, need_per_m * 1.02, "needed for level flight", color="#c0392b")
    ax.text(PRACTICAL_MAX_V / 1e3 + 1, ax.get_ylim()[0] + 0.02, "80 kV practical limit",
            color="#555", rotation=90, va="bottom")
    ax.set_xlabel("Voltage (kV)")
    ax.set_ylabel("Net thrust per metre of span (N/m)")
    ax.set_title(f"Wing-integrated thruster at {v:.1f} m/s\n"
                 "(each line stops at 90 % of the arcing screen for its gap)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _ion_wind_section(runs, rows, v, span, cruise, cruise_wind, capped, capped_wind, prop):
    """Text and tables for the ion wind's effect on the wing (flow-simulation results)."""
    cl = ion_wind.CRUISE_CL
    data_v = runs[0]["v"]
    worst = max(rows, key=lambda r: r.loss_fraction)
    least = min(rows, key=lambda r: r.loss_fraction)
    effect = _table(
        ["Gap (mm)", "kV", "Ion thrust (N/m)", "Extra wing drag (N/m)", "Share of thrust lost",
         "Lift gain at fixed angle"],
        [(f"{r.gap_m * 1000:.0f}", f"{r.voltage_v / 1e3:.0f}", f"{r.thrust_n_per_m:.3f}",
          f"{r.drag_delta_n_per_m:+.4f}", f"{r.loss_fraction:.1%}", f"{r.lift_gain_fraction:+.1%}")
         for r in rows])
    intro = (
        "The field solution gives the force the ions put on the air, point by point. That force "
        "was fed into a 2D flow simulation of the same wing section (OpenFOAM, steady RANS, "
        "k-omega SST turbulence model, mesh resolved down to the wall), run with the discharge "
        f"on and off at {data_v:.1f} m/s. The aircraft feels the electrostatic thrust on its "
        "electrodes, which the tables above already count, plus the air's pressure and friction "
        "on the wing skin. The ion wind can only change the second, so its effect is the change "
        f"in wing drag at the same total lift (section lift coefficient {cl:.2f}, the cruise "
        "value). Model output, not a measurement:")
    summary = (
        f"The ion wind costs between {least.loss_fraction:.0%} and {worst.loss_fraction:.0%} of "
        "the ion thrust as extra wing drag. The reason is that the thrust is spread over a deep "
        "layer of air: it speeds the flow over the wing up by a few percent, so the wing's "
        "friction and pressure drag go up by a few percent too. The same faster flow gives a "
        "little more lift at a fixed angle, so the aircraft flies at a slightly lower angle of "
        "attack; that is already inside the equal-lift comparison and is not a separate gain. "
        "No sign of the ion wind reducing drag (for example by re-energising the boundary "
        "layer) appears at cruise, where the flow is attached anyway.")

    def state(c):
        if c.closes:
            return (f"closes at about {c.voltage_v / 1e3:.0f} kV, {c.input_power_w:.0f} W, about "
                    f"{c.endurance_min:.0f} minutes")
        if c.too_heavy:
            return "does not close (converter too heavy to fly at this speed)"
        return f"does not close, short by {c.shortfall_n:.2f} N of {c.drag_n:.2f} N"
    verdict = (
        f"**With the ion wind included, ion-only cruise {state(cruise_wind)}**; without it, it "
        f"{state(cruise)}. **Within 80 kV it {state(capped_wind)}**; without it, it "
        f"{state(capped)}. The propeller aircraft manages about {prop.endurance_min:.0f} minutes "
        f"at {prop.cruise_power_w:.0f} W. "
        + ("So the ion wind hurts the case slightly and does not change either verdict."
           if (cruise_wind.closes, capped_wind.closes) == (cruise.closes, capped.closes) else
           "So the ion wind is a small loss, but the margin was smaller still: it changes a "
           "verdict above from closing to not closing."))

    def check(tag, label):
        try:
            r = ion_wind.interaction(runs, ion_wind.CHECK_GAP_M, ion_wind.CHECK_VOLTAGE_V, tag=tag)
        except (KeyError, ValueError):
            return (label, "run failed", "-", "-")
        used = [x for x in runs if x["tag"] == tag and (x["ion"] is None or (
            x["ion"][0] == ion_wind.CHECK_GAP_M and x["ion"][2] == ion_wind.CHECK_VOLTAGE_V))]
        if any(x["unsteadiness"] > 0.02 * abs(x["drag_aero"]) for x in used):
            label += " (did not settle to a steady flow; averaged, not relied on)"
        return (label, f"{r.clean_drag_n_per_m / runs[0]['q']:.4f}",
                f"{r.drag_delta_n_per_m:+.4f}", f"{r.loss_fraction:.1%}")
    ref = ion_wind.interaction(runs, ion_wind.CHECK_GAP_M, ion_wind.CHECK_VOLTAGE_V)
    checks = _table(
        ["Variation", "Clean wing drag coefficient", "Extra wing drag (N/m)", "Share of thrust lost"],
        [check("main", "As used above"),
         check("fine", "Flow mesh 1.5 times finer in each direction"),
         check("h2", "Ion force from a 2 mm field grid instead of 3 mm"),
         check("nofill", "Ion force fading to zero in the last field-grid cell at the skin"),
         check("lm", "Turbulence model with laminar-to-turbulent transition")])
    est = [ion_wind.momentum_estimate(ref.thrust_n_per_m, data_v, ref.clean_drag_n_per_m, h)
           for h in (0.30, 0.10)]
    xf = ion_wind.XFOIL_CHECK
    trust = [
        f"Each row repeats the {ion_wind.CHECK_GAP_M * 1000:.0f} mm, "
        f"{ion_wind.CHECK_VOLTAGE_V / 1e3:.0f} kV case with one thing changed. The rows show how "
        "much the answer depends on numerical choices; they do not test the physics.",
        f"- **Clean wing check:** the standard airfoil code XFOIL gives a drag coefficient of "
        f"{xf['cd_tripped']:.4f} for this section at the same lift and Reynolds number "
        f"({xf['reynolds']:,.0f}) with the boundary layer tripped near the nose, and "
        f"{xf['cd_free']:.4f} with natural transition. The flow simulation used here is fully "
        "turbulent and should be compared with the tripped figure.\n"
        f"- **Momentum check:** if the thrust simply speeds up a layer of air 100 to 300 mm deep "
        f"and the wing sits inside it, the extra drag would be {est[0]:.3f} to {est[1]:.3f} N/m. "
        f"The simulation gives {ref.drag_delta_n_per_m:.3f} N/m. The layer depth is a guess, so "
        "this only shows the simulation is of the expected size, and somewhat above it.\n"
        "- **Published tests:** wind-tunnel work at Politecnico di Milano on a wire-and-airfoil "
        "thruster (Trovato et al., J. Phys. D 58, 2025) found ion thrust nearly constant with "
        "air speed up to 12 m/s and treated collector drag as a separate, additive term, which "
        "is the structure this result supports. Tests of corona actuators on a NACA 0015 wing "
        "(Belan and Messanelli, J. Electrostatics 85, 2017) found lift and drag changes that "
        "were negligible at small angles and visible only near stall. Neither is a direct "
        "check of this geometry.",
        "What remains assumed or not modelled:\n"
        "- **Laminar flow:** both flow states are fully turbulent. If the real clean wing kept "
        "laminar flow over part of its surface and the discharge destroyed it, the penalty "
        f"would be larger, by up to {(xf['cd_tripped'] - xf['cd_free']) * runs[0]['q'] * span:.2f} N "
        "over the span on XFOIL's figures. That matters if the aircraft's drag budget counts on "
        "laminar flow; Reducing the disturbance, below, looks at how likely the discharge is to "
        "destroy it.\n"
        f"- **Wing section:** the runs in this section are on NACA {WING_SECTION}, the section "
        "the study started on. Reducing the disturbance, below, repeats two layouts on the "
        "airframe's current SD7037 section and finds a slightly smaller loss. The cruise "
        f"closure above still uses the NACA {WING_SECTION} thrust and loss figures.\n"
        "- **One-way coupling:** the changed airflow does not feed back on the discharge. Ions "
        "drift at 100 m/s or more and the ion wind changes the air speed by well under 1 m/s.\n"
        "- **Near the skin:** the field grid is coarser than the boundary layer, so how the ion "
        "force is distributed in the last few millimetres above the skin is interpolated, not "
        "resolved. The fourth row of the table tries one alternative and sees no change; it does "
        "not cover every possibility.\n"
        "- **Strip theory:** the 2D result is multiplied by the exposed span. Tips, the fuselage "
        "junction and taper are not modelled.\n"
        "- **Stall:** only cruise angles were simulated. Any effect on maximum lift or stall, "
        "where published tests see the largest changes, is not covered."]
    return [intro, summary, verdict] + trust, {"effect": effect, "checks": checks}


def _sd7037_text(runs, other, found, chord, d):
    """The airframe's current wing section against the NACA 4412 the study started on."""
    if not other:
        return []
    ref = {g: i for g, z, i, c in found if z == 0.0}
    pairs = "; ".join(f"{i.loss_fraction:.1%} against {ref[g].loss_fraction:.1%} at {g * 1000:.0f} mm"
                      for g, i, c in other if g in ref)
    shift = max(abs(c["upper_end_on"] - c["upper_end_off"]) for g, i, c in other)
    n_max = max(max(c["upper_n_on"], c["lower_n_on"]) for g, i, c in other)
    clean = {r["alpha"]: laminar.analyse(r["wall"], chord, "sd7037")["upper"].x_end
             for r in runs if r["tag"] == "sd7037" and r["ion"] is None}
    xs = laminar.XFOIL_SEPARATION_SD7037
    check = ", ".join(f"{clean[a]:.2f} against {xs[a]:.2f} at {a} degrees" for a in xs if a in clean)
    xf = ion_wind.XFOIL_CHECK_SD7037
    q_span = runs[0]["q"] * exposed_span_m(d)
    return [
        "### On the current wing section (SD7037)",
        "The airframe's wing section is now SD7037, so the two layouts at the top of the 90 and "
        "150 mm gaps were rerun with SD7037 as both the collector in the field solution and the "
        "wing in the flow simulation (the SD7037 rows in the two tables above).",
        f"- **Drag:** the share of ion thrust lost is a little lower than on NACA 4412: {pairs}.\n"
        f"- **Smooth flow:** the same answer. The ion wind moves the end of attached laminar "
        f"flow on the upper surface by at most {shift:.3f} of chord and N stays at or below "
        f"{n_max:.1f}. The lower surface stays laminar to the trailing edge.\n"
        f"- **What is at stake:** SD7037 gains more from laminar flow than NACA 4412 does. XFOIL "
        f"gives a section drag coefficient of {xf['cd_free']:.4f} with natural transition and "
        f"{xf['cd_tripped']:.4f} with the boundary layer tripped near the nose, at cruise lift "
        f"and Reynolds number {xf['reynolds']:,.0f}. If the discharge tripped the whole wing, "
        f"that is about {(xf['cd_tripped'] - xf['cd_free']) * q_span:.2f} N of extra drag. That "
        "is the worst case, not a prediction.\n"
        f"- **Method check, weaker here:** on the clean SD7037 the march puts laminar separation "
        f"at {check} (this model against XFOIL). It separates the layer earlier than XFOIL does, "
        "by more than on NACA 4412. SD7037's gentle pressure recovery makes the separation point "
        "sensitive to small errors in the pressure, and the stored coordinates have only 41 "
        "points a side. The on-against-off difference uses the same pressures both times and is "
        "the result to rely on; the absolute position is not."]


def _disturbance_section(runs, d, v):
    """Which layout disturbs the wing least, and whether smooth (laminar) flow survives."""
    chord = d.mean_chord_m
    layouts = [("main", 0.09, 81e3, 0.0), ("height", 0.09, 81e3, 0.03), ("height", 0.09, 81e3, -0.03),
               ("main", 0.15, 115e3, 0.0), ("height", 0.15, 115e3, 0.03),
               ("height", 0.15, 115e3, -0.03)]
    layouts += sorted({("wide", r["ion"][0], r["ion"][2], 0.0) for r in runs if r["tag"] == "wide"})
    layouts += [("sd7037", 0.09, 81e3, 0.0), ("sd7037", 0.15, 115e3, 0.0)]
    label = {"sd7037": "SD7037"}
    rows, lam_rows, found, other = [], [], [], []
    for tag, g, volts, z in layouts:
        try:
            i = ion_wind.interaction(runs, g, volts, tag=tag, z_m=z)
            c = laminar.compare(runs, chord, g, volts, z, tag)
        except (KeyError, ValueError):
            continue
        on = next(r for r in runs if r["tag"] == tag and r["ion"] == [g, z, volts])
        if tag == "sd7037":
            other.append((g, i, c))
        else:
            found.append((g, z, i, c))
        rows.append((label.get(tag, f"NACA {WING_SECTION}"), f"{g * 1000:.0f}", f"{z * 1000:+.0f}", f"{volts / 1e3:.0f}",
                     f"{i.thrust_n_per_m:.3f}", f"{on['power_w_per_m']:.0f}",
                     f"{i.drag_delta_n_per_m:+.4f}", f"{i.loss_fraction:.1%}",
                     f"{i.lift_gain_fraction:+.1%}", f"{c['ue_gain']:+.1%}"))
        lam_rows.append((label.get(tag, f"NACA {WING_SECTION}"), f"{g * 1000:.0f}", f"{z * 1000:+.0f}", f"{volts / 1e3:.0f}",
                         f"{c['footprint']:.0%}",
                         f"{c['upper_end_off']:.3f} / {c['upper_end_on']:.3f}",
                         f"{c['upper_n_off']:.1f} / {c['upper_n_on']:.1f}",
                         f"{c['lower_n_off']:.1f} / {c['lower_n_on']:.1f}"))
    if not rows:
        return []
    level = [(g, i) for g, z, i, c in found if z == 0.0]
    best_g, best = min(level, key=lambda t: t[1].loss_fraction)
    worst_g, worst = max(level, key=lambda t: t[1].loss_fraction)
    shift = max(abs(c["upper_end_on"] - c["upper_end_off"]) for *_, c in found)
    n_max = max(max(c["upper_n_on"], c["lower_n_on"]) for *_, c in found)
    reach = max(c["footprint"] for *_, c in found)
    near = min(c["footprint"] for *_, c in found)
    heights = [(g, z, i) for g, z, i, c in found if z != 0.0]
    if heights:
        spread = max(abs(i.loss_fraction - next(j for gg, j in level if gg == g).loss_fraction)
                     for g, z, i in heights)
        height_text = (f"Moving the wire 30 mm above or below the leading-edge line changes the "
                       f"share of thrust lost by at most {spread:.1%} of thrust; ")
        up = [(g, i) for g, z, i in heights if z > 0]
        height_text += ("the main effect of height is on lift, not drag. " if up else "")
    else:
        height_text = ""
    wire_re = v * 2 * EMITTER_RADIUS_M / laminar.NU
    xs = laminar.XFOIL_SEPARATION
    clean = {r["alpha"]: laminar.analyse(r["wall"], chord)["upper"].x_end
             for r in runs if r["tag"] == "main" and r["ion"] is None and "wall" in r}
    check = ", ".join(f"{clean[a]:.2f} against {xs[a]:.2f} at {a} degrees" for a in xs if a in clean)
    return [
        "## Reducing the disturbance",
        "Two questions: which layout adds the least drag and changes the flow over the wing "
        "least, and does the wing's smooth (laminar) flow survive the discharge. Model output "
        "unless marked otherwise.",
        "### Layout",
        "Each row is one layout near the top of its voltage range. Wire height is above (+) or "
        "below (-) the leading-edge line. The last column is the rise in peak air speed over "
        "the upper surface, a direct measure of how much the ion wind changes the flow there.",
        _table(["Section", "Gap (mm)", "Wire height (mm)", "kV", "Ion thrust (N/m)",
                "Discharge power (W/m)",
                "Extra wing drag (N/m)", "Share of thrust lost", "Lift gain at fixed angle",
                "Peak speed rise"], rows),
        f"- **Gap is the lever.** The share of thrust lost falls from {worst.loss_fraction:.1%} "
        f"at {worst_g * 1000:.0f} mm to {best.loss_fraction:.1%} at {best_g * 1000:.0f} mm: a wire "
        "further ahead spreads the same thrust over a deeper layer of air, so the wing sees a "
        "smaller speed-up. The cost is voltage, since the same thrust needs more of it at a "
        "wider gap, and a longer, draggier wire support that is not modelled here. The rows "
        "beyond 150 mm need 150 kV or more and are there to show the trend.\n"
        f"- **Wire height.** {height_text}Thrust is best with the wire level with the leading "
        "edge (see Where the wire should sit), so there is no reason to move it.\n"
        "- **For a given layout, the disturbance scales with thrust.** The share lost barely "
        "changes with voltage, so running at lower thrust lowers the extra drag and the speed-up "
        "in proportion. There is no voltage at which the wing is disturbed less per unit of "
        "thrust.\n"
        "- **Not explored:** limiting the conducting skin to the nose, and other wing sections. "
        "The field solver treats the whole skin as one grounded conductor and has no insulating "
        "surfaces, and the wing section belongs to the main airframe design.",
        "### Smooth flow",
        "The boundary layer on each surface was marched from the stagnation point with a "
        "standard laminar method (Thwaites, with the e^N method for the growth of instability "
        "waves), driven by the simulated surface pressure and the ion force next to the skin. "
        "On this section at this Reynolds number the upper surface does not reach natural "
        "transition: the laminar layer separates near 40 % chord and goes turbulent in a "
        "separation bubble. The table gives where attached laminar flow ends on the upper "
        "surface and how far instability waves have grown (N; natural transition needs about 9), "
        "discharge off / on, averaged over the 3 and 4 degree runs. The lower surface stays "
        "laminar to the trailing edge in every case.",
        _table(["Section", "Gap (mm)", "Wire height (mm)", "kV",
                "Chord holding 90 % of near-skin ion force",
                "Upper laminar flow ends at (chord), off / on", "Upper N by then, off / on",
                "Lower N at trailing edge, off / on"], lam_rows),
        f"- **The steady effect is negligible.** The ion wind moves the end of attached laminar "
        f"flow by at most {shift:.3f} of chord, and N stays at or below {n_max:.1f}, far short of "
        "9. The ion wind does not push the laminar layer towards transition, and does not "
        "usefully delay separation either.\n"
        f"- **Where the discharge touches the skin.** 90 % of the ion force next to the skin "
        f"falls within the first {near:.0%} of chord at the narrowest gap in the table and the "
        f"first {reach:.0%} at the widest. A wider gap spreads the discharge over more of the "
        "wing, including more of the laminar region. In this steady model that force is too "
        "weak to matter, but it is the one way in which a wider gap exposes more smooth flow "
        "to the discharge.\n"
        f"- **The wire's wake.** At {v:.1f} m/s the 40 micrometre wire has a Reynolds number of "
        f"about {wire_re:.0f}, below the 40 to 50 at which a cylinder starts shedding vortices, so "
        "its wake should be steady. A thicker wire or a rough standoff would not be.\n"
        f"- **Method check:** on the clean wing the march puts laminar separation at {check} "
        "(this model against XFOIL), and it reproduces the textbook flat-plate transition "
        "Reynolds number of about 2.8 million.",
        *_sd7037_text(runs, other, found, chord, d),
        "What this cannot answer is whether unsteadiness in the discharge itself trips the flow. "
        "A real positive corona is not perfectly steady (current pulses, streamers near "
        "breakdown, wire vibration), and none of that is in a steady model. Published "
        "experiments point both ways:\n"
        "- Ketcham and Velkoff (Ohio State, 1967) hung positive corona wires above a flat plate, "
        "outside the boundary layer, and reported transition moved downstream by about 45 mm at "
        "53 m/s, with no effect at a lower speed. This is the closest published case to a wire "
        "ahead of a wing. The figures were read from a poor scan and should be checked before "
        "being quoted.\n"
        "- Kurz and others (TU Darmstadt and ONERA, 2013) delayed transition on an airfoil by up "
        "to 35 % of chord at 7 m/s with a steady surface plasma actuator, and moved it forward "
        "when they forced the boundary layer at its own instability frequency.\n"
        "- Joussot and others (Orleans, 2013) found on a flat plate at 20 m/s that the same "
        "actuator promoted transition when placed far upstream and delayed it when placed close "
        "to the natural transition point, and that too much excitation promoted it.\n"
        "The last two used surface actuators driven by alternating voltage, not a DC wire ahead "
        "of the wing, so they show the mechanisms, not this design's outcome. Taken together: a "
        "steady discharge is more likely neutral or mildly helpful than harmful, and an unsteady "
        "one is the risk. That is an assumption drawn from the literature, not a model result, "
        "and only a wind-tunnel or bench test with a hot wire or a microphone on the skin will "
        "settle it. Design choices that lower the risk: run well below the arcing margin, where "
        "the corona is steadier; use a smooth, well-tensioned wire; and keep standoffs thin and "
        "few."]


def _curve(runs, max_v=math.inf):
    return [(r.voltage_v, r.net_thrust_n_per_m, r.power_w_per_m)
            for r in runs if r.voltage_v <= max_v * 1.0001]


def _best(cruises: dict):
    """Gap whose cruise closes with the longest endurance, else the smallest shortfall."""
    closing = {g: c for g, c in cruises.items() if c.closes}
    if closing:
        return max(closing, key=lambda g: closing[g].endurance_min)
    return min(cruises, key=lambda g: cruises[g].shortfall_n)


def wing_study(outdir, d: Design, h: float = 0.006, margin_m: float = 0.9) -> dict:
    """Wing-as-collector study: validation, position sweep, cruise closure, rear stage."""
    for g in WING_GAPS:   # leading edge and wire must both sit on grid nodes
        if abs(g / h - round(g / h)) > 1e-6:
            raise ValueError(f"gap {g * 1000:g} mm is not a multiple of the {h * 1000:g} mm "
                             "grid spacing; the electrode gap would be off by part of a cell")
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    base = dataclasses.replace(d, ion_module=False)
    span = exposed_span_m(base)
    validation = _validation()
    attempted = []

    def run(*args, **kw):
        r = simulate_wing(base, *args, margin_m=margin_m, **kw)
        attempted.append(r)
        return r

    # Motorless aircraft with a mid-sized converter sets the cruise speed.
    ref_mass = mass_breakdown(base, ion_mass_kg=ion_system_mass(base, 250.0)[0],
                              motor_esc_kg=0.0)["total"]
    v = 1.3 * stall_speed_ms(base, ref_mass)

    # 1. where should the wire sit? Each gap at its own highest allowed voltage.
    position = [r for r in (run(g, z, max_voltage(g), v, h)
                            for g in WING_GAPS for z in WING_HEIGHTS) if r.usable]
    best_z = {g: max((r for r in position if r.gap_m == g),
                     key=lambda r: r.net_thrust_n_per_m).z_m
              for g in WING_GAPS if any(r.gap_m == g for r in position)}

    # 2. thrust against voltage up to the arcing margin, and whether cruise closes
    curves, cruises, capped = {}, {}, {}
    for g, z in best_z.items():
        volts = list(np.arange(VOLTAGE_START, max_voltage(g) - 1.0, VOLTAGE_STEP))
        volts.append(max_voltage(g))
        curves[g] = [r for r in (run(g, z, float(u), v, h) for u in volts) if r.usable]
        if curves[g]:
            cruises[g] = ion_cruise(base, _curve(curves[g]), v)
            if _curve(curves[g], PRACTICAL_MAX_V):
                capped[g] = ion_cruise(base, _curve(curves[g], PRACTICAL_MAX_V), v)
    if not cruises:
        raise RuntimeError("no wing-thruster run was usable; nothing to report")
    gap, gap_capped = _best(cruises), _best(capped)
    cruise, cruise_capped = cruises[gap], capped[gap_capped]

    # 2b. the same closure with the ion wind's extra wing drag taken off the thrust
    wind_runs = ion_wind.load_runs()
    wind_rows = ion_wind.table(wind_runs)
    wind = {g: ion_cruise(base, ion_wind.with_ion_wind(_curve(curves[g]), g, wind_rows), v)
            for g in cruises}
    wind_capped = {g: ion_cruise(base, ion_wind.with_ion_wind(
        _curve(curves[g], PRACTICAL_MAX_V), g, wind_rows), v) for g in capped}
    gap_wind, gap_wind_capped = _best(wind), _best(wind_capped)
    cruise_wind, cruise_wind_capped = wind[gap_wind], wind_capped[gap_wind_capped]
    top = curves[gap][-1]
    # operating point: the first simulated voltage at or above the closing voltage
    op = next((r for r in curves[gap] if cruise.closes and r.voltage_v >= cruise.voltage_v), top)
    top_mass = mass_breakdown(base, ion_mass_kg=ion_system_mass(base, top.power_w_per_m * span)[0],
                              motor_esc_kg=0.0)["total"]
    climb = (top.net_thrust_n_per_m * span - level_drag_n(base, top_mass, v)) * v / (top_mass * G)

    # 3. does a second stage behind the trailing edge help?
    rear = [(s, r) for s, r in ((s, run(gap, best_z[gap], op.voltage_v, v, h, rear=(s, gap)))
                                for s in REAR_OFFSETS) if r.usable]
    rear_cruise = [(s, r, ion_cruise(base, _curve([r]), v, r.extra_mass_kg_per_m))
                   for s, r in rear]

    # 4. would a lighter aircraft close within the practical voltage limit?
    variants = {
        "150 Wh battery": dataclasses.replace(base, battery_wh=150.0),
        "200 g payload": dataclasses.replace(base, payload_mass_kg=0.2),
        "Both": dataclasses.replace(base, battery_wh=150.0, payload_mass_kg=0.2),
    }
    variants = {name: ion_cruise(dv, _curve(curves[gap_capped], PRACTICAL_MAX_V), v)
                for name, dv in variants.items()}

    # 5. how much do grid and box size move the answer?
    point = (op.gap_m, op.z_m, op.voltage_v, v)
    small = 0.3   # grid check on a small box, where a finer grid is affordable
    at_h = simulate_wing(base, *point, h, margin_m=small)
    fine = simulate_wing(base, *point, h / 2, margin_m=small)
    big = simulate_wing(base, *point, h, margin_m=1.45 * margin_m)
    sensitivity = {
        "grid_pct": 100 * (fine.net_thrust_n_per_m / at_h.net_thrust_n_per_m - 1),
        "box_pct": 100 * (big.net_thrust_n_per_m / op.net_thrust_n_per_m - 1),
        "regime_pct": 100 * (validation["coax_wing_regime_ratio"] - 1),
    }
    spare_pct = 100 * (top.net_thrust_n_per_m * span / level_drag_n(base, top_mass, v) - 1)
    doubt = abs(sensitivity["grid_pct"]) + abs(sensitivity["box_pct"]) + abs(sensitivity["regime_pct"])

    runs = position + [r for rs in curves.values() for r in rs] + [r for _, r in rear]
    dropped = len(attempted) - len(runs)
    _field_plot(out / "wing_field.png", base, op)
    _sweep_plot(out / "wing_sweep.png", curves, level_drag_n(base, cruise.mass_kg, v) / span, v)

    prop = performance(base)

    def short(c):
        return ("no, converter too heavy to fly at this speed" if c.too_heavy
                else f"no, short by {c.shortfall_n:.2f} N")

    def holds(c):
        return (f"yes, about {c.endurance_min:.0f} min at {c.input_power_w:.0f} W" if c.closes
                else short(c))

    def n_per_kw(r):
        return f"{r.net_thrust_n_per_m / r.input_power_w_per_m * 1000:.1f}"

    pos_rows = [(f"{r.gap_m * 1000:.0f}", f"{r.z_m * 1000:+.0f}", f"{r.voltage_v / 1e3:.0f}",
                 f"{r.net_thrust_n_per_m:.3f}", f"{r.input_power_w_per_m:.0f}", n_per_kw(r),
                 f"{r.lift_n_per_m:+.3f}", f"{r.collected_fraction:.0%}") for r in position]

    def cruise_row(label, c):
        if c.closes:
            return (label, "yes", f"{c.voltage_v / 1e3:.0f}", f"{c.input_power_w:.0f}",
                    f"{c.converter_kg * 1000:.0f}", f"{c.mass_kg:.2f}", f"{c.endurance_min:.0f}")
        return (label, short(c), "-", "-", "-", f"{c.mass_kg:.2f}", "-")

    prop_row = ("Propeller aircraft (baseline)", "yes", "-", f"{prop.cruise_power_w:.0f}", "-",
                f"{prop.mass_kg:.2f}", f"{prop.endurance_min:.0f}")
    cruise_rows = [cruise_row(f"{g * 1000:.0f} mm gap", c) for g, c in cruises.items()] + [prop_row]
    capped_rows = [cruise_row(f"{g * 1000:.0f} mm gap", c) for g, c in capped.items()] + [prop_row]
    op_cruise = ion_cruise(base, _curve([op]), v)
    rear_rows = [("Leading edge only", f"{op.net_thrust_n_per_m:.3f}",
                  f"{op.input_power_w_per_m:.0f}", n_per_kw(op), holds(op_cruise))]
    rear_rows += [(f"Plus rear wire {s * 1000:.0f} mm behind trailing edge",
                   f"{r.net_thrust_n_per_m:.3f}", f"{r.input_power_w_per_m:.0f}", n_per_kw(r),
                   holds(c)) for s, r, c in rear_cruise]
    if rear:
        best_s, best_r = max(rear, key=lambda sr: sr[1].thrust_n_per_m)
        gross_gain = best_r.thrust_n_per_m - op.thrust_n_per_m
        net_gain = best_r.net_thrust_n_per_m - op.net_thrust_n_per_m
        rear_text = (
            "With the wing grounded, part of the rear wire's ion current flows forward onto "
            "the trailing edge and pushes the wrong way; the closer the wire, the worse it is. "
            f"The best case ({best_s * 1000:.0f} mm behind the trailing edge) changes "
            f"electrostatic thrust by {gross_gain:+.3f} N/m, and its bare collector rod adds "
            f"{best_r.thrust_n_per_m - best_r.net_thrust_n_per_m:.2f} N/m of drag, so the net "
            f"change is {net_gain:+.3f} N/m. "
            + ("Even a well-streamlined collector, at about a tenth of that drag, would cost "
               "about as much as the stage gains. " if gross_gain > 0 else
               "It loses thrust even before the collector's drag is counted. ")
            + "A rear stage does not pay in this form; it would need a non-conductive trailing "
            "edge and a collector that is already part of the airframe, which this simulation "
            "does not represent.")
    else:
        rear_text = "No rear-stage layout produced a usable run."
    variant_rows = [(name, f"{c.mass_kg:.2f}",
                     f"{c.converter_kg * 1000:.0f}" if c.closes else "-", holds(c))
                    for name, c in variants.items()]
    variant_rows.append(("Propeller aircraft (baseline)", f"{prop.mass_kg:.2f}", "-",
                         f"yes, about {prop.endurance_min:.0f} min at {prop.cruise_power_w:.0f} W"))

    wind_text, wind_tables = _ion_wind_section(wind_runs, wind_rows, v, span, cruise, cruise_wind,
                                                cruise_capped, cruise_wind_capped, prop)
    wind_cruise_rows = [cruise_row(f"{g * 1000:.0f} mm gap", c) for g, c in wind.items()]
    wind_capped_rows = [cruise_row(f"{g * 1000:.0f} mm gap", c) for g, c in wind_capped.items()]

    verdict = "closes" if cruise.closes else "does not close"
    verdict_capped = "closes" if cruise_capped.closes else "does not close"
    if cruise.closes:
        verdict_text = (
            f"**Ion-only cruise {verdict}** on paper, at high voltage. With the wire "
            f"{gap * 1000:.0f} mm ahead of the leading edge, about {cruise.voltage_v / 1e3:.0f} kV "
            f"gives {cruise.thrust_n:.2f} N, equal to the drag of the {cruise.mass_kg:.2f} kg "
            f"motorless aircraft at {v:.1f} m/s. It draws {cruise.input_power_w:.0f} W through "
            f"an assumed {cruise.converter_kg * 1000:.0f} g converter and lasts about "
            f"{cruise.endurance_min:.0f} minutes, against about {prop.endurance_min:.0f} minutes "
            f"at {prop.cruise_power_w:.0f} W for the propeller aircraft. At the highest voltage "
            f"allowed for that gap ({top.voltage_v / 1e3:.0f} kV) thrust exceeds drag by "
            f"{spare_pct:.0f} %, which "
            + ("is more than" if spare_pct > doubt else "is within")
            + f" the numerical doubt of about {doubt:.0f} % described under Validation, and gives "
            f"a climb rate of {climb:+.2f} m/s.")
    else:
        verdict_text = (
            f"**Ion-only cruise {verdict}** at any voltage under the arcing margin. The best "
            f"layout (wire {gap * 1000:.0f} mm ahead) is short by {cruise.shortfall_n:.2f} N of "
            f"the {cruise.drag_n:.2f} N needed at {v:.1f} m/s.")
    if cruise_capped.closes:
        capped_text = (
            f"**Within 80 kV it {verdict_capped}**: {gap_capped * 1000:.0f} mm gap, about "
            f"{cruise_capped.voltage_v / 1e3:.0f} kV, {cruise_capped.input_power_w:.0f} W, about "
            f"{cruise_capped.endurance_min:.0f} minutes.")
    else:
        capped_text = (
            f"**Within 80 kV it {verdict_capped}**: the best layout ({gap_capped * 1000:.0f} mm "
            f"gap) is short by {cruise_capped.shortfall_n:.2f} N of {cruise_capped.drag_n:.2f} N.")
    capped_text += (" The 80 kV figure is a practical limit chosen here for insulation and "
                    "converter size on a small airframe; it is not a limit of the physics model.")

    report = "\n\n".join([
        "# Wing-integrated ion thruster: 2D field simulation",
        "The emitter wire runs along the span ahead of the leading edge and the wing skin "
        "itself is the grounded collector. Each result is a 2D cross-section through the "
        f"mean-chord NACA {WING_SECTION} section, scaled by the {span:.2f} m of span outside "
        f"the fuselage. Grid spacing {h * 1000:g} mm. Every run reported here converged and "
        "is at or below 90 % of the 1.0 MV/m arcing screen"
        + (f"; {dropped} of {len(attempted)} attempted runs were dropped for failing that."
           if dropped else "; none of the attempted runs had to be dropped."),
        "## Validation",
        "The solver was checked against cases with known answers before use:",
        _table(["Check", "Simulation / exact"], [
            ("Corona current, coaxial wire-in-cylinder, mild case (100 um wire, 20 kV)",
             f"{validation['coax_ratio']:.3f}"),
            ("Corona current, coaxial, in this study's regime (20 um wire, 80 kV)",
             f"{validation['coax_wing_regime_ratio']:.3f}"),
            ("Line charge on a wire facing a flat plate (analytic)",
             f"{validation['plane_ratio']:.3f}"),
        ]),
        "It conserves current: every ion leaving a wire is collected or leaves the box. At "
        f"the operating point, halving the grid spacing changes thrust by "
        f"{abs(sensitivity['grid_pct']):.1f} %, and enlarging the simulation box by 45 % "
        f"changes it by {abs(sensitivity['box_pct']):.1f} % (thrust keeps falling slowly as the "
        "box grows, so the true open-air value is a little lower still). Together with the "
        f"{abs(sensitivity['regime_pct']):.1f} % offset in the second validation row, read "
        f"any margin smaller than about {doubt:.0f} % as borderline; these errors mostly point "
        "the optimistic way.",
        "## Assumptions",
        f"- **Launch:** a boosted launch (bungee or catapult) delivers the aircraft to "
        f"{v:.1f} m/s at height. The motor and propeller are removed.\n"
        "- **Airflow:** the field solution assumes a uniform free stream. The ion wind's effect "
        "on the wing is then added from a separate 2D flow simulation (see Ion wind on the "
        "wing). Tip and other 3D effects, unsteady flow and stall behaviour are not modelled.\n"
        f"- **Electronics:** converter at {CONVERTER_KG_PER_KW} kg/kW (minimum "
        f"{CONVERTER_MIN_KG} kg) and {CONVERTER_EFFICIENCY:.0%} efficient, both unproven at "
        "these voltages.\n"
        "- **Wing:** the whole skin is conductive and grounded; a real build would need a "
        "conductive leading edge and insulation for everything else aboard.\n"
        "- **Arcing:** a single average-field screen of 1.0 MV/m, run at 90 %. Humid air and "
        "a real leading-edge shape could arc sooner.",
        "## Where the wire should sit",
        "Each row is at the highest voltage allowed for that gap. Height is the wire position "
        "above (+) or below (-) the leading edge. The last force column is the vertical ion "
        "force on the air, positive up; the aircraft feels the opposite, and it is small.",
        _table(["Gap (mm)", "Height (mm)", "kV", "Net thrust (N/m)", "Input power (W/m)",
                "N per kW input", "Force on air, up (N/m)", "Ions collected"], pos_rows),
        "## Can it hold cruise?",
        "Up to the arcing margin for each gap:",
        _table(["Layout", "Closes", "kV", "Input power (W)", "Converter (g)",
                "All-up mass (kg)", "Endurance (min)"], cruise_rows),
        verdict_text,
        "Limited to 80 kV:",
        _table(["Layout", "Closes", "kV", "Input power (W)", "Converter (g)",
                "All-up mass (kg)", "Endurance (min)"], capped_rows),
        capped_text,
        "Both tables above leave the ion wind's effect on the wing out. The next section adds it.",
        "## Ion wind on the wing",
        *wind_text[:1], wind_tables["effect"], *wind_text[1:2],
        "Cruise closure with that extra drag included, up to the arcing margin:",
        _table(["Layout", "Closes", "kV", "Input power (W)", "Converter (g)",
                "All-up mass (kg)", "Endurance (min)"], wind_cruise_rows),
        "And limited to 80 kV:",
        _table(["Layout", "Closes", "kV", "Input power (W)", "Converter (g)",
                "All-up mass (kg)", "Endurance (min)"], wind_capped_rows),
        *wind_text[2:3],
        "### How far to trust it",
        wind_tables["checks"], *wind_text[3:],
        *_disturbance_section(wind_runs, base, v),
        "## Trailing stage",
        f"A second wire behind the trailing edge with its own rod collector, at "
        f"{op.voltage_v / 1e3:.0f} kV, compared with the leading-edge stage alone:",
        _table(["Layout", "Net thrust (N/m)", "Input power (W/m)", "N per kW input",
                "Holds cruise"], rear_rows),
        rear_text,
        "## What would make it close",
        "Two levers: more voltage with a wider gap (tables above), or a lighter aircraft. "
        f"The {gap_capped * 1000:.0f} mm leading-edge stage limited to 80 kV, at {v:.1f} m/s:",
        _table(["Change", "All-up mass (kg)", "Converter (g)", "Holds cruise"], variant_rows),
        "## What this does and does not show",
        "It shows how much electrostatic thrust and power a wing-as-collector layout gives, "
        "where the wire belongs, and a first estimate of what the ion wind does to the wing. It "
        "does not show that the aircraft would fly on it: the real converter mass, arcing "
        "margins in humid air, and insulating this voltage on a small airframe all need "
        "bench and wind-tunnel work. Either way the cost is plain: several times the power "
        "and a fraction of the endurance of the propeller.",
    ]) + "\n"
    (out / "wing_ion_report.md").write_text(report)
    return {"cruise_wind": cruise_wind, "cruise_wind_capped": cruise_wind_capped,
            "ion_wind": wind_rows,
            "validation": validation, "runs": runs, "cruise": cruise,
            "cruise_capped": cruise_capped, "gap_m": gap, "gap_capped_m": gap_capped,
            "speed_ms": v, "rear": rear, "rear_cruise": rear_cruise, "variants": variants,
            "sensitivity": sensitivity, "climb_ms": climb, "best_z": best_z,
            "dropped": dropped}


def main(outdir="out", d: Design | None = None, include_wing: bool = True) -> None:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    d = d or Design()
    no_ion = dataclasses.replace(d, ion_module=False)

    clean = performance(no_ion)
    v = clean.cruise_ms
    results = [optimise(d.ion_span_m, v, obj) for obj in ("thrust_per_power", "net_thrust_per_kg")]
    fitted = optimise(d.ion_span_m, v, "net_thrust_per_kg", stages=d.ion_stages)
    if d.ion_module:
        ion_mass = fitted.result.mass_kg + ION_MOUNT_KG
        loaded = performance(d, ion_mass_kg=ion_mass, ion_drag_n=fitted.result.drag_n)
    else:
        ion_mass, loaded = 0.0, None

    (out / "sizing.md").write_text(
        _sizing_report(d, clean, loaded, fitted.result, ion_mass, prop_report(no_ion, clean)))
    (out / "ead_report.md").write_text(_ead_report(d, v, results, fitted))
    _plots(out, d, v)
    (out / "drag_report.md").write_text(drag_report.report(no_ion))
    drag_report.plot(out / "drag_breakdown.png", no_ion)

    full = build_airframe(d, fitted.geometry if d.ion_module else None)
    export_step(full, str(out / "airframe.step"))
    export_step(build_airframe(no_ion, None), str(out / "airframe_no_ion.step"))
    three_view(full, d, str(out / "three_view.svg"), mass_kg=(loaded or clean).mass_kg)
    if include_wing:
        wing_study(out, d)


if __name__ == "__main__":
    main()
    print("Wrote outputs to out/")
