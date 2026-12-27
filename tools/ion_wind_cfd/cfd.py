"""Flow simulation of the wing section with the ion force: gmsh mesh + OpenFOAM simpleFoam.

Steady incompressible RANS on a body-fitted, wall-resolved mesh one cell thick.
The wing sits at zero incidence in the mesh, as in the field solver, and the
free stream is turned to set the angle of attack, so the ion force field (fixed
to the wing, like the wire) needs no rotation.
"""
import math
import os
import pathlib
import re
import shutil
import subprocess

import numpy as np

from quav.design import Design
from quav.ion_wind import cell_force
from quav.sizing import RHO
from quav.wing_thruster import WING_SECTION, section_mask, section_surfaces, simulate_wing

HERE = pathlib.Path(__file__).resolve().parent
NU = 1.5e-5          # kinematic viscosity of air, m^2/s
DEPTH = 0.01         # mesh thickness, m
FAR_CHORDS = 20      # far-field radius in chords
FIRST_CELL_M = 2.5e-5  # first cell height: y+ below 1 at cruise
ENV = {**os.environ, "LD_LIBRARY_PATH": str(HERE), "FOAM_SIGFPE": "false",
       "WM_PROJECT_DIR": "/usr/share/openfoam", "FOAM_ETC": "/usr/share/openfoam/etc"}
HEADER = "FoamFile{version 2.0;format ascii;class %s;object %s;}\n"


def mesh(path, chord, gap, refine=1.0, section=WING_SECTION):
    """Write a gmsh mesh: quad boundary layer on the wing, fine cells from the wire to the wake."""
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    geo, fld = gmsh.model.geo, gmsh.model.mesh.field
    upper, lower = section_surfaces(section, 120)

    def point(p):
        return geo.addPoint(p[0] * chord, p[1] * chord, 0, 0.001)
    te, le = point((1, 0)), point((0, 0))
    top = geo.addSpline([le] + [point(p) for p in upper[1:-1]] + [te])
    bottom = geo.addSpline([le] + [point(p) for p in lower[1:-1]] + [te])
    for c in (top, bottom):
        geo.mesh.setTransfiniteCurve(c, int(140 * refine), "Bump", 0.12)
    r = FAR_CHORDS * chord
    centre = geo.addPoint(chord / 2, 0, 0, 1)
    rim = [geo.addPoint(chord / 2 + r * math.cos(a), r * math.sin(a), 0, 2 * chord)
           for a in (0, math.pi / 2, math.pi, -math.pi / 2)]
    arcs = [geo.addCircleArc(rim[i], centre, rim[(i + 1) % 4]) for i in range(4)]
    surface = geo.addPlaneSurface([geo.addCurveLoop(arcs), geo.addCurveLoop([top, -bottom])])
    geo.synchronize()

    def box(size, x0, x1, y0, y1, blend):
        b = fld.add("Box")
        for k, v in dict(VIn=size / refine, VOut=2 * chord, XMin=x0, XMax=x1, YMin=y0, YMax=y1,
                         Thickness=blend).items():
            fld.setNumber(b, k, v)
        return b
    sizes = [box(0.004, -gap - 0.03, chord + 0.06, -0.08, 0.09, 2.0),
             box(0.0064, chord, chord + 0.6, -0.08, 0.09, 2.0),
             box(0.010, -gap - 0.12, chord + 0.3, -0.2, 0.2, 3.0)]
    dist = fld.add("Distance")
    fld.setNumbers(dist, "CurvesList", [top, bottom])
    fld.setNumber(dist, "Sampling", 400)
    near = fld.add("Threshold")
    for k, v in dict(InField=dist, SizeMin=0.0012 / refine, SizeMax=0.004 / refine,
                     DistMin=0.006, DistMax=0.04, StopAtDistMax=1).items():
        fld.setNumber(near, k, v)
    smallest = fld.add("Min")
    fld.setNumbers(smallest, "FieldsList", sizes + [near])
    fld.setAsBackgroundMesh(smallest)
    layer = fld.add("BoundaryLayer")
    fld.setNumbers(layer, "CurvesList", [top, bottom])
    fld.setNumbers(layer, "FanPointsList", [te])
    fld.setNumbers(layer, "FanPointsSizesList", [15])
    for k, v in dict(Size=FIRST_CELL_M / refine, Ratio=1 + 0.15 / refine, Thickness=0.0075,
                     Quads=1).items():
        fld.setNumber(layer, k, v)
    fld.setAsBoundaryLayer(layer)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm", 5)
    out = geo.extrude([(2, surface)], 0, 0, DEPTH, [1], recombine=True)
    geo.synchronize()
    faces = [t for d, t in out if d == 2]
    gmsh.model.addPhysicalGroup(3, [t for d, t in out if d == 3], name="air")
    gmsh.model.addPhysicalGroup(2, [surface, faces[0]], name="sides")
    gmsh.model.addPhysicalGroup(2, faces[1:5], name="far")
    gmsh.model.addPhysicalGroup(2, faces[5:], name="wing")
    gmsh.model.mesh.generate(3)
    gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
    gmsh.write(str(path))
    gmsh.finalize()


def _write(path, cls, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER % (cls, path.name) + body)


def _shell(cmd, case, log):
    with open(case / log, "w") as f:
        return subprocess.run(cmd, shell=True, cwd=case, env=ENV, stdout=f,
                              stderr=subprocess.STDOUT).returncode


def setup(case, alpha_deg, v_ms, model, with_force, turbulence=0.002, iters=1000):
    a = math.radians(alpha_deg)
    u = f"({v_ms * math.cos(a):.8g} {v_ms * math.sin(a):.8g} 0)"
    k = 1.5 * (turbulence * v_ms) ** 2
    omega = k / (5 * NU)
    tu = turbulence * 100
    re_theta = 1173.51 - 589.428 * tu + 0.2196 / tu**2 if tu <= 1.3 else 331.5 * (tu - 0.5658) ** -0.671
    units = {"p": "[0 2 -2 0 0 0 0]", "U": "[0 1 -1 0 0 0 0]", "k": "[0 2 -2 0 0 0 0]",
             "omega": "[0 0 -1 0 0 0 0]", "nut": "[0 2 -1 0 0 0 0]",
             "gammaInt": "[0 0 0 0 0 0 0]", "ReThetat": "[0 0 0 0 0 0 0]"}

    def field(name, value, far, wall):
        _write(case / "0" / name, "volVectorField" if name == "U" else "volScalarField",
               f"dimensions {units[name]};\ninternalField uniform {value};\n"
               f"boundaryField{{sides{{type empty;}} far{{{far}}} wing{{{wall}}}}}\n")

    def inflow(x):
        return f"type inletOutlet;inletValue uniform {x:.6g};value uniform {x:.6g};"
    field("U", u, f"type freestreamVelocity;freestreamValue uniform {u};value uniform {u};",
          "type noSlip;")
    field("p", 0, "type freestreamPressure;freestreamValue uniform 0;value uniform 0;",
          "type zeroGradient;")
    field("k", k, inflow(k), "type fixedValue;value uniform 1e-12;")
    field("omega", omega, inflow(omega), "type omegaWallFunction;value uniform 1e5;")
    field("nut", k / omega, "type calculated;value uniform 0;",
          "type nutLowReWallFunction;value uniform 0;")
    if "LM" in model:
        field("gammaInt", 1, inflow(1), "type zeroGradient;")
        field("ReThetat", re_theta, inflow(re_theta), "type zeroGradient;")
    _write(case / "constant" / "transportProperties", "dictionary",
           f"transportModel Newtonian; nu {NU};\n")
    _write(case / "constant" / "turbulenceProperties", "dictionary",
           f"simulationType RAS; RAS{{RASModel {model}; turbulence on; printCoeffs off; "
           f"{model}Coeffs{{decayControl yes; kInf {k:.6g}; omegaInf {omega:.6g};}}}}\n")
    # The option also logs the wing force, so it is always present; "force" switches the ion force.
    _write(case / "system" / "fvOptions", "dictionary",
           "ion{type ionForceSource;active yes;selectionMode all;"
           f"force {'yes' if with_force else 'no'};nu {NU};}}\n")
    _write(case / "system" / "controlDict", "dictionary",
           f"application simpleFoam; startFrom startTime; startTime 0; stopAt endTime; "
           f"endTime {iters}; deltaT 1; writeControl timeStep; writeInterval {iters}; "
           'purgeWrite 1; writePrecision 9; timePrecision 8;\nlibs ("libionForce.so");\n')
    _write(case / "system" / "fvSchemes", "dictionary", """ddtSchemes{default steadyState;} gradSchemes{default Gauss linear;}
divSchemes{default none; div(phi,U) bounded Gauss linearUpwind default; div(phi,k) bounded Gauss limitedLinear 1; div(phi,omega) bounded Gauss limitedLinear 1; div(phi,gammaInt) bounded Gauss limitedLinear 1; div(phi,ReThetat) bounded Gauss limitedLinear 1; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes{default Gauss linear corrected;} interpolationSchemes{default linear;} snGradSchemes{default corrected;} wallDist{method meshWave;}
""")
    _write(case / "system" / "fvSolution", "dictionary", """solvers{ p{solver GAMG;smoother GaussSeidel;tolerance 1e-9;relTol 0.05;} "(U|k|omega|gammaInt|ReThetat)"{solver smoothSolver;smoother symGaussSeidel;tolerance 1e-11;relTol 0.05;nSweeps 1;} }
SIMPLE{consistent yes;nNonOrthogonalCorrectors 0;residualControl{p 2e-7;U 2e-7;}} relaxationFactors{equations{U 0.85;k 0.7;omega 0.7;gammaInt 0.7;ReThetat 0.7;}}
""")


def _foam_list(path):
    return re.search(r"\n(\d+)\s*\n\((.*)\n\)", path.read_text(), re.S)[2]


def cells(case):
    """Cell centres (x, y) and volumes, from the faces on the z = 0 side of the one-cell-thick mesh."""
    pm = case / "constant" / "polyMesh"
    pts = np.array(_foam_list(pm / "points").replace("(", " ").replace(")", " ").split(),
                   float).reshape(-1, 3)
    faces = [list(map(int, line[line.index("(") + 1:-1].split()))
             for line in _foam_list(pm / "faces").split("\n") if "(" in line]
    owner = np.array(_foam_list(pm / "owner").split(), int)
    centres, volumes = np.zeros((owner.max() + 1, 2)), np.zeros(owner.max() + 1)
    for face, cell in zip(faces, owner):
        p = pts[face]
        if p[:, 2].max() < 1e-9:
            x, y = p[:, 0], p[:, 1]
            x2, y2 = np.roll(x, -1), np.roll(y, -1)
            cross = x * y2 - x2 * y
            area = cross.sum() / 2
            centres[cell] = ((x + x2) * cross).sum() / (6 * area), ((y + y2) * cross).sum() / (6 * area)
            volumes[cell] = abs(area) * DEPTH
    if not (volumes > 0).all():
        raise RuntimeError("mesh is not one cell thick")
    return centres, volumes


def run(case, alpha_deg, v_ms, ion=None, d: Design | None = None, model="kOmegaSST",
        refine=1.0, fill=True, field_h=0.003, iters=1000, keep=False,
        section=WING_SECTION) -> dict:
    """One flow run. ion = (gap_m, z_m, voltage_v) switches the discharge on.

    Returns wind-axis forces per metre of span. drag_aero and lift_aero are the
    air's force on the wing skin; body_thrust and body_up are the ion force on
    the air, whose reaction the electrodes feel, so the aircraft's totals are
    drag_net = drag_aero - body_thrust and lift_net = lift_aero - body_up.
    """
    d = d or Design()
    case = pathlib.Path(case)
    case.mkdir(parents=True, exist_ok=True)
    chord = d.mean_chord_m
    mesh(case / "m.msh", chord, ion[0] if ion else 0.15, refine, section)
    setup(case, alpha_deg, v_ms, model, ion is not None, iters=iters)
    if _shell("gmshToFoam m.msh", case, "log.mesh"):
        raise RuntimeError(f"gmshToFoam failed, see {case / 'log.mesh'}")
    (case / "m.msh").unlink()
    boundary = case / "constant" / "polyMesh" / "boundary"
    text = re.sub(r"(sides\s*\{\s*type\s+)patch", r"\1empty", boundary.read_text())
    boundary.write_text(re.sub(r"(wing\s*\{\s*type\s+)patch", r"\1wall", text))
    centres, volumes = cells(case)
    info, body = {}, np.zeros(2)
    if ion is not None:
        gap, z, volts = ion
        wing = simulate_wing(d, gap, z, volts, v_ms, h=field_h, section=section)
        if not wing.usable:
            raise RuntimeError(f"field solution for {ion} is not usable")
        f, info = cell_force(wing.field, v_ms, centres, volumes, DEPTH,
                             section_mask(section, chord) if fill else None)
        body = (f * volumes[:, None]).sum(axis=0) / DEPTH
        rows = "\n".join(f"({a:.7g} {b:.7g} 0)" for a, b in f / RHO)
        _write(case / "0" / "ionForce", "volVectorField",
               f"dimensions [0 1 -2 0 0 0 0];\ninternalField nonuniform List<vector>\n{len(f)}\n(\n"
               f"{rows}\n)\n;\nboundaryField{{sides{{type empty;}} "
               "far{type calculated;value uniform (0 0 0);} "
               "wing{type calculated;value uniform (0 0 0);}}\n")
        info.update(solver_fy=wing.lift_n_per_m, power_w_per_m=wing.power_w_per_m,
                    wire_drag_n_per_m=wing.thrust_n_per_m - wing.net_thrust_n_per_m)
    code = _shell("simpleFoam", case, "log.simpleFoam")
    log = np.loadtxt(case / "wingForce.dat")
    if code or log.ndim < 2 or len(log) < 40:
        raise RuntimeError(f"simpleFoam failed, see {case / 'log.simpleFoam'}")
    tail = log[-30:, 1:] * RHO / DEPTH
    pressure, viscous = tail[:, :2].mean(axis=0), tail[:, 2:].mean(axis=0)
    a = math.radians(alpha_deg)

    def drag(f):
        return float(f[0] * math.cos(a) + f[1] * math.sin(a))

    def lift(f):
        return float(f[1] * math.cos(a) - f[0] * math.sin(a))
    res = dict(alpha=alpha_deg, v=v_ms, ion=list(ion) if ion else None, model=model, refine=refine,
               fill=fill, field_h=field_h, section=section, cells=int(len(volumes)), samples=int(len(log)),
               drag_aero=drag(pressure + viscous), lift_aero=lift(pressure + viscous),
               drag_pressure=drag(pressure), drag_friction=drag(viscous),
               body_thrust=drag(body), body_up=lift(body),
               unsteadiness=float(np.hypot(*(tail[:, :2] + tail[:, 2:]).std(axis=0))),
               q=0.5 * RHO * v_ms**2 * chord, **info)
    wall = np.loadtxt(case / "wingWall.dat")
    res["wall"] = {"x": np.round(wall[:, 0], 6).tolist(), "y": np.round(wall[:, 1], 6).tolist(),
                   "p": np.round(wall[:, 2] * RHO, 4).tolist(),          # Pa, gauge
                   "fx": np.round(wall[:, 3] * RHO, 3).tolist(),         # N/m^3 next to the skin
                   "fy": np.round(wall[:, 4] * RHO, 3).tolist()}
    res["drag_net"] = res["drag_aero"] - res["body_thrust"]
    res["lift_net"] = res["lift_aero"] - res["body_up"]
    if not keep:
        for sub in case.iterdir():
            if sub.is_dir():
                shutil.rmtree(sub)
    return res
