"""Something taken apart along one line, every layer still in its place: here a burger.

``bun``, ``salad``, ``tomato``, ``cheese``, ``patty`` and ``base`` are the layers, each a list of shapes round (0, 0); ``lay`` puts one
on the page, ``axis`` is the line they all sit on. ``layers`` compares numbers by how thick each layer is, ``burgers`` counts, and
``building`` adds a layer with every step.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Layer = list[tuple[Shape, str]]

MINT, INK, CRUST, CRUST_DARK, CRUMB, SEED = "#BFE5DA", "#16302B", "#E8943A", "#C06D20", "#F8CB8C", "#FFF8EA"
GREEN, GREEN_DARK, GREEN_LIGHT, RED, RED_DARK, RED_LIGHT = "#4FAE3F", "#2F7F2E", "#83C878", "#E5412F", "#B42A1E", "#FF9C7E"
GOLD, GOLD_DARK, BROWN, BROWN_DARK, PALE, PALE_DARK, PALE_LIGHT, SHADE = "#FFC933", "#DD9C10", "#7A4128", "#53291A", "#9CCFC1", "#84BBAC", "#B0DACE", "#9ACFC1"
TINTS = ((CRUST, CRUST_DARK), (GREEN, GREEN_DARK), (BROWN, BROWN_DARK), (GOLD, GOLD_DARK), (RED, RED_DARK), (GREEN_LIGHT, GREEN), (CRUMB, CRUST))
FLAT = .30


class ExplodedError(ValueError):
    """This does not come apart; the message says what to change."""


def drum(paper, x: float, top: float, r: float, thick: float, color: str, dark: str, *, flat: float = FLAT) -> None:
    """A round layer exactly ``thick`` thick; the middle of its upper face is on (x, top)."""
    lid = oval(x, top, r, r * flat, 64)
    put(paper, lid | rect(x - r, top, 2 * r, thick) | oval(x, top + thick, r, r * flat, 64), dark)
    put(paper, lid, color)


def _slab(r: float, thick: float, color: str, dark: str) -> Layer:
    lid = oval(0, 0, r, r * FLAT, 64)
    return [(lid | rect(-r, 0, 2 * r, thick) | oval(0, thick, r, r * FLAT, 64), dark), (lid, color)]


def bun(r: float) -> Layer:
    """The upper half, with its seeds; its lower rim is round (0, 0)."""
    h, q, seeds = r * .84, random.Random(4), []
    dome = (oval(0, 0, r, h, 72) & rect(-r, -h, 2 * r, h)) | oval(0, 0, r, r * FLAT, 64)
    for _ in range(600):
        a, b = q.uniform(-.8, .8) * r, -q.uniform(.1, .9) * h
        if (a / r) ** 2 + (b / h) ** 2 < .74 and all((a - c) ** 2 + (b - d) ** 2 > (r * .22) ** 2 for c, d in seeds):
            seeds.append((a, b))
    return [(dome.move(0, r * .09), CRUST_DARK), (dome, CRUST), (join(oval(a, b, r * .056, r * .034, 14, a / r * .9) for a, b in seeds), SEED)]


def _leaf(r: float, waves: int, deep: float) -> Shape:
    n = waves * 4
    return blob([(r * (1 + deep * math.cos(waves * t)) * math.cos(t), r * FLAT * 1.05 * (1 + deep * math.cos(waves * t)) * math.sin(t)) for t in (2 * math.pi * i / n for i in range(n))], 4)


def salad(r: float) -> Layer:
    return [(_leaf(r * 1.08, 14, .07).move(0, r * .07), GREEN_DARK), (_leaf(r * 1.08, 14, .07), GREEN), (_leaf(r * .72, 11, .09), GREEN_LIGHT)]


def tomato(r: float) -> Layer:
    out: Layer = []
    for a, b in ((-.52, -.04), (.54, .04)):
        c, wide = (a * r, b * r), r * .55
        lid = oval(*c, wide, wide * .35, 48)
        out += [(lid | rect(c[0] - wide, c[1], 2 * wide, r * .08) | oval(c[0], c[1] + r * .08, wide, wide * .35, 48), RED_DARK), (lid, RED)]
        out.append((join(oval(c[0] + wide * .57 * math.cos(t), c[1] + wide * .2 * math.sin(t), wide * .18, wide * .07, 16) for t in (i * math.pi / 3 for i in range(6))), RED_LIGHT))
    return out


def cheese(r: float) -> Layer:
    top = poly([(-1.06 * r, 0), (0, -.36 * r), (1.06 * r, 0), (0, .36 * r)])
    return [(top | top.move(0, r * .08) | poly([(-1.06 * r, 0), (1.06 * r, 0), (1.06 * r, r * .08), (-1.06 * r, r * .08)]), GOLD_DARK), (top, GOLD)]


def patty(r: float) -> Layer:
    return [*_slab(r, r * .24, BROWN, BROWN_DARK), (join(oval(a * r, b * r, r * .08, r * .026, 14) for a, b in ((-.58, -.04), (-.30, .12), (-.20, -.14), (.08, .02), (.34, -.12), (.42, .11), (.66, 0))), BROWN_DARK)]


def base(r: float) -> Layer:
    return _slab(r, r * .26, CRUMB, CRUST_DARK)


PARTS = {"bun": bun, "salad": salad, "tomato": tomato, "cheese": cheese, "patty": patty, "base": base}
SIT = {"bun": .10, "salad": .12, "tomato": .11, "cheese": .11, "patty": .26, "base": .28}


def lay(paper, layer: Layer, x: float, y: float, turn: float = 0, *, pale: bool = False) -> None:
    """One layer on the page, tilted by ``turn`` degrees."""
    for i, (shape, color) in enumerate(layer):
        put(paper, (shape.turn(math.radians(turn)) if turn else shape).move(x, y), ((PALE_DARK, PALE, PALE_LIGHT)[i % 3] if pale else color))


def axis(x: float, y: float, turn: float, long: float, *, on: float = 13, off: float = 13, thick: float = 4) -> Shape:
    """The dashed line through (x, y) that the layers sit on, ``long`` to each side."""
    n = int(2 * long // (on + off))
    return join(rect(x - thick / 2, y - long + i * (on + off), thick, on) for i in range(n)).turn(math.radians(turn), x, y)


def apart(paper, names: Sequence[str], x: float, y: float, r: float, gaps: Sequence[float], turn: float = 0, *, line: bool = True) -> list[Point]:
    """Layers from top to bottom along one line; the first is on (x, y), ``gaps`` are the steps from one to the next. Returns where each one is."""
    if len(gaps) != len(names) - 1 or any(n not in PARTS for n in names):
        raise ExplodedError("层名只能是 " + "、".join(PARTS) + "，间隔比层数少一个")
    a, far, spots = math.radians(turn), 0.0, []
    for gap in (0, *gaps):
        far += gap
        spots.append((x - math.sin(a) * far, y + math.cos(a) * far))
    if line:
        put(paper, axis((spots[0][0] + spots[-1][0]) / 2, (spots[0][1] + spots[-1][1]) / 2, turn, far / 2 + r * 1.6), INK)
    for name, spot in reversed(list(zip(names, spots))):
        lay(paper, PARTS[name](r), *spot, turn)
    return spots


def burger(paper, x: float, foot: float, r: float, names: Sequence[str] = ("bun", "salad", "tomato", "cheese", "patty", "base"), *, pale: bool = False) -> float:
    """All layers on top of each other, standing on ``foot``; returns where the top is."""
    y = foot - r * (.26 + FLAT)
    spots = []
    for name in reversed(names):
        if spots:
            y -= r * SIT[name]
        spots.append((name, y))
        y -= r * .05
    for name, at in spots:
        lay(paper, PARTS[name](r), x, at, pale=pale)
    return spots[-1][1] - r * (.84 if spots[-1][0] == "bun" else FLAT)


def layers(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A layer for each number from top to bottom, exactly as thick as the number is large. Returns for each where its line to the name
    starts: the right edge, halfway down its side."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ExplodedError("要 2–7 个大于 0 的数")
    r, n = min(w / 2, h * .36), len(values)
    flat = FLAT if h > r * 1.6 else .2
    gap = min(r * flat * .95, h * .5 / n)
    unit = (h - 2 * r * flat - gap * (n - 1)) / sum(values)
    if r < 40 or unit <= 0 or unit * min(values) < 4:
        raise ExplodedError("层太薄，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    top, rows, out = y + r * flat, [], []
    for v in values:
        rows.append((top, unit * v))
        top += unit * v + gap
    mid = x + w / 2
    for i, (at, thick) in reversed(list(enumerate(rows))):
        color, dark = (RED, RED_DARK) if i + 1 == focus else TINTS[i % 7] if focus is None or TINTS[i % 7][0] != RED else (CRUMB, CRUST)
        drum(paper, mid, at, r, thick, color, dark, flat=flat)
    for at, thick in rows:
        out.append((mid + r, at + thick / 2))
    return out


def snack(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small burger inside a square of ``w`` round (x, y)."""
    r, tint = w * .42, (lambda c, p: c if on else p)
    half = lambda top, low: rect(x - r, y + top, 2 * r, low - top)  # noqa: E731
    put(paper, oval(x, y - r * .1, r, r * .78, 32) & half(-r, -r * .1), tint(CRUST, PALE))
    put(paper, rect(x - r, y + r * .36, 2 * r, r * .4, r * .18), tint(CRUST, PALE))
    put(paper, rect(x - r * 1.04, y - r * .06, r * 2.08, r * .15, r * .07), tint(GREEN_DARK, PALE_DARK))
    put(paper, rect(x - r, y + r * .12, 2 * r, r * .2, r * .09), tint(BROWN, PALE_DARK))
    if on and w > 36:
        put(paper, join(oval(x + a * r, y + b * r, r * .06, r * .045, 10) for a, b in ((-.5, -.42), (-.12, -.66), (.2, -.4), (.52, -.5))), SEED)


def burgers(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small burgers in rows; the first ``lit`` in colour, the rest faded into the page. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ExplodedError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise ExplodedError("汉堡太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        snack(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def building(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same burger once for every step, one layer higher each time; in colour at ``focus``, pale before it, and only a plate after it; the
    dashed line above each is where the next layers come down.
    Returns the middle of each and the line it stands on."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ExplodedError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ExplodedError("focus 是第几步，从 1 数起")
    order = {2: ("base", "bun"), 3: ("base", "patty", "bun"), 4: ("base", "patty", "salad", "bun"), 5: ("base", "patty", "cheese", "salad", "bun"), 6: ("base", "patty", "cheese", "tomato", "salad", "bun")}[count]
    step, now, foot, out = w / count, focus or count, y + h - 8, []
    r = min(step * .40, h / 2.45)
    if r < 24:
        raise ExplodedError("地方太小，看不清一层层；把 box 放大")
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        dash = max(4, h / 40)
        put(paper, join(rect(mid - 2, y + k * dash * 2, 4, dash) for k in range(int((h - 16) / dash / 2))), PALE_DARK)
        put(paper, rect(mid - r * 1.12, foot, r * 2.24, 8, 4), INK if i == now else PALE_DARK)
        if i <= now:
            burger(paper, mid, foot, r, order[:i][::-1], pale=i != now)
        out.append((mid, foot))
    return out


__all__ = ["BROWN", "BROWN_DARK", "CRUMB", "CRUST", "CRUST_DARK", "ExplodedError", "GOLD", "GOLD_DARK", "GREEN", "GREEN_DARK", "GREEN_LIGHT", "INK", "MINT", "PALE", "PALE_DARK", "PALE_LIGHT", "PARTS", "Print", "RED", "RED_DARK", "SEED", "SHADE", "TINTS", "apart", "axis", "building", "burger", "burgers", "drum", "join", "lay", "layers", "oval", "poly", "put", "rect", "side_by_side", "snack", "stroke"]
