# Quiet-leg options: slow propeller, glide, ion assist, ion level flight

Date: 2026-12-27. Model: `quav/quiet_modes.py`. All figures are model output, not measurements.

## Answer

**Ion thrust is not meaningfully quieter than gliding, and on current evidence it is not
reliably quieter than a slow propeller either.** Gliding is the noise floor: an ion mode has the
same airframe noise plus whatever the discharge adds. The discharge noise is the one number
nobody can predict yet. In the middle case ion is about 5 dB quieter than the slow propeller,
which is inside the error of both estimates; in the pessimistic case it is about 15 dB louder.
Ion costs six to seven times the battery power of propeller cruise.

The hybrid idea works on paper, but gliding does the same job for free: 5 minutes of silent
flight per 200 m of height, bought back with a 31-second climb that can be flown away from the
quiet area. Ion earns its place only if you need more than about 5 to 8 minutes of continuous
quiet without losing height, and only after a bench test shows the discharge is quiet.

## The four modes

Hybrid aircraft: motor and folding propeller kept, ion wire ahead of the leading edge, 200 Wh
battery. About 3.06 kg (3.14 kg with the larger converter for level ion flight), 12.4 m/s.

| Mode | Battery draw (W) | Sink (m/s) | Quiet time | Noise at 100 m (dBA) | Audible to (m), quiet rural night |
|---|---|---|---|---|---|
| Propeller, slow level cruise | 51 | 0 | 200 min (battery) | 32 (22 to 42) | 220 (70 to 700) |
| Glide, propeller stopped | 20 | 0.63 | 5.3 min per 200 m | 16 | 35 |
| Glide + ion assist, 60 kV | 137 | 0.36 | 9.3 min per 200 m | 16 / 22 / 41 | 36 / 72 / 630 |
| Glide + ion assist, 80 kV | 288 | 0.14 | 25 min per 200 m | 16 / 27 / 46 | 37 / 120 / 1100 |
| Ion level flight, 123 kV | 357 | 0 | 29 min (battery) | 17 / 29 / 48 | 39 / 150 / 1500 |

Ion noise is given as low / middle / high cases (0.1 %, 1 %, 10 % of thrust fluctuating at
2 kHz). "Audible to" is the distance at which the level falls to a 25 dBA background. Against a
40 dBA daytime suburb every distance shrinks by a factor of 5.6, and the propeller is inaudible
beyond about 40 m. Glide times assume starting at 300 m and stopping at 100 m; gliding all the
way from 300 m to the ground takes 7.9 minutes.

At 300 m overhead subtract 9.5 dB: the slow propeller is then about 22 dBA, already under a
quiet rural night. **Height is the cheapest noise control on this aircraft.**

## Flight time with both systems on board

- Carrying the ion gear costs about 26 minutes before it is switched on: 200 minutes of
  propeller cruise against 226 for the propeller-only aircraft (0.4 kg heavier).
- Each minute of ion level flight uses the battery of 7 minutes of propeller cruise (357 W
  against 51 W). Ten quiet minutes leave 140 minutes total; twenty leave 80.
- Glide cycles cost nothing extra. Regaining 200 m takes 31 s at full power and 3.2 Wh; the
  average draw over a glide-and-climb cycle is about the same as level cruise. The climb is
  loud (about 53 dBA at 100 m), so it belongs outside the quiet area.
- Ion assist at 80 kV stretches a 200 m glide from 5 to 25 minutes for about 118 Wh, two thirds
  of the battery.

## Corrections to the earlier rough numbers

| Earlier figure | Checked |
|---|---|
| Glide about 8 min from 300 m, L/D near 19, sink 0.6 m/s | Right: 7.9 min, L/D 19.6 with the folded propeller, sink 0.63 m/s. Usable quiet time is 5.3 min if the glide stops at 100 m. |
| 80 kV covers almost 90 % of drag | 88 % only for the motorless aircraft. On the hybrid it is 79 % (1.20 N of 1.53 N), because motor, propeller and converter add 0.4 kg. |
| One ion minute costs 11 propeller minutes | 11 compares propulsion power only. Counting payload and avionics it is 7. |
| Ten quiet minutes take about half the battery | 60 Wh, about 35 % of the usable 170 Wh. |
| Level ion flight at about 115 kV, 277 W | The heavier hybrid needs about 123 kV and 337 W into the converter (357 W total), with the 150 mm gap. The 90 mm gap cannot hold it level below its arcing limit. |

The MIT 2018 figures from the handoff (3.2 N, about 5 N/kW) could not be verified: the paper's
body is behind a paywall. The public abstract and figure captions confirm a 5 m span, 40.3 kV,
0.2 mm wire at a 60 mm gap and flights of 10 to 12 seconds. The paper reports no noise
measurement; "nearly silently" is a description, not data.

## How each noise source was estimated

**Airframe.** Lilley's clean-airframe lower bound (Lockard and Lilley, NASA TM-2004-213013,
eq. 8): intensity = 5.6e-7 x weight x speed x Mach^2 / (lift coefficient x height^2). The code
reproduces the paper's worked example to 1.3 dB. It gives 16 dB at 100 m. Fink's clean-wing
formula gives 12 dB. These are unweighted; the A-weighted level is lower still.
Caveat: both assume a turbulent boundary layer. At this wing's Reynolds number (about 150 000)
an untripped laminar layer can produce a pure whistle many dB louder (Hardin 1977 notes intense
tones below a chord Reynolds number of about 2 million). Not modelled; a trip strip is the
usual cure and a glide test would show it.

**Propeller.** The existing `quav.prop.noise_dba` formula, a general-aviation fit used far
outside its range, so +/-10 dB. Motor and speed-controller whine are not included.

**Corona.** No accepted prediction method exists. A perfectly steady discharge pushes steadily
on the air and makes no sound. Sound comes from the fluctuating part: streamer pulses, supply
ripple that turns the discharge into a loudspeaker, and wire vibration. The model treats the
discharge as a fluctuating force (pressure = frequency x fluctuating force / (2 x distance x
speed of sound)) and leaves the fluctuating share as the unknown. Published anchors are thin:

- Hou et al. 2026 (Aerospace Science and Technology 168, 111081) report under 33 dB at 1 m for
  a nine-unit rigid-electrode laboratory array, and name electrode vibration as a main noise
  source in wire thrusters. Abstract only was readable; the thrust for that reading is not given.
- Undefined Technologies claimed 90, then 85, then under 75 dB for its ion drone. These are
  company figures with no distance stated and no independent measurement.

With guessed thrust and distance both anchors land between 0.1 % and 1 %, which is why 1 % is
the middle case; that back-calculation is my own and is rough. The thrust axis is horizontal,
so the ground directly below is in the quiet direction of this source; the table gives the
loud direction.

**Converter.** No published acoustic data for flight high-voltage converters was found. A
few-hundred-watt supply with audible coil whine is typically 20 to 30 dBA at 1 m (my estimate),
which is 40 dB lower at 100 m and negligible. The real risk is electrical: ripple or burst-mode
regulation below 20 kHz modulates the discharge directly. Requirement: switching and regulation
frequencies above 20 kHz and low output ripple.

## Assumptions

- Hybrid mass uses the existing structure fraction (35 %), 0.9 kg/kW converter at 85 % efficiency.
- Ion thrust and power are a stored table from the 2D solver (wire level with the leading edge,
  11.9 m/s, 6 mm grid, main at 9a1a18c). The ion wind's effect on wing lift and drag is not
  included; another study is modelling it and its result could move every ion row.
- Stopped folding propeller adds 0.03 N of drag (assumed).
- Quiet-leg speed is 1.3 x stall. Sea level, still air.
- Audible distance uses spherical spreading only: no air absorption, ground effect, wind or
  terrain. A clear tone can be heard a few dB below the background.

## What would settle it

A bench rig with one metre of wire and a wing section, measuring thrust, current and sound at
1 m across 40 to 120 kV, would replace the factor-of-100 spread in the ion rows with one number.
A recorded glide past a microphone would confirm the airframe floor and show any laminar whistle.

## Sources

- Lockard and Lilley, The Airframe Noise Reduction Challenge, NASA TM-2004-213013: https://ntrs.nasa.gov/api/citations/20040065977/downloads/20040065977.pdf
- Hardin, Airframe Noise: A Design and Operating Problem, NASA 1977: https://ntrs.nasa.gov/api/citations/19770011166/downloads/19770011166.pdf
- Fink, Airframe Noise Prediction Method, FAA-RD-77-29, 1977. Formula quoted from memory and cross-checked against the two sources above; not re-read.
- Xu et al., Flight of an aeroplane with solid-state propulsion, Nature 563, 2018: https://www.doi.org/10.1038/S41586-018-0707-9
- Hou et al., High-thrust, low-noise ionic wind thrusters with sawtooth multi-ring airfoil electrodes, 2026: https://www.sciencedirect.com/science/article/abs/pii/S1270963825011447
- New Atlas on Undefined Technologies' noise claims, 2022: https://newatlas.com/drones/undefined-ion-propulsion-drone/
