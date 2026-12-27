"""Regenerate every output: python build.py"""
import dataclasses
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from quav.cad import build_airframe, export_step, tail_panel_dims
from quav.design import Design
from quav.drawing import three_view
from quav.ead import (CONVERTER_KG_PER_KW, SPARKOVER_FIELD, EadGeometry, ead_performance,
                      onset_voltage)
from quav.ead_search import BOUNDS, PUBLISHED, optimise, pareto
from quav.prop import prop_report, shaft_power_w
from quav.sizing import PROP_EFFICIENCY, mass_breakdown, performance

ION_MOUNT_KG = 0.10  # pylons, wiring and insulation, on top of electrodes and converter
MIT = {"geometry": EadGeometry(0.05, 1e-4, 0.1, 6.0, 4), "voltage_v": 40e3, "v_ms": 4.8,
       "thrust_n": 3.2, "n_per_kw": 5.0}


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _sizing_report(d, clean, loaded, ion, ion_mass, prop_clean) -> str:
    masses_c = mass_breakdown(d, 0.0)
    masses_l = mass_breakdown(d, ion_mass)
    tail = tail_panel_dims(d)
    prop_w_for_ion_thrust = shaft_power_w(d.prop_dia_m, max(ion.net_thrust_n, 1e-9),
                                          clean.cruise_ms)
    perf_rows = [
        ("All-up mass (kg)", f"{clean.mass_kg:.2f}", f"{loaded.mass_kg:.2f}"),
        ("Stall speed (m/s)", f"{clean.stall_ms:.1f}", f"{loaded.stall_ms:.1f}"),
        ("Cruise speed (m/s)", f"{clean.cruise_ms:.1f}", f"{loaded.cruise_ms:.1f}"),
        ("Cruise drag (N)", f"{clean.cruise_drag_n:.2f}", f"{loaded.cruise_drag_n:.2f}"),
        ("Cruise propulsion power (W)", f"{clean.cruise_power_w:.0f}", f"{loaded.cruise_power_w:.0f}"),
        ("Endurance (min)", f"{clean.endurance_min:.0f}", f"{loaded.endurance_min:.0f}"),
        ("Full-power climb (m/s)", f"{clean.climb_ms:.1f}", f"{loaded.climb_ms:.1f}"),
        ("Best glide ratio", f"{clean.best_ld:.1f}", f"{clean.best_ld:.1f} (wing only)"),
    ]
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
            ("Fuselage length / diameter", f"{d.fuselage_len_m * 1000:.0f} / {d.fuselage_dia_m * 1000:.0f} mm"),
            ("V-tail", f"{tail['area_m2']:.3f} m2 total, {tail['dihedral_deg']:.0f} deg from horizontal"),
            ("Propeller", f"{d.prop_dia_m * 1000:.0f} mm folding tractor, 2 blades"),
            ("Payload allowance", f"{d.payload_mass_kg} kg, {d.payload_power_w:g} W, empty bay "
             + " x ".join(f"{v:g}" for v in d.payload_bay_mm) + " mm"),
        ]),
        "## Mass (kg)",
        _table(["Item", "Without ion module", "With ion module"],
               [(k, f"{masses_c[k]:.2f}", f"{masses_l[k]:.2f}") for k in masses_c]),
        "## Performance",
        "\"With ion module\" means the module is fitted but switched off: the aircraft carries "
        "its weight and drag and flies on the propeller.",
        _table(["Quantity", "Without ion module", "With ion module"], perf_rows),
        "## Propeller and noise",
        "Noise figures are for the propeller only, at 100 m, from an empirical formula "
        "extrapolated well below the engine sizes it was fitted to. Treat them as +/-10 dB "
        "and use them to compare designs, not as predictions. For scale, a quiet rural "
        "night is roughly 30 dBA.",
        _table(["Quantity", "Cruise", "Full-power climb"], [
            ("Propeller speed (rpm)", f"{prop_clean['cruise_rpm']:.0f}", f"{prop_clean['climb_rpm']:.0f}"),
            ("Tip Mach number", f"{prop_clean['cruise_tip_mach']:.2f}", f"{prop_clean['climb_tip_mach']:.2f}"),
            ("Estimated level at 100 m (dBA)", f"{prop_clean['cruise_dba_100m']:.0f}",
             f"{prop_clean['climb_dba_100m']:.0f}"),
        ]),
        "The motor can also be stopped and the propeller folded for a silent glide: from 100 m "
        f"height the aircraft glides roughly {clean.best_ld * 0.1:.1f} km in still air.",
        "## Ion module switched on at cruise",
        _table(["Quantity", "Value"], [
            ("Net ion thrust (thrust minus its own drag)", f"{ion.net_thrust_n:.2f} N"),
            ("Share of cruise drag it covers", f"{100 * ion.net_thrust_n / loaded.cruise_drag_n:.0f} %"),
            ("Electrical power it draws", f"{ion.power_w:.0f} W"),
            ("Propeller power for the same thrust", f"{prop_w_for_ion_thrust / 1.0:.0f} W shaft"),
            ("Module mass incl. converter and mounting", f"{ion_mass:.2f} kg"),
        ]),
        f"On this aircraft the propeller delivers thrust for roughly "
        f"{ion.power_w / max(prop_w_for_ion_thrust, 1e-9):.0f} times less power than the ion "
        "module. The module is on the aircraft as an experiment, not as propulsion.",
    ]) + "\n"


def _ead_report(d, v, results, chosen, chosen_result, mit) -> str:
    rows = []
    for s in results:
        r, g = s.result, s.geometry
        rows.append((s.objective.replace("_", " "), f"{g.gap_m * 1000:.0f}",
                     f"{g.emitter_radius_m * 1e6:.0f}", g.stages, f"{s.voltage_v / 1e3:.0f}",
                     f"{r.thrust_n:.2f}", f"{r.net_thrust_n:.2f}", f"{r.power_w:.0f}",
                     f"{r.mass_kg:.2f}", f"{r.thrust_per_power_n_per_kw:.1f}",
                     ", ".join(s.active_bounds) or "none"))
    area = chosen.span_m * (chosen.gap_m + 0.03) * chosen.stages
    return "\n\n".join([
        "# Ion-thrust (EAD) model and search",
        "## What the model is",
        "A one-dimensional corona-discharge model: Peek's law for the voltage at which the "
        "wire starts to ionise air, Townsend's law for current, and thrust equal to current "
        "times gap divided by ion mobility. Thrust per unit power at rest is 1 / (mobility x "
        "field), and falls further in flight because the airflow adds to the ion current. "
        f"Mass counts electrodes plus converter mass at {CONVERTER_KG_PER_KW} kg per kW. "
        f"Designs whose average field exceeds {SPARKOVER_FIELD / 1e6:.1f} MV/m are rejected as "
        "likely to arc. It ignores electrode shape, humidity, altitude and detailed "
        "stage-to-stage interaction.",
        "## Check against the MIT 2018 flight",
        _table(["Quantity", "Model", "Published (approx.)"], [
            ("Thrust (N)", f"{mit.thrust_n:.1f}", MIT["thrust_n"]),
            ("Thrust per power (N/kW)", f"{mit.thrust_per_power_n_per_kw:.1f}", MIT["n_per_kw"]),
        ]),
        "The electrode layout of the MIT aircraft is approximated (24 m of emitter/collector "
        "pairs at a 50 mm gap, 40 kV), so this shows the model is in the right range, not "
        "that it is calibrated.",
        f"## Search results for a {d.ion_span_m} m module at {v:.1f} m/s",
        _table(["Objective", "Gap (mm)", "Wire radius (um)", "Stages", "kV", "Thrust (N)",
                "Net thrust (N)", "Power (W)", "Mass (kg)", "N/kW", "At a search bound"], rows),
        "Search ranges: gap " + " to ".join(f"{b * 1000:.0f}" for b in BOUNDS["gap_m"])
        + " mm, wire radius " + " to ".join(f"{b * 1e6:.0f}" for b in BOUNDS["emitter_radius_m"])
        + " um, voltage " + " to ".join(f"{b / 1e3:.0f}" for b in BOUNDS["voltage_v"])
        + " kV, stages " + " to ".join(str(b) for b in BOUNDS["stages"]) + ".",
        "## What the search found",
        "Every result sits against at least one search bound. In this model there is no hidden "
        "sweet spot: a wider gap, a thinner wire and a higher voltage are always better until "
        "something outside the model stops you (the space available under the wing, wire "
        "strength, arcing, and converter mass at high voltage). So the search did not produce "
        "a breakthrough; it shows that the simple physics is monotonic and that real gains "
        "have to come from things this model does not contain.",
        "Results that beat the published figure of "
        f"{PUBLISHED['thrust_per_power_n_per_kw']} N/kW do so by running at a lower field, "
        "which is expected from the formula and comes with lower thrust for the size. "
        + " ".join(f"{s.objective.replace('_', ' ')}: {s.note}" for s in results),
        "## Module fitted to the aircraft",
        _table(["Quantity", "Value"], [
            ("Gap / stages / voltage", f"{chosen.gap_m * 1000:.0f} mm / {chosen.stages} / "
             f"{results[-1].voltage_v / 1e3:.0f} kV"),
            ("Corona onset voltage", f"{onset_voltage(chosen) / 1e3:.1f} kV"),
            ("Thrust / net thrust", f"{chosen_result.thrust_n:.2f} / {chosen_result.net_thrust_n:.2f} N"),
            ("Power", f"{chosen_result.power_w:.0f} W"),
            ("Thrust per plan area", f"{chosen_result.thrust_n / area:.1f} N/m2 "
             f"(published bench values are around {PUBLISHED['thrust_density_n_per_m2']:g})"),
            ("Electrode and converter mass", f"{chosen_result.mass_kg:.2f} kg"),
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
    ax.set_xlabel("Electrical power (W)")
    ax.set_ylabel("Net thrust (N)")
    ax.set_title(f"Best trade-offs, {d.ion_span_m} m module at {v:.1f} m/s")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "ead_pareto.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    volts = np.linspace(5e3, 80e3, 200)
    for gap in (0.04, 0.06, 0.08, 0.11):
        geo = EadGeometry(gap, 2e-5, 0.1, d.ion_span_m, d.ion_stages)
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


def main(outdir="out", d: Design | None = None) -> None:
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    d = d or Design()

    clean = performance(d)
    v = clean.cruise_ms
    results = [optimise(d.ion_span_m, v, obj) for obj in ("thrust_per_power", "net_thrust_per_kg")]
    chosen = dataclasses.replace(results[-1].geometry, stages=d.ion_stages)
    chosen_result = ead_performance(chosen, results[-1].voltage_v, v)
    ion_mass = chosen_result.mass_kg + ION_MOUNT_KG
    loaded = performance(d, ion_mass_kg=ion_mass, ion_drag_n=chosen_result.drag_n)
    mit = ead_performance(MIT["geometry"], MIT["voltage_v"], MIT["v_ms"])

    (out / "sizing.md").write_text(
        _sizing_report(d, clean, loaded, chosen_result, ion_mass, prop_report(d, clean)))
    (out / "ead_report.md").write_text(_ead_report(d, v, results, chosen, chosen_result, mit))
    _plots(out, d, v)

    full = build_airframe(d, chosen)
    export_step(full, str(out / "airframe.step"))
    export_step(build_airframe(dataclasses.replace(d, ion_module=False), None),
                str(out / "airframe_no_ion.step"))
    three_view(full, d, str(out / "three_view.svg"), mass_kg=loaded.mass_kg)


if __name__ == "__main__":
    main()
    print("Wrote outputs to out/")
