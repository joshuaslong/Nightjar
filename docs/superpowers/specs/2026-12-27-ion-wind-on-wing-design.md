# Ion wind's effect on the wing: design

Date: 2026-12-27. Status: built on the go-ahead to start; method chosen by the builder, open to review in the pull request.

## Intent and why

The wing-integrated thruster study left one thing out and called it the largest
unknown: the ion wind blows onto and over the wing, and nobody had checked
whether that adds drag, removes it, or changes lift. The question: does it help
or hurt the case for ion-only cruise, and by how much?

## Goals

- A number for the change in wing drag and lift caused by the discharge, at
  cruise, for the layouts in the existing study.
- Ion-only cruise closure redone with that number, next to the old result.
- A clear split between model output and assumption, and checks on the method.

## Non-goals

- Stall and high-angle behaviour, 3D effects, unsteady flow.
- Feedback of the changed airflow on the discharge.
- Any change to the field solver or the electrode layout.

## Anti-goals

- A result that cannot be regenerated, or one that makes `build.py` and the
  tests depend on a flow solver being installed.

## Approaches

1. **Momentum estimate only.** Treat the thrust as speeding up a layer of air
   and scale wing drag with dynamic pressure. Minutes of work, but the layer
   depth is a guess and it cannot see boundary-layer effects in either
   direction. Kept as an independent check.
2. **Airfoil panel code with a modified onset flow (XFOIL).** Cannot take a
   distributed body force; would need the same guess as 1.
3. **Flow simulation with the ion force as a volume force (chosen).** The
   field solver already produces the force on the air cell by cell; a RANS
   solve of the wing section with and without it answers the question directly
   and resolves the boundary layer. Costs an OpenFOAM dependency, kept out of
   the package by storing the results as data.

## The design

- `quav/ion_wind.py`: maps the field solver's force onto a flow mesh
  (conserving thrust), reads stored flow results, and turns them into an
  extra-drag fraction per gap and voltage that is taken off the thrust curve
  before the existing cruise closure runs.
- `tools/ion_wind_cfd/`: mesh, case set-up, the study's run list and the small
  OpenFOAM option that applies the force. Writes `quav/data/ion_wind_runs.json`.
- Comparison at equal total lift, since the aircraft trims to its weight.
- Checks: clean wing against XFOIL, finer flow mesh, finer field grid, the
  near-wall treatment of the force, a transition turbulence model, and the
  momentum estimate.
- `build.py` adds an "Ion wind on the wing" section to the wing report.

## Assumptions (not model output)

One-way coupling; fully turbulent flow with the discharge on and off; 2D
result times exposed span; steady flow; near-wall force interpolated from a
field grid coarser than the boundary layer.

## Follow-up: reducing the disturbance

Asked next: how to lay the thruster out so the ion wind adds less drag and
disturbs the flow less, and whether smooth (laminar) flow survives it.

- Layout: more flow runs with the wire 30 mm above and below the leading-edge
  line and with gaps of 210 and 270 mm, compared by share of thrust lost, lift
  change and the rise in peak surface speed.
- Laminar flow: `quav/laminar.py` marches a laminar boundary layer along each
  surface (Thwaites plus the e^N envelope) from the simulated wall pressure
  and the ion force next to the skin, and reports where attached laminar flow
  ends with the discharge on and off. Checked against XFOIL's laminar
  separation point and the flat-plate transition Reynolds number.
- Approaches not taken: a transition turbulence model in the flow solver (it
  did not settle to a steady flow in the first study), and unsteady
  simulation of the discharge (no model of corona unsteadiness exists here).
- Assumed, not modelled: whether unsteadiness in a real corona trips the
  boundary layer. The report gives the published evidence and says so.
- Out of scope: insulating skin panels (the field solver has none) and other
  wing sections (owned by the airframe work).

## Round three: the current wing section

Asked for as part of continued ion research, once the airframe work moved the
wing to SD7037.

- The field solver, the mesh and the laminar march take a section name.
  Sections without a NACA four-digit code are built from the coordinate
  table in `quav.geometry`.
- Eight more flow runs on SD7037 (clean at four angles, discharge on at two
  layouts) give the share of thrust lost and where laminar flow ends, on and
  off. They are reported in their own subsection and kept out of the gap
  trend, which stays a like-for-like NACA 4412 comparison.
- Checked against XFOIL on the same section. The laminar separation point
  agrees less well than on NACA 4412, and the report says so.
- Not done: the cruise closure still uses the NACA 4412 loss figures. Moving
  it to SD7037 needs the full gap and voltage table rerun on that section.
