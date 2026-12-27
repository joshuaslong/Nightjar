# 2D ion-thrust field simulation and wing-integrated thruster — design

Date: 2026-12-27. Status: approved in conversation.

## Intent and why

The 1D model treats every collector alike and found no sweet spot. Two ideas
change the question: (1) launch with an external boost, so ion thrust only has
to hold cruise; (2) build the thruster into the wing, so the wing skin is the
collector and the separate collectors and pylons disappear. Whether a wing
leading edge is a good collector, and where the emitter wire belongs, needs a
2D field solution. The question to answer: can a wing-integrated thruster hold
cruise on this airframe after a boosted launch, and at what power and endurance?

## Goals

- A 2D cross-section simulator: emitter wires plus collectors of any shape
  (including the wing airfoil); solves electric field and ion drift; outputs
  thrust and power per metre of span and field / charge pictures.
- Validation before use: analytic wire-to-plane line charge, analytic coaxial
  corona current (Townsend), discrete thrust identity T = I·d/μ, grid
  convergence, and rough agreement with the 1D model for a plain collector.
- Wing-integrated study: wire ahead of the leading edge with the wing as
  collector; a trailing stage behind the trailing edge; sweep wire position
  and voltage.
- Ion-only cruise closure: boosted launch, no motor; thrust = drag; report
  voltage, power, converter mass, endurance, or state that it does not close.

## Non-goals

- No coupling of ion wind back into the airflow (free stream is uniform); no
  effect of the discharge on wing lift or drag.
- No launcher design; launch is a stated assumption (bungee / catapult to
  cruise speed and height).
- No payload, guidance or weapon content (unchanged).
- No 3D effects, humidity, altitude, negative corona or streamer physics.

## Anti-goals

- A simulator that is used before it reproduces the analytic cases.
- Headline claims of ion-only flight without the power, converter-mass and
  endurance cost beside them.

## Approaches considered

1. **External multiphysics package (FEniCS, Elmer, COMSOL-like).** Most
   capable, but heavy to install and script, and opaque to verify here.
2. **Field-line / method-of-characteristics code.** Accurate for one wire, but
   awkward with free stream and several electrodes.
3. **Own finite-difference solver on a uniform grid (chosen).** Poisson by
   sparse direct solve; steady upwind charge transport as a linear system;
   thin wire by a sub-grid "well" model with Kaptzov's condition (surface
   field pinned at Peek's onset value), which makes emission current a small
   linear solve per iteration. Small, testable against analytic cases, fast
   enough to sweep.

## The design

- Electrodes: collectors at 0 V given as shape masks; wires at +V as grid
  nodes with effective radius 0.208 h. Outer box is flux-free (Neumann).
- Per iteration: unit-source transport solve per wire, Poisson solve, emission
  currents from the Kaptzov conditions, under-relaxed update, until currents
  settle. Wires below onset stay passive conductors.
- Outputs per metre of span: emission current, collected fraction, thrust
  (x) and vertical force (y) from the sum of charge times field, power V·I.
- Arcing screen as before: voltage / shortest wire-to-collector distance must
  not exceed 1.0 MV/m.
- Wing study uses the mean-chord NACA 4412 section, conductive skin as
  collector, and scales per-metre results by the exposed span.
- Cruise closure reuses the sizing drag polar with the motor removed and the
  converter at 0.9 kg/kW and 85 % efficiency.

## Left to the builder

Grid sizes, relaxation, sweep ranges, plot style, report layout.
