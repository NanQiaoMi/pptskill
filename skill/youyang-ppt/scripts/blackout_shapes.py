"""A page of writing with nearly everything crossed out by a fat marker; what is left open reads as one sentence.

``bar`` is one crossed out word, ``line`` a line of them with gaps left for words that stay, ``swipe`` the yellow under what counts.
``columns`` compares numbers by how high the crossed out text is, ``sheets`` counts pages, and ``drafts`` crosses out more of the
same page at every step.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from cut_shapes import Shape, join, poly, put, rect
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PAPER, INK, WHITE, YELLOW, YELLOW_DARK = "#F4F1E8", "#15130F", "#FFFFFF", "#FFD62E", "#E0B400"
PALE, PALE_DARK, EDGE, SHADE = "#DEDACD", "#BDB8A8", "#8D8879", "#D3CEBF"


class BlackoutError(ValueError):
    """This cannot be crossed out like that; the message says what to change."""


def bar(x: float, y: float, w: float, h: float, seed: int = 0) -> Shape:
    """One word gone under the marker: a box whose edges wobble a little, never outside ``h`` / 16 of it."""
    q = random.Random(f"{seed}-{x:.0f}-{y:.0f}")
    j = lambda: q.uniform(-h, h) / 16  # noqa: E731
    return poly([(x + j(), y + j()), (x + w / 2, y + j()), (x + w + j(), y + j()), (x + w + j(), y + h + j()), (x + w / 2, y + h + j()), (x + j(), y + h + j())])


def line(y: float, h: float, x0: float, x1: float, gaps: Sequence[tuple[float, float]] = (), seed: int = 0) -> list[Shape]:
    """A crossed out line from ``x0`` to ``x1``, word by word; each gap is (where it starts, how wide), and stays open."""
    q, out, x = random.Random(f"{seed}-{y:.0f}"), [], x0
    for start, stop in [*((a, a + w) for a, w in sorted(gaps)), (x1, x1)]:
        while start - x > h * .5:
            w = min(h * q.choice((1, 2, 2, 3, 4)) * .95, start - x)
            if start - x - w < h * .7:
                w = start - x
            out.append(bar(x, y, w, h, seed))
            x += w + h * .16
        x = stop
    return out


def crossed(paper, lines: Sequence[tuple], x0: float, x1: float, color: str = INK, seed: int = 0) -> None:
    """Several lines; each is (top, height) or (top, height, gaps)."""
    put(paper, join(s for y, h, *gaps in lines for s in line(y, h, x0, x1, gaps[0] if gaps else (), seed)), color)


def swipe(paper, x: float, y: float, w: float, h: float, color: str = YELLOW) -> None:
    """One stroke of the yellow pen, a little slanted at both ends."""
    put(paper, poly([(x + h * .2, y), (x + w, y + h * .06), (x + w - h * .2, y + h), (x, y + h * .94)]), color)


def columns(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Crossed out text for each number, exactly as high as the number is large; the one that matters is yellow. Returns the middle of
    each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise BlackoutError("要 2–7 个大于 0 的数")
    most, step, out = max(values), w / len(values), []
    wide, sheets = min(step * .66, 170), []
    if wide < 40 or h * min(values) / most < 8:
        raise BlackoutError("字栏太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values, 1):
        high, mid, sheet = h * v / most, x + step * (i - .5), Print()
        rows = max(1, round(high / 24))
        each, color, q = high / rows, YELLOW_DARK if i == focus else INK, random.Random(i * 7)
        shapes = []
        for r in range(rows):
            top, thick = y + h - high + each * r, each * (.78 if rows > 1 else 1)
            if r == rows - 1:
                top = y + h - thick
            left, cut = mid - wide / 2, wide * q.choice((.3, .42, .58, .7))
            gap = max(3, wide * .045)
            shapes += [rect(left, top, cut - gap / 2, thick), rect(left + cut + gap / 2, top, wide - cut - gap / 2, thick)]
        put(sheet, join(shapes), color)
        sheets.append(sheet)
        out.append((mid, y + h - high))
    side_by_side(paper, sheets)
    return out


LINES = ((.10, 1), (.235, .82), (.37, .94), (.505, .7), (.64, .9), (.775, .55))


def sheet_of(paper, x: float, y: float, w: float, h: float, *, on: bool = True, left: Sequence[int] = (), mark: bool = False, color: str = INK) -> None:
    """A page round (x, y). ``on`` is a page that is kept: yellow, its lines readable; otherwise every line is crossed out, except the
    ones in ``left``; ``mark`` puts the yellow pen over those."""
    x0, y0, edge = x - w / 2, y - h / 2, max(1.4, w * .018)
    put(paper, rect(x0, y0, w, h), YELLOW_DARK if on else EDGE)
    put(paper, rect(x0 + edge, y0 + edge, w - 2 * edge, h - 2 * edge), YELLOW if on else WHITE)
    inner, at = w * .8, x0 + w * .1
    thin, thick = [], []
    for i, (down, long) in enumerate(LINES):
        if on or i in left:
            thin.append(rect(at, y0 + h * (down + .035), inner * long, h * .035))
        else:
            thick.append(rect(at, y0 + h * down, inner * long, h * .095))
    if mark and left:
        put(paper, join(rect(at - w * .02, y0 + h * LINES[i][0], inner * LINES[i][1] + w * .04, h * .1) for i in left), YELLOW)
    for shapes, c in ((thick, color), (thin, INK)):
        if shapes:
            put(paper, join(shapes), c)


def sheets(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` pages in rows; the first ``lit`` are kept, the rest crossed out. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise BlackoutError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.25, 190, across)
    if wide < 24:
        raise BlackoutError("页太小，数不清；把 box 放大")
    parts = []
    for i, (a, b) in enumerate(spots):
        part = Print()
        sheet_of(part, a, b, wide * .8, wide * 1.06, on=i < lit)
        parts.append(part)
    side_by_side(paper, parts)
    return spots


def drafts(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same page at every step with more of it crossed out; at ``focus`` what is left is yellow, and after it the page is still
    empty. Returns the middle of each and its lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise BlackoutError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise BlackoutError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    high = min(h, step * .8 * 1.3)
    wide = high / 1.3
    if high < 70:
        raise BlackoutError("地方太小，看不清划掉了什么；把 box 放大")
    parts, out = [], []
    for i in range(1, count + 1):
        mid, part, edge = x + step * (i - .5), Print(), max(2, wide * .014)
        x0, y0 = mid - wide / 2, y + h - high
        put(part, rect(x0, y0, wide, high), INK if i == now else PALE_DARK)
        put(part, rect(x0 + edge, y0 + edge, wide - 2 * edge, high - 2 * edge), WHITE if i <= now else PAPER)
        kept = (3, 0, 4, 1, 5, 2)[:len(LINES) - round((len(LINES) - 1) * (i - 1) / (count - 1))]
        if i <= now:
            gone, stay = [], []
            for n, (down, long) in enumerate(LINES):
                (stay if n in kept else gone).append((y0 + high * down, wide * .8 * long))
            if i == now:
                put(part, join(rect(x0 + wide * .08, a, b + wide * .04, high * .1) for a, b in stay), YELLOW)
            put(part, join(rect(x0 + wide * .1, a, b, high * .095) for a, b in gone), INK if i == now else PALE_DARK)
            put(part, join(rect(x0 + wide * .1, a + high * .034, b, high * .03) for a, b in stay), INK if i == now else PALE_DARK)
        parts.append(part)
        out.append((mid, y + h))
    side_by_side(paper, parts)
    return out


__all__ = ["BlackoutError", "EDGE", "INK", "PALE", "PALE_DARK", "PAPER", "Print", "SHADE", "WHITE", "YELLOW", "YELLOW_DARK", "bar", "columns", "crossed", "drafts", "join", "line", "put", "rect", "sheet_of", "sheets", "side_by_side", "swipe"]
