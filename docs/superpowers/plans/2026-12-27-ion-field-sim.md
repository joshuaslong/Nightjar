# 2D Ion Field Simulation Implementation Plan

**Goal:** A validated 2D corona-drift simulator and a wing-integrated thruster study that says whether ion-only cruise closes after a boosted launch.

**Architecture:** `quav/field2d.py` (solver), `quav/shapes.py` (collector masks), `quav/wing_thruster.py` (wing layout, sweep, cruise closure), `build.py` additions (report + plots). Reuses `Design`, `sizing`, `ead` constants.

**Tech Stack:** numpy, scipy.sparse, matplotlib, pytest.

**Spec:** `docs/2026-12-27-ion-field-sim-design.md`

## Global Constraints

- SI units; forces, currents and power are per metre of span until scaled.
- Collectors at 0 V; wires at +V; arcing screen 1.0 MV/m on shortest wire-to-collector distance.
- No result is reported from a run that did not converge.
- Payload stays an empty allowance; no launcher design.

## Review Focus

- Wire below onset: zero current, zero thrust, no NaN.
- Non-converged run: flagged, never reported as a number.
- Wire placed inside or touching a collector: clear error.
- Ions blown out of the box by the free stream: collected fraction reported.
- Cruise that does not close: says so and by how much.

## Tasks

1. **Shapes** — `circle(cx, cy, r)`, `outside_circle`, `half_plane_x`, `airfoil(code, chord, x_le, z_le)` returning `mask(X, Y) -> bool array`. Tests: membership of known points; airfoil area within 3 % of 0.685·t·c².
2. **Solver** — `Grid(x0, x1, y0, y1, h)`, `Wire(x, y, radius_m, voltage_v)`, `simulate(grid, wires, collector_mask, v_ms=0.0, mobility=2e-4, max_iter=200, tol=1e-3) -> FieldResult(currents_a_per_m, thrust_n_per_m, lift_n_per_m, power_w_per_m, collected_fraction, converged, iterations, in_corona, phi, rho, grid)`. Tests: wire-to-plane Laplace line charge within 5 %; below onset gives zeros; coaxial corona current within 25 % of Townsend's formula and near-zero net force; grid convergence within 10 %; wire-cylinder thrust equals I·d_eff/μ identity and within a factor 2 of the 1D model; free stream lowers thrust per power; wire inside collector raises.
3. **Wing thruster** — `wing_layout(d, gap_m, z_m, voltage_v)`, `sweep(...)`, `ion_cruise(d, per_m_curve)` returning closure result (closes, voltage, thrust, power, converter mass, endurance, shortfall). Sizing gains `level_drag_n` and an optional motor mass. Tests: closure algebra on a synthetic curve; non-closing case reports shortfall; sweep returns only converged, non-arcing points.
4. **Report and plots** — `out/wing_ion_report.md`, `out/wing_field.png`, `out/wing_sweep.png`; build test checks they exist and state convergence, collected fraction and the closure verdict.
