"""Ice lollies: they get shorter while you wait, layer by layer, until only the stick is left.

``lolly`` draws one, any number of layers high, whole or with its top running down; ``stick`` is what remains, ``puddle`` and
``drop`` where the rest went and ``ghost`` the dashed outline of what it was. ``upright`` compares numbers by height, ``boxful``
counts whole ones and bare sticks, and ``melting`` takes a layer off at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, flatten, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

LILAC, PALE, TABLE, SHADE, INK, WINE = "#D3C5F5", "#F1ECFD", "#A78FE0", "#8F76CC", "#33205C", "#A6123A"
RED, CREAM, BLUE = "#FF5D73", "#FFF1D6", "#3FB8C9"
DARK = {RED: "#D63C57", CREAM: "#E6D0A8", BLUE: "#2391A3"}
WOOD, WOOD_DARK = "#E3B77C", "#BF8E52"
THREE = (BLUE, CREAM, RED)  # from the stick up


class IceError(ValueError):
    """The lollies cannot stand like this; the message says what to change."""


def _dark(color: str) -> str:
    return DARK.get(color) or mix(color, "#3A1530", .22)


def _body(w: float, tall: float) -> Shape:
    """The ice, its lower edge on y = 0 and its top at exactly ``tall``: round above, nearly square below."""
    r, n = min(w * .46, tall * .92), 14
    arc = [(-w / 2 + w / 2 * (1 - math.cos(math.pi / 2 * i / n)), -tall + r * (1 - math.sin(math.pi / 2 * i / n))) for i in range(n + 1)]
    q = min(w * .05, tall * .08)
    left = [*((-w / 2 + q - q * math.sin(math.pi / 2 * i / 4), -q + q * math.cos(math.pi / 2 * i / 4)) for i in range(5)), *arc]
    return poly([*left, *[(-x, y) for x, y in left[::-1][1:]]])


def stick(paper, x: float, y: float, w: float, long: float, turn: float = 0.0) -> None:
    """A stick ``w`` wide that hangs down from (x, y)."""
    sheet = Turned(paper, x, y, 1, turn)
    shape = rect(-w / 2, 0, w, long, w / 2)
    put(sheet, shape, WOOD)
    put(sheet, shape - shape.move(-w * .24, 0), WOOD_DARK)
    if w > 22:
        put(sheet, rect(-w * .22, long * .25, w * .06, long * .55), mix(WOOD, WOOD_DARK, .6))
        put(sheet, rect(w * .04, long * .38, w * .06, long * .4), mix(WOOD, WOOD_DARK, .6))


def _melt(w: float, room: float) -> tuple[Shape, Shape, list[Shape]]:
    """What runs down from the top edge, y = 0 there; it reaches at most ``room`` down."""
    k = w / 292
    d = min(k, room / 216)
    line = [(-155, 14), (-150, -14), (-96, -30), (-26, -22), (44, -34), (116, -20), (154, -6), (156, 60), (155, 150), (142, 176), (128, 150), (126, 70), (112, 40), (94, 66), (86, 104), (70, 108),
            (58, 60), (34, 34), (8, 58), (-4, 190), (-20, 214), (-36, 190), (-44, 56), (-88, 36), (-108, 60), (-120, 108), (-138, 118), (-154, 96)]
    shape = blob([(a * k, b * (d if b > 0 else k)) for a, b in line], 5)
    shine = [blob([(a * k, b * k) for a, b in ((-122, -8), (-76, -17), (-18, -10), (-66, -3), (-112, 2))], 4), oval(-22 * k, 190 * d, 4 * k, 11 * d, 14), oval(-145 * k, 92 * d, 4 * k, 10 * d, 14)]
    return shape, shape.move(5 * k, 7 * k), shine


def lolly(paper, x: float, foot: float, w: float, tall: float, *, layer: float | None = None, flavours: Sequence[str] = THREE, melted: str | None = None,
          handle: float | None = None, turn: float = 0.0) -> None:
    """A lolly whose ice stands on ``foot`` and is ``tall`` high, ``layer`` for each colour from the stick up. ``melted`` is the
    colour that is just running down over its (then flat) top. The stick, ``handle`` long, reaches below ``foot``."""
    sheet, layer = Print(), layer or tall / 3
    wood = w * .19
    stick(sheet, 0, -min(w * .07, tall * .5), wood, (w * .54 if handle is None else handle) + min(w * .07, tall * .5))
    body = _body(w, tall) if not melted else rect(-w / 2, -tall, w, tall, w * .05) | rect(-w / 2, -tall, w, tall * .6)
    side = rect(w / 2 - w * .15, -tall - 9, w, tall + 18)
    n = max(1, math.ceil(tall / layer - 1e-6))
    grooves = join(rect(a * w - w * .03, -tall + w * .16, w * .06, max(tall - w * .29, 1), w * .03) for a in (-.25, 0, .25))
    for i in range(n):
        color = flavours[i % len(flavours)]
        band = body & rect(-w, -(i + 1) * layer, 2 * w, layer)
        put(sheet, band, color)
        put(sheet, band & side, _dark(color))
        if tall > w * .5 and w > 40:
            put(sheet, grooves & band, mix(color, _dark(color), .55))
    if w > 40 and tall > w * .5:
        put(sheet, rect(-w * .445, -tall + w * (.10 if melted else .30), w * .04, min(tall * .4, w * .5), w * .02), "#FFFFFF" if flavours[(n - 1) % len(flavours)] == CREAM else mix(flavours[(n - 1) % len(flavours)], "#FFFFFF", .5))
    if melted:
        coat, under, shine = _melt(w, tall * .82)
        up = -tall + w * .02
        put(sheet, under.move(0, up) & body, mix(_dark(melted), "#C9A98A", .45))
        put(sheet, coat.move(0, up), melted)
        put(sheet, (coat - coat.move(-w * .02, -w * .024)).move(0, up), _dark(melted))
        if w > 40:
            for s in shine:
                put(sheet, s.move(0, up), mix(melted, "#FFFFFF", .52))
    flatten(sheet)
    out = Turned(paper, x, foot, 1, turn)
    for color, shapes in sheet.layers:
        for shape in shapes:
            out.fill(shape, color)


def ghost(paper, x: float, foot: float, w: float, tall: float, *, below: float = 0.0, color: str = "#FFFFFF", width: float = 4.5, dash: float = 15, turn: float = 0.0) -> None:
    """The dashed outline of a lolly ``tall`` high, from ``below`` upwards."""
    sheet, ring = Turned(paper, x, foot, 1, turn), max(_body(w, tall).rings(), key=len)
    i = min(range(len(ring)), key=lambda j: (abs(ring[j][1]) > .01, ring[j][0]))
    ring = [*ring[i:], *ring[:i], ring[i]] if below <= 0 else [p for p in sorted(ring, key=lambda p: math.atan2(p[1] + below, p[0]) if p[1] < -below else 9) if p[1] < -below]
    if below > 0:
        ring = [(-w / 2, -below), *ring, (w / 2, -below)]
    run, piece, on = 0.0, [ring[0]], True
    for a, b in zip(ring, ring[1:]):
        steps = max(1, round(math.dist(a, b) / 3))
        for j in range(1, steps + 1):
            c = (a[0] + (b[0] - a[0]) * j / steps, a[1] + (b[1] - a[1]) * j / steps)
            run += math.dist(piece[-1], c)
            piece.append(c)
            if run >= dash:
                if on:
                    put(sheet, stroke(piece, width, round_ends=False), color)
                run, piece, on = 0.0, [c], not on


def puddle(paper, x: float, y: float, w: float, color: str = RED) -> None:
    """What has melted, ``w`` across, its middle on (x, y)."""
    k = w / 510
    shape = blob([(x + a * k, y + b * k) for a, b in ((-245, -8), (-165, -42), (-55, -36), (45, -52), (165, -42), (255, -16), (235, 20), (125, 32), (45, 52), (-85, 42), (-175, 52), (-255, 28))])
    put(paper, shape.move(0, 9 * k), _dark(color))
    put(paper, shape, color)
    put(paper, blob([(x + a * k, y + b * k) for a, b in ((-165, -14), (-95, -26), (-25, -22), (-65, -10), (-145, -2))], 4) | oval(x + 165 * k, y, 30 * k, 8 * k), mix(color, "#FFFFFF", .4))
    for a, b, r in ((-295, -20, 15), (305, 16, 18), (-215, 64, 9)):
        put(paper, oval(x + a * k, y + (b + 4) * k, r * 1.5 * k, r * .6 * k), _dark(color))
        put(paper, oval(x + a * k, y + b * k, r * 1.5 * k, r * .6 * k), color)


def drop(paper, x: float, y: float, r: float, color: str = RED) -> None:
    """A falling drop; its round end is ``r`` thick around (x, y)."""
    side = [(0, -2.7 * r), (.3 * r, -1.6 * r), (.86 * r, -.62 * r)]
    turns = [math.radians(-20 + i * 22) for i in range(11)]
    shape = poly([(x + a, y + b) for a, b in side] + [(x + r * math.cos(t), y + r * math.sin(t)) for t in turns] + [(x - a, y + b) for a, b in side[::-1][:-1]])
    put(paper, shape, color)
    put(paper, shape - shape.move(-r * .24, -r * .1), _dark(color))
    put(paper, oval(x - r * .42, y + r * .05, r * .14, r * .34, 16, .3), mix(color, "#FFFFFF", .6))


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Lollies that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def _pair(color: str) -> tuple[str, str]:
    return color, mix(color, "#FFFFFF", .34) if color != CREAM else mix(CREAM, DARK[CREAM], .4)


def upright(paper, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A lolly for each number; its ice is exactly as high as the number is large and one layer is ``cell``. The sticks are all
    alike and stand on the lower edge of ``box``. Returns the middle of each and the top of the ice."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise IceError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 14)
    if most / cell > 40:
        raise IceError("层数太多，数不清；让一层代表更多（cell 调大）")
    wide = min(step * .62, 150, h * .4)
    handle = min(wide * .5, h * .16)
    k = (h - handle - 2) / most
    if wide < 22 or k * most < 40 or k * min(values) < 3:
        raise IceError("冰棍太小，看不清；少放几根、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        lolly(sheet, mid, y + h - handle - 1, wide, v * k, layer=cell * k, flavours=_pair(RED if i == focus else BLUE), handle=handle)
        sheets.append(sheet)
        out.append((mid, y + h - handle - 1 - v * k))
    side_by_side(paper, sheets)
    return out


def boxful(paper, count: int, left: int, box: Box, *, flavours: tuple[str, str | None] = (RED, None)) -> None:
    """``count`` lollies in rows; the first ``left`` are whole, of the others there is only the stick, or they have a flavour too."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= left <= count:
        raise IceError("要 1–100 根，没化的不能比一共的多")
    high, across = max((min(w / n / .56, h / math.ceil(count / n) / 1.10, 260), n) for n in range(1, count + 1))
    if high < 34:
        raise IceError("冰棍太小，数不清；把 box 放大")
    rows, wide, sheets = math.ceil(count / across), high * .44, []
    x0, y0 = x + (w - across * high * .56) / 2, y + (h - rows * high * 1.10) / 2
    for i in range(count):
        row, col = divmod(i, across)
        sheet, mid, top = Print(), x0 + high * .56 * (col + .5), y0 + row * high * 1.10 + high * .05
        color = flavours[0] if i < left else flavours[1]
        if color:
            lolly(sheet, mid, top + high * .76, wide, high * .76, flavours=(color,), handle=high * .24)
        else:
            stick(sheet, mid, top + high * .30, wide * .19, high * .70)
        sheets.append(sheet)
    side_by_side(paper, sheets)


def melting(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One lolly for each step, a layer shorter every time and red at ``focus``; after it there is only the outline of what will be left."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise IceError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise IceError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .54, h * .42)
    handle = min(wide * .5, h * .18)
    layer = (h - handle - wide * .14) / count
    if wide < 30 or layer < 8:
        raise IceError("地方太小，冰棍看不清；把 box 放大")
    foot, sheets, out = y + h - handle - 1, [], []
    for i in range(1, count + 1):
        sheet, mid, tall = Print(), x + step * (i - .5), layer * (count - i + 1)
        if i > now:
            stick(sheet, mid, foot, wide * .19, handle)
            ghost(sheet, mid, foot, wide, tall, color=SHADE, width=max(2.5, wide * .025), dash=max(8, wide * .09))
        else:
            pair = _pair(RED if i == focus else BLUE)
            lolly(sheet, mid, foot, wide, tall, layer=layer, flavours=pair, handle=handle, melted=None if i == 1 else pair[(count - i + 1) % 2])
        sheets.append(sheet)
        out.append((mid, foot - tall))
    side_by_side(paper, sheets)
    return out


__all__ = ["BLUE", "CREAM", "INK", "IceError", "LILAC", "PALE", "RED", "SHADE", "TABLE", "THREE", "WINE", "boxful", "drop", "ghost", "lolly",
           "melting", "puddle", "side_by_side", "stick", "upright"]
