# Source check of the N-001, N-002, multi-day solar and weather reports

Date: 2026-12-28. Every fact the four reports marked as unchecked, from memory, from a text
extraction or from a blocked page was looked up at its original source where one could be reached.
Re-runs use the N-002 model unchanged (`quav/n002_verify.py`).

## Answer

**No figure that the designs are built on was wrong. Two things that were only suspected are now
confirmed and matter: the proposed rule for flight out of sight limits wingspan to 25 ft, which
N-002 exceeds, and a storm's wind reaches much further than the 20 mile stand-off.**

- **The Amprius cell figures are right.** The data sheet page itself reads 11.05 Ah, 37.57 Wh,
  97.3 g, 390 Wh/kg and 500 cycles, exactly as the text extraction gave them.
- **The 25 ft span limit is real.** It is in section 108.805 of the proposed Part 108. N-002's wing
  is 30 ft. Held to 25 ft, the best N-002 stays up 99 days a year with an aged battery in place of
  173. The final rule is still not published and may differ.
- **Thunderstorms reach 12 to 18 km**, not the 12 to 16 km I gave from memory. The conclusion
  stands: N-002 can hold 8 km at best.
- **One weather figure was wrong for the season that matters.** I gave the wind at 5 km as
  commonly 15 to 25 m/s. Over Tucson that is true in spring. In July and August it is about 6 m/s.
- **A storm's outflow reaches 50 miles or more** at 10 to 15 m/s, by the FAA's glider handbook.
  N-002 cruises at 9 m/s and holds against 15, so 20 miles is not a safe distance for it.

## What was checked

| Fact in the reports | Was | Source says | Effect |
|---|---|---|---|
| Amprius SA504: 11.05 Ah, 37.57 Wh, 97.3 g, 390 Wh/kg, 500 cycles | Text extraction of the catalogue | The same, on the data sheet page. Minimum capacity is 36.72 Wh; weight is plus or minus 2 g | None on the design |
| Whether the SA504 must be held under pressure | Not checked | No. The sheet asks for none and its cycle chart shows about 560 cycles without and 590 with | Removes a doubt about the 15 % pack overhead |
| Charging in the cold | Not checked | Charge 0 to 45 C, discharge -20 to 60 C | Confirms a cold dawn needs a heater or a late start |
| Part 108 span limit of 25 ft | One secondary tracker | Proposed section 108.805: span 25 ft, weight 1,320 lb, speed 87 knots | N-002 (30 ft) and the 50 and 55 lb versions (36 and 37 ft) would not qualify |
| Part 108 status | Secondary trackers that disagreed | Review finished 22 December 2026; no final rule in the Federal Register on 28 December | None yet |
| Thunderstorm tops | 12 to 16 km, from memory | 12 to 18 km (NOAA) | None |
| Wind at 5 km | 15 to 25 m/s, from memory | Tucson at 5.8 km: 17 m/s typical in March and April, 6 m/s in July and August | In high summer it could hold station at height; in spring it could not |
| Freezing level | 4.5 to 5 km in summer, from memory | Tucson: 4.7 to 4.9 km June to September; 3.3 to 3.7 km in March and April | Summer figure right. Spring ice and cold start lower than the report implied |
| Spring is the windy season | From memory | Tucson soundings agree at every height | None |
| South-west monsoon dates | From memory, page not opened | 15 June to 30 September (National Weather Service) | None |
| Stay 20 miles from severe storms | Unsourced | FAA circular 00-24C says so. The FAA glider handbook adds winds of 20 to 30 knots 50 miles or more from large storms, and outflow of 20 to 40 knots, sometimes over 60 | The stand-off for N-002 must be set by its own wind limit and is larger than 20 miles |
| MetPASS planner results | Abstract only | Full paper: 106 hours cut to 53 (52 in the abstract); inputs as described | None |
| Zephyr break-up quotes | A summary page | Quotes match. The heights were 5,200 and 8,700 ft | None |
| Gallium arsenide cells: 29 %, 0.35 kg per m2 | Assumed from makers' claims | MicroLink solar sheets: over 30 %, 250 W per m2 at over 700 W/kg, so about 0.36 kg per m2 | None. The +50 days in the N-002 table stands as a maker's claim |
| Silicon-anode cells at 435 Wh/kg | Quoted second hand | Amprius, 2018: "over 435 Wh/kg". Its Q4 2026 catalogue tops out at 445 Wh/kg | None |
| Camera: 750 g, 102 x 152 mm, 15 W average, 75 W peak | Listed as published | Trillium HD40-LVV data sheet, the same | None |
| Solar cell: 3.64 W, 23.7 %, 0.62 V, 165 micron | Listed as published | Maxeon data sheet, the same | None |
| Motor: 128 g, 0.27 ohm, 0.4 A idle, 15 A and 720 W for 180 s | Listed as published | Maker's page, the same | None |
| AtlantikSolar: 6.93 kg, 5.69 m, 251 Wh/kg, 23.7 %, 1.52 kg structure, 62 % | Listed as published | The paper, the same | None |

## What changes in the results

| Case | Weight | Span | Battery | Stays up, new battery | Stays up, aged battery |
|---|---|---|---|---|---|
| N-002 as designed | 20.3 kg (45 lb) | 9.00 m (30 ft) | 78 cells, 2930 Wh | 21 Mar to 22 Sep (186 days) | 27 Mar to 15 Sep (173 days) |
| Wing held to 25 ft (7.62 m), any weight to 55 lb | 19.0 kg (42 lb) | 7.62 m (25 ft) | 78 cells, 2930 Wh | 22 Apr to 21 Aug (122 days) | 3 May to 9 Aug (99 days) |
| N-002 with cells at the data sheet's minimum capacity | 20.3 kg (45 lb) | 9.00 m (30 ft) | 78 cells, 2864 Wh | 21 Mar to 22 Sep (186 days) | 4 Apr to 8 Sep (158 days) |
| Best at 45 lb on the 445 Wh/kg SA147 cell (preliminary data) | 20.4 kg (45 lb) | 10.50 m (34 ft) | 186 cells, 2790 Wh | 21 Feb to 19 Oct (241 days) | 26 Feb to 14 Oct (231 days) |

- **The span limit is the largest finding.** With a 25 ft wing, more weight does not help: the
  best aircraft is 42 lb, and its aged season is 3 May to 9 August. If the final rule keeps the
  limit, N-002 as drawn needs a waiver for every flight out of sight, as it does today. The season
  the study promised needs 36 ft.
- **The minimum-capacity cell costs about two weeks** with an aged battery and nothing with a new
  one. A pack built from cells at the low end of the tolerance is a real case.
- **A better cell is in the same catalogue.** The SA147 is 445 Wh/kg against 390. In the model it
  adds about eight weeks at the same weight, because the lighter battery pays for a longer wing.
  Treat it as a lead and not a result: its data sheet is marked preliminary, it gives 300 cycles
  where the SA504 gives 500, the pack needs 186 small cells, and the wing it wants is 34 ft with an
  aspect ratio of 21, which this model does not check for twist or flutter.
- **Weather.** The height table is unchanged. What changes is where the risks sit in the year.
  Spring has the strong winds aloft and a freezing level near 3.5 km. High summer has light winds
  aloft, a freezing level near 4.8 km, and the storms.

### Tucson soundings, 1996 to 2026

Wind speed in m/s, typical and the worst tenth of soundings, by height above sea level. Tucson is
at 0.8 km.

| Month | 1.5 km | 3.1 km | 5.8 km | Freezing level (km) |
|---|---|---|---|---|
| March | 5 / 11 | 9 / 16 | 17 / 33 | 3.4 |
| April | 6 / 11 | 9 / 16 | 17 / 31 | 3.7 |
| May | 6 / 10 | 8 / 14 | 13 / 25 | 4.2 |
| June | 6 / 10 | 6 / 12 | 9 / 20 | 4.8 |
| July | 4 / 8 | 5 / 8 | 6 / 12 | 4.9 |
| August | 4 / 8 | 4 / 8 | 6 / 11 | 4.9 |
| September | 4 / 9 | 6 / 11 | 8 / 17 | 4.7 |

The tropopause over Tucson in July and August is at about 16.4 km, which is where the tallest
storms stop.

## Still not checked

- **How fast storms travel** (20 to 55 km/h) and **desert thermal strength** (3 to 5 m/s). I found
  no primary source that states either.
- **Prices** of solar cells and silicon-anode batteries. No maker publishes them.
- **Power of the video link and avionics** (6 W and 10 W), which are assumptions with no source.
- **The K1000ULE's 75 hour flight**, which is still the company's claim.
- **Export rules for thermal cameras.**

## Pages that could not be reached

| Host | What it held | What happened |
|---|---|---|
| www.atsb.gov.au | The Zephyr investigation | The connection fails. The quotes were confirmed from Australian Defence Magazine's report of it |
| web.archive.org | Stored copies | The connection is reset |
| iarpa.gov | A MicroLink presentation | Refused (403). MicroLink's own page was used |
| www.businesswire.com | An Amprius press release | Refused (403). Not needed |
| avinc.com | The Puma 3 data sheet linked from the N-001 report | The page has moved (404). Not a figure the designs use |

## Sources

- Amprius product catalogue, Q4 2026, data sheets AMP-TDS-SA504-R1 and AMP-TDS-SA147-P0: https://amprius.com/documents/Amprius_Product_Catalog.pdf
- Amprius on Zephyr, "over 435 Wh/kg": https://amprius.com/corporate-announcements/amprius-silicon-nanowire-lithium-ion-batteries-power-airbus-zephyr-s-haps-solar-aircraft
- Part 108 as proposed, Federal Register, 7 August 2025, section 108.805: https://www.federalregister.gov/documents/2025/08/07/2025-14992/normalizing-unmanned-aircraft-systems-beyond-visual-line-of-sight-operations
- Part 108 review finished, AVweb, 24 December 2026: https://avweb.com/aviation-news/part-108-clears-white-house-review/
- Thunderstorm height, NOAA JetStream: https://www.noaa.gov/jetstream/thunderstorms/life-cycle-of-thunderstorm
- FAA Advisory Circular 00-24C, Thunderstorms: https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC%2000-24C.pdf
- FAA Glider Flying Handbook, chapter 9, soaring weather: https://www.faa.gov/regulations_policies/handbooks_manuals/aviation/glider_handbook/gfh_chapter_9.pdf
- Monsoon dates, National Weather Service Flagstaff: https://www.weather.gov/fgz/MonsoonInfo
- Tucson soundings, NOAA Integrated Global Radiosonde Archive, station USM00072274: https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/USM00072274-data.txt.zip
- MetPASS, Oettershagen and others: https://arxiv.org/abs/1711.10328
- Zephyr break-up, Australian Defence Magazine quoting the investigators: https://www.australiandefence.com.au/events/awards/report-outlines-how-airbus-zephyr-uav-disintegrated-over-wa
- MicroLink Devices solar sheets: https://mldevices.com/photovoltaics-2/
- Trillium HD40 data sheet: https://www.trilliumeng.com/uploads/documents/Trillium-HD40-2026.pdf
- Maxeon cell data sheet: https://midsummerwholesale.co.uk/pdfs/sunpower-back-contact-gen3-solar-cell-ds-en-a4-m3.pdf
- T-Motor MN5008 KV170: https://www.ligpower.com/product/mn5008-kv170-motor-antigravity-type.html
- AtlantikSolar paper: https://www.doc.ic.ac.uk/~sleutene/publications/JFR_81hFlight_paper_final-1.pdf

## Rebuild

`python -m quav.n002_verify` prints the results table. `tools/sounding_stats.py` prints the
sounding figures from a downloaded station file; its header says how.
