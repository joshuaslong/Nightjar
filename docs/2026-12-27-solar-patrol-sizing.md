# Solar patrol aircraft: sizing for 1 kg, 2 kg and 5 kg of sensors

Date: 2026-12-27. Model: `quav/patrol.py`, tables from `quav/patrol_report.py`. Every figure
is model output at sea-level density under a clear sky at 32 degrees north
(the US south-west border). Nothing here has been built or measured.

Scope: an unarmed aircraft that watches and reports. The payload is a camera.

## Answer

**Build for 1 to 2 kg of camera, not 9 to 14 kg (20 to 30 lb).** A 1 kg payload gives a
6 kg (13 lb) aircraft with a 3.3 m
wing that flies 17 hours on a clear midsummer day, against
5 hours with no solar cells. A 12 kg payload
gives a 53 kg (117 lb) aircraft, more than
double the FAA's 55 lb small-drone limit.

Three findings drive that:

1. **Solar pays most on small aircraft.** At midsummer noon the cells make
   139% of what the 1 kg aircraft uses, and
   69% of what the 12 kg aircraft uses.
   Solar roughly triples the small aircraft's midsummer endurance and doubles the large one's.
   Heavier aircraft fly faster and carry hungrier cameras, and wing area does not keep up.
2. **Flying through the night is not practical with a useful camera.** A solar array on these
   wings collects about half of a full day's consumption or less. It only closes on a very large,
   very slow aircraft (see "Overnight").
3. **Extra battery has sharply diminishing returns.** Each added hour costs more weight than
   the last, because the wing, structure and motor all grow to carry the battery.

The existing product to beat is the Kraus Hamdani K1000ULE: 19.3 kg, 5 m span, 2.5 kg payload,
about 24 hours with a typical payload, already bought by the US Army, Navy and Air Force. This
model lands in the same place for that size, which is a useful check and a warning: a 2 kg,
20-hour aircraft would be a copy of an established product. The opening is below it: a
hand-launched 4 to 6 kg aircraft that flies sunrise to sunset, is quiet, and is cheap.

## The aircraft

Each is the NJ-1 layout scaled up, with 65% of the wing under solar cells and
35% of the weight in batteries.

| Payload | All-up weight | Span | Wing area (m2) | Stall (m/s) | Cruise | Propulsion (W) | Total draw (W) | Battery (Wh) |
|---|---|---|---|---|---|---|---|---|
| 1 kg | 5.9 kg (13 lb) | 3.3 m (11 ft) | 0.79 | 10 | 13 m/s (25 kt) | 51 | 76 | 518 |
| 2 kg | 10.7 kg (24 lb) | 4.5 m (15 ft) | 1.43 | 10 | 13 m/s (25 kt) | 89 | 126 | 936 |
| 5 kg | 23.6 kg (52 lb) | 5.9 m (19 ft) | 2.18 | 12 | 16 m/s (30 kt) | 216 | 286 | 2063 |
| 12 kg (reference) | 53.3 kg (117 lb) | 7.6 m (25 ft) | 3.63 | 14 | 18 m/s (35 kt) | 561 | 701 | 4660 |

The 5 kg aircraft lands at 52 lb, just under the 55 lb limit, with
no margin: any weight growth during design puts it over. The 12 kg row is a reference only.

## What solar does

| Payload | Solar at midsummer noon (W) | Share of total draw | Hours a day the sun carries everything | No cells fitted: endurance (h) | Cells fitted, flown in the dark (h) | Midsummer day (h) | Equinox (h) | Midwinter (h) |
|---|---|---|---|---|---|---|---|---|
| 1 kg | 106 | 139% | 6.0 | 5.1 | 5.8 | 16.8 | 13.7 | 9.6 |
| 2 kg | 191 | 151% | 6.6 | 5.6 | 6.3 | 18.3 | 14.9 | 10.5 |
| 5 kg | 292 | 102% | 1.5 | 5.7 | 6.1 | 14.3 | 12.0 | 8.9 |
| 12 kg | 484 | 69% | 0.0 | 5.4 | 5.7 | 11.0 | 9.5 | 7.5 |

"Midsummer day" is the flight time from the best morning launch on a full battery under a clear
sky. Cloud, haze, banking in turns and dust on the cells all reduce it. The cells and their
electronics weigh 0.69 kg per
square metre, which is why an aircraft fitted with cells has to be bigger than one without.

## Overnight

| Case | Weight (kg) | Span (m) | Cruise (m/s) | Sun collected, midsummer day (Wh) | Used in 24 h (Wh) | Midsummer (h) | Equinox (h) |
|---|---|---|---|---|---|---|---|
| 1 kg, as sized above | 5.9 | 3.3 | 13 | 845 | 1828 | 16.8 | 13.7 |
| 1 kg, half the weight in 400 Wh/kg cells | 18.5 | 5.9 | 13 | 2640 | 3759 | 49.2 | 42.4 |
| 1 kg, slow wing: stall 7.5 m/s, 45 % battery | 17.4 | 8.6 | 10 | 4403 | 2571 | continuous | continuous |
| 2 kg, slow wing: stall 7.5 m/s, 45 % battery, 350 Wh/kg | 31.3 | 11.6 | 10 | 7949 | 4308 | continuous | continuous |

The first two rows show the problem is not the battery: the array simply collects less energy
in a day than the aircraft uses, so no battery can carry it through. Flight through the night
needs a wing that is lightly loaded enough to fly on about 100 W, which means stalling near
7.5 m/s and cruising near 10 m/s (19 knots). That aircraft is 17 kg with an 8.6 m wing for a
1 kg camera, cannot make headway in an ordinary breeze, and assumes the same 35 % structure
weight as a small stiff wing, which is optimistic at that span. AtlantikSolar, the research
aircraft that flew 81 hours in 2015, was built this way and flew at its no-payload weight.

## More battery, or a lighter aircraft

Same payload and stall speed, with the battery's share of all-up weight varied.

| Payload | Battery share of weight | All-up weight | Span (m) | Total draw (W) | Battery alone (h) | Midsummer day (h) | Midwinter day (h) |
|---|---|---|---|---|---|---|---|
| 1 kg | 15% | 3.1 kg (7 lb) | 2.4 | 57 | 1.7 | 8.5 | 3.2 |
| 1 kg | 25% | 4.1 kg (9 lb) | 2.8 | 64 | 3.4 | 12.5 | 6.2 |
| 1 kg | 35% | 5.9 kg (13 lb) | 3.3 | 76 | 5.8 | 16.8 | 9.6 |
| 1 kg | 45% | 10.8 kg (24 lb) | 4.5 | 108 | 9.6 | 21.8 | 14.5 |
| 2 kg | 15% | 5.6 kg (12 lb) | 3.2 | 93 | 1.9 | 10.0 | 3.8 |
| 2 kg | 25% | 7.4 kg (16 lb) | 3.7 | 104 | 3.7 | 13.8 | 7.0 |
| 2 kg | 35% | 10.7 kg (24 lb) | 4.5 | 126 | 6.3 | 18.3 | 10.5 |
| 2 kg | 45% | 19.6 kg (43 lb) | 6.0 | 183 | 10.2 | 22.6 | 15.6 |
| 5 kg | 15% | 12.8 kg (28 lb) | 4.4 | 210 | 2.0 | 6.1 | 3.0 |
| 5 kg | 25% | 16.6 kg (37 lb) | 5.0 | 237 | 3.7 | 10.3 | 5.8 |
| 5 kg | 35% | 23.6 kg (52 lb) | 5.9 | 286 | 6.1 | 14.3 | 8.9 |
| 5 kg | 45% | 40.6 kg (89 lb) | 7.8 | 406 | 9.6 | 19.5 | 13.0 |

![Endurance against weight](patrol_battery_trade.png)

For the 1 kg payload, going from 25 % to 35 % battery adds
4 summer hours for
1.8 kg. Going from 35 % to 45 % adds
5 more hours for
4.9 kg, nearly doubling the aircraft. **The light end is the
better buy.** At 25 % battery the 1 kg aircraft weighs 4.1 kg with a
2.8 m wing, close to NJ-1's size, and flies 12 hours
in midsummer and 6 hours in midwinter. Below about 20 % the battery
is too small to bridge morning, evening and passing cloud.

## Noise on the ground

| Payload | Propeller (m) | Cruise rpm | Propeller at 120 m (dBA) | Gliding at 120 m (dB) | Propeller at 300 m (dBA) | Gliding at 300 m (dB) | Silent glide per 200 m of height (min) |
|---|---|---|---|---|---|---|---|
| 1 kg | 0.67 | 1402 | 31 | 18 | 23 | 10 | 6.2 |
| 2 kg | 0.89 | 1038 | 32 | 20 | 24 | 12 | 6.5 |
| 5 kg | 1.18 | 916 | 37 | 26 | 29 | 18 | 5.9 |
| 12 kg | 1.52 | 828 | 42 | 32 | 34 | 24 | 5.2 |

120 m is 400 ft, the normal ceiling for small drones in the US; 300 m is 1,000 ft. The
propeller figures come from a general-aviation formula used far below its range, so read them
as plus or minus 10 dB and as a ranking. A quiet rural night is about 25 dBA and a quiet suburb
by day about 40 dBA. On that basis the 1 kg and 2 kg aircraft are a few dB above a quiet rural
night at 120 m and below it at 300 m, and the 12 kg aircraft is clearly audible at both. Motor and speed-controller
whine are not included and may dominate on the small aircraft. All of them can stop the
propeller and glide silently for about six minutes per 200 m of height, as NJ-1 does. Ion
thrust was not sized here; the earlier study found it no quieter than gliding.

## Cameras that fit

| Payload | Example sensors (maker's published weights) | Build cost class (my judgement, not priced) |
|---|---|---|
| 1 kg | Trillium HD40-LVV, 0.75 kg, 102 mm ball: two daylight cameras and an uncooled thermal camera. NextVision Raptor 360, 0.64 kg: 40x daylight zoom and a 1280x720 uncooled thermal camera. A Trillium HD25 (0.35 kg) leaves room to spare. | Low. Hobby-scale composite airframe, off-the-shelf motor and autopilot. The camera is likely the most expensive part. |
| 2 kg | Trillium HD45 (1.35 kg, continuous-zoom thermal) or HD59 (1.55 to 2.0 kg, 147 mm ball). The HD59 can carry a cooled mid-wave thermal camera, which sees much further at night than the uncooled cameras in the 1 kg class. | Low to medium. A 4.5 m wing needs moulds and a two- or three-piece spar, but is still a two-person hand or bungee launch. |
| 5 kg | Trillium HD80, 4.3 to 5.35 kg, 191 mm ball: 192x daylight zoom, cooled mid-wave thermal with 28x to 40x zoom, optional short-wave infrared. | Medium to high. Catapult or runway, a 6 m wing, and a cooled camera that costs far more than the airframe. |
| 12 kg | Trillium HD95 (7.6 kg) or L3Harris WESCAM MX-8 (under 6.8 kg) with room for a second sensor such as a small radar. The WESCAM MX-10 is 17.3 kg and does not fit. | High. Over the 55 lb limit, so every flight needs a special FAA approval; trailer, ground crew, runway. |

Makers do not publish power draw for these cameras. The model assumes
15 W for 1 kg, 25 W for 2 kg, 50 W for 5 kg, 100 W for 12 kg, including the video
link. Thermal cameras are generally export-controlled, which matters if customers are abroad;
the specific rules were not checked here.

## Where US rules change

- **Under 55 lb (25 kg):** ordinary small-drone rules (FAA Part 107). The pilot must keep the
  aircraft in sight and stay at or below 400 ft unless the FAA grants a waiver. Patrol beyond
  line of sight needs that waiver today, case by case.
- **55 lb and over:** outside Part 107. Each operation needs an exemption under 49 USC 44807.
  This is the line the 12 kg aircraft crosses and the 5 kg aircraft sits against.
- **Part 108, the new rule for routine flight beyond line of sight, is not yet final.** White
  House review ended on 22 December 2026 and publication is expected next. As proposed it
  allows aircraft up to 1,320 lb at or below 400 ft, with lower weight caps on some permit
  types (55 lb or 110 lb), an FAA-accepted airworthiness standard and detect-and-avoid
  equipment. The final text may differ.
- "Higher flying" is the hard part: both the current and the proposed rules centre on 400 ft.
  Government customers can fly their own aircraft under separate public-aircraft approvals;
  I have not checked the current terms of those.

## Corrections to the earlier rough numbers

| Earlier figure | Checked |
|---|---|
| NJ-1's wing could carry 60 to 70 W of solar | About 60 W at midsummer noon, 49 W at the equinox and 29 W in midwinter, from 0.29 m2 of cells. The top of the range is right for one hour of one season. |
| NJ-1 cruises on about 25 W | 22 W is propulsion only. With the camera allowance and avionics it draws 42 W, and 46 W once the cells add 0.31 kg. |
| Solar turns a 4 hour aircraft into an all-day one | Roughly right in summer: 14 hours at midsummer, with the sun carrying the whole load for 5.4 hours. In midwinter the cells never cover the load and it flies 7 hours. |
| A 20 to 30 lb payload means 80 to 120 lb and a 20 to 26 ft wing | Right. 12 kg (26 lb) gives 117 lb and 25 ft with solar and 35 % battery. |
| A good day and night camera weighs 2 to 5 lb | Right: 0.64 to 2.0 kg (1.4 to 4.4 lb) covers everything from the NextVision Raptor to the Trillium HD59 with a cooled thermal camera. |

## Recommendation

1. Aim the next aircraft at a **1 kg camera, about 4 to 6 kg all-up,
   2.8 to 3.3 m span, 25 to 35 % battery, solar on the wing.** It is
   a modest stretch of NJ-1, stays hand-launched, and flies sunrise to sunset in summer.
2. Keep the 2 kg class as the growth step if a customer needs a cooled thermal camera for
   long-range night work. It runs straight into the K1000ULE.
3. Drop the 20 to 30 lb payload. It triples NJ-1's span, crosses the 55 lb line and gets the
   least from solar.
4. Do not promise overnight flight.
5. Before any of this, the cheapest test is to fit cells to one NJ-1 wing panel and measure
   real output in flight against the 60 W predicted.

## How far to trust this

- **Checked against a real aircraft.** For AtlantikSolar (6.93 kg, 5.69 m, 8.6 m/s) this model
  gives 40 W total draw against 35 to
  46 W reported, and 257 W peak solar against
  275 W reported. The 2 kg class at 45 % battery comes out at
  20 kg and
  23
  hours, beside the K1000ULE's 19.3 kg and about 24 hours.
- **Structure is 35% of weight at every size**, NJ-1's figure. Long thin wings
  usually cost more, so the larger aircraft are probably heavier than shown.
- **Batteries at 250 Wh/kg** at pack level, against 200 in the
  NJ-1 baseline. AtlantikSolar flew 251 in 2015.
- **Propulsion is 60 % efficient battery to thrust**, NJ-1's figure. A well-matched large
  propeller could do better.
- **Wing section data stops at a Reynolds number of 500 000**, so the 12 kg wing's drag is
  slightly overstated.
- **Camera ball drag is a rough estimate** (0.4 on 60% of its frontal
  area) and is about a tenth of the total.
- **Wind is ignored.** A 13 m/s (25 knot) cruise is slow for patrol in open country; flying
  faster costs endurance.
- Cruise is at 1.3 times stall speed, the convention used elsewhere in this repository.

## Sources

- Trillium gimbal weights: https://trilliumeng.com/gimbals/all-gimbals
- NextVision Raptor 360: https://www.deltaquad.com/payload/surveillance/nextvision-raptor
- WESCAM MX-8 and MX-10: https://engage.l3harris.com/wescam-mx-8 and
  https://engage.l3harris.com/wescam-mx-10
- K1000ULE: https://www.airforce-technology.com/projects/k1000ule-unmanned-aerial-system-us/ and
  https://designation-systems.net/dusrm/app4/k1000ule.html
- AtlantikSolar: Oettershagen et al., Journal of Field Robotics,
  https://www.doc.ic.ac.uk/~sleutene/publications/JFR_81hFlight_paper_final-1.pdf
- Part 108 status (secondary trackers, read 27 December 2026):
  https://uashield.com/guides/part-108-bvlos-status and https://dronebundle.com/blog/part-108
