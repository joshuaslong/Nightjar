"""Writes the N-002 flyable-day note and its two charts from the downloaded weather.

`python -m quav.n002_flydays_data out/flydays` first, then
`python -m quav.n002_flydays_report out/flydays` writes n002_flydays_report.md,
n002_flydays_months.png and n002_flydays_daytypes.png into the same folder.
"""
import sys
from dataclasses import replace
from pathlib import Path

from . import n002 as M
from . import n002_flydays as F
from . import n002_flydays_data as W

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SITE_COLOURS = ("#257de0", "#f47230", "#00b894")
DAY_KINDS = (("clear", "Clear all day and night", "#257de0"), ("gust", "Gust over the limit", "#f47230"),
             ("thunderstorm", "Thunderstorm", "#00b894"), ("rain", "Rain", "#f2a600"))
INK, SOFT = "#191919", "#666666"


def collect(folder: Path) -> list:
    out = []
    for s in W.SITES:
        w = W.load(folder, s)
        years = len(w) / 8766.0
        table = F.day_table(w)
        kinds = {k: [0.0] * 12 for k in ("clear",) + F.CAUSES}
        for (_, m), d in table.items():
            for k, n in d.items():
                kinds[k][m - 1] += n / years
        season = [i for i in range(len(w)) if 4 <= F.local_day(w, i)[2] <= 9]
        frost = len({F.local_day(w, i)[:2] for i in season if w.temp_c[i] < 0.0}) / years
        out.append({
            "site": s, "w": w, "kinds": kinds, "frost_days": frost,
            "density": sum(w.density) / len(w),
            "summer_density": sum(w.density[i] for i in season) / len(season),
            "new": F.summary(w, F.BASE), "aged": F.summary(w, replace(F.BASE, aged=True)),
            "energy_new": F.summary(F.hazards_off(w), F.ENERGY_ONLY),
            "energy_aged": F.summary(F.hazards_off(w), replace(F.ENERGY_ONLY, aged=True)),
            "paper_new": F.clear_sky_days(w), "paper_aged": F.clear_sky_days(w, True),
            "variants": {name: F.summary(w, r) for name, r in F.variants().items()},
            "thunder_days": F.thunder_days(w),
            "gusts": {(src, lim): F.gust_days(w, lim, src) for src in ("gust_ms", "gust_era5_ms", "gust_airport_ms")
                      for lim in (8.0, 11.0, 15.0)},
            "sun_vs_model": F.clear_day_sun_ratio(w), "sun_vs_satellite": W.satellite_sun_ratio(folder, w),
            "reported": sum(w.reported) / len(w),
        })
    return out


def _axes(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#cccccc")
    ax.tick_params(colors=SOFT, labelsize=8, length=0)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)


def months_chart(data: list, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(10.0, 3.4), sharey=True)
    for ax, d, colour in zip(axes, data, SITE_COLOURS):
        v = d["new"]["multi_days_by_month"]
        ax.bar(range(12), v, width=0.72, color=colour)
        ax.plot(range(12), d["aged"]["multi_days_by_month"], color=INK, linewidth=0, marker="_", markersize=11,
                markeredgewidth=1.6, label="aged battery")
        ax.set_xticks(range(12), [m[0] for m in MONTHS])
        ax.set_title(f"{d['site'].name.split(',')[0].split(' /')[0]}: {d['new']['multi_days']:.0f} days a year",
                     fontsize=9.5, color=INK, loc="left")
        ax.set_ylim(0, 31)
        _axes(ax)
    axes[0].set_ylabel("days in the air, by month", fontsize=8.5, color=SOFT)
    axes[0].legend(frameon=False, fontsize=8, labelcolor=SOFT, loc="upper left")
    fig.suptitle("Days a year N-002 spends in flights of two days or longer, new battery (bars)", fontsize=10.5,
                 color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="#ffffff")
    plt.close(fig)


def daytypes_chart(data: list, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(10.0, 3.6), sharey=True)
    for ax, d in zip(axes, data):
        base = [0.0] * 12
        for key, label, colour in DAY_KINDS:
            v = d["kinds"][key]
            ax.bar(range(12), v, bottom=base, width=0.72, color=colour, edgecolor="#ffffff", linewidth=0.8, label=label)
            base = [b + x for b, x in zip(base, v)]
        ax.set_xticks(range(12), [m[0] for m in MONTHS])
        ax.set_title(d["site"].name.split(",")[0].split(" /")[0], fontsize=9.5, color=INK, loc="left")
        _axes(ax)
    axes[0].set_ylabel("days in the month", fontsize=8.5, color=SOFT)
    fig.suptitle("Every day of ten years sorted by the worst weather in it", fontsize=10.5, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8, labelcolor=SOFT, ncols=4, loc="lower center")
    fig.savefig(path, dpi=150, facecolor="#ffffff")
    plt.close(fig)


def _short(d) -> str:
    return d["site"].name.split(",")[0].split(" /")[0]


def markdown(data: list) -> str:
    a = M.concept().aircraft
    L = []
    add = L.append
    best = max(data, key=lambda d: d["new"]["multi_days"])
    rest = [d for d in data if d is not best]
    add("# N-002: how many days a year the real weather lets it fly, first pass\n")
    add(f"Date: 2026-12-28. Model: `quav/n002_flydays.py`, on the N-002 of `2026-12-28-n002-concept.md` and the "
        f"weather limits of `2026-12-28-n002-weather-autonomy.md`. Weather: {W.FIRST_YEAR} to {W.LAST_YEAR}, every hour, "
        "from the ERA5 reanalysis and from airport reports. Every figure is model output. Nothing has been built "
        "or measured, and the rules below see the recorded weather, which no forecast can.\n")
    add("## Answer\n")
    add(f"**{_short(best)} is the place to start. There N-002 would spend about {best['new']['multi_days']:.0f} days a "
        f"year in flights of two days or longer with a new battery, and {best['aged']['multi_days']:.0f} with an aged one. "
        f"At {_short(rest[0])} and {_short(rest[1])} the same rules give {rest[0]['new']['multi_days']:.0f} and "
        f"{rest[1]['new']['multi_days']:.0f} days. Gusts decide this, more than storms, cloud or sun.**\n")
    add(f"- **Stretches are days long, not weeks.** At {_short(best)} the typical multi-day flight lasts "
        f"{best['new']['median_days']:.1f} days, about {best['new']['week_flights']:.0f} a year last a week or more, and "
        f"the longest in ten years was {best['new']['longest_days']:.0f} days. No site gave a flight of a month.")
    add(f"- **Gusts end most flights.** The rule grounds N-002 when gusts reach {F.BASE.gust_ms:.0f} m/s (21 knots). "
        f"That happens on {best['gusts'][('gust_ms', 11.0)]:.0f} days a year at {_short(best)} and on "
        f"{rest[0]['gusts'][('gust_ms', 11.0)]:.0f} and {rest[1]['gusts'][('gust_ms', 11.0)]:.0f} at the two high sites. "
        "Airport instruments and the reanalysis agree on this separately.")
    add("- **That gust limit is the weakest number in the count, and the most valuable to test.** It is a textbook "
        "estimate applied to a wing nobody has loaded. If the aircraft proves good for 15 m/s gusts, "
        + ", ".join(f"{_short(d)} goes from {d['new']['multi_days']:.0f} to "
                    f"{d['variants']['Gust limit 15 m/s (wing reaches 4 g at cruise)']['multi_days']:.0f} days" for d in data) + ".")
    add(f"- **Summer storms close the two high sites in July and August.** {_short(rest[0])} has a thunderstorm on "
        f"{rest[0]['thunder_days']:.0f} days a year and {_short(rest[1])} on {rest[1]['thunder_days']:.0f}; "
        f"{_short(best)} has {best['thunder_days']:.0f}.")
    add(f"- **Thin air costs the high sites again.** At 1,400 m the aircraft draws about "
        f"{F.load_w(0, rest[0]['summer_density']) - F.load_w(0, 1.0):.0f} W more. With an aged battery the clear-sky "
        f"season there is {rest[0]['paper_aged']} days, against {best['paper_aged']} at {_short(best)}.")
    add(f"- **The sun is better than this project assumed.** Recorded sunlight on clear June days is "
        f"{(best['sun_vs_model'] - 1) * 100:.0f} to {(max(d['sun_vs_model'] for d in data) - 1) * 100:.0f} % above the "
        "clear-sky formula used so far. That stretches the season at both ends and is why some counts here beat the "
        "N-002 report's.\n")
    add("| | " + " | ".join(f"**{_short(d)}**" for d in data) + " |")
    add("|---|" + "---|" * len(data))

    def row(label, f):
        add(f"| {label} | " + " | ".join(f(d) for d in data) + " |")

    row("Days a year in flights of 2 days or more, new battery", lambda d: f"**{d['new']['multi_days']:.0f}**")
    row("Same, aged battery", lambda d: f"**{d['aged']['multi_days']:.0f}**")
    row("Best and worst year of the ten, new battery", lambda d: f"{d['new']['best_year']:.0f} and {d['new']['worst_year']:.0f}")
    row("Multi-day flights a year, new battery", lambda d: f"{d['new']['multi_flights']:.0f}")
    row("Typical length of one", lambda d: f"{d['new']['median_days']:.1f} days")
    row("Flights of a week or more, a year", lambda d: f"{d['new']['week_flights']:.1f}")
    row("Longest flight in ten years", lambda d: f"{d['new']['longest_days']:.0f} days")
    row("Days a year with no weather over any limit", lambda d: f"{sum(d['kinds']['clear']):.0f}")
    add("")
    add("![Days in multi-day flights by month](n002_flydays_months.png)\n")
    add("A \"flight of two days or more\" stays up at least 48 hours. \"Aged\" is a battery at 80 % of its capacity "
        "and cells at 95 %, as in the N-002 report.\n")

    add("## The three sites\n")
    add("Joshua has not picked a place, so these three span the border's climates near 32 N. Each is beside "
        "airspace set aside for test or military flying. I have not checked whether N-002 could get into any of it.\n")
    add("| | " + " | ".join(f"**{d['site'].name}**" for d in data) + " |")
    add("|---|" + "---|" * len(data))
    row("Why it is a candidate", lambda d: d["site"].why)
    row("Weather station", lambda d: f"K{d['site'].airport}")
    row("Ground height", lambda d: f"{d['w'].elevation_m:.0f} m ({d['w'].elevation_m * 3.28084:,.0f} ft)")
    row("Air density, April to September", lambda d: f"{d['summer_density']:.0%} of sea level")
    row("Draw in still air there", lambda d: f"{F.load_w(0, d['summer_density']):.0f} W")
    row("Days a year with a thunderstorm reported", lambda d: f"{d['thunder_days']:.0f}")
    row("Days a year with a gust of 11 m/s or more", lambda d: f"{d['gusts'][('gust_ms', 11.0)]:.0f}")
    row("Days a year with a gust of 15 m/s or more", lambda d: f"{d['gusts'][('gust_ms', 15.0)]:.0f}")
    row("Other days a year with rain", lambda d: f"{sum(d['kinds']['rain']):.0f}")
    row("Frosty dawns a year, April to September", lambda d: f"{d['frost_days']:.0f}")
    add("")
    add("The draw at sea level in still air is 148 W. The hot desert air thins it further than the height alone: "
        "these densities are from recorded temperature and pressure.\n")

    add("## What kind of day each day was\n")
    add("![Days by worst weather](n002_flydays_daytypes.png)\n")
    add("Each day is counted once, under the worst thing in it, in this order: thunderstorm, gust, rain."
        + (f" Wind at flight height over {F.BASE.wind_ms:.0f} m/s never appeared on a day that was not already one of these."
           if all(sum(d["kinds"]["wind"]) == 0 for d in data) else "") + "\n")
    add("| Days a year | " + " | ".join(_short(d) for d in data) + " |")
    add("|---|" + "---|" * len(data))
    for key, label, _ in DAY_KINDS:
        row(label, lambda d, key=key: f"{sum(d['kinds'][key]):.0f}")
    add("")
    add("| Clear days by month | " + " | ".join(MONTHS) + " |")
    add("|---|" + "---|" * 12)
    for d in data:
        add(f"| {_short(d)} | " + " | ".join(f"{x:.0f}" for x in d["kinds"]["clear"]) + " |")
    add("")
    add("- **Spring is the gusty season everywhere**, and at the high sites it is most days from March to June.")
    add("- **July and August are the storm season at the high sites.** Few days there pass with no storm, gust or rain.")
    add("- **Autumn is the calm season**, but by October the nights are too long for N-002 to stay up for many days.\n")

    add("## From the paper season to the real one\n")
    add("| Days a year | " + " | ".join(_short(d) for d in data) + " |")
    add("|---|" + "---|" * len(data))
    row("N-002 report: clear sky, still air, sea level, new battery", lambda d: "186")
    row("Same formula at this site's height", lambda d: f"{d['paper_new']}")
    row("Recorded sun and wind, no weather limits, in flights of 2 days or more", lambda d: f"{d['energy_new']['multi_days']:.0f}")
    row("With the weather limits (the answer above)", lambda d: f"**{d['new']['multi_days']:.0f}**")
    row("Aged battery: same formula at this site's height", lambda d: f"{d['paper_aged']}")
    row("Aged battery: recorded sun and wind, no weather limits", lambda d: f"{d['energy_aged']['multi_days']:.0f}")
    row("Aged battery: with the weather limits", lambda d: f"**{d['aged']['multi_days']:.0f}**")
    add("")
    add("- **The third row is larger than the second for two reasons.** The recorded sun is stronger than the "
        "formula's, and a flight of a few days does not need each day to pay the night back in full. It can start "
        "full and run the battery down slowly, which the N-002 report's \"stays up\" test does not allow.")
    add("- **Cloud is a small loss here. Weather limits are the large one.** They take "
        + ", ".join(f"{1 - d['new']['multi_days'] / d['energy_new']['multi_days']:.0%} at {_short(d)}" for d in data)
        + " of the days the energy would allow.\n")

    add("## What ends the flights\n")
    add("Multi-day flights a year by what brought them down, new battery:\n")
    add("| | " + " | ".join(_short(d) for d in data) + " |")
    add("|---|" + "---|" * len(data))
    for c in F.CAUSES:
        row({"thunderstorm": "Thunderstorm coming", "gust": "Gusts coming", "rain": "Rain coming",
             "wind": "Wind at flight height", "battery": "Battery down to a tenth"}[c],
            lambda d, c=c: f"{d['new']['ended_by'][c]:.1f}")
    add("")
    add("Storms end few flights only because the launch rule keeps the aircraft on the ground through storm "
        "season: it will not launch unless the next 24 hours are clear.\n")

    add("## How much each rule matters\n")
    add("Days a year in flights of two days or more, new battery, changing one rule at a time:\n")
    add("| Rule | " + " | ".join(_short(d) for d in data) + " |")
    add("|---|" + "---|" * len(data))
    for name in F.variants():
        row(name, lambda d, name=name: f"{d['variants'][name]['multi_days']:.0f}")
    add("")
    add("- **The gust limit moves the answer more than everything else together.**")
    add("- **Light rain, the lead time and the sunlight figure matter far less**: a few days a year each.")
    add("- **Launching in more wind helps a little**, because calm mornings are common in the desert anyway.")

    add("- **Stronger wind at flight height changes nothing**, because it is seldom faster than the aircraft's cruise "
        "on a day that passes the gust rule.\n")
    add("## The rules\n")
    r = F.BASE
    add("| Rule | Value | Where it comes from |")
    add("|---|---|---|")
    add("| Thunderstorm | None reported at or near the airport | Weather note: no margin, stay 20 miles away |")
    add(f"| Gust, at 10 m | Under {r.gust_ms:.0f} m/s (21 knots) | Weather note: an 11 m/s up-gust reaches 4 g at the "
        "12 m/s rough-air speed. Using it on the reported gust is my assumption |")
    add(f"| Wind at flight height | Under {r.wind_ms:.0f} m/s (29 knots) | N-002 report: holds against 15 m/s through a "
        "midsummer night |")
    add("| Rain | None measurable, none reported | Weather note: assume none until tested |")
    add(f"| On the ground ahead of weather | {r.lead_h} hours | Weather note: leave three to six hours ahead |")
    add("| Battery | Never under a tenth of a new one | N-002 report |")
    add(f"| Launch | In the morning, wind under {r.launch_wind_ms:.0f} m/s, gusts under {r.launch_gust_ms:.0f} m/s, "
        f"next {r.launch_clear_h} hours clear | Assumed; the bungee launch needs calm air |")
    add("")
    add(f"- **Energy:** the N-002 model, hour by hour. Sunlight is the recorded figure on a level surface. The "
        f"aircraft flies at cruise, or as fast as the wind at 100 m if that is faster, in air of the recorded "
        f"density. The 15 % allowance for real air stays. The battery is {a.battery_wh:.0f} Wh.")
    add("- **After a landing** it launches again on the first morning the launch rule allows, with a full battery.\n")

    add("## How far to trust the weather data\n")
    add("| Check | " + " | ".join(_short(d) for d in data) + " |")
    add("|---|" + "---|" * len(data))
    row("ERA5 sunlight over NASA's satellite figure, 2023", lambda d: f"{d['sun_vs_satellite']:.2f}")
    row("Recorded clear June days over this project's clear-sky formula", lambda d: f"{d['sun_vs_model']:.2f}")
    row("Gust days at 11 m/s: airport alone", lambda d: f"{d['gusts'][('gust_airport_ms', 11.0)]:.0f}")
    row("Gust days at 11 m/s: ERA5 alone", lambda d: f"{d['gusts'][('gust_era5_ms', 11.0)]:.0f}")
    row("Gust days at 11 m/s: either", lambda d: f"{d['gusts'][('gust_ms', 11.0)]:.0f}")
    row("Hours with an airport report", lambda d: f"{d['reported']:.0%}")
    add("")
    add("- **Sunlight:** ERA5 is up to 5 % sunnier than the satellite figure at the high sites. The table above "
        "shows 5 % less sun changes little.")
    add("- **Gusts:** two independent sources give about the same number of gust days, so the count of gusty days "
        "is sound. What is uncertain is the limit, not the weather.")
    add("- **Wind at flight height** is ERA5's on a 25 km grid. It is smoother than the real wind near mountains, "
        "and ERA5's 10 m wind averages a fifth to a third below the airports' at the two high sites.")
    add("- **Thunderstorms** are only those the airport reported at or near the field. A storm 30 km away on the "
        "patrol route is not counted.\n")

    add("## What this does not count\n")
    add("1. **Forecast error.** The rules know the weather to come. A real planner will land for storms that "
        "never arrive and will sometimes be caught. Expect fewer days and shorter flights than these.")
    add("2. **Rough air without gusts at the ground.** Desert thermals on a calm, clear afternoon are not in any "
        "of these records, and the weather note says a 2 m/s up-gust stalls the wing briefly at cruise.")
    add("3. **Heat and cold.** Hot solar cells give less than the fixed 20 % assumed. Charging a battery below "
        "freezing is not allowed; the record shows no frost from April to September, but March and October have some.")
    add("4. **Dust and smoke**, which dim the sun and are common in spring wind.")
    add("5. **People and rules.** Every landing needs a crew to launch again. Airspace hours at a range are not counted.")
    add("6. **Anything away from these three points.** One grid cell and one airport stand for each site.\n")

    add("## Next steps, cheapest first\n")
    add("1. **Find the real gust limit.** Load a wing panel, and fly N-001 in measured gusts. This one number "
        "moves the count by up to a factor of three at the high sites.")
    add("2. Replay real past forecasts in place of the recorded weather, to count false alarms and misses.")
    add("3. Add sites if the border is not the first market: this takes minutes per site now.")
    add("4. Put battery heating and hot-cell losses into the energy model.\n")

    add("## Sources\n")
    add("- ERA5 reanalysis through Open-Meteo's historical weather API: https://open-meteo.com/en/docs/historical-weather-api")
    add("- Airport reports (METAR) through the Iowa Environmental Mesonet: https://mesonet.agron.iastate.edu/request/download.phtml")
    add("- NASA POWER hourly sunlight, used as a check: https://power.larc.nasa.gov/")
    add("- FAA list of unmanned-aircraft test sites, which gives New Mexico State University's site at Las Cruces "
        "over 15,000 square miles of coordinated airspace: https://www.faa.gov/uas/programs_partnerships/test_sites/locations")
    add("- US Army, 12 April 2023, on private customers at Yuma Proving Ground and its 2,000 square miles of "
        "restricted airspace: https://www.army.mil/article/265711")
    add("- US Army, 20 February 2024, on Fort Huachuca's 946 square miles of restricted airspace: "
        "https://www.army.mil/article/273858/armys_restricted_airspace_is_home_to_joint_allied_nation_training")
    add("- N-002 concept: 2026-12-28-n002-concept.md. Weather limits: 2026-12-28-n002-weather-autonomy.md\n")
    add("## Rebuild\n")
    add("`python -m quav.n002_flydays_data out/flydays` downloads the weather (about 5 MB, a few minutes).")
    add("`python -m quav.n002_flydays_report out/flydays` writes this note and its charts.")
    return "\n".join(L) + "\n"


def main(folder: Path) -> None:
    data = collect(folder)
    months_chart(data, folder / "n002_flydays_months.png")
    daytypes_chart(data, folder / "n002_flydays_daytypes.png")
    (folder / "n002_flydays_report.md").write_text(markdown(data))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "out/flydays"))
