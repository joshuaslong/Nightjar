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
ANDERSON_DEPTH = 6
ANDERSON_BETA = 0.3
MAX_ITER = 300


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
    escaped_fraction: float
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

    def transport(self, wx, wy, v_ms, source_node: int, absorb):
        """Upwind steady transport of charge from a unit current source (1 A/m).

        absorb marks nodes that remove any charge reaching them: collectors and
        wires that are not emitting.
        """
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
        keep = ~absorb[rows] & ~absorb[cols] & (vals != 0.0)
        diag = np.where(absorb, 1.0, diag + 1e-12 * diag.max())
        mat = sp.coo_matrix((np.concatenate([vals[keep], diag]),
                             (np.concatenate([rows[keep], np.arange(n)]),
                              np.concatenate([cols[keep], np.arange(n)]))), shape=(n, n)).tocsc()
        rhs = np.zeros(n)
        rhs[source_node] = 1.0
        return spsolve(mat, rhs)

    def force(self, phi, rho, wx, wy):
        """Force on the air per metre of span: sum of upwinded charge times field."""
        out = []
        for a, b, w in ((self.xa, self.xb, wx), (self.ya, self.yb, wy)):
            up = np.where(w > 0, rho[a], rho[b])
            out.append(float(np.sum(up * (phi[a] - phi[b])) * self.h))
        return out[0], out[1]

    def inflow(self, rho, wx, wy, target):
        """Current per metre flowing into the nodes marked by target."""
        total = 0.0
        for a, b, w in ((self.xa, self.xb, wx), (self.ya, self.yb, wy)):
            flux = self.h * w * np.where(w > 0, rho[a], rho[b])
            total += float(np.sum(flux[target[b] & ~target[a]]) - np.sum(flux[target[a] & ~target[b]]))
        return total

    def escaped(self, rho, v_ms):
        """Current per metre carried out of the box by the free stream."""
        wall = self.right if v_ms >= 0 else self.left
        return float(self.h * abs(v_ms) * np.sum(rho[wall]))


def laplace_line_charges(grid: Grid, wires, collector_mask) -> list[float]:
    """Line charge (C/m) on each wire with no space charge."""
    mesh = _Mesh(grid, wires, collector_mask)
    phi = mesh.poisson_solver(wires, [False] * len(wires))()
    flux = mesh.lap @ phi
    return [float(EPS0 * flux[k]) for k in mesh.wire_nodes]


def min_gap(grid: Grid, wire: Wire, collector_mask) -> float:
    """Shortest distance from a wire to any collector node, to within a grid cell."""
    x, y = grid.mesh()
    m = np.asarray(collector_mask(x, y), dtype=bool)
    if not m.any():
        return math.inf
    return float(np.sqrt((x[m] - wire.x) ** 2 + (y[m] - wire.y) ** 2).min())


def _solve_corona(mesh, wires, in_corona, v_ms, mobility, max_iter, tol):
    """Coupled field and charge solution for a fixed set of emitting wires."""
    active = [m for m, c in enumerate(in_corona) if c]
    nodes = [mesh.wire_nodes[m] for m in active]
    absorb = mesh.collector.copy()
    for m, k in enumerate(mesh.wire_nodes):
        if not in_corona[m]:
            absorb[k] = True
    solve = mesh.poisson_solver(wires, in_corona)
    phi_l = solve()
    flux_l = mesh.lap @ phi_l
    target = np.array([2 * math.pi * wires[m].radius_m * peek_field(wires[m].radius_m)
                       for m in active])
    cell = mesh.h**2 / EPS0
    v_scale = max(abs(w.voltage_v) for w in wires)

    def step(phi):
        """One pass: move charge in the field of phi, then re-solve currents and potential."""
        wx, wy = mesh.face_velocities(phi, mobility, v_ms)
        rho_hat = [mesh.transport(wx, wy, v_ms, k, absorb) for k in nodes]
        psi = [solve(r) for r in rho_hat]
        a = np.array([[(mesh.lap @ psi[m])[k] - rho_hat[m][k] * cell
                       for m in range(len(active))] for k in nodes])
        new = np.clip(np.linalg.solve(a, target - flux_l[nodes]), 0.0, None)
        return new, phi_l + sum(i * p for i, p in zip(new, psi))

    # Fixed-point iteration phi -> step(phi) with Anderson mixing: plain damping
    # needs ~75 passes on strongly driven wires because the map overshoots.
    phi = phi_l.copy()
    currents = np.zeros(len(active))
    converged = False
    xs, rs = [], []
    best = math.inf
    for it in range(1, max_iter + 1):
        new, phi_new = step(phi)
        change = np.max(np.abs(new - currents)) / max(np.max(new), 1e-30)
        res = phi_new - phi
        residual = np.max(np.abs(res)) / v_scale
        currents = new
        # Converged only when the potential is self-consistent with the charge it
        # produces, not merely when the iteration has stopped moving.
        if it > 2 and residual < tol and change < tol:
            phi, converged = phi_new, True
            break
        if residual > 2.0 * best:      # mixing made things worse: restart from here
            xs, rs = [], []
        best = min(best, residual)
        xs.append(phi)
        rs.append(res)
        xs, rs = xs[-ANDERSON_DEPTH:], rs[-ANDERSON_DEPTH:]
        if len(rs) == 1:
            phi = phi + ANDERSON_BETA * res
        else:
            dr = np.stack([rs[-1] - r for r in rs[:-1]], axis=1)
            dx = np.stack([xs[-1] - x for x in xs[:-1]], axis=1)
            gamma = np.linalg.lstsq(dr, rs[-1], rcond=None)[0]
            phi = (xs[-1] - dx @ gamma) + ANDERSON_BETA * (rs[-1] - dr @ gamma)

    wx, wy = mesh.face_velocities(phi, mobility, v_ms)
    rho = sum(i * mesh.transport(wx, wy, v_ms, k, absorb) for i, k in zip(currents, nodes))
    return active, currents, phi, rho, wx, wy, converged, it


def simulate(grid: Grid, wires, collector_mask, v_ms: float = 0.0,
             mobility: float = ION_MOBILITY, max_iter: int = MAX_ITER,
             tol: float = 1e-3) -> FieldResult:
    wires = list(wires)
    mesh = _Mesh(grid, wires, collector_mask)
    shape = (grid.nx, grid.ny)

    # Which wires are above corona onset with no space charge present?
    phi0 = mesh.poisson_solver(wires, [False] * len(wires))()
    flux0 = mesh.lap @ phi0
    in_corona = [bool(w.voltage_v > 0
                      and flux0[k] / (2 * math.pi * w.radius_m) > peek_field(w.radius_m))
                 for w, k in zip(wires, mesh.wire_nodes)]

    while True:
        if not any(in_corona):
            return FieldResult([0.0] * len(wires), 0.0, 0.0, 0.0, 1.0, 0.0, True, 0, in_corona,
                               phi0.reshape(shape), np.zeros(shape), grid)
        active, currents, phi, rho, wx, wy, converged, it = _solve_corona(
            mesh, wires, in_corona, v_ms, mobility, max_iter, tol)
        # A wire whose discharge is shut off by its neighbours' space charge is a
        # plain conductor, not a clamped emitter: re-solve with it passive.
        off = [m for m, i in zip(active, currents) if i <= 0.0]
        if not off or not converged:
            break
        for m in off:
            in_corona[m] = False

    fx, fy = mesh.force(phi, rho, wx, wy)
    total = float(currents.sum())
    all_currents = [0.0] * len(wires)
    for m, i in zip(active, currents):
        all_currents[m] = float(i)
    power = float(sum(i * wires[m].voltage_v for m, i in zip(active, currents)))
    collected = mesh.inflow(rho, wx, wy, mesh.collector)
    for m, k in enumerate(mesh.wire_nodes):
        if not in_corona[m]:   # ions landing on a non-emitting wire return energy at its voltage
            node = np.zeros(mesh.n, dtype=bool)
            node[k] = True
            landed = mesh.inflow(rho, wx, wy, node)
            collected += landed
            power -= landed * wires[m].voltage_v
    escaped = mesh.escaped(rho, v_ms)
    frac = (lambda x: x / total) if total > 0 else (lambda x: 0.0)
    return FieldResult(all_currents, fx, fy, power, frac(collected) if total > 0 else 1.0,
                       frac(escaped), converged, it, in_corona,
                       phi.reshape(shape), rho.reshape(shape), grid)
