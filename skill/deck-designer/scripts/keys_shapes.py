"""Keys and one padlock: only the key that fits is in the lock, the others lie beside it.

``key`` comes in four kinds, ``padlock`` is open or shut, ``inserted`` puts a key in from below. ``standing`` compares numbers by how
long each key is, ``bunch`` counts the keys that fit, and ``unlocking`` opens one more lock at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CRIMSON, WINE, WHITE, SUN, SHADE = "#B5172F", "#8E1224", "#FFFFFF", "#FFD65C", "#7C0D1D"
GOLD, GOLD_DARK, GOLD_LIGHT, PLATE, PLATE_DARK, SLOT = "#F5BE3B", "#C08512", "#FFE9A6", "#D99B1E", "#A97110", "#5C3A00"
STEEL, STEEL_DARK, STEEL_DEEP = "#C9D1DE", "#8E99AD", "#6C778B"
MINT, AMBER, SKY, IVORY, DULL = "#3FB7A5", "#FFA63D", "#7FA8FF", "#FFFFFF", "#D4808B"
DARK = {MINT: "#1F8274", AMBER: "#CC7410", SKY: "#4A72CC", IVORY: "#C3CAD8", GOLD: GOLD_DARK, DULL: "#A85462", STEEL: STEEL_DARK}
_TEETH = (((11, 60), (30, 70), (16, 86), (30, 102), (13, 120), (27, 138), (11, 154)), ((11, 70), (34, 70), (34, 92), (20, 92), (20, 112), (34, 112), (34, 140), (11, 140)),
          ((11, 50), (24, 64), (14, 78), (34, 96), (14, 114), (24, 132), (11, 146)), ((11, 84), (34, 84), (34, 104), (22, 104), (22, 122), (34, 122), (34, 146), (11, 146)))


class KeysError(ValueError):
    """The keys cannot do this; the message says what to change."""


def outline(kind: int = 0, long: float = 172) -> Shape:
    """A key with its head on top and its bit pointing down; head and blade meet in (0, 0) and the blade is ``long``. The head
    reaches up to -108."""
    if kind == 0:
        head = oval(0, -52, 56, sides=48) - oval(0, -66, 20, sides=28)
    elif kind == 1:
        head = rect(-54, -108, 108, 106, 24) - rect(-24, -88, 48, 26, 13)
    elif kind == 2:
        head = poly([(58 * math.cos(math.pi * k / 3), -58 + 58 * math.sin(math.pi * k / 3)) for k in range(6)]) - oval(0, -70, 17, sides=26)
    elif kind == 3:
        head = (oval(-28, -40, 31) | oval(28, -40, 31) | oval(0, -77, 31) | oval(0, -46, 26)) - oval(0, -77, 13, sides=22) - oval(-28, -40, 11, sides=20) - oval(28, -40, 11, sides=20)
    else:
        raise KeysError("钥匙只有四种，写 0 到 3")
    teeth = [(a, b + long - 172) for a, b in _TEETH[kind]]
    return join([head, rect(-22, -6, 44, 16, 4), poly([(-13, 0), (13, 0), (13, long - 16), (0, long), (-13, long - 16)]), poly([(0, teeth[0][1]), *teeth, (0, teeth[-1][1])])])


def key(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, kind: int = 0, color: str = IVORY, long: float = 172, shade: str | None = SHADE) -> None:
    """A key around the point where its head meets the blade."""
    shape = outline(kind, long)
    if shade:
        put(Turned(paper, x + 10 * k, y + 16 * k, k, turn), shape, shade)
    p = Turned(paper, x, y, k, turn)
    put(p, shape, color)
    put(p, shape - shape.move(-6, -6), DARK.get(color) or mix(color, "#201008", .3))
    put(p, rect(-3, 8, 5, long - 36, 2), DARK.get(color) or mix(color, "#201008", .3))


def padlock(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, open: bool = True, color: str = GOLD, shade: str | None = SHADE) -> Point:  # noqa: A002
    """A padlock whose body is 312 by 244 at ``k`` = 1, its middle on (x, y). Returns where a figure on its plate belongs."""
    p, cast = Turned(paper, x, y, k, turn), Turned(paper, x + 17 * k, y + 25 * k, k, turn)
    lift = -104 if open else -52
    arch = (oval(0, lift - 126, 107, sides=64) - oval(0, lift - 126, 69, sides=52)) & rect(-200, lift - 326, 400, 200)
    shackle = join([arch, rect(-107, lift - 128, 38, -lift + 60), rect(69, lift - 128, 38, 50 if open else -lift + 60)])
    body, dark = rect(-156, -140, 312, 244, 34), DARK.get(color) or mix(color, "#201008", .32)
    if shade:
        put(cast, shackle, shade)
        put(cast, body, shade)
    put(p, shackle, STEEL)
    put(p, shackle - shackle.move(-10, -3), STEEL_DARK)
    put(p, rect(-101, lift - 120, 7, 116, 3), "#FFFFFF")
    if open:
        put(p, rect(70, lift - 86, 36, 8), STEEL_DEEP)
        put(p, rect(74, -146, 28, 12, 4), SLOT)
    put(p, body, color)
    put(p, body - body.move(-12, -14), dark)
    put(p, rect(-134, -122, 250, 10, 5), mix(color, "#FFFFFF", .55))
    plate = rect(-106, -84, 200, 122, 16)
    put(p, plate, mix(color, dark, .5))
    put(p, plate - plate.move(3, 5), dark)
    return p.at(-6, -23)


def inserted(paper, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, kind: int = 0, color: str = IVORY, shade: str | None = SHADE) -> None:
    """A key pushed up into the lock at (x, y), only its head and a bit of the blade still out. Goes down after the lock."""
    whole = outline(kind).path.transform(1, 0, 0, -1, 0, 178)
    shape = Shape(whole) & rect(-200, 104, 400, 400)
    if shade:
        put(Turned(paper, x + 14 * k, y + 20 * k, k, turn), shape, shade)
    p = Turned(paper, x, y, k, turn)
    put(p, rect(-36, 95, 72, 14, 5), SLOT)
    put(p, shape, color)
    put(p, shape - shape.move(-9, -5), DARK.get(color) or mix(color, "#201008", .3))


def standing(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A key for each number, standing on its head, exactly as long as the number is large. Returns the middle of each and its tip."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise KeysError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall, foot = h - 10, y + h - 10
    least = tall * min(values) / most
    k = min(step * .62 / 116, least / 185, 1.35)
    if k * 116 < 30:
        raise KeysError("钥匙太小，看不清；少放几把、把 box 放大，或者别把相差太多的数放在一起")
    put(paper, rect(x, foot, w, 10), SHADE)
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        kind = (i - 1) % 4
        shape = outline(kind, high / k - 108)
        top = min(p[1] for r in shape.rings() for p in r)  # the four heads are not all equally high
        shape = outline(kind, high / k + top)
        shape = Shape(shape.path.transform(k, 0, 0, -k, mid, foot + top * k))
        color = GOLD if i == focus else STEEL
        put(sheet, shape, color)
        put(sheet, shape - shape.move(-6 * k, 0), DARK[color])
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    return out


def bunch(paper, count: int, lit: int, box: Box, *, colors: tuple[str, str] = (GOLD, DULL), across: int | None = None) -> list[Point]:
    """``count`` keys on hooks, the first ``lit`` in the first colour. Returns where they hang."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise KeysError("要 1–100 把，对得上的不能比一共的多")
    spots, wide, n = grid(count, box, 2.35, 200, across)
    if wide < 16:
        raise KeysError("钥匙太小，数不清；把 box 放大")
    k, sheets = wide * .74 / 116, []
    shape = outline(1 if count > 60 else 0)
    for r in range(math.ceil(count / n)):
        here = min(n, count - r * n)
        a, b = spots[r * n]
        paper.rect(a - wide / 2, b - 157 * k, here * wide, 12 * k, SHADE)
    for i, (a, b) in enumerate(spots):
        sheet, own = Print(), Shape(shape.path.transform(k, 0, 0, k, a, b - 32 * k))
        color = colors[0] if i < lit else colors[1]
        put(sheet, own, color)
        put(sheet, own - own.move(-8 * k, -4 * k), DARK.get(color) or mix(color, "#201008", .3))
        put(sheet, stroke([(a, b - 150 * k), (a, b - 118 * k), (a + 9 * k, b - 104 * k)], 9 * k, round_ends=False), STEEL)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def unlocking(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A padlock for each step: those done are open, the one at ``focus`` is red and has the key in it, those to come are shut."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise KeysError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise KeysError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .74 / 312, (h - 6) / 622)
    if k * 312 < 40:
        raise KeysError("地方太小，锁看不清；把 box 放大")
    middle, sheets, out = y + h / 2 + 26 * k, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        done = i <= now
        padlock(sheet, mid, middle, k, open=done, color="#FF7A6B" if i == focus else GOLD if done else "#C46A78", shade=None)
        if i == now:
            inserted(sheet, mid, middle, k, shade=None)
        sheets.append(sheet)
        out.append((mid, middle - 337 * k))
    side_by_side(paper, sheets)
    return out


__all__ = ["AMBER", "CRIMSON", "DULL", "GOLD", "IVORY", "KeysError", "MINT", "SHADE", "SKY", "STEEL", "SUN", "WHITE", "WINE", "bunch", "inserted", "key", "outline", "padlock",
           "side_by_side", "standing", "unlocking"]
