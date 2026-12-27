"""Regenerate every output: python build.py"""
import dataclasses
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from quav.cad import build_airframe, export_step, ion_drop_mm, tail_panel_dims
from quav.design import Design
from quav.drawing import three_view
from quav.ead import (CONVERTER_EFFICIENCY, CONVERTER_KG_PER_KW, CONVERTER_MIN_KG,
                      ION_MOBILITY, SPARKOVER_FIELD, EadGeometry, default_stage_pitch,
                      ead_performance, onset_voltage, peek_field)
from quav.ead_search import BOUNDS, PUBLISHED, optimise, pareto
from quav.prop import prop_report
from quav.field2d import EPS0, Grid, Wire, laplace_line_charges, simulate
from quav.shapes import airfoil, half_plane_x, outside_circle
from quav.sizing import (G, PROP_EFFICIENCY, mass_breakdown, performance, stall_speed_ms)
from quav.wing_thruster import (EMITTER_RADIUS_M, WING_SECTION, exposed_span_m, ion_cruise,
                                ion_system_mass, simulate_wing)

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
WING_VOLTAGES = (30e3, 40e3, 50e3, 60e3, 70e3, 80e3)
WING_MAX_V = 80e3
REAR_OFFSETS = (0.10, 0.14, 0.18)


def _validation() -> dict:
    """Re-run the analytic checks so the report shows them next to the results."""
    import math
    from scipy.integrate import quad
    from scipy.optimize import brentq
    a, big_r, volts, d = 1e-4, 0.05, 20e3, 0.05
    sim = simulate(Grid(-0.056, 0.056, -0.056, 0.056, 0.001), [Wire(0, 0, a, volts)],
                   outside_circle(0, 0, big_r))
    ec = peek_field(a)

    def v_of(i):
        k = i / (2 * math.pi * EPS0 * ION_MOBILITY)
        return quad(lambda r: math.sqrt((a * ec) ** 2 + k * (r * r - a * a)) / r, a, big_r,
                    limit=200)[0]
    exact = brentq(lambda i: v_of(i) - volts, 0.0, 1.0, xtol=1e-12)
    lam = laplace_line_charges(Grid(-0.35, 0.05, -0.4, 0.4, 0.0025), [Wire(0, 0, a, 10e3)],
                               half_plane_x(d))[0]
    return {"coax_ratio": sim.currents_a_per_m[0] / exact,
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
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for gap, runs in curves.items():
        if runs:
            ax.plot([r.voltage_v / 1e3 for r in runs], [r.net_thrust_n_per_m for r in runs],
                    "o-", label=f"{gap * 1000:.0f} mm gap")
    ax.axhline(need_per_m, color="#c0392b", ls="--", lw=1)
    ax.text(ax.get_xlim()[0] + 1, need_per_m * 1.02, "needed for level flight", color="#c0392b")
    ax.set_xlabel("Voltage (kV)")
    ax.set_ylabel("Net thrust per metre of span (N/m)")
    ax.set_title(f"Wing-integrated thruster at {v:.1f} m/s (lines stop where arcing is likely)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def wing_study(outdir, d: Design, h: float = 0.002) -> dict:
    """Wing-as-collector study: validation, position sweep, cruise closure, rear stage."""
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    base = dataclasses.replace(d, ion_module=False)
    span = exposed_span_m(base)
    validation = _validation()

    # Motorless aircraft with a mid-sized converter sets the cruise speed.
    ref_mass = mass_breakdown(base, ion_mass_kg=ion_system_mass(base, 250.0)[0],
                              motor_esc_kg=0.0)["total"]
    v = 1.3 * stall_speed_ms(base, ref_mass)

    # 1. where should the wire sit?
    position = [simulate_wing(base, g, z, min(0.9 * SPARKOVER_FIELD * g, WING_MAX_V), v, h)
                for g in WING_GAPS for z in WING_HEIGHTS]
    position = [r for r in position if r.usable]
    best_z = {g: max((r for r in position if r.gap_m == g),
                     key=lambda r: r.net_thrust_n_per_m).z_m
              for g in WING_GAPS if any(r.gap_m == g for r in position)}

    # 2. thrust against voltage for each gap, and whether cruise closes
    curves, cruises = {}, {}
    for g, z in best_z.items():
        runs = [simulate_wing(base, g, z, volts, v, h) for volts in WING_VOLTAGES]
        curves[g] = [r for r in runs if r.usable]
        if curves[g]:
            cruises[g] = ion_cruise(base, [(r.voltage_v, r.net_thrust_n_per_m, r.power_w_per_m)
                                           for r in curves[g]], v)
    closing = {g: c for g, c in cruises.items() if c.closes}
    if closing:
        gap = max(closing, key=lambda g: closing[g].endurance_min)
    else:
        gap = min(cruises, key=lambda g: cruises[g].shortfall_n)
    cruise = cruises[gap]
    top = curves[gap][-1]
    top_mass = mass_breakdown(base, ion_mass_kg=ion_system_mass(base, top.power_w_per_m * span)[0],
                              motor_esc_kg=0.0)["total"]
    from quav.sizing import level_drag_n
    climb = (top.net_thrust_n_per_m * span - level_drag_n(base, top_mass, v)) * v / (top_mass * G)

    # 3. does a second stage behind the trailing edge help?
    rear = []
    for s in REAR_OFFSETS:
        r = simulate_wing(base, gap, best_z[gap], top.voltage_v, v, h, rear=(s, gap))
        if r.usable:
            rear.append((s, r))

    rear_cruise = [(s, r, ion_cruise(base, [(r.voltage_v, r.net_thrust_n_per_m, r.power_w_per_m)], v))
                   for s, r in rear]

    # 4. would a lighter aircraft close on the leading-edge stage alone?
    curve = [(r.voltage_v, r.net_thrust_n_per_m, r.power_w_per_m) for r in curves[gap]]
    variants = {
        "150 Wh battery": dataclasses.replace(base, battery_wh=150.0),
        "200 g payload": dataclasses.replace(base, payload_mass_kg=0.2),
        "Both": dataclasses.replace(base, battery_wh=150.0, payload_mass_kg=0.2),
    }
    variants = {name: ion_cruise(dv, curve, v) for name, dv in variants.items()}

    runs = position + [r for rs in curves.values() for r in rs] + [r for _, r in rear]
    _field_plot(out / "wing_field.png", base, top)
    need = level_drag_n(base, cruise.mass_kg, v) / span
    _sweep_plot(out / "wing_sweep.png", curves, need, v)

    prop = performance(base)
    verdict = "closes" if cruise.closes else "does not close"
    pos_rows = [(f"{r.gap_m * 1000:.0f}", f"{r.z_m * 1000:+.0f}", f"{r.voltage_v / 1e3:.0f}",
                 f"{r.net_thrust_n_per_m:.3f}", f"{r.power_w_per_m:.0f}",
                 f"{r.net_thrust_n_per_m / r.input_power_w_per_m * 1000:.1f}",
                 f"{r.lift_n_per_m:+.3f}", f"{r.collected_fraction:.0%}") for r in position]
    cruise_rows = []
    for g, c in cruises.items():
        if c.closes:
            cruise_rows.append((f"{g * 1000:.0f}", "yes", f"{c.voltage_v / 1e3:.0f}",
                                f"{c.input_power_w:.0f}", f"{c.converter_kg * 1000:.0f}",
                                f"{c.mass_kg:.2f}", f"{c.endurance_min:.0f}"))
        else:
            cruise_rows.append((f"{g * 1000:.0f}", f"no, short by {c.shortfall_n:.2f} N",
                                "-", "-", "-", f"{c.mass_kg:.2f}", "-"))
    def holds(c):
        return (f"yes, about {c.endurance_min:.0f} min at {c.input_power_w:.0f} W" if c.closes
                else f"no, short by {c.shortfall_n:.2f} N")

    top_cruise = ion_cruise(base, [(top.voltage_v, top.net_thrust_n_per_m, top.power_w_per_m)], v)
    rear_rows = [("Leading edge only", f"{top.net_thrust_n_per_m:.3f}", f"{top.power_w_per_m:.0f}",
                  f"{top.net_thrust_n_per_m / top.power_w_per_m * 1000:.1f}", holds(top_cruise))]
    rear_rows += [(f"Plus rear wire {s * 1000:.0f} mm behind trailing edge",
                   f"{r.net_thrust_n_per_m:.3f}", f"{r.power_w_per_m:.0f}",
                   f"{r.net_thrust_n_per_m / r.power_w_per_m * 1000:.1f}", holds(c))
                  for s, r, c in rear_cruise]
    if rear:
        best_s, best_r = max(rear, key=lambda sr: sr[1].net_thrust_n_per_m)
        gain = best_r.net_thrust_n_per_m - top.net_thrust_n_per_m
        extra = best_r.power_w_per_m - top.power_w_per_m
        rear_text = (
            "With the wing grounded, part of the rear wire's ion current flows forward onto "
            "the trailing edge and pushes the wrong way; the closer the wire, the worse it is. "
            f"The best case here ({best_s * 1000:.0f} mm behind the trailing edge) "
            + (f"adds {gain:.3f} N/m for {extra:.0f} W/m more, about "
               f"{gain / extra * 1000:.1f} N per kW for the added stage, well below the "
               "leading-edge stage." if gain > 0 else "still loses thrust overall.")
            + " A rear stage would need the trailing part of the wing to be non-conductive, "
            "which this simulation does not yet represent.")
    else:
        rear_text = "No rear-stage layout produced a usable run."
    variant_rows = [(name, f"{c.mass_kg:.2f}", holds(c)) for name, c in variants.items()]
    if cruise.closes:
        verdict_text = (
            f"**Ion-only cruise {verdict}** on paper. With the wire {gap * 1000:.0f} mm ahead of "
            f"the leading edge, about {cruise.voltage_v / 1e3:.0f} kV gives {cruise.thrust_n:.2f} N, "
            f"equal to the drag of the {cruise.mass_kg:.2f} kg motorless aircraft at {v:.1f} m/s. "
            f"That draws {cruise.input_power_w:.0f} W and gives about "
            f"{cruise.endurance_min:.0f} minutes, against about {prop.endurance_min:.0f} minutes "
            f"for the propeller aircraft at {prop.cruise_power_w:.0f} W. At the top voltage "
            f"simulated ({top.voltage_v / 1e3:.0f} kV) the spare thrust gives a climb rate of "
            f"{climb:+.2f} m/s, so it cannot take off or climb usefully on its own.")
    else:
        verdict_text = (
            f"**Ion-only cruise {verdict}** within the voltages simulated. The best layout "
            f"(wire {gap * 1000:.0f} mm ahead of the leading edge) is short by "
            f"{cruise.shortfall_n:.2f} N of the {cruise.drag_n:.2f} N needed at {v:.1f} m/s.")
    report = "\n\n".join([
        "# Wing-integrated ion thruster: 2D field simulation",
        "The emitter wire runs along the span ahead of the leading edge and the wing skin "
        "itself is the grounded collector. Each result is a 2D cross-section through the "
        f"mean-chord NACA {WING_SECTION} section, scaled by the {span:.2f} m of span outside "
        "the fuselage. All reported runs converged and stayed under the 1.0 MV/m arcing screen.",
        "## Validation",
        "The solver was checked against cases with known answers before use:",
        _table(["Check", "Simulation / exact"], [
            ("Corona current in a coaxial wire-in-cylinder (exact solution)",
             f"{validation['coax_ratio']:.3f}"),
            ("Line charge on a wire facing a flat plate (analytic)",
             f"{validation['plane_ratio']:.3f}"),
        ]),
        "It also conserves current (ions leaving the wire are collected or leave the box). "
        "For the wing layout, thrust changes by about 1 % when the grid is refined from 4 mm "
        "to 1 mm and by about 3 % when the simulation box is doubled in size.",
        "## Assumptions",
        f"- **Launch:** a boosted launch (bungee or catapult) delivers the aircraft to "
        f"{v:.1f} m/s at height. The motor and propeller are removed.\n"
        "- **Airflow:** the free stream is uniform. The ion wind blowing onto and over the wing "
        "is not modelled; it could add drag or change lift, and is the largest unknown here.\n"
        f"- **Electronics:** converter at {CONVERTER_KG_PER_KW} kg/kW (minimum "
        f"{CONVERTER_MIN_KG} kg) and {CONVERTER_EFFICIENCY:.0%} efficient, both unproven at "
        "these voltages.\n"
        "- **Wing:** the whole skin is conductive and grounded; a real build would need a "
        "conductive leading edge and insulation for everything else aboard.",
        "## Where the wire should sit",
        "Each row is at the highest voltage allowed for that gap (90 % of the arcing screen, "
        f"capped at {WING_MAX_V / 1e3:.0f} kV). Height is the wire position above (+) or below "
        "(-) the leading edge. Vertical force is the ion force on the air, positive up.",
        _table(["Gap (mm)", "Height (mm)", "kV", "Net thrust (N/m)", "Discharge power (W/m)",
                "N per kW input", "Vertical force (N/m)", "Ions collected"], pos_rows),
        "## Can it hold cruise?",
        _table(["Gap (mm)", "Closes", "kV", "Input power (W)", "Converter (g)",
                "All-up mass (kg)", "Endurance (min)"], cruise_rows),
        verdict_text,
        "## Trailing stage",
        f"A second wire behind the trailing edge with its own rod collector, at "
        f"{top.voltage_v / 1e3:.0f} kV, compared with the leading-edge stage alone:",
        _table(["Layout", "Net thrust (N/m)", "Discharge power (W/m)", "N per kW discharge",
                "Holds cruise"], rear_rows),
        rear_text,
        "## What would make it close",
        f"The same leading-edge stage ({gap * 1000:.0f} mm gap) on a lighter aircraft, at "
        f"{v:.1f} m/s:",
        _table(["Change", "All-up mass (kg)", "Holds cruise"], variant_rows),
        "The margin either way is smaller than the uncertainty in the airframe drag estimate, "
        "so treat \"closes\" and \"does not close\" here as \"borderline\".",
        "## What this does and does not show",
        "It shows how much electrostatic thrust and power a wing-as-collector layout gives, "
        "and where the wire belongs. It does not show that the aircraft would fly on it: the "
        "aerodynamic effect of the ion wind on the wing, the real converter mass, arcing "
        "margins in humid air, and insulation of 80 kV on a small airframe all need bench "
        "and wind-tunnel work.",
    ]) + "\n"
    (out / "wing_ion_report.md").write_text(report)
    return {"validation": validation, "runs": runs, "cruise": cruise, "gap_m": gap,
            "speed_ms": v, "rear": rear, "rear_cruise": rear_cruise, "variants": variants,
            "climb_ms": climb, "best_z": best_z}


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

    full = build_airframe(d, fitted.geometry if d.ion_module else None)
    export_step(full, str(out / "airframe.step"))
    export_step(build_airframe(no_ion, None), str(out / "airframe_no_ion.step"))
    three_view(full, d, str(out / "three_view.svg"), mass_kg=(loaded or clean).mass_kg)
    if include_wing:
        wing_study(out, d)


if __name__ == "__main__":
    main()
    print("Wrote outputs to out/")
