# Quiet fixed-wing UAV with ion-thrust test section — design

Date: 2026-12-27. Status: approved in conversation; this is the written record.

## Intent and why

A first prototype concept for a possible defense startup: a small, low-flying,
hard-to-hear aircraft for getting a sensor into an area unnoticed. It also
serves as a testbed to find out, with real numbers, whether ion thrust
(electroaerodynamic, EAD) can earn a place on such an aircraft, and whether
computational search can improve on published EAD thruster designs.

## Goals

- A flyable-on-paper 2–3 m fixed-wing airframe that is quiet by design:
  glider-like, high-aspect-ratio wing, large slow-turning propeller.
- A removable wing section that carries an EAD thruster array as an
  experiment, comparable against the propeller on thrust, power and noise.
- An EAD performance model plus an automated geometry search, to look for
  designs better than the published baselines.
- Deliverables: sizing calculations, a parametric 3D model with STEP export,
  a three-view drawing, and the EAD model with its search results.

## Non-goals

- No payload design. The payload bay is an empty volume with a mass and power
  allowance only. No weapons, release mechanisms, terminal guidance or
  targeting.
- Not an interceptor. Speed and climb are not design drivers.
- No autopilot software, radio links or ground station at this stage.
- No detailed manufacturing drawings; this is concept-level geometry.

## Anti-goals

- Numbers that look good but ignore physics (for example EAD thrust claims
  with no power supply mass, or noise claims with no stated distance).
- An airframe that only works with the ion section fitted. It must fly
  on the propeller alone.

## Constraints

- EAD reality: thrust density of a few N/m² of array, tens of kV, flight
  speeds near 5 m/s for pure-EAD aircraft; corona hiss, glow, radio noise
  and ozone. Treated as an experiment, not the main propulsion.
- Hand- or bungee-launched, belly landing, all-up mass about 3 kg class.
- All work is done in open tools that run in this environment
  (Python, CadQuery or similar), so everything is reproducible.

## Approaches considered

1. **Pure ion-thrust aircraft.** Most novel, but too slow and too fragile
   to fly outdoors, and not actually silent. Rejected as the vehicle.
2. **Quiet conventional aircraft only.** Useful, but drops the ion-thrust
   question the project started from.
3. **Quiet propeller aircraft with a modular ion-thrust test section
   (chosen).** Gives a useful aircraft and honest side-by-side data, and
   keeps the novel-technology track alive without betting the airframe on it.

## The design

- **Layout:** high-wing or shoulder-wing glider form, 2.5 m span target,
  aspect ratio about 14, conventional or V tail, pusher or folding tractor
  propeller. Final choice is the builder's, from the sizing results.
- **Quiet propulsion:** large-diameter, low-rpm propeller with tip speed
  held low (target below roughly Mach 0.3), brushless motor, glide-capable
  so it can loiter with the motor off.
- **Ion test section:** a centre-wing or under-wing module of
  emitter-wire and collector-airfoil pairs with its own high-voltage
  converter, removable without changing the rest of the aircraft.
- **Payload bay:** empty nose or belly volume, allowance about 300–500 g
  and 10–20 W. Contents out of scope.
- **EAD model and search:** a one-dimensional thrust and power model
  (thrust from ion current, gap and ion mobility; thrust-to-power falling
  with field strength), checked against the MIT 2018 flight numbers, then
  an optimiser sweeps gap, voltage, electrode spacing, staging and
  converter mass to map the best achievable thrust per watt and per
  kilogram. Any result beating published values is flagged as needing
  bench verification, not claimed as a breakthrough.

## Left to the builder

Airfoil selection, exact tail layout, battery and motor choice, CAD tool,
file layout, and how results are presented.
