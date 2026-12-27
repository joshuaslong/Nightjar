# N-001 solar observation aircraft, first concept: design

Date: 2026-12-27. Status: built as a pull request for review. Choices below are
Claude's calls unless marked otherwise.

## Intent and why

Joshua's decision: the 1 kg camera solar aircraft from the sizing study becomes
the main design, working name N-001, and NJ-1 stays as the small test aircraft.
The sizing study worked in shares of weight. This step replaces the shares with
named parts so that the study's numbers can be believed or corrected before
anything is built.

## Goals

- A layout, 3D model and three-view drawing.
- A weight breakdown by part, a solar cell layout on the wing, battery and
  charging, a quiet folding propeller, and a bay for a real 1 kg camera.
- Hand launch, landing and transport.
- Endurance in summer and winter, drag and ground noise, each beside the study.

## Non-goals and anti-goals

- Unarmed, camera payload only. No weapons, munitions, payload release, strike
  use, or measures against detection or air defences.
- The 10 kg payload aircraft Joshua mentioned is later work.
- Ion thrust is not designed in; only room is left for an experiment.
- NJ-1's build, defaults and outputs do not change.
- No figure is presented as measured, and no gain is claimed from an assumption
  without naming it.

## Approaches

1. **Use the study's aircraft as it is and only draw it.** Fast, but the 35 %
   structure, 65 % cell coverage and 250 Wh/kg would go unchallenged.
2. **Bottom-up from parts, wing still set by the 10 m/s stall (chosen).** A named
   camera, real battery cells, cells placed one by one, a motor sized by the
   launch, a balance check. The aircraft is allowed to grow, and the difference
   from the study is the result.
3. **Hold the study's 5.9 kg and 3.3 m and cut parts to fit.** Gives a tidier
   headline but hides which assumptions failed. Reported instead as one row of
   the sensitivity table (the 24-cell battery).

Layout alternatives (propeller behind the pod, twin booms) are in the report.

## Decisions

- NJ-1's pod-and-boom, V-tail, nose-propeller layout and its low-drag sections.
- Three-piece wing, raised tips, ailerons on the outer tips only, no flaps, so
  the centre panel is free for cells.
- Cells cut in three and wired per panel, one boost tracker per panel.
- 30-cell lithium-ion pack, 6 in series.
- Camera on a short lift under the belly, between the folded blade tips and the
  wing; the nose is lengthened to make that gap.
- Belly landing on skids; ailerons raised as air brakes.
- A 3 % growth allowance.

## Second pass (same day, at Joshua's request)

Three changes, each switchable so the first pass can still be reproduced
(`n001.first_pass()`):

- **Deeper pod.** An oval 150 x 180 mm pod so that the camera retracts fully.
  Drag and weight treat it as a round body of the same girth.
- **Motor and propeller as real parts.** Propeller, motor and controller
  efficiencies worked out at the cruise point, with the motor scaled from one
  published motor and sized by launch torque. Alternatives considered: keep the
  assumed 60 % (hides the torque problem), or assume 70 % (not supported by the
  sums). Result: about 62 %, and a motor twice as heavy.
- **More cells.** Hinge moved to 78 % of chord, shorter ailerons, cells from
  7 % of chord. A strip on the aileron itself is allowed where it fits; none does.

## Third pass (same day, at Joshua's request)

Hand launch dropped. Still switchable: `n001.second_pass()` reproduces the
hand-launched aircraft (`LAUNCH_METHOD="hand"`).

- **Launch.** Three ways compared in a point-mass model: a bungee with the
  aircraft held by hand (drops to the ground, because a person cannot hold
  enough pull), a ground bungee with a 1.5 m cradle and foot release (chosen),
  and a 2.4 m rail (heavier kit, smaller speed margin, works on any ground).
- **Motor.** Sized by the torque for a steady 3 m/s climb in place of the
  launch torque (first 2 m/s, raised for reserve in sinking air;
  `n001.gentle_climb()` reproduces the 2 m/s motor). Checked for the climb after release and for a missed landing
  with the air brakes in and out (`n001.climb_out`).
- **Kit.** Rubber sized from an assumed latex stress; cradle, release, stake
  and line weights are estimates.

## Left to the builder

Structure, spar and joiner design; the camera lift mechanism; tracker and
battery management hardware; the choice between air brakes and a deep-stall
landing; everything in the report's list of assumptions to check.
