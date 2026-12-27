"""Three-view line drawing (SVG) made by hidden-line projection of the CAD model."""
import datetime

import cadquery as cq
from cadquery import Compound, Shape
from cadquery.occ_impl.exporters.svg import getPaths
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape

from .design import Design

PAGE_W, PAGE_H = 1600, 1650
SCALE = 0.55  # pixels per millimetre
# name: (view normal toward the viewer, page-right direction, page centre x, page centre y)
VIEWS = {
    "Top view": ((0, 0, 1), (0, 1, 0), 800, 450),
    "Front view": ((1, 0, 0), (0, 1, 0), 800, 1010),
    "Side view": ((0, -1, 0), (1, 0, 0), 480, 1400),
}


def _project(shape: Shape, normal, xdir):
    """Visible outline of a shape as SVG path strings plus its 2D bounding box."""
    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*normal), gp_Dir(*xdir))))
    hlr.Update()
    hlr.Hide()
    out = HLRBRep_HLRToShape(hlr)
    visible = []
    for comp in (out.VCompound(), out.Rg1LineVCompound(), out.OutLineVCompound()):
        if not comp.IsNull():
            BRepLib.BuildCurves3d_s(comp, 1e-6)
            visible.append(Shape(comp))
    _, paths = getPaths(visible, [])
    return paths, Compound.makeCompound(visible).BoundingBox()


def _dim_h(x1, x2, y, text):
    xm = (x1 + x2) / 2
    return (f'<path d="M{x1:.1f},{y:.1f} L{x2:.1f},{y:.1f} M{x1:.1f},{y - 6:.1f} L{x1:.1f},{y + 6:.1f} '
            f'M{x2:.1f},{y - 6:.1f} L{x2:.1f},{y + 6:.1f}" class="dim"/>'
            f'<text x="{xm:.1f}" y="{y - 6:.1f}" class="dimtext" text-anchor="middle">{text}</text>')


def _dim_v(x, y1, y2, text):
    ym = (y1 + y2) / 2
    return (f'<path d="M{x:.1f},{y1:.1f} L{x:.1f},{y2:.1f} M{x - 6:.1f},{y1:.1f} L{x + 6:.1f},{y1:.1f} '
            f'M{x - 6:.1f},{y2:.1f} L{x + 6:.1f},{y2:.1f}" class="dim"/>'
            f'<text x="{x + 10:.1f}" y="{ym + 5:.1f}" class="dimtext">{text}</text>')


def three_view(asm: cq.Assembly, d: Design, path: str, mass_kg: float | None = None) -> None:
    solids = [o.obj.val() for name, o in asm.objects.items()
              if name not in (asm.name, "payload_bay")]
    body = Compound.makeCompound(solids)
    bay = asm.objects["payload_bay"].obj.val()
    parts = []
    boxes = {}
    for label, (normal, xdir, cx, cy) in VIEWS.items():
        paths, bb = _project(body, normal, xdir)
        bay_paths, _ = _project(bay, normal, xdir)
        mx, my = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
        tf = f'translate({cx},{cy}) scale({SCALE},-{SCALE}) translate({-mx:.3f},{-my:.3f})'
        parts.append(f'<g transform="{tf}" class="geo">'
                     + "".join(f'<path d="{p}"/>' for p in paths) + "</g>")
        parts.append(f'<g transform="{tf}" class="bay">'
                     + "".join(f'<path d="{p}"/>' for p in bay_paths) + "</g>")
        w, h = bb.xlen * SCALE, bb.ylen * SCALE
        boxes[label] = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, bb)
        parts.append(f'<text x="{cx - w / 2:.1f}" y="{cy - h / 2 - 28:.1f}" class="label">{label}</text>')

    x1, y1, x2, y2, _ = boxes["Front view"]
    parts.append(_dim_h(x1, x2, y2 + 30, f"{round(d.span_m * 1000)}"))
    x1, y1, x2, y2, bb = boxes["Top view"]
    parts.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))
    x1, y1, x2, y2, bb = boxes["Side view"]
    parts.append(_dim_h(x1, x2, y2 + 30, f"{round(bb.xlen)}"))
    parts.append(_dim_v(x2 + 25, y1, y2, f"{round(bb.ylen)}"))

    bar = 500 * SCALE
    mass = f"{mass_kg:.2f} kg" if mass_kg is not None else "see sizing.md"
    title = [
        "Quiet UAV concept: three-view",
        f"Date {datetime.date.today().isoformat()}   Dimensions in mm",
        f"All-up mass {mass}   Wing area {d.wing_area_m2:.3f} m2   Aspect ratio {d.aspect_ratio:g}",
        "Dashed box: empty payload volume "
        + " x ".join(f"{v:g}" for v in d.payload_bay_mm) + " mm",
        "Propeller shown as its swept disc. Concept geometry, not for manufacture.",
    ]
    tx, ty = 1010, 1340
    parts.append(f'<rect x="{tx - 15}" y="{ty - 30}" width="575" height="200" class="frame"/>')
    for i, line in enumerate(title):
        cls = "title" if i == 0 else "note"
        parts.append(f'<text x="{tx}" y="{ty + i * 26}" class="{cls}">{line}</text>')
    parts.append(f'<path d="M{tx},{ty + 140} h{bar} M{tx},{ty + 134} v12 M{tx + bar},{ty + 134} v12" class="dim"/>'
                 f'<text x="{tx + bar + 10}" y="{ty + 145}" class="dimtext">500 mm</text>')

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}" height="{PAGE_H}" '
           f'viewBox="0 0 {PAGE_W} {PAGE_H}">'
           '<style>.geo path{stroke:#111;stroke-width:1.6;fill:none;vector-effect:non-scaling-stroke}'
           '.bay path{stroke:#1668b3;stroke-width:1.4;fill:none;stroke-dasharray:6 4;'
           'vector-effect:non-scaling-stroke}'
           '.dim{stroke:#555;stroke-width:1;fill:none}'
           '.frame{stroke:#111;stroke-width:1.2;fill:none}'
           'text{font-family:Helvetica,Arial,sans-serif;fill:#111}'
           '.label{font-size:20px;font-weight:bold}.title{font-size:22px;font-weight:bold}'
           '.note,.dimtext{font-size:16px}</style>'
           f'<rect width="{PAGE_W}" height="{PAGE_H}" fill="#fff"/>'
           f'<rect x="10" y="10" width="{PAGE_W - 20}" height="{PAGE_H - 20}" class="frame"/>'
           + "".join(parts) + "</svg>")
    with open(path, "w") as f:
        f.write(svg)
