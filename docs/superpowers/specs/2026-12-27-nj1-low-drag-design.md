# NJ-1 low-drag airframe for quiet gliding: design

Date: 2026-12-27. Status: built as a pull request for review; the choices below
are Claude's calls unless marked otherwise.

## Intent and why

Joshua's direction: the propeller plus quiet gliding is the main design for
NJ-1, ion thrust stays an experiment, and airflow disturbance and drag should be
as low as possible. Time aloft with the motor off is what the low drag is for.

## Goals

- Say where the drag comes from, by source, instead of one assumed coefficient.
- Change the outer shape where that lowers drag most at low speed.
- Make glide time, sink rate, powered endurance and noise comparable before and
  after, from one command.

## Non-goals and anti-goals

- Payload stays an empty volume. No change to span (2.5 m), mass or propulsion.
- The ion-wing study and its files are not touched.
- No gain is claimed from an assumption without saying it is one.

## Approaches

1. **Tune the two polar numbers by judgement.** Fast, but nothing would connect
   a shape change to a drag change, and the gain would be an opinion.
2. **Component build-up from the shape (chosen).** Section drag tables at the
   real Reynolds numbers, lifting-line lift distribution, fuselage friction and
   separation screen, junctions, a stated allowance for fittings. Cheap to run,
   lists drag by source, and refits the two polar numbers the other modules use.
3. **3D flow simulation of the whole aircraft.** The only way to see junction
   and taper flow properly, but slow, and at these Reynolds numbers transition
   modelling decides the answer. Better used later on the two or three spots the
   build-up flags.

## The design

- `quav/drag.py`: the build-up, the glide curve, the before/after summary and
  the parabolic fit. `quav/geometry.py`: shape helpers shared with the 3D model.
- `quav/data/section_polars.json`: section drag tables and coordinates, made by
  `tools/section_polars` (needs NeuralFoil and AeroSandbox; the table is
  committed so nothing else does).
- `Design` gains the shape choices the build-up reads: wing and tail section,
  where the pod taper starts and ends, fillets, and the fittings allowance.
  `drag.BASELINE` is the aircraft as it was.
- Changes adopted: SD7037 wing section, HT14 tail section, pod-to-boom taper
  stretched to 80 % of the fuselage length, filleted joints, fittings allowance
  5 % instead of 10 %.
- Left out, with numbers in the report: a larger wing on the same span, more
  taper, a longer tail arm, a pusher propeller, drooped flaperons, a trip strip.
- `python build.py` writes `out/drag_report.md` and `out/drag_breakdown.png`.

## Open for the project

- A larger wing (aspect ratio 12) is the biggest remaining gain in glide time.
  It changes the wing chord the ion study is built on, so it is Joshua's call.
- The taper and junction results are screens. A tuft test or a flow simulation
  of the pod and wing root is the next check.
