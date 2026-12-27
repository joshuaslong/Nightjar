"""Drag report: where the drag comes from, what was changed, and before against after."""
import dataclasses
import math

from .design import Design
from .drag import (BASELINE, FILLET_REMAINING, GLIDE_SPEED_FACTOR, PARTS, SLOW_GLIDE_FACTOR,
                   TAPER_LIMIT_DEG, Summary, clean_mass_kg, drag, fuselage_cda, glide_curve,
                   section_cl_max, span_efficiency, steps, summary, wing_strips)
from .geometry import section_data, section_thickness, tail_panel_dims, taper_max_angle_deg
from .sizing import G, MAX_STALL_MS, RHO

UNFOLDED_BLADE_AREA_M2 = 0.015   # two blades of about 250 x 30 mm, stopped broadside; assumed
UNFOLDED_BLADE_CD = 1.0          # flat plate across the flow; assumed


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _pct(new: float, old: float) -> str:
    return f"{100 * (new - old) / old:+.0f} %"


def headline_rows(b: Summary, a: Summary) -> list[tuple]:
    def row(label, fmt, x, y, change=True):
        return (label, fmt.format(x), fmt.format(y), _pct(y, x) if change else f"{y - x:+.1f} dB")
    return [
        row("Drag in level cruise (N)", "{:.2f}", b.cruise.total_n, a.cruise.total_n),
        row("Cruise propulsion power, electrical (W)", "{:.1f}", b.cruise_power_w, a.cruise_power_w),
        row("Powered endurance (min)", "{:.0f}", b.endurance_min, a.endurance_min),
        row("Propeller speed in cruise (rpm)", "{:.0f}", b.prop_rpm, a.prop_rpm),
        row("Propeller noise in cruise at 100 m (dBA)", "{:.1f}", b.prop_dba_100m, a.prop_dba_100m,
            False),
        row("Glide sink rate, propeller folded (m/s)", "{:.2f}", b.glide_sink_ms, a.glide_sink_ms),
        row("Glide time per 200 m of height (min)", "{:.1f}", b.glide_min_per_200m,
            a.glide_min_per_200m),
        row("Best glide ratio", "{:.1f}", b.best_glide_ratio, a.best_glide_ratio),
        row("Slowest glide: sink rate (m/s)", "{:.2f}", b.slow_sink_ms, a.slow_sink_ms),
        row("Slowest glide: time per 200 m (min)", "{:.1f}", b.slow_min_per_200m,
            a.slow_min_per_200m),
    ]


def options(d: Design) -> list[tuple[str, str, str]]:
    """Changes looked at and left out of the design: (what, effect, why not)."""
    base = summary(d)
    mass = base.mass_kg
    v, slow = base.speed_ms, base.slow_speed_ms
    glide = base.glide.total_n
    slow_drag = drag(d, mass, slow, prop_folded=True).total_n

    def sink_change(other: Design) -> str:
        s = summary(other)
        return (f"sink {s.glide_sink_ms:.2f} m/s at {s.speed_ms:.1f} m/s "
                f"({_pct(s.glide_sink_ms, base.glide_sink_ms)}), endurance {s.endurance_min:.0f} min")

    big = dataclasses.replace(d, aspect_ratio=12.0)
    arm = dataclasses.replace(d, tail_arm_m=d.tail_arm_m + 0.15, fuselage_len_m=d.fuselage_len_m + 0.15)
    out = [
        ("Larger wing on the same span (aspect ratio 12, 17 % more area)", sink_change(big),
         "The biggest single gain in glide time, and it lowers stall speed to "
         f"{summary(big).stall_ms:.1f} m/s. Left out because the mass model does not charge for "
         "the extra wing, the aircraft gets slower against wind, and the ion-wing study is built "
         "on the present chord. A decision for the project, not a drag fix."),
        ("More wing taper (0.5 instead of 0.6)", sink_change(dataclasses.replace(d, taper=0.5)),
         "Under 1 %, and it lowers the tip Reynolds number and loads the tip harder, which makes "
         "the stall less gentle."),
        ("Tail 150 mm further aft (smaller tail for the same stability)", sink_change(arm),
         "Under 1 %. A longer boom adds mass and bending that the model does not count."),
        ("Pusher propeller, so the nose stays smooth (laminar over the first 300 mm)",
         f"glide drag {_pct(drag(d, mass, v, prop_folded=True, laminar_nose_m=0.3).total_n, glide)}",
         "A pusher runs in the wake of the pod and wing, which makes a propeller louder. The "
         "tractor keeps clean air into the propeller for a 2 % drag cost."),
        ("Flaperons drooped 3 degrees for the slowest glide",
         f"drag at {slow:.1f} m/s "
         f"{_pct(drag(d, mass, slow, prop_folded=True, wing_variant='flap+3').total_n, slow_drag)}; "
         f"at {v:.1f} m/s "
         f"{_pct(drag(d, mass, v, prop_folded=True, wing_variant='flap+3').total_n, glide)}",
         "Worth having if the wing gets full-span flaperons anyway: it is a setting, not a "
         "shape change. Not counted in the figures above."),
        ("Trip strip at 75 % chord under the wing (stops a laminar whistle)",
         f"glide drag {_pct(drag(d, mass, v, prop_folded=True, wing_variant='tone_trip').total_n, glide)}",
         "A cost, not a saving, but small. Fit it if a test shows a tone; the noise model "
         "assumes there is none."),
    ]
    q = 0.5 * RHO * v * v
    out.append(("Propeller that stops without folding",
                f"about {q * UNFOLDED_BLADE_AREA_M2 * UNFOLDED_BLADE_CD:.1f} N extra, against "
                f"{glide:.2f} N for the whole aircraft",
                "Flat-plate estimate of two stopped blades. It is why the propeller folds; the "
                "folded blades cost about 0.03 N."))
    return out


def report(d: Design, before: Design = BASELINE) -> str:
    b, a = summary(before), summary(d)
    fus_b, fus_a = fuselage_cda(before, b.speed_ms), fuselage_cda(d, a.speed_ms)
    strips = wing_strips(d, a.cruise.cl, a.speed_ms)
    slow_strips = wing_strips(d, a.mass_kg * G / (0.5 * RHO * a.slow_speed_ms**2 * d.wing_area_m2),
                              a.slow_speed_ms)
    tail = tail_panel_dims(d)
    tail_re = a.speed_ms * tail["area_m2"] / (2 * tail["length_mm"] / 1000) / 1.5e-5
    step_rows, prev = [], b
    for label, design in steps(before, d):
        s = summary(design)
        step_rows.append((label, f"{s.cruise.total_n - prev.cruise.total_n:+.3f}",
                          f"{100 * (s.cruise.total_n - prev.cruise.total_n) / b.cruise.total_n:+.1f} %",
                          f"{s.glide_min_per_200m - prev.glide_min_per_200m:+.2f}"))
        prev = s
    part_rows = [(p, f"{b.cruise.parts_n[p]:.3f}", f"{100 * b.cruise.share(p):.0f} %",
                  f"{a.cruise.parts_n[p]:.3f}", f"{100 * a.cruise.share(p):.0f} %")
                 for p in PARTS if p != "Stopped propeller"]
    part_rows.append(("Total", f"{b.cruise.total_n:.3f}", "100 %", f"{a.cruise.total_n:.3f}", "100 %"))
    src = section_data()["source"]
    tip_margin = min(section_cl_max(d.wing_section, s["reynolds"]) - s["cl"] for s in slow_strips)
    return "\n\n".join([
        "# NJ-1 drag: where it comes from and what was changed",
        "Model output, not measurements. Propeller aircraft without ion equipment, "
        f"{a.mass_kg:.2f} kg, sea level. Cruise and the standard glide are both flown at "
        f"{GLIDE_SPEED_FACTOR} times stall speed ({a.speed_ms:.1f} m/s), as in the rest of the "
        f"repository; the slowest glide is at {SLOW_GLIDE_FACTOR} times stall "
        f"({a.slow_speed_ms:.1f} m/s), which leaves little margin and suits calm air only. "
        "\"Before\" is the aircraft that was on main, put through the same build-up.",
        "## Before and after",
        _table(["Quantity", "Before", "After", "Change"], headline_rows(b, a)),
        f"Airframe noise in the glide does not change at the same speed ({a.glide_airframe_db_100m:.0f} dB "
        "at 100 m in the model, which depends only on weight, speed and lift coefficient). "
        f"Slowing to the slowest glide lowers it by "
        f"{a.glide_airframe_db_100m - a.slow_airframe_db_100m:.1f} dB. The gain from this work is "
        "time aloft with the motor off and less propeller power when it is on, not a quieter glide "
        "at a given speed.",
        "The build-up gives the old aircraft "
        f"{b.cruise.total_n:.2f} N in cruise, and the parabolic polar it replaces gave about the "
        "same, so the earlier figures were a fair starting point.",
        "## Where the drag comes from (level cruise)",
        _table(["Source", "Before (N)", "Share", "After (N)", "Share"], part_rows),
        "Two things carry about three quarters of the drag: the wing's skin and pressure drag, "
        "and the drag that comes with making lift. The second is set by weight, span and speed "
        f"(span efficiency {span_efficiency(d):.2f} from lifting-line theory) and nothing done "
        "here reduces it; only more span, less weight or more wing area would.",
        "## What each change buys",
        _table(["Change", "Cruise drag (N)", "Share of old drag", "Glide time per 200 m (min)"],
               step_rows),
        f"- **Wing section.** NACA 4412 to SD7037 ({100 * section_thickness(d.wing_section):.1f} % "
        "thick), a section designed for this Reynolds number range, with a gentle pressure "
        "recovery that keeps the laminar separation bubble short. The wing in the 3D model "
        "now uses it. The ion-wing study still uses NACA 4412.\n"
        f"- **Pod-to-boom taper.** The old taper reached {fus_b['taper_deg']:.0f} degrees, steep "
        f"enough that the flow would probably leave the surface (screened at {TAPER_LIMIT_DEG:.0f} "
        f"degrees). It now runs to {100 * d.boom_start_frac:.0f} % of the fuselage length and "
        f"peaks at {fus_a['taper_deg']:.0f} degrees. This is also the main reduction in disturbed "
        "air reaching the tail.\n"
        f"- **Tail section.** NACA 0009 to HT14 ({100 * section_thickness(d.tail_section):.1f} % "
        f"thick), made for tails at Reynolds numbers near {tail_re / 1000:.0f} 000.\n"
        f"- **Joints.** Fillets at the wing root and tail root, assumed to leave "
        f"{100 * FILLET_REMAINING:.0f} % of the junction drag.\n"
        f"- **Gaps and fittings.** Allowance cut from {100 * before.excrescence_fraction:.0f} % to "
        f"{100 * d.excrescence_fraction:.0f} % of skin drag, on the assumption of sealed hinge "
        "lines, linkages inside the wing and tail, a flush hatch and no external antenna. This "
        "one is a build-quality target, not a calculated result.",
        "## Looked at and left out",
        _table(["Option", "Effect", "Why it is not in the design"], options(d)),
        "## Keeping the airflow smooth",
        f"The wing works at Reynolds numbers from {strips[0]['reynolds'] / 1000:.0f} 000 at the "
        f"root to {strips[-1]['reynolds'] / 1000:.0f} 000 near the tip in cruise, and "
        f"{slow_strips[-1]['reynolds'] / 1000:.0f} 000 at the tip in the slowest glide. In this "
        "range the boundary layer stays laminar over most of the upper surface, separates, and "
        "reattaches as a bubble; a section either manages that bubble or pays for it. What "
        "follows from that:\n"
        "- The first 60 to 70 % of the upper surface must stay smooth and free of steps: no "
        "hatch edges, tape lines or spar bumps there.\n"
        "- Forcing transition early does not help this section: in the model an upper-surface "
        "trip at 60 % chord is worth about 1 % at the mid-span Reynolds number and costs drag "
        "further forward.\n"
        f"- In the slowest glide the tightest section is {tip_margin:.2f} below its maximum lift "
        "coefficient, so the wing is not near a tip stall in the model. The method is optimistic "
        "near stall, so this margin needs a test.\n"
        "- A tractor propeller puts its slipstream over the wing root under power and its folded "
        "blades on the nose in the glide, so the pod is treated as fully turbulent.",
        "## What this rests on",
        f"- Section drag: {src}. Its NACA 4412 value matches the hand-run XFOIL case in "
        "quav.ion_wind. Methods of this kind are optimistic near stall and below a Reynolds "
        "number of about 100 000.\n"
        "- Fuselage skin friction: turbulent flat plate with a form factor. Taper separation "
        "and junction drag use relations quoted from memory of Hoerner's \"Fluid-Dynamic "
        "Drag\"; verify before citing. The taper result is a yes-or-no screen at "
        f"{TAPER_LIMIT_DEG:.0f} degrees.\n"
        "- Mass is unchanged: a thinner wing section and a longer taper are assumed to weigh "
        "the same.\n"
        f"- Stall speed still uses the assumed maximum lift coefficient of {d.cl_max} "
        f"(limit {MAX_STALL_MS:.0f} m/s).\n"
        "- Not modelled: trim drag, slipstream, wing twist and flexing, gusts, surface "
        "waviness, any payload opening.\n"
        f"- The parabolic polar used by the other modules is refitted to this build-up: "
        f"zero-lift drag coefficient {a.cd0:.4f} (was {before.cd0}), Oswald factor "
        f"{a.oswald:.2f} (was {before.oswald}). The Oswald factor is lower because it now "
        "carries the section's own drag rise with lift.",
    ]) + "\n"


def plot(path, d: Design, before: Design = BASELINE) -> None:
    import matplotlib.pyplot as plt
    b, a = summary(before), summary(d)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    names = [p for p in PARTS if p != "Stopped propeller"]
    colours = ["#2a78d6", "#1d4f91", "#e0862a", "#b3541e", "#3c9a5f", "#8a8f98", "#c2c6cc"]
    for x, s in enumerate((b, a)):
        bottom = 0.0
        for name, colour in zip(names, colours):
            val = s.cruise.parts_n[name]
            ax1.bar(x, val, bottom=bottom, color=colour, edgecolor="white", linewidth=1.5,
                    width=0.6, label=name if x == 0 else None)
            bottom += val
        ax1.text(x, bottom + 0.02, f"{bottom:.2f} N", ha="center")
    ax1.set_xticks([0, 1], ["Before", "After"])
    ax1.set_ylabel("Drag in level cruise (N)")
    ax1.set_ylim(0, 1.25 * b.cruise.total_n)
    ax1.set_xlim(-0.5, 3.6)
    handles, labels = ax1.get_legend_handles_labels()
    ax1.legend(handles[::-1], labels[::-1], frameon=False, fontsize=8, loc="center right",
               bbox_to_anchor=(1.0, 0.45))
    for design, label, colour in ((before, "Before", "#8a8f98"), (d, "After", "#2a78d6")):
        curve = glide_curve(design)
        ax2.plot([p[0] for p in curve], [p[1] for p in curve], color=colour, linewidth=2, label=label)
    ax2.axvline(a.speed_ms, color="#c2c6cc", linewidth=1, linestyle="--")
    ax2.text(a.speed_ms + 0.15, ax2.get_ylim()[1] * 0.97, f"{GLIDE_SPEED_FACTOR} x stall", fontsize=8,
             va="top")
    ax2.set_xlabel("Glide speed (m/s)")
    ax2.set_ylabel("Sink rate, propeller folded (m/s)")
    ax2.legend(frameon=False)
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("NJ-1 drag by source and glide sink rate (model, not measured)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
