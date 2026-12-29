"""A jigsaw puzzle whose pieces really fit: every knob is exactly the hole of its neighbour.

``board`` lays a picture out in pieces and leaves out the ones that are missing, ``loose`` puts one of them beside it. ``stacks``
compares numbers by piles of pieces, ``laid`` counts pieces that are in their place, and ``growing`` puts one more in at every step.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Iterable, Sequence

from cut_shapes import Shape, blob, drawn, join, oval, poly, put, rect
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Sides = tuple[int, int, int, int]

BLUE, NAVY, WHITE, SUN, PALE = "#2457C5", "#173E96", "#FFFFFF", "#FFDD66", "#F7E9D0"
RED, BUTTER, GAP = "#E8453C", "#FFC94A", "#1B4AAF"
DARK = {RED: "#A92420", BUTTER: "#D0921A", PALE: "#D5BE97", "#3FB08F": "#22806A", "#8E5BC4": "#66389A"}
GREEN, PURPLE = "#3FB08F", "#8E5BC4"
EDGE, HOLE, HOLE_DARK, SEAM = "#D5BE97", "#94784C", "#6F5732", "#A98A5C"


class JigsawError(ValueError):
    """The pieces cannot lie like this; the message says what to change."""


def grid(count: int, box: Box, tall: float = 1.0, most: float = 1e9, across: int | None = None) -> tuple[list[Point], float, int]:
    """Room for ``count`` equal things in rows, each ``tall`` times as high as it is wide: their middles, how wide each may be, and
    how many go in a row."""
    x, y, w, h = box
    wide, n = max((min(w / n, h / math.ceil(count / n) / tall, most), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    rows = math.ceil(count / n)
    left, top = x + (w - wide * n) / 2, y + (h - wide * tall * rows) / 2
    return [(left + wide * (i % n + .5), top + wide * tall * (i // n + .5)) for i in range(count)], wide, n


def _edge(a: Point, b: Point, sign: int, size: float, fine: int = 5) -> list[Point]:
    """From ``a`` to just before ``b``, clockwise; ``sign`` 1 has a knob outwards, -1 a hole for one."""
    if not sign:
        return [a]
    long = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / long, (b[1] - a[1]) / long
    at = lambda t, v: (a[0] + ux * (long / 2 + (t - .5) * size) + uy * v * sign * size, a[1] + uy * (long / 2 + (t - .5) * size) - ux * v * sign * size)  # noqa: E731
    out = [a, at(.37, 0)]
    for hull in (((.37, 0), (.44, 0), (.43, .06), (.39, .11)), ((.39, .11), (.30, .25), (.70, .25), (.61, .11)), ((.61, .11), (.57, .06), (.56, 0), (.63, 0))):
        for t in (k / fine for k in range(1, fine + 1)):
            u = 1 - t
            out.append(at(*(u**3 * hull[0][z] + 3 * u * u * t * hull[1][z] + 3 * u * t * t * hull[2][z] + t**3 * hull[3][z] for z in (0, 1))))
    return out


def piece(x: float, y: float, w: float, h: float, sides: Sides, fine: int = 5) -> Shape:
    """One piece on the cell at (x, y); ``sides`` says top, right, bottom, left: 1 a knob, -1 a hole, 0 straight."""
    a, b, c, d = (x, y), (x + w, y), (x + w, y + h), (x, y + h)
    size = min(w, h) * 1.05
    return poly([*_edge(a, b, sides[0], size, fine), *_edge(b, c, sides[1], size, fine), *_edge(c, d, sides[2], size, fine), *_edge(d, a, sides[3], size, fine)])


def _sign(i: int, j: int, down: bool) -> int:
    return 1 if (i * 7 + j * 5 + 3 * down + i * j) % 2 else -1


def sides(i: int, j: int, there) -> Sides:
    """How the piece in column ``i`` and row ``j`` is cut; ``there`` says whether a cell belongs to the puzzle."""
    return (-_sign(i, j - 1, True) if there(i, j - 1) else 0, _sign(i, j, False) if there(i + 1, j) else 0,
            _sign(i, j, True) if there(i, j + 1) else 0, -_sign(i - 1, j, False) if there(i - 1, j) else 0)


def plain(paper, shape: Shape, color: str, thick: float) -> None:
    """A piece of one colour with a darker rim to the right and below."""
    put(paper, shape, color)
    put(paper, shape - shape.move(-thick, -thick), DARK.get(color, EDGE))


@functools.lru_cache(maxsize=2)
def _picture() -> tuple[tuple[str, Shape], ...]:
    """A sailing boat before the mountains on 580 by 528, only what can be seen of each colour."""
    water = rect(-60, 322, 700, 260)
    layers = [
        (rect(-60, -60, 700, 660), "#FFD36B"), (oval(400, 190, 92), "#FFF1B8"), (oval(400, 190, 66), "#FF7A45"),
        (poly([(-60, 330), (110, 110), (200, 220), (262, 158), (440, 330)]), "#8E5BC4"), (poly([(110, 110), (200, 220), (230, 330), (130, 330)]), "#6D3FA3"),
        (poly([(110, 110), (70, 162), (100, 176), (118, 160), (142, 178), (152, 161)]), "#FFFFFF"),
        (blob([(260, 345), (400, 270), (520, 282), (680, 250), (680, 360), (300, 360)]), "#3FA66B"),
        (water, "#1FA7B8"), (rect(330, 338, 140, 9, 4) | rect(350, 360, 104, 8, 4) | rect(372, 382, 62, 7, 3), "#FFB37A"),
        (blob([(-60, 470), (120, 448), (330, 480), (660, 452), (660, 640), (-60, 640)]), "#14808F"),
        (drawn("M128 414H318Q300 462 268 462H172Q144 460 128 414Z"), "#D92E3F"), (rect(128, 414, 190, 10), "#FFFFFF"), (rect(219, 232, 7, 182), "#5A2E1A"),
        (drawn("M232 240Q318 320 306 396H232Z"), "#FFFFFF"), (drawn("M213 262Q150 330 146 396H213Z"), "#FFE3D2"),
    ]
    seen, out = Shape(), []
    for shape, color in reversed(layers):
        out.append((color, shape - seen))
        seen = seen | shape
    return tuple(out)


def _scaled(shape: Shape, k: float, m: float, x: float, y: float) -> Shape:
    return Shape(shape.path.transform(k, 0, 0, m, x, y))


def _cells(cols: int, rows: int, missing: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    gone = set(missing)
    if not 2 <= cols <= 8 or not 2 <= rows <= 6 or any(not (0 <= i < cols and 0 <= j < rows) for i, j in gone) or len(gone) >= cols * rows:
        raise JigsawError("一幅 2–8 列、2–6 行；缺的要在里面，不能全缺")
    return [(i, j) for j in range(rows) for i in range(cols) if (i, j) not in gone]


def _cut(i: int, j: int, cols: int, rows: int, w: float, h: float) -> Shape:
    return piece(i * w, j * h, w, h, sides(i, j, lambda a, b: 0 <= a < cols and 0 <= b < rows))


def board(paper, x: float, y: float, wide: float, *, cols: int = 5, rows: int = 4, missing: Iterable[tuple[int, int]] = (), frame: bool = True, shade: str | None = NAVY) -> None:
    """The puzzle ``wide`` across around (x, y) without the ``missing`` pieces, each a (column, row)."""
    missing = set(missing)
    cells = _cells(cols, rows, missing)
    high = wide * .91
    left, top, w, h = x - wide / 2, y - high / 2, wide / cols, high / rows
    rim = wide * .038 if frame else 0
    outer = rect(left - rim, top - rim, wide + 2 * rim, high + 2 * rim, rim * .5)
    if shade:
        put(paper, outer.move(wide * .024, wide * .034), shade)
    if frame:
        put(paper, outer, PALE)
        put(paper, outer - outer.move(-wide * .01, -wide * .01), EDGE)
        put(paper, rect(left, top, wide, high), SEAM)
    here = [_cut(i, j, cols, rows, w, h).move(left, top) for i, j in cells]
    gap = max(.7, wide * .0026)
    body = join([p & p.move(gap, gap) & p.move(-gap, -gap) for p in here])
    if missing and frame:
        hole = join([_cut(i, j, cols, rows, w, h).move(left, top) for i, j in missing])
        put(paper, hole, HOLE)
        put(paper, hole - hole.move(wide * .009, wide * .012), HOLE_DARK)
        body = body - hole
    for color, shape in _picture()[::-1]:
        put(paper, _scaled(shape, wide / 580, high / 528, left, top) & body, color)


def loose(paper, x: float, y: float, wide: float, cell: tuple[int, int], *, cols: int = 5, rows: int = 4, turn: float = 0.0, shade: str | None = NAVY) -> None:
    """The piece of ``cell`` from a board ``wide`` across, lying by itself around (x, y)."""
    _cells(cols, rows, [cell])
    high, w, h = wide * .91, wide / cols, wide * .91 / rows
    i, j = cell
    cx, cy = (i + .5) * w, (j + .5) * h
    shape = _cut(i, j, cols, rows, w, h)
    lay = lambda s, a=0.0, b=0.0: s.move(-cx, -cy).turn(turn).move(x + a, y + b)  # noqa: E731
    if shade:
        put(paper, lay(shape, w * .11, w * .17), shade)
    put(paper, lay(shape, w * .04, w * .06), EDGE)
    for color, part in _picture()[::-1]:
        put(paper, lay(_scaled(part, wide / 580, high / 528, 0, 0) & shape), color)


def stacks(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A pile of fitted pieces for each number, together exactly as high as the number is large; one piece is ``cell`` and the top
    one is only as high as what is left over. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise JigsawError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20, 50) if most / (ten * m) <= 7)
    tall, foot = h - 10, y + h - 10
    each, wide = tall * cell / most, min(step * .64, 150)
    if each < 18 or wide < 34 or tall * min(values) / most < 8:
        raise JigsawError("拼图块太小，看不清；少放几摞、把 box 放大，或者别把相差太多的数放在一起")
    put(paper, rect(x, foot, w, 10), NAVY)
    sheets, out = [], []
    for n, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (n - .5), tall * v / most
        whole = math.ceil(high / each - 1e-6)
        color, other = (RED, "#F4766B") if n == focus else (PALE, "#E6D2AB")
        for k in range(whole):
            low, top = foot - k * each, max(foot - high, foot - (k + 1) * each)
            size = low - top
            above = (1 if k + 1 < whole and foot - high < top - each * .3 else 0)
            shape = piece(mid - wide / 2, top, wide, size, (above, 0, 0, 0), 4)
            below = 1 if k and size > each * .3 else 0
            if below:
                shape = shape - piece(mid - wide / 2, low, wide, each, (1, 0, 0, 0), 4)
            tint = color if k % 2 == 0 else other
            put(sheet, shape, tint)
            put(sheet, shape & rect(mid + wide / 2 - wide * .07, top - each, wide * .07, 3 * each), "#A92420" if n == focus else EDGE)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    return out


def laid(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str | None] = (BUTTER, None), across: int | None = None) -> list[Point]:
    """``count`` pieces that fit, the first ``lit`` in their place in the first colour; the others are holes, or pieces in the second
    colour. Returns the middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise JigsawError("要 1–100 块，拼好的不能比一共的多")
    spots, wide, n = grid(count, box, 1.0, 190, across)
    if wide < 20:
        raise JigsawError("拼图块太小，数不清；把 box 放大")
    there = lambda i, j: 0 <= i < n and j >= 0 and j * n + i < count  # noqa: E731
    shapes = [piece(a - wide / 2, b - wide / 2, wide, wide, sides(k % n, k // n, there), 4) for k, (a, b) in enumerate(spots)]
    gap, thick = max(.6, wide * .012), wide * .05
    sheets = []
    for k, shape in enumerate(shapes):
        sheet, inner = Print(), shape & shape.move(gap, gap) & shape.move(-gap, -gap)
        if k < lit or colors[1]:
            plain(sheet, inner, colors[0] if k < lit else colors[1], thick)
        else:
            put(sheet, inner, NAVY)
            put(sheet, inner - inner.move(thick, thick), "#0F2C70")
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def growing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same small puzzle once for each step with one more piece in it; the newest at ``focus`` is red, and after it the
    holes are still empty."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise JigsawError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise JigsawError("focus 是第几步，从 1 数起")
    step, now, n = w / count, focus or count, 2 if count <= 4 else 3
    rows = math.ceil(count / n)
    wide = min(step * .80 / n, h / rows / 1.05, 130)
    if wide < 26:
        raise JigsawError("地方太小，拼图块看不清；把 box 放大")
    there = lambda i, j: 0 <= i < n and j >= 0 and j * n + i < count  # noqa: E731
    top, sheets, out = y + (h - rows * wide) / 2, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        left, pad, lit = mid - n * wide / 2, wide * .1, i if i <= now else 0
        put(sheet, rect(left - pad, top - pad, n * wide + 2 * pad, rows * wide + 2 * pad, pad), PALE if lit else "#4F7BD6")
        for k in range(count):
            shape = piece(left + wide * (k % n), top + wide * (k // n), wide, wide, sides(k % n, k // n, there), 4)
            shape = shape & shape.move(1, 1) & shape.move(-1, -1)
            if k < lit:
                plain(sheet, shape, RED if k == i - 1 and i == focus else BUTTER, wide * .05)
            else:
                put(sheet, shape, NAVY)
        sheets.append(sheet)
        out.append((mid, top - pad))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "BUTTER", "GREEN", "JigsawError", "NAVY", "PALE", "PURPLE", "RED", "SUN", "WHITE", "board", "grid", "growing", "laid", "loose", "piece", "plain",
           "side_by_side", "sides", "stacks"]
