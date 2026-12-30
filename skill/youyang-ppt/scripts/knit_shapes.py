"""Knitting: rows of stitches on a needle, and what happens when one of them slips off.

``cloth`` knits a chart, a letter for each stitch, and can let columns run down some rows; ``needle``, ``ball`` and ``thread`` go
with it. ``scarves`` compares numbers by how far the scarves hang down, ``swatch`` counts with stitches and ``growing`` knits a
few rows more at every step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Mapping, Sequence

from cut_shapes import oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

YELLOW, CREAM, NAVY, WINE, SHADE = "#F2B632", "#FFF3DC", "#1E2C55", "#9A100C", "#C98B12"
WOOL = {"C": "#FFF3DC", "R": "#D7372B", "N": "#1E3A73", "G": "#2E8B74", "Y": "#F2B632"}
BACK, GAP = "#C9B48C", "#7A5A2A"  # between the stitches, and where a column has run down
HEART = ("....R....", "...RRR...", "..RRRRR..", ".RRRRRRR.", "RRRRRRRRR", "RRRRRRRRR", ".RRR.RRR.", "..R...R..")[::-1]


class KnitError(ValueError):
    """This cannot be knitted; the message says what to change."""


def _bow(a: Point, b: Point, c: Point, d: Point, n: int = 3) -> list[Point]:
    return [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t**3 * d[i] for i in (0, 1)) for t in (k / n for k in range(n))]


@functools.lru_cache(maxsize=64)
def _leaf(w: float, h: float, side: int) -> tuple[list[Point], list[list[Point]]]:
    """Half a stitch, its top on (0, 0), and the dark edge of it."""
    at = lambda u, v: (side * u, v * h)  # noqa: E731
    tip, n = at(w * .03, 1.22), 3 if w > 22 else 2
    ring = [*_bow(tip, at(w * .02, .8), at(w * .04, .32), at(w * .33, -.06), n), *_bow(at(w * .33, -.06), at(w * .56, .08), at(w * .5, .5), at(w * .34, .78), n),
            *_bow(at(w * .34, .78), at(w * .22, 1), at(w * .1, 1.12), tip, n)]
    shape = poly(ring)
    return ring, (shape - shape.move(-w * .13, -h * .1)).rings() if side > 0 else []


def _stitch(leaves: dict, darks: dict, x: float, y: float, w: float, h: float, wool: str, end: float) -> None:
    for side in (-1, 1):
        ring, dark = _leaf(w, h, side)
        for kind, rings in ((leaves, [ring]), (darks, dark)):
            for r in rings:
                points = [(x + a, y + b) for a, b in r]
                if max(p[1] for p in points) > end:
                    kind.setdefault(wool, []).extend((poly(points) & rect(x - w, y - h, 2 * w, end - y + h)).rings())
                else:
                    kind.setdefault(wool, []).append(points)


def plain(rows: int, columns: int, wool: str = "C") -> list[str]:
    return [wool * columns] * rows


def picture(rows: int, columns: int, motif: Sequence[str] = HEART, *, ground: str = "C", top: int = 0, left: int = 0) -> list[str]:
    """A chart with one motif on plain ground."""
    chart = [list(ground * columns) for _ in range(rows)]
    for i, row in enumerate(motif):
        for j, letter in enumerate(row):
            if letter != "." and top + i < rows and left + j < columns:
                chart[top + i][left + j] = letter
    return ["".join(row) for row in chart]


def cloth(paper, x: float, y: float, chart: Sequence[str], w: float = 29, h: float = 25, *, drops: Mapping[int, int] | None = None,
          cut: float | None = None, on_needle: bool = True, shadow: str | None = SHADE, lost: str = "R") -> int:
    """Knit ``chart`` with its upper left corner on (x, y). ``drops`` tells how many rows a column has run down, ``cut`` where the
    lowest edge is if the last row is not a whole one. Returns how many stitches there are."""
    drops, wide, long = drops or {}, len(chart[0]) * w, len(chart) * h if cut is None else cut
    if shadow:
        put(paper, rect(x + 9, y + 12, wide + 8, long, 6), shadow)
    paper.rect(x - 4, y, wide + 8, long, BACK)
    leaves, darks, count = {}, {}, 0
    for r, row in enumerate(chart):
        for c, letter in enumerate(row):
            if letter != " " and r >= drops.get(c, 0):
                _stitch(leaves, darks, x + (c + .5) * w, y + r * h, w, h, letter, y + long)
                count += 1
    for wool, rings in leaves.items():
        for ring in rings:
            paper.fill(ring, WOOL[wool])
    for wool, rings in darks.items():
        for ring in rings:
            paper.fill(ring, mix(WOOL[wool], "#5A3510", .28))
    for c, rows in drops.items():
        if not rows:
            continue
        paper.rect(x + c * w - 1, y, w + 2, rows * h + h * .3, GAP)
        for r in range(rows):
            put(paper, stroke([(x + c * w - w * .2, y + (r + .3) * h), (x + (c + .5) * w, y + (r + .55) * h), (x + (c + 1.2) * w, y + (r + .3) * h)], h * .24, smooth=True, fine=3), WOOL[chart[r][c]])
        a, b = x + (c + .5) * w, y + rows * h + h * .24
        ring = [(a - w * .24, b + h * .72), (a - w * .45, b - h * .16), (a - w * .28, b - h * .8), (a, b - h), (a + w * .28, b - h * .8), (a + w * .45, b - h * .16), (a + w * .24, b + h * .72)]
        put(paper, stroke(ring, h * .48, smooth=True, fine=4), mix(WOOL[lost], "#3A0A06", .45))
        put(paper, stroke(ring, h * .34, smooth=True, fine=4), mix(WOOL[lost], "#FFFFFF", .2))
    if on_needle:
        loops(paper, x, y, [c for c in range(len(chart[0])) if not drops.get(c)], w, WOOL[chart[0][0]])
    return count


def loops(paper, x: float, y: float, columns: Sequence[int], w: float, wool: str = CREAM) -> None:
    """The stitches that are on the needle, laid over ``needle`` at the height ``y - 0.42 * w``."""
    k, n = w / 29, y - w * .42
    for width, color in ((9.5 * k, mix(wool, "#5A3510", .4)), (7.6 * k, wool)):
        for c in columns:
            a = x + (c + .5) * w
            put(paper, stroke([(a - 7 * k, n + 20 * k), (a - 10 * k, n + 1 * k), (a - 6 * k, n - 14 * k), (a + 2 * k, n - 16 * k), (a + 9 * k, n - 7 * k)], width, smooth=True, fine=3), color)


def needle(paper, x0: float, x1: float, y: float, thick: float = 18, color: str = "#2F9E8F") -> None:
    """A needle with its point to the left."""
    t = thick / 2
    paper.fill([(x0, y), (x0 + thick * 1.9, y - t), (x1, y - t), (x1, y + t), (x0 + thick * 1.9, y + t)], color)
    paper.fill([(x0 + 4, y + t * .22), (x1, y + t * .3), (x1, y + t), (x0 + thick * 1.9, y + t)], mix(color, "#0A2A28", .38))
    paper.fill([(x0 + thick * 2, y - t * .72), (x1, y - t * .72), (x1, y - t * .42), (x0 + thick * 2, y - t * .42)], mix(color, "#FFFFFF", .5))


def thread(paper, points: Sequence[Point], width: float = 8, color: str = WOOL["R"], shadow: str | None = None) -> None:
    if shadow:
        put(paper, stroke([(a + 5, b + 8) for a, b in points], width, smooth=True), shadow)
    put(paper, stroke(points, width, smooth=True), color)


def ball(paper, x: float, y: float, r: float, color: str = WOOL["R"], shadow: str | None = SHADE) -> None:
    """A ball of wool around (x, y)."""
    dark = mix(color, "#3A0505", .42)
    if shadow:
        put(paper, oval(x + r * .18, y + r * .95, r * 1.1, r * .2), shadow)
    whole, half = oval(x, y, r, sides=72), [math.pi * i / 16 for i in range(17)]
    put(paper, whole, color)
    put(paper, whole - oval(x - r * .21, y - r * .23, r * 1.02, sides=72), dark)
    for k in (-.75, -.5, -.25, 0, .25, .5, .75):
        put(paper, stroke([(x + math.cos(t) * r * 1.02, y + math.sin(t) * r * k) for t in half], r * .026, fine=2).turn(-.61, x, y) & whole, dark)
    lens = oval(x + r * .08, y + r * .05, r, r * .5, 56, .84) & whole
    put(paper, lens, mix(color, "#FFFFFF", .13))
    for k in (-.8, -.5, -.2, .1, .4, .7):
        put(paper, stroke([(x + r * .08 + math.cos(t) * r, y + r * .05 + math.sin(t) * r * .5 * k) for t in half], r * .026).turn(.84, x + r * .08, y + r * .05) & lens, dark)


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Pieces that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def _banded(rows: int, columns: int, wool: str) -> list[str]:
    """Two stripes near the needle and one more every eight rows."""
    other = "N" if wool == "R" else "G"
    return [(wool if r % 8 not in (2, 4) else "C" if wool != "C" else other) * columns for r in range(rows)]


def scarves(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None, shadow: str | None = None, columns: int = 8) -> list[Point]:
    """A scarf for each number, all on one needle; it hangs down exactly as far as the number is large, one row is ``cell``.
    Returns the middle of each and its lower edge."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise KnitError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 20)
    if most / cell > 40:
        raise KnitError("行数太多，数不清；让一行代表更多（cell 调大）")
    wide = min(step * .72 / columns, 26)
    top = y + wide * 1.25
    high = min((y + h - top - 4) / (most / cell), wide * 1.5)
    if wide < 7 or high < 6:
        raise KnitError("针脚太小，看不清；少放几条，或者把 box 放大")
    needle(paper, x, x + w, top - wide * .42, wide * .6)
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, rows = Print(), x + step * (i - .5), math.ceil(v / cell - 1e-9)
        cloth(sheet, mid - wide * columns / 2, top, _banded(rows, columns, "R" if i == focus else "C"), wide, high, cut=v / cell * high, shadow=shadow)
        sheets.append(sheet)
        out.append((mid, top + v / cell * high))
    side_by_side(paper, sheets)
    return out


def swatch(paper, count: int, lit: int, box: Box, *, wools: tuple[str, str] = ("R", "C"), shadow: str | None = None) -> None:
    """``count`` stitches knitted from below, ten to a row; the first ``lit`` of them in the first wool. The last row is on the needle."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise KnitError("要 1–100 针，挑出来的不能比一共的多")
    across = min(count, 10)
    rows = math.ceil(count / across)
    k = min((w - 60) / across, (h - 4) / (rows * .86 + 1.25), 110)
    if k < 14:
        raise KnitError("针脚太小，数不清；把 box 放大")
    left, high = x + (w - across * k) / 2, k * .86
    top = y + (h - rows * high - k * 1.25) / 2 + k * 1.25
    letters = wools[0] * lit + wools[1] * (count - lit)
    chart = [letters[r * across:(r + 1) * across].ljust(across) for r in range(rows)][::-1]
    base = top
    short = count - (rows - 1) * across
    if shadow:
        less = high if short < across else 0
        put(paper, rect(left + 9, base + 12 + less, across * k + 8, rows * high - less, 6), shadow)
    if short < across:  # the last row is not full: the needle sits on the row below where it ends
        paper.rect(left - 4, base, short * k + 8, high + 1, BACK)
        paper.rect(left - 4, base + high, across * k + 8, (rows - 1) * high, BACK)
    else:
        paper.rect(left - 4, base, across * k + 8, rows * high, BACK)
    leaves, darks = {}, {}
    for r, row in enumerate(chart):
        for c, letter in enumerate(row):
            if letter != " ":
                _stitch(leaves, darks, left + (c + .5) * k, base + r * high, k, high, letter, base + rows * high)
    for wool, rings in leaves.items():
        for ring in rings:
            paper.fill(ring, WOOL[wool])
    for wool, rings in darks.items():
        for ring in rings:
            paper.fill(ring, mix(WOOL[wool], "#5A3510", .28))
    needle(paper, max(x, left - k), min(x + w, left + across * k + k * .6), base - k * .42, min(k * .5, 22))
    for wool in sorted(set(chart[0][:short])):
        loops(paper, left, base, [c for c in range(short) if chart[0][c] == wool], k, WOOL[wool])


def growing(paper, count: int, box: Box, *, focus: int | None = None, rows: int = 4, shadow: str | None = None) -> list[Point]:
    """One piece for each step, ``rows`` rows longer every time; after ``focus`` there are only the stitches on the needle."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise KnitError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise KnitError("focus 是第几步，从 1 数起")
    cell, done, columns = w / count, focus or count, 7
    wide = min(cell * .70 / columns, 30, (h - 10) / (count * rows * .72 + 1.35))
    if wide < 7:
        raise KnitError("地方太小，针脚看不清；把 box 放大")
    high, top = wide * .86, y + wide * 1.25
    high = min((y + h - top - 4) / (count * rows), wide * 1.1)
    sheets, out = [], []
    for i in range(1, count + 1):
        mid = x + cell * (i - .5)
        needle(paper, mid - cell * .46, mid + cell * .46, top - wide * .42, wide * .6)
        sheet, wool = Print(), "R" if i == focus else "C"
        if i <= done:
            cloth(sheet, mid - wide * columns / 2, top, _banded(i * rows, columns, wool), wide, high, shadow=shadow)
        else:
            loops(sheet, mid - wide * columns / 2, top, range(columns), wide, WOOL["C"])
        sheets.append(sheet)
        out.append((mid, top + (i * rows * high if i <= done else wide * .4)))
    side_by_side(paper, sheets)
    return out


__all__ = ["BACK", "CREAM", "HEART", "KnitError", "NAVY", "SHADE", "WINE", "WOOL", "YELLOW", "ball", "cloth", "growing", "loops",
           "needle", "picture", "plain", "scarves", "side_by_side", "swatch", "thread"]
