"""2D steady corona-drift solver for ion-thrust cross-sections.

Solves, on a uniform grid, for emitter wires at positive voltage and grounded
collectors of any shape:

    Poisson:    -laplacian(phi) = rho / eps0
    Transport:  div(rho * (mu * E + u)) = 0,   E = -grad(phi)

The free stream u is uniform along +x; the ion wind does not feed back on it.

Thin wires are far smaller than a grid cell, so each wire is one grid node
with a "well" model: a node held at a potential behaves like a cylinder of
radius 0.208 h, and the potential between the true wire surface and that
radius follows the logarithmic line-charge solution. Emission follows
Kaptzov's assumption: once a wire is in corona its surface field stays at
Peek's onset value, which fixes its line charge and makes each wire's
emission current the solution of a small linear system per iteration.

Limits: positive corona only, uniform emission around the wire, no streamers
or arcing, no humidity or altitude effects, flux-free outer box. Forces are
per metre of span; x is aft, so positive thrust pushes air aft.
"""
import math
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu, spsolve

from .ead import ION_MOBILITY, peek_field

EPS0 = 8.854e-12
NODE_RADIUS_FACTOR = math.exp(-math.pi / 2)  # effective radius of a 5-point node, in cells
RELAX = 0.5        # starting under-relaxation; halved whenever the iteration oscillates
RELAX_MIN = 0.02


@dataclass(frozen=True)
class Grid:
    x0: float
    x1: float
    y0: float
    y1: float
    h: float

    @property
    def nx(self) -> int:
        return int(round((self.x1 - self.x0) / self.h)) + 1

    @property
    def ny(self) -> int:
        return int(round((self.y1 - self.y0) / self.h)) + 1

    def mesh(self):
        xs = self.x0 + self.h * np.arange(self.nx)
        ys = self.y0 + self.h * np.arange(self.ny)
        return np.meshgrid(xs, ys, indexing="ij")

    def node(self, x: float, y: float) -> tuple[int, int]:
        return int(round((x - self.x0) / self.h)), int(round((y - self.y0) / self.h))


@dataclass(frozen=True)
class Wire:
    x: float
    y: float
    radius_m: float
    voltage_v: float


@dataclass
class FieldResult:
    currents_a_per_m: list[float]
    thrust_n_per_m: float
    lift_n_per_m: float
    power_w_per_m: float
    collected_fraction: float
    converged: bool
    iterations: int
    in_corona: list[bool]
    phi: np.ndarray
    rho: np.ndarray
    grid: Grid


class _Mesh:
    """Grid connectivity shared by the Poisson and transport systems."""

    def __init__(self, grid: Grid, wires, collector_mask):
        self.grid, self.h = grid, grid.h
        nx, ny = grid.nx, grid.ny
        self.n = nx * ny
        idx = np.arange(self.n).reshape(nx, ny)
        self.xa, self.xb = idx[:-1, :].ravel(), idx[1:, :].ravel()   # x-faces a -> b
        self.ya, self.yb = idx[:, :-1].ravel(), idx[:, 1:].ravel()   # y-faces a -> b
        a = np.concatenate([self.xa, self.ya])
        b = np.concatenate([self.xb, self.yb])
        adj = sp.coo_matrix((np.ones(2 * a.size), (np.concatenate([a, b]), np.concatenate([b, a]))),
                            shape=(self.n, self.n)).tocsr()
        deg = np.asarray(adj.sum(axis=1)).ravel()
        self.lap = (sp.diags(deg) - adj).tocsr()   # (lap @ phi)_i = sum_nb (phi_i - phi_nb)
        x, y = grid.mesh()
        self.collector = np.asarray(collector_mask(x, y), dtype=bool).ravel()
        self.left, self.right = idx[0, :], idx[-1, :]
        self.wire_nodes = []
        for w in wires:
            i, j = grid.node(w.x, w.y)
            if not (0 < i < nx - 1 and 0 < j < ny - 1):
                raise ValueError(f"wire at ({w.x}, {w.y}) is outside the grid interior")
            k = idx[i, j]
            if self.collector[k]:
                raise ValueError(f"wire at ({w.x}, {w.y}) lies inside a collector")
            if w.radius_m >= NODE_RADIUS_FACTOR * self.h:
                raise ValueError("grid is too fine for the thin-wire model: "
                                 "wire radius must be below 0.2 h")
            self.wire_nodes.append(int(k))
        if len(set(self.wire_nodes)) != len(self.wire_nodes):
            raise ValueError("two wires fall on the same grid node")

    def log_term(self, wire: Wire) -> float:
        return math.log(NODE_RADIUS_FACTOR * self.h / wire.radius_m)

    def poisson_solver(self, wires, clamped: list[bool]):
        """Factorised Poisson system. Clamped wires are fixed-potential nodes; the
        others obey V = phi_node + ln(r_eff / r_wire) / (2 pi) * (flux out of node)."""
        scale = np.where(self.collector, 0.0, 1.0)
        ident = np.where(self.collector, 1.0, 0.0)
        fixed = np.zeros(self.n)
        for w, k, c in zip(wires, self.wire_nodes, clamped):
            if c:
                scale[k], ident[k] = 0.0, 1.0
                fixed[k] = w.voltage_v - w.radius_m * peek_field(w.radius_m) * self.log_term(w)
            else:
                scale[k], ident[k] = self.log_term(w) / (2 * math.pi), 1.0
                fixed[k] = w.voltage_v
        lu = splu((sp.diags(scale) @ self.lap + sp.diags(ident)).tocsc())
        generic = (scale == 1.0)

        def solve(rho=None):
            rhs = fixed.copy() if rho is None else np.where(generic, rho * self.h**2 / EPS0, 0.0)
            return lu.solve(rhs)
        return solve

    def face_velocities(self, phi, mobility, v_ms):
        wx = mobility * (phi[self.xa] - phi[self.xb]) / self.h + v_ms
        wy = mobility * (phi[self.ya] - phi[self.yb]) / self.h
        return wx, wy

    def transport(self, wx, wy, v_ms, source_node: int):
        """Upwind steady transport of charge from a unit current source (1 A/m)."""
        h, n = self.h, self.n
        diag = np.zeros(n)
        rows, cols, vals = [], [], []
        for a, b, w in ((self.xa, self.xb, wx), (self.ya, self.yb, wy)):
            wp, wm = np.maximum(w, 0.0), np.maximum(-w, 0.0)
            np.add.at(diag, a, h * wp)
            np.add.at(diag, b, h * wm)
            rows += [b, a]
            cols += [a, b]
            vals += [-h * wp, -h * wm]
        np.add.at(diag, self.right, h * max(v_ms, 0.0))
        np.add.at(diag, self.left, h * max(-v_ms, 0.0))
        rows, cols, vals = map(np.concatenate, (rows, cols, vals))
        keep = ~self.collector[rows] & ~self.collector[cols] & (vals != 0.0)
        diag = np.where(self.collector, 1.0, diag + 1e-12 * diag.max())
        mat = sp.coo_matrix((np.concatenate([vals[keep], diag]),
                             (np.concatenate([rows[keep], np.arange(n)]),
                              np.concatenate([cols[keep], np.arange(n)]))), shape=(n, n)).tocsc()
        rhs = np.zeros(n)
        rhs[source_node] = 1.0
        return spsolve(mat, rhs)

    def forces_and_collection(self, phi, rho, wx, wy):
        h = self.h
        out = []
        collected = 0.0
        for a, b, w in ((self.xa, self.xb, wx), (self.ya, self.yb, wy)):
            up = np.where(w > 0, rho[a], rho[b])
            out.append(float(np.sum(up * (phi[a] - phi[b])) * h))
            flux = h * w * up
            collected += float(np.sum(flux[self.collector[b] & ~self.collector[a]])
                               - np.sum(flux[self.collector[a] & ~self.collector[b]]))
        return out[0], out[1], collected


def laplace_line_charges(grid: Grid, wires, collector_mask) -> list[float]:
    """Line charge (C/m) on each wire with no space charge."""
    mesh = _Mesh(grid, wires, collector_mask)
    phi = mesh.poisson_solver(wires, [False] * len(wires))()
    flux = mesh.lap @ phi
    return [float(EPS0 * flux[k]) for k in mesh.wire_nodes]


def min_gap(grid: Grid, wire: Wire, collector_mask) -> float:
    """Shortest distance from a wire to any collector, to within a grid cell."""
    x, y = grid.mesh()
    m = np.asarray(collector_mask(x, y), dtype=bool)
    if not m.any():
        return math.inf
    return float(np.sqrt((x[m] - wire.x) ** 2 + (y[m] - wire.y) ** 2).min())


def simulate(grid: Grid, wires, collector_mask, v_ms: float = 0.0,
             mobility: float = ION_MOBILITY, max_iter: int = 200,
             tol: float = 1e-3) -> FieldResult:
    wires = list(wires)
    mesh = _Mesh(grid, wires, collector_mask)
    shape = (grid.nx, grid.ny)

    # Which wires are above corona onset with no space charge present?
    phi0 = mesh.poisson_solver(wires, [False] * len(wires))()
    flux0 = mesh.lap @ phi0
    in_corona = [w.voltage_v > 0 and flux0[k] / (2 * math.pi * w.radius_m) > peek_field(w.radius_m)
                 for w, k in zip(wires, mesh.wire_nodes)]
    active = [m for m, c in enumerate(in_corona) if c]
    if not active:
        return FieldResult([0.0] * len(wires), 0.0, 0.0, 0.0, 1.0, True, 0, in_corona,
                           phi0.reshape(shape), np.zeros(shape), grid)

    solve = mesh.poisson_solver(wires, in_corona)
    phi_l = solve()
    flux_l = mesh.lap @ phi_l
    target = np.array([2 * math.pi * wires[m].radius_m * peek_field(wires[m].radius_m)
                       for m in active])
    nodes = [mesh.wire_nodes[m] for m in active]
    cell = mesh.h**2 / EPS0

    phi = phi_l.copy()
    currents = np.zeros(len(active))
    converged = False
    relax, last_step = RELAX, 0.0
    for it in range(1, max_iter + 1):
        wx, wy = mesh.face_velocities(phi, mobility, v_ms)
        rho_hat = [mesh.transport(wx, wy, v_ms, k) for k in nodes]
        psi = [solve(r) for r in rho_hat]
        a = np.array([[(mesh.lap @ psi[m])[k] - rho_hat[m][k] * cell
                       for m in range(len(active))] for k in nodes])
        new = np.clip(np.linalg.solve(a, target - flux_l[nodes]), 0.0, None)
        phi_new = phi_l + sum(i * p for i, p in zip(new, psi))
        change = np.max(np.abs(new - currents)) / max(np.max(new), 1e-30)
        step = float(new.sum() - currents.sum())
        if step * last_step < 0:   # overshooting back and forth: damp harder
            relax = max(RELAX_MIN, 0.5 * relax)
        last_step = step
        currents = new
        phi = (1 - relax) * phi + relax * phi_new
        if change < tol and it > 3:
            converged = True
            break

    wx, wy = mesh.face_velocities(phi, mobility, v_ms)
    rho = sum(i * mesh.transport(wx, wy, v_ms, k) for i, k in zip(currents, nodes))
    fx, fy, collected = mesh.forces_and_collection(phi, rho, wx, wy)
    total = float(currents.sum())
    all_currents = [0.0] * len(wires)
    for m, i in zip(active, currents):
        all_currents[m] = float(i)
    power = float(sum(i * wires[m].voltage_v for m, i in zip(active, currents)))
    return FieldResult(all_currents, fx, fy, power,
                       collected / total if total > 0 else 1.0, converged, it, in_corona,
                       phi.reshape(shape), rho.reshape(shape), grid)
