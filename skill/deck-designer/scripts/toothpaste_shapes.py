"""Toothpaste: squeeze from the end, roll up what is empty, and a little more always comes out.

``tube`` draws one lying in any direction, its flat part exactly as long as asked and marked off in cells, with a pressed end or a
rolled one; ``standing`` puts it on its cap. ``brush``, ``squirt``, ``cap``, ``cup`` and ``wall`` furnish the washbasin. ``lengths``
compares numbers by length, ``tray`` counts full and squeezed ones, and ``squeezing`` rolls up one more cell at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, curve, flatten, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from ice_shapes import side_by_side

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Paint = tuple[str, str]

TILE, GROUT, LIGHT, PALE, SHELF, EDGE = "#8FDDDB", "#7CD3D3", "#9FE6E2", "#E6F7F5", "#F6F1E6", "#D9D2C2"
SHADE, INK, WINE = "#6FC3C4", "#10294A", "#A50F1B"
RED, BLUE, GOLD, WHITE, SKY, ORANGE, CHALK = "#E8343F", "#1F55C8", "#FFC93C", "#FFFFFF", "#38B6E8", "#FF7A2F", "#C9DCE0"
DARK = {RED: "#B81F2D", BLUE: "#153E9A", ORANGE: "#D2561A", SKY: "#2492C2", CHALK: "#AEC6CB"}
TIN, TIN_DARK, LINE = "#E3E8F0", "#A9B3C4", "#8D99B3"
STRIPES, REDS, BLUES, PALES = (RED, BLUE), (RED, RED), (BLUE, BLUE), (CHALK, CHALK)
HEAD, NECK, PRESSED = .64, .46, .15  # how far the cap, the open neck and the pressed end reach, for a tube 1 high


class ToothpasteError(ValueError):
    """The tubes cannot be drawn like this; the message says what to change."""


def _dark(color: str) -> str:
    return DARK.get(color) or mix(color, "#0B1C3A", .25)


def tail(rolled: float) -> float:
    """How thick the end of a tube 1 high is after ``rolled`` cells have been rolled up."""
    return PRESSED if rolled <= 0 else .20 + .035 * min(rolled, 8)


def tube(paper, x: float, y: float, long: float, high: float, *, cells: int = 0, rolled: float = 0, paint: Paint = STRIPES, closed: str | None = BLUE,
         turn: float = 0.0, flip: bool = False, full: float | None = None, waist: float = 0.0) -> None:
    """A tube that begins at (x, y) and runs to the right, ``high`` at its end. The flat part is exactly ``long`` with a mark after
    every cell; behind it is the pressed end or, after ``rolled`` cells, the roll. ``closed`` is the colour of the cap, None leaves the
    neck open. ``waist`` 0-1 pinches it in the middle."""
    h, sheet, small = high, Print(), high < 70
    half = lambda u: h * (.40 + .10 * u / (full or long)) * (1 - waist * math.exp(-(((u / long) - .5) / .17) ** 2))  # noqa: E731
    marks = [long * i / 30 for i in range(31)] if waist else [0, long]
    body = poly([(u, -half(u)) for u in marks] + [(u, half(u)) for u in marks[::-1]])
    # neck or cap, and the shoulder
    if closed:
        top = poly([(-HEAD * h, -.27 * h), (-HEAD * h, .27 * h), (-.20 * h, .33 * h), (-.20 * h, -.33 * h)])
        put(sheet, top, closed)
        put(sheet, top & rect(-h, .12 * h, 2 * h, h), _dark(closed))
        if not small:
            put(sheet, join(rect(-.58 * h, v * h, .32 * h, .025 * h) for v in (-.19, -.11, -.03, .05)), mix(closed, WHITE, .25))
    else:
        put(sheet, rect(-NECK * h, -.15 * h, .30 * h, .30 * h, .02 * h), "#E6E9EE")
        put(sheet, join(rect(u * h, -.16 * h, .03 * h, .32 * h) for u in (-.41, -.33, -.25)), "#B7BEC9")
    shoulder = poly([(-.20 * h, -.22 * h), (-.12 * h, -.28 * h), (1, -.40 * h), (1, .40 * h), (-.12 * h, .28 * h), (-.20 * h, .22 * h)])
    put(sheet, shoulder, WHITE)
    put(sheet, shoulder & rect(-h, .14 * h, 2 * h, h), "#CDD5E0")
    # what is printed on it
    put(sheet, body, WHITE)
    up, down = body & rect(-9, -h, long + 18, .82 * h), body & rect(-9, .18 * h, long + 18, h)
    put(sheet, up, paint[0])
    put(sheet, down, paint[1])
    put(sheet, body & rect(-9, .33 * h, long + 18, h), _dark(paint[1]))
    if not small:
        put(sheet, body & (rect(-9, -.18 * h, long + 18, .045 * h) | rect(-9, .135 * h, long + 18, .045 * h)), GOLD if paint[0] != CHALK else WHITE)
        put(sheet, body & (rect(-9, -.36 * h, long + 18, .05 * h)), mix(paint[0], WHITE, .45))
        if cells:
            step = long / cells
            put(sheet, join([rect(i * step - .011 * h, -.075 * h, .022 * h, .15 * h) for i in range(1, cells) if i * step < long - 2] or [rect(0, 0, .1, .1)]), INK if paint[0] != CHALK else LINE)
        if (rolled or waist) and long > .7 * h and paint[0] != CHALK:
            at, w = (long / 2 + .1 * h, .24) if waist else (long, .26)
            fold = lambda u, v, a: blob([(at + (u - a) * h, (v - .015) * h), (at + u * h, (v - .05) * h), (at + (u + a * .7) * h, v * h), (at + u * h, (v + .015) * h)], 5)  # noqa: E731
            put(sheet, join([fold(-.22, -.29, w), fold(-.42, -.24, w * .8)]) & up, _dark(paint[0]))
            put(sheet, fold(-.30, .25, w) & down, _dark(paint[1]))
            put(sheet, fold(-.45, .10, w * .8) & body & rect(-9, -.13 * h, long + 18, .26 * h), "#D5DBE6")
    # the end
    t = tail(rolled) * h
    if rolled > 0:
        roll = rect(long, -.54 * h, t, 1.08 * h, min(.09 * h, t * .45)) | rect(long, -.54 * h, t * .5, 1.08 * h, .02 * h)
        put(sheet, roll, TIN)
        put(sheet, roll & rect(long + t * .66, -h, h, 2 * h), TIN_DARK)
        if not small:
            put(sheet, rect(long + t * .10, -.50 * h, t * .10, 1.0 * h), WHITE)
            put(sheet, join(rect(long + t * u, -.52 * h, .012 * h, 1.04 * h) for u in (.32, .5)), LINE)
        put(sheet, oval(long + t / 2, .54 * h, t / 2, .07 * h, 28), "#F4F6FA")
        if not small:
            turns = min(3, 1 + rolled * .3)
            put(sheet, stroke([(long + t / 2 + (t / 2 - .02 * h) * (1 - a / (turns * 12.6)) * math.cos(a * .5), .54 * h + .055 * h * (1 - a / (turns * 12.6)) * math.sin(a * .5)) for a in range(int(turns * 12))], max(1.6, .012 * h)), "#6F7C95")
    else:
        put(sheet, rect(long, -.52 * h, t, 1.04 * h, .015 * h), TIN)
        put(sheet, join(rect(long + t * u, -.50 * h, t * .09, 1.0 * h) for u in ((.45,) if small else (.24, .46, .68))), TIN_DARK)
    flatten(sheet)
    out = Turned(paper, x, y, 1, turn, flip)
    for color, shapes in sheet.layers:
        for shape in shapes:
            out.fill(shape, color)


def standing(paper, x: float, foot: float, wide: float, tall: float, *, turn: float = 0.0, **how) -> float:
    """A tube on its cap; the flat part is ``tall``. Returns how high it all reaches."""
    a = turn - math.pi / 2
    tube(paper, x + HEAD * wide * math.cos(a), foot + HEAD * wide * math.sin(a), tall, wide, turn=a, **how)
    return foot - (HEAD + tail(how.get("rolled", 0))) * wide - tall


def squirt(paper, line: Sequence[Point], width: float) -> None:
    """Paste along ``line``: white with a red and a blue stripe."""
    w, way = width, curve(line)
    whole = stroke(way, w)
    put(paper, whole, WHITE)
    put(paper, whole - whole.move(-w * .02, -w * .24), "#CBD6E4")
    put(paper, stroke([(x, y - w * .24) for x, y in way], w * .17), RED)
    put(paper, stroke([(x, y + w * .10) for x, y in way], w * .17), SKY)


def brush(paper, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, flip: bool = False, color: str = ORANGE, paste: bool = False) -> None:
    """A toothbrush 780 k long, its head at (x, y) and the handle to the right; with ``paste`` on it if asked."""
    sheet = Print()
    body = poly([*curve([(-40, 4), (-40, -12), (-22, -24), (100, -25), (232, -24), (330, -14), (520, -17), (700, -20), (738, -2), (700, 18), (520, 13), (330, 8), (232, 18), (100, 19), (-22, 18)], True)])
    put(sheet, body, color)
    put(sheet, body - body.move(0, -14), _dark(color))
    put(sheet, stroke([(350, -8), (690, -12)], 5), mix(color, WHITE, .42))
    one = lambda i: -28 + i * 21  # noqa: E731
    for blue, main, dark in ((False, WHITE, "#D6DEE8"), (True, SKY, _dark(SKY))):
        those = [i for i in range(12) if (i % 3 == 0) == blue]
        put(sheet, join(rect(one(i), -78, 18, 56, 3) for i in those), main)
        put(sheet, join(rect(one(i) + 11, -76, 7, 54, 2) for i in those), dark)
    if paste:
        squirt(sheet, [(-14, -92), (30, -100), (80, -95), (130, -103), (180, -96), (222, -108)], 40)
    flatten(sheet)
    out = Turned(paper, x, y, k, turn, flip)
    for c, shapes in sheet.layers:
        for shape in shapes:
            out.fill(shape, c)


def cap(paper, x: float, y: float, k: float = 1.0, color: str = BLUE) -> None:
    """A cap that has been taken off, the middle of its foot on (x, y)."""
    sheet = Turned(paper, x, y - 38 * k, k)
    body = poly([(-44, -40), (44, -40), (54, 30), *curve([(54, 30), (28, 38), (0, 40), (-28, 38), (-54, 30)])])
    put(sheet, body, color)
    put(sheet, body & rect(16, -60, 60, 120), _dark(color))
    put(sheet, join(rect(-36 + i * 13, -26, 4, 54, 2) for i in range(4)), mix(color, WHITE, .25))
    put(sheet, oval(0, -40, 44, 12), mix(color, WHITE, .25))
    put(sheet, oval(0, -40, 32, 8), "#0F2C70")


def cup(paper, x: float, foot: float, wide: float, colors: Sequence[str]) -> None:
    """A tumbler with a brush for each colour in it."""
    k, high = wide / 300, wide * 1.05
    for i, color in enumerate(colors):
        lean = (i - (len(colors) - 1) / 2) * .17
        reach = 560 * k
        brush(paper, x + math.sin(lean) * reach, foot - 40 * k - math.cos(lean) * reach, k * .72, turn=math.pi / 2 + lean, color=color)
    glass = poly([(x - wide / 2, foot - high), (x + wide / 2, foot - high), (x + wide * .42, foot), (x - wide * .42, foot)])
    put(paper, glass, "#FDFEFF")
    put(paper, glass & rect(x + wide * .22, foot - high, wide, high), "#D3E1EA")
    put(paper, glass & rect(x - wide, foot - high * .62, 2 * wide, high * .16), SKY)
    put(paper, glass & rect(x + wide * .22, foot - high * .62, wide, high * .16), _dark(SKY))
    put(paper, rect(x - wide * .52, foot - high - 6, wide * 1.04, 14, 7), "#E8F0F5")


def wall(paper, floor: float = 560, size: float = 150, width: float = 1280) -> None:
    """The tiled wall down to ``floor``: only the joints and a few lighter tiles, for a page in the colour TILE."""
    rows = math.ceil(floor / size)
    lighter, joints = [], [rect(0, r * size - 3, width, 6) for r in range(1, rows)]
    for r in range(rows):
        low, shift = min(size, floor - r * size), -size / 2 if r % 2 else 0
        for c in range(math.ceil(width / size) + 2):
            left = shift + c * size
            joints += [rect(left - 3, r * size, 6, low)] if 3 < left < width - 3 else []
            if (2 * c + 5 * r) % 7 == 1:
                a, b = max(0, left + 3), min(width, left + size - 3)
                lighter += [rect(a, r * size + 3, b - a, low - 3)] if b > a else []
    put(paper, join(lighter), LIGHT)
    put(paper, join(joints), GROUT)


def shelf(paper, y: float = 560, width: float = 1280) -> None:
    """What everything stands on, from ``y`` to the foot of the page."""
    paper.rect(0, y, width, 720 - y, SHELF)
    paper.rect(0, y, width, 12, EDGE)


def lengths(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A tube for each number; its flat part is exactly as long as the number is large, one mark every ``cell``. Returns the right end
    of each and its middle."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ToothpasteError("要 2–7 个大于 0 的数")
    most, step = max(values), h / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 14)
    if most / cell > 40:
        raise ToothpasteError("格子太多，数不清；让一格代表更多（cell 调大）")
    high = min(step * .76, w * .16, 130)
    k = (w - (HEAD + PRESSED) * high) / most
    if high < 26 or k * most < 60 or k * min(values) < 3:
        raise ToothpasteError("牙膏太小，看不清；少放几支、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, left = [], [], x + HEAD * high
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), y + step * (i - .5)
        tube(sheet, left, mid, v * k, high, paint=REDS if i == focus else BLUES, closed=RED if i == focus else BLUE, full=most * k)
        n = math.ceil(v / cell - 1e-6)
        if high >= 40:
            put(sheet, join([rect(left + j * cell * k - 1.2, mid - high * .075, 2.4, high * .15) for j in range(1, n)] or [rect(left, mid, .1, .1)]), INK)
        sheets.append(sheet)
        out.append((left + v * k + PRESSED * high, mid))
    side_by_side(paper, sheets)
    return out


def tray(paper, count: int, full: int, box: Box, *, paints: tuple[Paint, Paint | None] = (STRIPES, None)) -> None:
    """``count`` tubes on their caps in rows; the first ``full`` are full, the others squeezed out and rolled up, or full too in another paint."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= full <= count:
        raise ToothpasteError("要 1–100 支，没挤的不能比一共的多")
    wide, across = max((min(w / n / 1.4, h / math.ceil(count / n) / 2.5, 130), n) for n in range(1, count + 1))
    if wide < 13:
        raise ToothpasteError("牙膏太小，数不清；把 box 放大")
    rows, sheets = math.ceil(count / across), []
    x0, y0 = x + (w - across * wide * 1.4) / 2, y + (h - rows * wide * 2.5) / 2
    for i in range(count):
        row, col = divmod(i, across)
        sheet, flat = Print(), i >= full and paints[1] is None
        paint = paints[0] if i < full or flat else paints[1]
        standing(sheet, x0 + wide * 1.4 * (col + .5), y0 + wide * 2.5 * (row + 1) - wide * .1, wide, wide * (.22 if flat else 1.5), rolled=5 if flat else 0, paint=paint, closed=BLUE, full=wide * 1.5)
        sheets.append(sheet)
    side_by_side(paper, sheets)


def squeezing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One tube for each step, rolled up by a cell more every time and red at ``focus``; those after it are pale. Returns the middle
    of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ToothpasteError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ToothpasteError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .52, h * .32)
    cell = (h - 2 - (HEAD + tail(1)) * wide) / count
    if wide < 30 or cell < 8:
        raise ToothpasteError("地方太小，牙膏看不清；把 box 放大")
    foot, sheets, out = y + h - 1, [], []
    for i in range(1, count + 1):
        sheet, mid, left = Print(), x + step * (i - .5), count + 1 - i
        paint = PALES if i > now else REDS if i == focus else BLUES
        top = standing(sheet, mid, foot, wide, cell * left, cells=left, rolled=i, paint=paint, closed=paint[0], full=cell * count)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "BLUES", "CHALK", "EDGE", "GOLD", "GROUT", "HEAD", "INK", "LIGHT", "ORANGE", "PALE", "PALES", "RED", "REDS", "SHADE", "SHELF", "SKY", "STRIPES",
           "TILE", "ToothpasteError", "WINE", "brush", "cap", "cup", "lengths", "squirt", "shelf", "side_by_side", "squeezing", "standing", "tail", "tray", "tube", "wall"]
