"""N-002 re-run with the figures that the source check of 28 December 2026 turned up.

Three questions, each answered with the N-002 model unchanged:
  - the wing held to the 25 ft span of the proposed Part 108 (section 108.805);
  - the battery at the data sheet's minimum capacity in place of its typical one;
  - the catalogue's highest-energy cell, the preliminary SA147, in place of the SA504.

`python -m quav.n002_verify` prints the table in docs/2026-12-28-source-check.md.
"""
from __future__ import annotations

from . import n002 as M

PART_108_SPAN_M = 25.0 * 0.3048          # proposed limit on wingspan
SA504_MIN_WH = 36.72                     # data sheet minimum; the model uses the typical 37.57
# Amprius SA147, data sheet AMP-TDS-SA147-P0, marked preliminary: 4.4 Ah, 15 Wh typical, 33.6 g,
# 445 Wh/kg at C/10, 300 cycles at 0.2C each way, 1C at most.
SA147 = {"name": "Amprius SiCore SA147", "wh": 15.0, "kg": 0.0336, "overhead": M.PACK_OVERHEAD}
SA147_CYCLES = 300


def _best(spans, max_kg: float, cell_steps: range) -> M.Concept | None:
    """Longest aged season over the given spans, both chords and a range of battery sizes."""
    best = None
    for chord in M.CHORDS:
        for span in spans:
            for cells in cell_steps:
                c = M.close(span, cells, "ribbed", "silicon", chord)
                if c is None or c.aircraft.stall_ms > M.MAX_STALL_MS or c.mass_kg > max_kg:
                    break
                s = M.season(c.aircraft, aged=True)
                key = (s[2] if s else 0, -c.mass_kg)
                if best is None or key > best[0]:
                    best = (key, c)
    return best[1] if best else None


def span_limited(max_lb: float = 55.0, span_m: float = PART_108_SPAN_M) -> M.Concept | None:
    """The best N-002 with its wing no longer than the proposed Part 108 limit."""
    return _best((span_m,), max_lb / M.LB, range(M.SERIES * 6, M.SERIES * 40, M.SERIES))


def minimum_capacity() -> M.Concept:
    """N-002 as designed, with every cell at the data sheet's minimum capacity."""
    c = M.concept()
    return M._with({"SILICON": {**M.SILICON, "wh": SA504_MIN_WH}},
                   lambda: M.close(c.design.span_m, c.cells, c.build, "silicon", c.design.mean_chord_m))


def higher_energy_cell(max_lb: float = M.DESIGN_LB) -> M.Concept | None:
    """The best aircraft at N-002's weight on the SA147 cell."""
    spans = tuple(s for s in M.SEARCH_SPANS if s >= 8.0)
    return M._with({"SILICON": SA147}, lambda: _best(spans, max_lb / M.LB, range(120, 360, M.SERIES)))


def rows() -> list:
    out = []
    for name, c in (("N-002 as designed", M.concept()),
                    ("Wing held to 25 ft (7.62 m), any weight to 55 lb", span_limited()),
                    ("N-002 with cells at the data sheet's minimum capacity", minimum_capacity()),
                    ("Best at 45 lb on the 445 Wh/kg SA147 cell (preliminary data)", higher_energy_cell())):
        out.append((name, c, M.season(c.aircraft), M.season(c.aircraft, aged=True)))
    return out


def main() -> None:
    from .n002_report import _season
    print("| Case | Weight | Span | Battery | Stays up, new battery | Stays up, aged battery |")
    print("|---|---|---|---|---|---|")
    for name, c, new, aged in rows():
        print(f"| {name} | {c.mass_kg:.1f} kg ({c.mass_kg * M.LB:.0f} lb) | {c.design.span_m:.2f} m "
              f"({c.design.span_m / 0.3048:.0f} ft) | {c.cells} cells, {c.aircraft.battery_wh:.0f} Wh | "
              f"{_season(new) if new else 'never'} | {_season(aged) if aged else 'never'} |")


if __name__ == "__main__":
    main()
