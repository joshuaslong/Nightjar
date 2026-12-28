# Multi-day solar aircraft: can a Nightjar stay up through the night?

Date: 2026-12-27. Model: `quav/perpetual.py`, numbers from `quav/perpetual_data.py`, tables
from `quav/perpetual_report.py`. Every sizing figure is model output at sea-level density.
Nothing here has been built or measured. Assumptions are marked where they are used and
listed at the end.

Scope: an unarmed civil aircraft that observes, measures or relays radio. The payload is a
camera.

## Answer

**Yes, it is feasible, as a summer aircraft, and it is worth a staged look. It is not a
year-round product at this size, and it is not new: two aircraft have already done it.**

- **Smallest that flies through the night with a useful margin, carrying the 1 kg camera:**
  10.7 kg (24 lb), 6.0 m (20 ft) span, 4.2 kg of battery. It needs the
  best battery cells sold today. With ordinary lithium-ion cells the same job takes
  20.4 kg (45 lb) and 7.8 m (25 ft).
- **Comfortable size:** 20.4 kg (45 lb), 8.5 m (28 ft) span. It still works at 32 N from
  6 Mar to 7 Oct after its battery has aged to 80 %.
- **With a 0.3 kg camera instead:** 6.4 kg (14 lb) and 4.8 m (16 ft) for the
  smallest, 11.5 kg (25 lb) and 6.5 m (21 ft) for the comfortable one.
- **The smallest one is a demonstrator, not a product.** New, it stays up at 32 N from
  31 Mar to 12 Sep under clear skies. Once its battery has lost a fifth of
  its capacity it has 5% left at dawn at
  midsummer, and one overcast day brings it down.
- **All of them cruise at about 9 m/s (18 knots).**
  That is the price of flying on 82 to 125 W. In a wind stronger than
  that they go backwards.

## How the others did it

**AtlantikSolar (ETH Zurich): 81.5 hours, 14 to 17 July 2015, Rafz, Switzerland, 47.6 N.**
It is a 6.93 kg aircraft with a 5.69 m straight wing only 0.305 m wide, hand-launched. Four
things made the flight work, all from the team's paper:

1. **It needed very little power.** About 42 W in level flight, because it flew at 8.6 m/s
   on a long narrow wing.
2. **42 % of its weight was battery** (2.92 kg, 733 Wh, 251 Wh/kg) and only 22 % was
   structure (1.52 kg).
3. **88 SunPower silicon cells covered about 79 % of the wing** and gave up to 275 W, six
   times what it drew.
4. **It carried no payload**, and it flew in fine July weather at a latitude where the
   midsummer night is short (8.6 hours of darkness on those dates).

The battery never fell below 35 % and was full again by about noon each day. The team's
own analysis says a 0.8 kg, 10 W payload would make continuous flight "barely feasible in
mid-June" at that size. (That last point is from a summary of the paper's later sections,
not text I read directly.)

**Kraus Hamdani K1000ULE: 26 hours in 2021, and a claimed 75 hours 53 minutes in 2023.**
It is 19.3 kg with a 5 m wing and carries up to 2.5 kg at 30 to 40 knots. It is a
sailplane with solar cells on the wing, lithium-ion batteries and a folding propeller. Its
distinctive trick is software that finds rising air and circles in it with the motor off,
as a glider pilot does; the company says the motor is needed about 20 % of the time in
good conditions. The 26 hour flight was under continuous thrust without soaring. The
75 hour flight, at the Pendleton test range in Oregon in late July 2023, is the company's
claim; the international record body had not confirmed it when the trade press reported
it. It launches from the roof of a moving car and lands on a skid. I found no published
battery weight, cell type or glide figures, so I cannot say how much of its endurance is
sun and how much is rising air.

**Others that have flown through several nights:**

| Aircraft | Size | Longest flight | Note |
|---|---|---|---|
| SoLong (AC Propulsion) | about 13 kg | 48 hours, 2005 | The record AtlantikSolar beat |
| Zephyr 6 and 7 (QinetiQ) | 53 kg (Zephyr 7) | 82 hours in 2008, 14 days in 2010 | Stratosphere |
| Zephyr 8 (Airbus) | 60 kg, 25 m span, 5 kg payload | 64 days, June to August 2022 | Lost in turbulence at 17 km; gallium arsenide cells, 435 Wh/kg silicon-anode cells |
| Skydweller | 236 ft span, 800 lb payload | 73 hours, 2025, with the US Navy | A converted crewed aircraft |

Every one of these is either a stratospheric aircraft, which climbs above the weather, or a
low-altitude aircraft that flew in summer.

### Checking the summary you were given

| Claim | Checked |
|---|---|
| AtlantikSolar weighed about 15 lb, the same as N-001 | Right: 6.93 kg (15.3 lb) against N-001's 6.9 kg. But it carried no camera and N-001 carries 1 kg. |
| It flew 81 hours straight in 2015 | Right: 81.5 hours. |
| The K1000ULE flies about 24 hours | Understated. 26 hours in 2021, and the company claims 75 hours 53 minutes in 2023. |
| Staying up for days would set you apart from most products | Only partly. The nearest existing product already claims three days, and is in US military service. |
| Climbing in the afternoon and gliding after dark helps | It helps a little. See "Trading height for time": 1,000 m buys 49 minutes. |
| The hard parts are winter, cloud and wind | Right, and battery ageing belongs on the list. |

## How far to trust the model

| AtlantikSolar, mid-July at 47.6 N | This model | Reported |
|---|---|---|
| All-up weight (kg) | 6.87 | 6.93 |
| Structure (kg) | 1.51 | 1.52 (calibrated to this) |
| Stall speed (m/s) | 7.3 | 7.4 |
| Power in level flight at night (W) | 39 | 35 to 46, mean 44 |
| Lowest battery charge at dawn | 44% | 35% to 43% |
| Battery full again (solar time) | 10.2 h | 11.9 h |

The model is slightly optimistic by day: the real aircraft was full again about
1.7
hours later than predicted, because in real air it drew 44 W at night and 54 W by day
against a still-air figure of 39 W. All sizing below therefore adds 15 % to the propulsion
power, which matches the night figure. Daytime turbulence costs more than that and is not
included.

## Why the earlier study said 17 kg and AtlantikSolar weighs 7 kg

The [solar patrol study](2026-12-27-solar-patrol-sizing.md) found that overnight flight with
a 1 kg camera needed 17.4 kg and 8.6 m. Both numbers are right for their own assumptions.
This table walks from one to the other.

| Assumption added (each row keeps the ones above) | Lightest aircraft (kg) | Span (m) | Draw (W) | Battery share |
|---|---|---|---|---|
| AtlantikSolar's own case: no payload, 47.6 N in mid-July, built as a research aircraft | 3.0 | 3.0 | 26 | 41% |
| Move it to 32 N at midsummer, where the night is longer | 3.1 | 3.0 | 27 | 43% |
| Draw 15 % more power than still-air theory, as it did in flight | 3.6 | 3.2 | 30 | 46% |
| Build the structure 30 % heavier, as a product that is handled and repaired | 4.1 | 3.5 | 33 | 44% |
| Carry the 1 kg camera and its 15 W, day and night | 11.1 | 5.8 | 88 | 43% |
| Cover 65 % of the wing with cells instead of 80 % | 11.0 | 6.0 | 84 | 42% |
| Use only 85 % of the battery | 14.5 | 6.8 | 103 | 46% |
| Cruise at 1.3 times stall speed instead of 1.16 | 14.9 | 6.5 | 110 | 48% |

Three things explain it:

1. **AtlantikSolar was far bigger than the minimum for its own job.** The lightest aircraft
   that just lasts its night with no payload is about 3 kg. The team
   built 6.93 kg to carry margin: 35 % left at dawn and about six hours of spare charging time.
2. **The camera is most of the difference.** Adding 1 kg and 15 W takes the lightest
   aircraft from 4.1 kg to 11.1 kg. The camera
   runs all night, so its 15 W and the 8 W of avionics are 26%
   of everything the aircraft draws, and each kilogram of payload needs about
   7 kg of aircraft to carry it.
3. **The earlier study used cautious daytime assumptions.** Cells on 65 % of the wing, 85 %
   of the battery usable, and a cruise at 1.3 times stall speed bring this model to
   14.9 kg. The rest of the gap to 17.4 kg is structure: the earlier
   study took 35 % of weight, and this one weighs the structure from AtlantikSolar's
   figures plus 30 %, which comes to 23%.

The latitude matters less than expected at midsummer: the night at 32 N is
1.3 hours longer than AtlantikSolar's, but the sun is higher by day.

## Sizing

Three requirements, all at 32 N on 21 June with 15 % added to propulsion power:

- **On paper:** a clear day pays back the night and the battery reaches zero at dawn.
- **Useful margin:** a quarter of the battery is left at dawn, and the day collects 1.5 times
  what the night took.
- **Comfortable:** it also stays up at the September equinox with an aged battery (80 %
  capacity, cells at 95 %) and on a midsummer day with only 70 % of clear-sky sunlight,
  with 15 % left at dawn.

| Payload | Requirement | Silicon cells, ordinary lithium-ion | Silicon cells, silicon-anode battery | Gallium arsenide cells, silicon-anode battery |
|---|---|---|---|---|
| 1 kg camera | On paper | 11.1 kg, 5.8 m | 7.7 kg, 4.8 m | 6.7 kg, 4.2 m |
| 1 kg camera | Useful margin | 20.4 kg, 7.8 m | 10.7 kg, 6.0 m | 9.1 kg, 5.0 m |
| 1 kg camera | Comfortable | does not close | 20.4 kg, 8.5 m | 15.2 kg, 7.0 m |
| 0.3 kg camera | On paper | 6.6 kg, 4.5 m | 4.4 kg, 3.5 m | 4.0 kg, 3.2 m |
| 0.3 kg camera | Useful margin | 11.5 kg, 6.0 m | 6.4 kg, 4.8 m | 5.4 kg, 4.0 m |
| 0.3 kg camera | Comfortable | does not close | 11.5 kg, 6.5 m | 8.9 kg, 5.5 m |
| no payload | On paper | 4.6 kg, 3.8 m | 3.1 kg, 3.0 m | 2.8 kg, 3.0 m |
| no payload | Useful margin | 7.9 kg, 5.2 m | 4.5 kg, 3.8 m | 3.8 kg, 3.5 m |
| no payload | Comfortable | does not close | 8.0 kg, 5.8 m | 6.1 kg, 4.5 m |

"Does not close" means no aircraft up to 15 m span met the requirement with a stall speed
at or below 9 m/s. Reading the table:

- **The battery matters more than the solar cells.** Going from 250 to 350 Wh/kg roughly
  halves the aircraft. Going on to gallium arsenide cells saves a further 15 to 25 %.
- **Payload sets the size almost in proportion.** The 0.3 kg camera needs about 60 % of
  the aircraft the 1 kg camera does.
- **A comfortable aircraft is about twice the smallest one.**

### The two aircraft

Both use silicon cells on 80 % of the wing and a silicon-anode battery at 350 Wh/kg.

|  | Smallest | Comfortable | Smallest, 0.3 kg camera |
|---|---|---|---|
| All-up weight | 10.7 kg (24 lb) | 20.4 kg (45 lb) | 6.4 kg (14 lb) |
| Span | 6.0 m (20 ft) | 8.5 m (28 ft) | 4.8 m (16 ft) |
| Wing area (m2) and aspect ratio | 2.25, 16 | 4.52, 16 | 1.41, 16 |
| Mean chord (m) | 0.38 | 0.53 | 0.30 |
| Stall and cruise (m/s) | 8.0 and 9.3 (18 kt) | 7.8 and 9.0 (18 kt) | 7.8 and 9.1 (18 kt) |
| Battery | 4.2 kg, 1464 Wh, 39% of weight | 8.5 kg, 2987 Wh, 42% of weight | 2.5 kg, 875 Wh, 39% of weight |
| Structure | 2.6 kg, 24% of weight | 6.0 kg, 30% of weight | 1.5 kg, 23% of weight |
| Solar cells | 1.80 m2, 1.2 kg, 360 W in full sun | 3.61 m2, 2.5 kg, 723 W in full sun | 1.13 m2, 0.8 kg, 226 W in full sun |
| Payload, avionics, wiring, propulsion (kg) | 1.0, 0.6, 0.7, 0.4 | 1.0, 0.6, 0.9, 0.8 | 0.3, 0.6, 0.5, 0.3 |
| Draw in still air, and as sized with 15 % added (W) | 82 and 91 | 125 and 140 | 49 and 54 |
| Sun collected on a clear 21 June at 32 N (Wh) | 2962 | 5944 | 1856 |
| Used in 24 hours (Wh) | 2185 | 3360 | 1308 |
| Hours a night on the battery | 13.4 | 12.8 | 13.3 |
| Battery left at dawn | 25% | 45% | 25% |
| Battery full again (solar time) | 12.8 h | 11.4 h | 12.5 h |

**Wing shape.** A straight, narrow wing with an aspect ratio near 16, like AtlantikSolar's
18.7. The search tried 14 to 21 and preferred 16: narrower wings have less drag but the spar
gets heavy quickly and there is less chord to lay cells on. A constant chord of
0.38 to 0.53 m takes three rows of
standard 125 mm cells with no cut cells.

**Cells.** Silicon cells of the SunPower type (23.7 % as a finished module, 0.59 kg per m2,
AtlantikSolar's measured figures) are the sensible first choice. Thin-film gallium arsenide
is lighter and about a fifth more efficient, and shrinks the aircraft 15 to 25 %, at
something like twenty times the price. The efficiency and weight I used for it
match what MicroLink Devices publishes for its solar sheets (over 30 %, 250 W per m2 at more than
700 W/kg, so about 0.36 kg per m2). The price is unverified.

**Battery.** This is the choice that decides the project. Ordinary lithium-ion cells in a
pack give about 250 Wh/kg, which AtlantikSolar already flew in 2015. Silicon-anode cells
are sold at 435 Wh/kg (the figure quoted for Zephyr's Amprius cells); I assumed 350 Wh/kg
once built into a pack, and I assumed they last fewer cycles. The maker's Q4 2026
catalogue lists a 390 Wh/kg cell at 500 cycles and a 445 Wh/kg cell at 300, so both roughly hold. An aircraft that cycles its battery every night
ages it faster than almost any other use.

## Trading height for time

| Aircraft | Height gained in the afternoon | Minutes of motor-off glide after dusk | Change in battery left at dawn | Same as adding this much battery (kg) |
|---|---|---|---|---|
| Smallest | 120 m (394 ft) | 6 | +0.5% | 0.02 |
| Smallest | 1000 m (3,281 ft) | 49 | +3.8% | 0.16 |
| Smallest | 3000 m (9,843 ft) | 148 | +11.4% | 0.48 |
| Comfortable | 120 m (394 ft) | 7 | +0.4% | 0.04 |
| Comfortable | 1000 m (3,281 ft) | 55 | +3.6% | 0.30 |
| Comfortable | 3000 m (9,843 ft) | 164 | +10.7% | 0.91 |

Height is a poor battery. One kilometre of height stores 2.7 Wh
for each kilogram of aircraft, the same as a battery weighing
1.8% of the aircraft. Climbing 1,000 m on spare afternoon sun
buys about 49 minutes with the motor off, out of a
13 hour night. It is worth doing where the airspace allows, because the sun
that pays for it would otherwise be wasted once the battery is full. Under the ordinary US
400 ft ceiling it is worth six minutes.

Rising air by day is the bigger free gain, and it is what the K1000ULE is built around. It
is not modelled here. It also works against you: AtlantikSolar's 30 % higher daytime draw
was mostly sinking and rough air.

## Where and when it stays up

![Where and when it stays up](perpetual_map.png)

Dates between which each aircraft stays up under a clear sky with at least 10 % left at dawn:

| Latitude | Smallest, new | Smallest, aged | Comfortable, new | Comfortable, aged |
|---|---|---|---|---|
| 25 N (south Florida, south Texas) | 19 Mar to 24 Sep (190 days) | never | 11 Feb to 29 Oct (261 days) | 18 Feb to 23 Oct (248 days) |
| 32 N (south-west border) | 31 Mar to 12 Sep (166 days) | never | 1 Mar to 12 Oct (226 days) | 6 Mar to 7 Oct (216 days) |
| 40 N (Denver, Philadelphia) | 12 Apr to 31 Aug (142 days) | never | 17 Mar to 26 Sep (194 days) | 21 Mar to 21 Sep (185 days) |
| 47 N (Seattle, North Dakota) | 22 Apr to 21 Aug (122 days) | 8 Jun to 5 Jul (28 days) | 29 Mar to 13 Sep (169 days) | 2 Apr to 10 Sep (162 days) |

Further north the summer nights are shorter but the season is too. Further south the season
is longer. Nothing at this size stays up through a US winter: on 21 December at 32 N the
comfortable aircraft collects
61% of what it
uses in a day.

### Ageing

| Battery capacity left | Smallest: charge at dawn, midsummer | Comfortable: charge at dawn, midsummer |
|---|---|---|
| 100% | 25% | 45% |
| 90% | 15% | 35% |
| 80% | 5% | 25% |
| 70% | comes down before dawn | 15% |

Cells are taken at 95 % of new in every row but the first. The smallest aircraft has no
room for an aged battery. The comfortable one is sized for it.

### Cloud

| Aircraft | Least sunlight, every day, that still pays the night back | Days in a row at half sun (thin cloud) it flies through | Days in a row at a quarter sun (overcast) it flies through |
|---|---|---|---|
| Smallest, new | 76% | 1 (down after 61 h) | 0 (down after 42 h) |
| Smallest, aged | 80% | 0 (down after 41 h) | 0 (down after 38 h) |
| Comfortable, new | 58% | 3 (down after 113 h) | 1 (down after 61 h) |
| Comfortable, aged | 61% | 1 (down after 67 h) | 1 (down after 56 h) |

Each run starts with a full battery at noon. Thin cloud is survivable for the comfortable
aircraft; a properly overcast day is roughly one day's grace and no more. In practice the
aircraft has to be brought home ahead of a front, which means a forecast and a landing site
within reach at 9 m/s.

### Wind

| Aircraft | Airspeed held all day and night | Draw (W) | Hours on a full battery alone | Clear midsummer day still pays for it |
|---|---|---|---|---|
| Smallest | 9 m/s (18 kt) | 91 | 16 | yes, 25% left at dawn |
| Smallest | 12 m/s (23 kt) | 102 | 14 | yes, 15% left at dawn |
| Smallest | 15 m/s (29 kt) | 135 | 11 | no |
| Smallest | 18 m/s (35 kt) | 202 | 7 | no |
| Comfortable | 9 m/s (18 kt) | 140 | 21 | yes, 45% left at dawn |
| Comfortable | 12 m/s (23 kt) | 156 | 19 | yes, 38% left at dawn |
| Comfortable | 15 m/s (29 kt) | 215 | 14 | yes, 12% left at dawn |
| Comfortable | 18 m/s (35 kt) | 347 | 9 | no |

This is the hard limit on usefulness. To hold position against a 15 m/s (29 knot) wind the
smallest aircraft needs more power than a clear midsummer day gives it. I did not pull
wind statistics for specific sites, so I cannot say how many days a year that is, but winds
of 10 m/s and more a few hundred metres up are ordinary over open country. The sizing also
assumes sea-level air; from a field at 1,500 m the aircraft needs about 8 % more power.

## Launch and landing

- **Smallest (11 kg, stall 8 m/s):** AtlantikSolar was thrown by hand
  at 6.9 kg. At this weight the N-001 bungee cradle is the safer assumption. The
  6 m wing breaks into three panels.
- **Comfortable (20 kg, stall 8 m/s):** a bungee rail or a
  car-roof launch, which is what the K1000ULE uses at 19.3 kg.
- **Landing:** on a belly skid on grass, with the propeller folded and the cells on the
  upper surface out of harm's way. A wing this light is most at risk on the ground and in
  the last metre of the landing, and a multi-day flight may have to land at night or in
  the wind it was recalled for.

## US rules that matter for a flight this long

- **Under 55 lb, so ordinary small-drone rules (Part 107) apply**, and both aircraft qualify.
  Those rules require the pilot to keep the aircraft in sight and stay at or below 400 ft.
  Night flight is allowed with anti-collision lights. A multi-day flight out of sight needs
  a waiver, granted case by case.
- **Crew, not aircraft, is the practical limit.** Someone has to be responsible for the
  aircraft for every hour of a three-day flight, in shifts.
- **The 400 ft ceiling rules out trading height for time** without a specific approval.
- **Part 108, the new rule for routine flight out of sight, is still not published** as of
  28 December 2026: the Federal Register lists no final rule. White House review finished on
  22 December. As proposed in August 2025 (section 108.805) it limits wingspan to 25 ft, weight to
  1,320 lb and speed to 87 knots, and keeps the 400 ft ceiling. The comfortable aircraft's wing is
  28 ft, so it would not qualify for routine flight out of sight unless the final rule differs.
- **The realistic place for a first multi-day flight is an FAA test site** such as
  Pendleton, where the K1000ULE flew its 75 hours.
- Thermal cameras are generally export-controlled; not checked here.

## Rough cost

My judgement, not quotes. The cell and battery prices per watt and per kWh are unverified.

| Aircraft | Silicon cells, bare | Silicon-anode battery | Gallium arsenide cells instead |
|---|---|---|---|
| Smallest | $2,133 | $2,928 | $42,660 |
| Comfortable | $4,281 | $5,974 | $85,616 |

- A first flying prototype of the smallest aircraft: roughly $20,000 to $40,000 in parts,
  of which the camera is the largest single item, before moulds and labour.
- Moulds for a 6 m wing: roughly $30,000 to $80,000 once.
- Gallium arsenide cells would cost more than everything else on the aircraft together.
- A battery replaced every few hundred nights is a running cost a daytime aircraft does not have.

## The hardest engineering risk

**Building the wing as light as the model assumes, and having it survive real handling and
weather.** The model's structure is 24% to
30% of all-up weight, taken from one research aircraft
with 30 % added. N-001 is at 35 %. At 35 % the comfortable aircraft would be much heavier, and
I have not shown that it would close at all. The structure rule here is two terms fitted to a single data point and
has not been through `quav/n001_structure.py`.

Behind it, in order: battery life under nightly deep cycling; surviving wind and rough air
at 9 m/s; and bringing a fragile 8 m aircraft down safely at night.

## What would make it different

Flying through the night is not the difference: AtlantikSolar did it in 2015 and the
K1000ULE claims it now. What neither offers:

- **Small and hand-portable with a real camera.** The K1000ULE is 19 kg, car-launched and
  sold to the military. AtlantikSolar was a research aircraft with no payload on its record
  flight. A 11 kg aircraft that carries a 1 kg stabilised camera through a
  summer night sits between them.
- **Quiet.** A 82 W aircraft at 9 m/s should be quieter than N-001.
  That is not calculated here; the noise tools already in this repository would do it.
- **A civil price.**

The honest weakness is the same for all of them: summer only, fair weather only, slow.

## Recommendation

**Pursue it as a second-stage project behind N-001, in three steps, and stop at any step
that fails.**

1. **Do not start with a multi-day aircraft. Start by measuring.** Fit cells to an N-001
   wing panel and fly a battery through simulated nightly cycles on the bench. That
   settles the two numbers this study leans on hardest, real array output and real
   battery life, for a few thousand dollars.
2. **Then build the smallest aircraft with the 0.3 kg camera** (6.4 kg (14 lb),
   4.8 m (16 ft)). It is close to N-001's weight, reuses its launcher and avionics, and
   one dusk-to-dusk flight at a test site proves the claim.
3. **Only then decide on the comfortable aircraft** for the 1 kg camera
   (20.4 kg (45 lb), 8.5 m (28 ft)), which is the one that could be a product. Sell it as
   "stays up for days from Mar to Oct in fair weather", not
   as an aircraft that never lands.

Do not pursue it if the plan depends on year-round or all-weather flight, or on carrying
more than about 1 kg. Neither closes at a size under 55 lb.

## Assumptions

- **Propulsion is 60 % efficient battery to thrust**, as elsewhere in this repository
  (AtlantikSolar measured 62 %), with 15 % added to propulsion power for real air.
- **Cruise at 1.16 times stall speed**, AtlantikSolar's ratio. This is a
  thin margin and suits calm air. The rest of the repository uses 1.3.
- **Maximum lift coefficient 1.2**, stall speed no higher than 9 m/s.
- **Structure:** 0.52 kg per m2 of wing for skins, tail and pod, plus a spar that
  scales with weight times span squared over chord, fitted to AtlantikSolar's 1.52 kg and
  multiplied by 1.3. The 60/40 split and the 1.3 are my assumptions.
- **Avionics 0.6 kg and 8 W, wiring 0.11 kg per metre
  of span, propulsion 4% of weight**, from AtlantikSolar's weight table.
- **Camera: 1 kg and 15 W, or 0.3 kg and 5 W**, running day and night. Makers do not
  publish power draw.
- **Sunlight:** clear sky at sea level on a level wing, the same formula as the patrol
  study. Cells deliver 84% of their rated efficiency at the battery; charging
  is 95% efficient.
- **The whole battery is usable when new.** Margin is carried as charge left at dawn.
  Cold nights, which reduce capacity, are not modelled.
- **Not modelled:** rising and sinking air, wind, turns, the weight of a parachute or
  landing gear, temperature, altitude above sea level.

## Sources

- AtlantikSolar: Oettershagen et al., "Design of small hand-launched solar-powered UAVs:
  From concept study to a multi-day world endurance record flight", Journal of Field Robotics,
  https://www.doc.ic.ac.uk/~sleutene/publications/JFR_81hFlight_paper_final-1.pdf and
  https://robohub.org/solar-powered-flight-for-81-hours-a-new-endurance-world-record
- K1000ULE: https://www.airforce-technology.com/projects/k1000ule-unmanned-aerial-system-us/ ,
  https://designation-systems.net/dusrm/app4/k1000ule.html ,
  https://www.defenseone.com/technology/2021/07/bird-mimicking-electric-drone-hits-new-endurance-record/183906/
  and https://flightglobal.com/military-uavs/solar-uav-breaks-endurance-record-with-three-day-flight/154446.article
- Zephyr: https://www.wikiwand.com/en/articles/Airbus_Zephyr
- Skydweller: https://www.usff.navy.mil/Press-Room/News-Stories/Article/4354688/navy-demonstrates-multi-day-solar-uas-flight/
  and https://electrek.co/2025/08/14/massive-skydweller-solar-drone-flies-for-days-on-end-without-recharging/
- Amprius cells: "over 435 Wh/kg" in https://amprius.com/corporate-announcements/amprius-silicon-nanowire-lithium-ion-batteries-power-airbus-zephyr-s-haps-solar-aircraft
  and the Q4 2026 catalogue, https://amprius.com/documents/Amprius_Product_Catalog.pdf
- Gallium arsenide solar sheets, MicroLink Devices: https://mldevices.com/photovoltaics-2/
- Part 108 as proposed, Federal Register, 7 August 2025, section 108.805:
  https://www.federalregister.gov/documents/2025/08/07/2025-14992/normalizing-unmanned-aircraft-systems-beyond-visual-line-of-sight-operations
- Part 108 review finished, AVweb, 24 December 2026: https://avweb.com/aviation-news/part-108-clears-white-house-review/
- Part 108 status (secondary trackers, read 27 December 2026):
  https://dronebundle.com/blog/part-108 , https://thedronegeek.com/2026/12/23/faa-part-108-bvlos-rule-update/
  and https://www.flyusi.org/guides/get-108-ready
