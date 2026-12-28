# N-002: how many days a year the real weather lets it fly, first pass

Date: 2026-12-28. Model: `quav/n002_flydays.py`, on the N-002 of `2026-12-28-n002-concept.md` and the weather limits of `2026-12-28-n002-weather-autonomy.md`. Weather: 2016 to 2025, every hour, from the ERA5 reanalysis and from airport reports. Every figure is model output. Nothing has been built or measured, and the rules below see the recorded weather, which no forecast can.

## Answer

**Yuma is the place to start. There N-002 would spend about 139 days a year in flights of two days or longer with a new battery, and 108 with an aged one. At Fort Huachuca and Las Cruces the same rules give 38 and 52 days. Gusts decide this, more than storms, cloud or sun.**

- **Stretches are days long, not weeks.** At Yuma the typical multi-day flight lasts 3.8 days, about 5 a year last a week or more, and the longest in ten years was 18 days. No site gave a flight of a month.
- **Gusts end most flights.** The rule grounds N-002 when gusts reach 11 m/s (21 knots). That happens on 106 days a year at Yuma and on 196 and 188 at the two high sites. Airport instruments and the reanalysis agree on this separately.
- **That gust limit is the weakest number in the count, and the most valuable to test.** It is a textbook estimate applied to a wing nobody has loaded. If the aircraft proves good for 15 m/s gusts, Yuma goes from 139 to 192 days, Fort Huachuca goes from 38 to 104 days, Las Cruces goes from 52 to 114 days.
- **Summer storms close the two high sites in July and August.** Fort Huachuca has a thunderstorm on 59 days a year and Las Cruces on 50; Yuma has 13.
- **Thin air costs the high sites again.** At 1,400 m the aircraft draws about 12 W more. With an aged battery the clear-sky season there is 111 days, against 162 at Yuma.
- **The sun is better than this project assumed.** Recorded sunlight on clear June days is 8 to 10 % above the clear-sky formula used so far. That stretches the season at both ends and is why some counts here beat the N-002 report's.

| | **Yuma** | **Fort Huachuca** | **Las Cruces** |
|---|---|---|---|
| Days a year in flights of 2 days or more, new battery | **139** | **38** | **52** |
| Same, aged battery | **108** | **17** | **25** |
| Best and worst year of the ten, new battery | 167 and 106 | 53 and 20 | 74 and 33 |
| Multi-day flights a year, new battery | 29 | 13 | 17 |
| Typical length of one | 3.8 days | 2.7 days | 2.4 days |
| Flights of a week or more, a year | 5.4 | 0.1 | 0.5 |
| Longest flight in ten years | 18 days | 9 days | 11 days |
| Days a year with no weather over any limit | 238 | 129 | 141 |

![Days in multi-day flights by month](n002_flydays_months.png)

A "flight of two days or more" stays up at least 48 hours. "Aged" is a battery at 80 % of its capacity and cells at 95 %, as in the N-002 report.

## The three sites

Joshua has not picked a place, so these three span the border's climates near 32 N. Each is beside airspace set aside for test or military flying. I have not checked whether N-002 could get into any of it.

| | **Yuma, Arizona** | **Fort Huachuca / Sierra Vista, Arizona** | **Las Cruces, New Mexico** |
|---|---|---|---|
| Why it is a candidate | Low desert at the west end of the border. The driest and sunniest of the three, with the Army's Yuma Proving Ground next door, which takes private customers. | High desert about 25 km from the border, on an Army post with its own restricted airspace. In the middle of the summer thunderstorm belt. | High desert about 60 km from the border. Home of the New Mexico State University test site, one of the FAA's unmanned-aircraft test sites. Known for spring wind. |
| Weather station | KNYL | KFHU | KLRU |
| Ground height | 56 m (184 ft) | 1414 m (4,639 ft) | 1354 m (4,442 ft) |
| Air density, April to September | 94% of sea level | 83% of sea level | 83% of sea level |
| Draw in still air there | 152 W | 160 W | 160 W |
| Days a year with a thunderstorm reported | 13 | 59 | 50 |
| Days a year with a gust of 11 m/s or more | 106 | 196 | 188 |
| Days a year with a gust of 15 m/s or more | 30 | 79 | 73 |
| Other days a year with rain | 17 | 21 | 20 |
| Frosty dawns a year, April to September | 0 | 0 | 0 |

The draw at sea level in still air is 148 W. The hot desert air thins it further than the height alone: these densities are from recorded temperature and pressure.

## What kind of day each day was

![Days by worst weather](n002_flydays_daytypes.png)

Each day is counted once, under the worst thing in it, in this order: thunderstorm, gust, rain. Wind at flight height over 15 m/s never appeared on a day that was not already one of these.

| Days a year | Yuma | Fort Huachuca | Las Cruces |
|---|---|---|---|
| Clear all day and night | 238 | 129 | 141 |
| Gust over the limit | 97 | 156 | 154 |
| Thunderstorm | 13 | 59 | 50 |
| Rain | 17 | 21 | 20 |

| Clear days by month | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Yuma | 22 | 18 | 17 | 18 | 19 | 21 | 16 | 17 | 21 | 24 | 23 | 22 |
| Fort Huachuca | 17 | 12 | 9 | 7 | 6 | 5 | 3 | 5 | 9 | 16 | 19 | 19 |
| Las Cruces | 17 | 12 | 9 | 8 | 6 | 6 | 8 | 10 | 14 | 16 | 18 | 18 |

- **Spring is the gusty season everywhere**, and at the high sites it is most days from March to June.
- **July and August are the storm season at the high sites.** Few days there pass with no storm, gust or rain.
- **Autumn is the calm season**, but by October the nights are too long for N-002 to stay up for many days.

## From the paper season to the real one

| Days a year | Yuma | Fort Huachuca | Las Cruces |
|---|---|---|---|
| N-002 report: clear sky, still air, sea level, new battery | 186 | 186 | 186 |
| Same formula at this site's height | 180 | 170 | 168 |
| Recorded sun and wind, no weather limits, in flights of 2 days or more | 244 | 225 | 226 |
| With the weather limits (the answer above) | **139** | **38** | **52** |
| Aged battery: same formula at this site's height | 162 | 111 | 115 |
| Aged battery: recorded sun and wind, no weather limits | 190 | 129 | 137 |
| Aged battery: with the weather limits | **108** | **17** | **25** |

- **The third row is larger than the second for two reasons.** The recorded sun is stronger than the formula's, and a flight of a few days does not need each day to pay the night back in full. It can start full and run the battery down slowly, which the N-002 report's "stays up" test does not allow.
- **Cloud is a small loss here. Weather limits are the large one.** They take 43% at Yuma, 83% at Fort Huachuca, 77% at Las Cruces of the days the energy would allow.

## What ends the flights

Multi-day flights a year by what brought them down, new battery:

| | Yuma | Fort Huachuca | Las Cruces |
|---|---|---|---|
| Thunderstorm coming | 0.6 | 0.7 | 1.9 |
| Gusts coming | 21.7 | 9.1 | 10.1 |
| Rain coming | 2.7 | 1.8 | 2.9 |
| Wind at flight height | 0.0 | 0.0 | 0.0 |
| Battery down to a tenth | 4.5 | 1.8 | 1.9 |

Storms end few flights only because the launch rule keeps the aircraft on the ground through storm season: it will not launch unless the next 24 hours are clear.

## How much each rule matters

Days a year in flights of two days or more, new battery, changing one rule at a time:

| Rule | Yuma | Fort Huachuca | Las Cruces |
|---|---|---|---|
| Base rules | 139 | 38 | 52 |
| Gust limit 8 m/s (stricter) | 47 | 5 | 9 |
| Gust limit 15 m/s (wing reaches 4 g at cruise) | 192 | 104 | 114 |
| Light rain allowed (under 1 mm an hour) | 147 | 45 | 58 |
| On the ground 6 hours ahead, not 3 | 132 | 31 | 46 |
| Launch in up to 8 m/s wind | 148 | 38 | 55 |
| Launch with only 12 clear hours ahead | 139 | 38 | 52 |
| Sunlight 5 % weaker than recorded | 131 | 34 | 48 |
| Wind at flight height 30 % stronger than recorded | 139 | 38 | 52 |

- **The gust limit moves the answer more than everything else together.**
- **Light rain, the lead time and the sunlight figure matter far less**: a few days a year each.
- **Launching in more wind helps a little**, because calm mornings are common in the desert anyway.
- **Stronger wind at flight height changes nothing**, because it is seldom faster than the aircraft's cruise on a day that passes the gust rule.

## The rules

| Rule | Value | Where it comes from |
|---|---|---|
| Thunderstorm | None reported at or near the airport | Weather note: no margin, stay 20 miles away |
| Gust, at 10 m | Under 11 m/s (21 knots) | Weather note: an 11 m/s up-gust reaches 4 g at the 12 m/s rough-air speed. Using it on the reported gust is my assumption |
| Wind at flight height | Under 15 m/s (29 knots) | N-002 report: holds against 15 m/s through a midsummer night |
| Rain | None measurable, none reported | Weather note: assume none until tested |
| On the ground ahead of weather | 3 hours | Weather note: leave three to six hours ahead |
| Battery | Never under a tenth of a new one | N-002 report |
| Launch | In the morning, wind under 5 m/s, gusts under 8 m/s, next 24 hours clear | Assumed; the bungee launch needs calm air |

- **Energy:** the N-002 model, hour by hour. Sunlight is the recorded figure on a level surface. The aircraft flies at cruise, or as fast as the wind at 100 m if that is faster, in air of the recorded density. The 15 % allowance for real air stays. The battery is 2930 Wh.
- **After a landing** it launches again on the first morning the launch rule allows, with a full battery.

## How far to trust the weather data

| Check | Yuma | Fort Huachuca | Las Cruces |
|---|---|---|---|
| ERA5 sunlight over NASA's satellite figure, 2023 | 1.01 | 1.03 | 1.05 |
| Recorded clear June days over this project's clear-sky formula | 1.08 | 1.10 | 1.10 |
| Gust days at 11 m/s: airport alone | 80 | 162 | 171 |
| Gust days at 11 m/s: ERA5 alone | 83 | 149 | 140 |
| Gust days at 11 m/s: either | 106 | 196 | 188 |
| Hours with an airport report | 99% | 98% | 99% |

- **Sunlight:** ERA5 is up to 5 % sunnier than the satellite figure at the high sites. The table above shows 5 % less sun changes little.
- **Gusts:** two independent sources give about the same number of gust days, so the count of gusty days is sound. What is uncertain is the limit, not the weather.
- **Wind at flight height** is ERA5's on a 25 km grid. It is smoother than the real wind near mountains, and ERA5's 10 m wind averages a fifth to a third below the airports' at the two high sites.
- **Thunderstorms** are only those the airport reported at or near the field. A storm 30 km away on the patrol route is not counted.

## What this does not count

1. **Forecast error.** The rules know the weather to come. A real planner will land for storms that never arrive and will sometimes be caught. Expect fewer days and shorter flights than these.
2. **Rough air without gusts at the ground.** Desert thermals on a calm, clear afternoon are not in any of these records, and the weather note says a 2 m/s up-gust stalls the wing briefly at cruise.
3. **Heat and cold.** Hot solar cells give less than the fixed 20 % assumed. Charging a battery below freezing is not allowed; the record shows no frost from April to September, but March and October have some.
4. **Dust and smoke**, which dim the sun and are common in spring wind.
5. **People and rules.** Every landing needs a crew to launch again. Airspace hours at a range are not counted.
6. **Anything away from these three points.** One grid cell and one airport stand for each site.

## Next steps, cheapest first

1. **Find the real gust limit.** Load a wing panel, and fly N-001 in measured gusts. This one number moves the count by up to a factor of three at the high sites.
2. Replay real past forecasts in place of the recorded weather, to count false alarms and misses.
3. Add sites if the border is not the first market: this takes minutes per site now.
4. Put battery heating and hot-cell losses into the energy model.

## Sources

- ERA5 reanalysis through Open-Meteo's historical weather API: https://open-meteo.com/en/docs/historical-weather-api
- Airport reports (METAR) through the Iowa Environmental Mesonet: https://mesonet.agron.iastate.edu/request/download.phtml
- NASA POWER hourly sunlight, used as a check: https://power.larc.nasa.gov/
- FAA list of unmanned-aircraft test sites, which gives New Mexico State University's site at Las Cruces over 15,000 square miles of coordinated airspace: https://www.faa.gov/uas/programs_partnerships/test_sites/locations
- US Army, 12 April 2023, on private customers at Yuma Proving Ground and its 2,000 square miles of restricted airspace: https://www.army.mil/article/265711
- US Army, 20 February 2024, on Fort Huachuca's 946 square miles of restricted airspace: https://www.army.mil/article/273858/armys_restricted_airspace_is_home_to_joint_allied_nation_training
- N-002 concept: 2026-12-28-n002-concept.md. Weather limits: 2026-12-28-n002-weather-autonomy.md

## Rebuild

`python -m quav.n002_flydays_data out/flydays` downloads the weather (about 5 MB, a few minutes).
`python -m quav.n002_flydays_report out/flydays` writes this note and its charts.
