# N-002: height, severe weather and round-the-clock autonomy, first pass

Date: 2026-12-28. Model: `quav/n002_weather.py`, on the N-002 of `2026-12-28-n002-concept.md`.
Every figure is model output under a clear sky. Nothing has been built or measured. Weather
figures marked "from memory" are general knowledge I did not check at a source. On 28 December the
rest were checked at NOAA and FAA pages and against 30 years of weather balloon soundings from Tucson.

## Answer

**N-002 cannot fly above severe weather, and it cannot outrun it either. It has to be somewhere
else, or on the ground, before the weather arrives. That makes the forecast and the planning
software the real weather protection, and they matter as much as anything on the aircraft.**

- **How high it can stay:** about 8 km (26,000 ft) with a new battery on a clear midsummer day,
  about 3 km (10,000 ft) with an aged one, and under 1 km by 1 September with an aged one. These
  are optimistic, for the reasons below.
- **Thunderstorms top out at 12 to 18 km** (NOAA). At 12 km N-002 draws 264 W against the
  148 W it draws low down, and the day no longer pays the night back. The motor could carry it
  up there for a visit. It could not stay.
- **It can sit above low cloud and fog**, which top out at 1 to 3 km, with a new battery in high
  summer. That is the one case where "go above it" works, and it needs an approval to exceed 400 ft.
- **It cannot outrun a storm.** Its best running speed is 12 m/s (43 km/h). Storms travel at 20 to
  55 km/h (from memory), and the wind they push out ahead usually blows at 10 to 20 m/s and can pass
  30 m/s (FAA). Into a 10 m/s headwind it makes 7 km/h.
- **Rough air is the danger, more than rain.** By a textbook estimate, a 15 m/s gust at cruise
  reaches the 4 g the wing is sized for. Storm up and down draughts exceed that several times over.
- **So the plan is to avoid, in three steps:** do not launch into a bad forecast, move or come home
  hours ahead, and as the last resort land at a surveyed site and wait.
- **Round-the-clock flight needs three pieces of software that do not exist in the project yet:** a
  weather feed, a planner that redoes the route and energy plan every hour, and onboard rules that
  bring the aircraft down safely with no link. The hardware it adds is small: a second command link
  and an air temperature and humidity sensor.

## How high it can fly

In thinner air the aircraft must fly faster to make the same lift. Drag stays the same, so power
rises as speed does. The sun gets only slightly stronger.

| Height | Air density | True airspeed | Total draw | Dawn charge, 21 June, new battery | Aged battery | 1 September, new | Aged |
|---|---|---|---|---|---|---|---|
| Sea level | 100% | 9 m/s | 148 W | 40% | 19% | 33% | 13% |
| 1.2 km (4,000 ft) | 89% | 9 m/s | 155 W | 36% | 16% | 30% | 9% |
| 3.0 km (10,000 ft) | 74% | 10 m/s | 167 W | 31% | 11% | 24% | comes down |
| 5.0 km (16,000 ft) | 60% | 12 m/s | 182 W | 24% | 4% | comes down | comes down |
| 8.0 km (26,000 ft) | 43% | 14 m/s | 210 W | 11% | comes down | comes down | comes down |
| 12.0 km (39,000 ft) | 25% | 18 m/s | 264 W | comes down | comes down | comes down | comes down |
| 15.0 km (49,000 ft) | 16% | 22 m/s | 326 W | comes down | comes down | comes down | comes down |
| 18.0 km (59,000 ft) | 10% | 28 m/s | 404 W | comes down | comes down | comes down | comes down |

"Dawn charge" is the share of a new battery left at the lowest point of the night, with the whole
day and night spent at that height. The N-002 report keeps a tenth in hand; on that rule the
greatest height it can hold day after day is:

| | New battery | Aged battery |
|---|---|---|
| 21 June | 8.1 km (26,700 ft) | 3.2 km (10,400 ft) |
| 1 September | 3.8 km (12,600 ft) | 0.9 km (3,100 ft) |

- **The first row of the N-002 report is already too kind for the south-west border.** The ground
  there is around 1.2 km above sea level (assumed), which costs about 4 points of dawn charge and
  some days of season. The report's figures are all at sea level.
- **These ceilings are optimistic.** The model does not count the wing and propeller working worse
  in thin air at this low speed, or the cold: about -4 C at 3 km and -37 C at 8 km in a standard
  atmosphere, and lithium cells must not be charged below freezing. Battery heating is not in the
  weight or the energy budget.
- **Ice.** In cloud above the freezing level, ice forms on the wing. N-002 has no protection and a
  wing that depends on a clean shape. Over Tucson the freezing level is 4.7 to 4.9 km above sea level
  from June to September, but 3.3 to 3.7 km in March and April and below 2.7 km on one spring day in ten.
- **Wind grows with height, most of all in spring.** Over Tucson the usual wind at 5.8 km is 17 m/s
  in March and April and passes 30 m/s one day in ten, so the aircraft, flying 12 m/s there, would
  drift off station. In July and August it is 6 m/s and passes 12 m/s one day in ten, so it could
  hold. At 3 km the figures are 9 m/s (16 on the worst tenth) in spring and 4 to 5 m/s (8) in high summer.
- **The standard atmosphere is too cold for a south-west summer.** The -4 C at 3 km above is the
  textbook figure. The measured summer air there is above freezing up to about 4.8 km.
- **A climb is affordable; staying is not.** Climbing to 3 km takes about 330 Wh, 11 % of the
  battery, and most of that comes back in the glide down. Climbing to 15 km takes about 1,660 Wh,
  over half the battery.
- **The law is lower than the physics.** Small-drone rules cap flight at 400 ft above ground. Above
  18,000 ft is airspace reserved for aircraft under air traffic control.

### What flying above the weather would take

The aircraft that do it cruise at 18 to 21 km, above the jet stream and all cloud. At 18 km N-002
would draw about 400 W. It collects 5,210 Wh on a clear midsummer day, an average of 217 W. Getting
there means roughly half the weight per square metre of wing and several times the span, which is
a different aircraft from N-002 and far over 55 lb.

Those aircraft are also at their most fragile on the way up. An Airbus Zephyr broke up over Western
Australia in September 2019 while climbing through 5,000 to 9,000 ft. The investigators found it
"extremely sensitive to atmospheric instability" in climb and descent, and noted that turbulence
forecasting methods were "still evolving".

## What weather does to it

| Hazard | What it does to N-002 | Limit, from the model |
|---|---|---|
| Steady wind | Cannot hold position or get home | Holds against 15 m/s through a midsummer night; not 18 m/s |
| Gusts and rough air | Overloads or stalls the wing | 4 g at about a 15 m/s gust at cruise; a 2 m/s up-gust is enough to stall it briefly at cruise speed |
| Thunderstorm | Draughts of tens of m/s, hail, lightning, a gust front | No margin. Stay 20 miles (32 km) away, the FAA's advice to all pilots for severe storms. That is not enough for N-002: winds of 10 to 15 m/s can reach 50 miles (80 km) or more from a large storm |
| Overcast | No recharge | About one overcast day (N-002 report) |
| Rain | Roughens the airflow over the wing; water in the hatches | Not modelled. Assume none until tested |
| Ice | Weight and a spoiled wing shape | None. Stay out of cloud above the freezing level |
| Cold | Battery cannot take charge | Not modelled |

The gust figures are a textbook estimate (a sharp gust softened by Pratt's factor for a light
aircraft, here 0.28). They show the trade and not a certified limit:

| Airspeed | Up-gust that stalls the wing | Up-gust that reaches 4 g |
|---|---|---|
| 8.9 m/s (cruise) | 1.7 m/s | 14.9 m/s |
| 12 m/s | 5.3 m/s | 11.1 m/s |
| 15 m/s | 8.3 m/s | 8.9 m/s |

Cruise is only 16 % above the stall, which is where the energy is best and the gust margin is
worst. In rough air the autopilot should speed up to about 12 m/s. A brief stall in a gust is
recoverable at height. Desert thermals of 3 to 5 m/s on a summer afternoon (from memory) are
enough to matter, and the 4 g case is still an assumption no structures engineer has checked.

### Running away

On the battery alone, starting full, at low level:

| Airspeed | Draw | Hours | Still air | 10 m/s headwind | 15 m/s headwind |
|---|---|---|---|---|---|
| 9 m/s | 148 W | 20 | 32 km/h, 640 km | goes backwards | goes backwards |
| 12 m/s | 159 W | 18 | 43 km/h, 800 km | 7 km/h, 130 km | goes backwards |
| 15 m/s | 211 W | 14 | 54 km/h, 750 km | 18 km/h, 250 km | goes backwards |
| 18 m/s | 331 W | 9 | 65 km/h, 570 km | 29 km/h, 260 km | 11 km/h, 100 km |
| 20 m/s | 451 W | 6 | 72 km/h, 470 km | 36 km/h, 230 km | 18 km/h, 120 km |

- **It has range but no speed.** 800 km on a full battery is plenty to leave a region. It takes 18
  hours.
- **A storm 40 km away moving at 10 m/s arrives in about an hour.** In that hour N-002 covers 43 km
  in still air. The decision to leave therefore has to come from a forecast, three to six hours
  ahead or more, and never from seeing the storm.
- **Landing is the fast way out.** From 120 m it can be on the ground in a few minutes if a surveyed
  landing site is within reach. It lands on its belly and needs people and the bungee to fly again,
  so a landing ends the unattended flight.

## The season runs through the storm season

N-002's season at 32 N is 27 March to 15 September with an aged battery. The National Weather
Service counts the south-west monsoon from 15 June to 30 September: afternoon and evening
thunderstorms on many days in July and August. Spring there is the windy season, which the Tucson
balloon soundings confirm at every height. So
about half of the flyable season on the south-west border has regular afternoon storms.

I could not put a number on this. Counting the flyable days needs several years of hourly weather
for a real site, and the weather archive I tried is blocked from this workspace. This is the most
useful next step, because it could show that the south-west border in July is the wrong first
place and that somewhere drier in summer is right.

## Round-the-clock autonomy

AtlantikSolar, the aircraft the study is fitted to, flew its 81 hours with a ground planner called
MetPASS from ETH Zurich. It is the closest thing to a template:

- **Inputs:** forecast wind, gusts, humidity, rain, thunderstorm potential and sunlight on a grid,
  in steps of 1 to 6 hours, from European forecast models.
- **Method:** it scores every route on flight time, weather hazard, battery charge and terrain, and
  rejects any route that crosses a hazard above a threshold.
- **Use:** it replans when a new forecast arrives. Choosing the launch day and route cut a planned
  Atlantic crossing from 106 hours to 52.

For N-002 that becomes three layers.

**1. Weather service, on the ground.** Collects, every hour or better: the US high-resolution
forecast (3 km grid, hourly, 18 to 48 hours ahead), weather radar, satellite cloud, lightning
strikes, and airport reports. Turns them into maps of wind at flight height, rough air, storm cells
with their tracks, cloud, and the freezing level. All of these feeds are free in the US.

**2. Planner, on the ground.** Runs this project's own energy model forward on the forecast for
the next 24 to 48 hours and answers four questions every hour:

- Does the battery stay above a tenth at each of the next two dawns, given forecast cloud and wind?
- Is any storm cell, or any forecast of one, within reach of the patrol area in the next six hours?
- Can it still get home, or to a surveyed landing site, against the forecast wind?
- If not, where should it go, and when must it leave?

It sends the aircraft a new route, or a recall, and tells a person. Before launch the same code
gives the go or no-go.

**3. On the aircraft.** The autopilot already in the weight budget flies routes and holds a
geofence. What has to be added is mostly rules, because the aircraft must be safe with no link:

- **Energy watch.** Compare charge and solar input with the plan. Solar input below the clear-sky
  figure is a cloud detector that costs nothing.
- **Air watch.** Estimate the wind from airspeed and ground speed. Measure rough air from the
  accelerometers. Speed up to 12 m/s when it is rough, and leave the area when it is rough enough.
- **Ice watch.** Air temperature and humidity; stay out of cloud when it is cold.
- **Ladder of responses with no link:** carry on with the last plan, then return, then go to the
  nearest surveyed landing site, then land where it is.
- **Traffic.** The receiver in the weight budget hears aircraft that broadcast their position. It
  does not see those that do not.

**Hardware this adds (assumed):** a temperature and humidity probe of a few grams, and a second
command link that works beyond sight, by mobile network or a small satellite modem of about 30 g
drawing under 1 W on average. The N-002 report already warns that a beyond-sight video link may
draw more than the 6 W allowed.

**People.** Software can do the watching, but today's rules put a pilot in charge of each
aircraft, in sight, below 400 ft; anything else is a waiver. The new rule for routine flight out of
sight, Part 108, cleared White House review around 22 December 2026 and is not yet published; its
final contents are not public. Plan for a person on call per aircraft until it says otherwise.

## Assumptions to check, most important first

1. **The gust limits.** One textbook formula and an unchecked 4 g case. They set every stand-off
   distance here.
2. **How often the weather actually forces a retreat** at a real site. Not measured; see above.
3. **Thin-air performance.** No loss counted for the wing and propeller, and no battery heating.
4. **Climb figures.** Half the battery energy reaching height is the study's assumption.
5. **Weather figures still marked "from memory":** how fast storms travel and the strength of desert
   thermals. Storm heights, the freezing level, winds aloft and the monsoon dates are now from sources.
6. **Rain** on this wing, the cells and the hatches. Unknown.

## Next steps, cheapest first

1. Count flyable days and forced retreats over five or more years of hourly weather for two or
   three candidate sites. Needs access to a weather archive.
2. Build the planner's core as a simulation: this energy model flown through real past forecasts,
   to see how much warning the retreat rules get and how often they cry wolf.
3. Add the 1.2 km ground height, and battery heating, to the N-002 season figures.
4. Have the gust case checked when the wing structure is.

## Sources

- N-002 concept: 2026-12-28-n002-concept.md. Multi-day solar study: 2026-12-27-multi-day-solar.md
- MetPASS, the weather-aware planner flown on AtlantikSolar (Oettershagen and others, ETH
  Zurich; the full paper read on 28 December, which gives 106 hours cut to 53 in the text and 52 in the abstract): https://arxiv.org/abs/1711.10328
- Zephyr break-up, Australian Transport Safety Bureau summary of investigation AO-2019-056: https://www.atsb.gov.au/node/11984
  (not reachable on 28 December; the quotes and the 5,200 and 8,700 ft heights match Australian Defence Magazine's report of it: https://www.australiandefence.com.au/events/awards/report-outlines-how-airbus-zephyr-uav-disintegrated-over-wa)
- Part 108 status, AVweb, 24 December 2026: https://avweb.com/aviation-news/part-108-clears-white-house-review/
- South-west monsoon season, "officially runs from June 15th to September 30th", National Weather Service Flagstaff: https://www.weather.gov/fgz/MonsoonInfo
- Thunderstorm height, "often reaching 40,000 to 60,000 feet (12 to 18 km)", NOAA JetStream: https://www.noaa.gov/jetstream/thunderstorms/life-cycle-of-thunderstorm
- The 20 mile rule and gust fronts, FAA Advisory Circular 00-24C, Thunderstorms: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC%2000-24C.pdf
- Outflow winds of 20 to 40 knots, over 60 at times, and 20 to 30 knots 50 miles or more from large storms, FAA Glider Flying Handbook, chapter 9: https://www.faa.gov/regulations_policies/handbooks_manuals/aviation/glider_handbook/gfh_chapter_9.pdf
- Winds aloft and freezing level: Tucson balloon soundings, 1996 to 2026, NOAA Integrated Global Radiosonde Archive, station USM00072274, worked out with `tools/sounding_stats.py`: https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/USM00072274-data.txt.zip

## Rebuild

`python -m quav.n002_weather` prints the tables in this note.
