"""What the baggage scanner sees: everything lets light through, and where two things lie on each other it is darker.

Orange is cloth, paper and food, green is plastic, blue is metal. A ``Thing`` is a few such layers that move together; ``THINGS`` has
them all and ``show`` lays one down. ``bottles`` compares numbers by height, ``things`` counts, and ``belt`` sends a bag through.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable, Sequence

import pathops
from cut_shapes import Shape, drawn, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

GLASS, CLOTH_PALE, INK, WINE = "#F4F7F1", "#FFE9CF", "#10264F", "#C01E26"
CLOTH, PLASTIC, METAL, RED, DARK = "#F07F13", "#1E9C6B", "#1F4FB0", "#D8232A", "#0B2A6E"
FAINT, FAINT_DARK, MACHINE, MACHINE_DARK = "#D5DDE5", "#B4C0CF", "#33476B", "#1E2F50"


class ScannerError(ValueError):
    """The scanner cannot show this; the message says what to change."""


def veil(color: str, much: float) -> str:
    return f"{color}{round(255 * min(.97, much * 1.14)):02X}"


def rim(shape: Shape, width: float) -> Shape:
    """The edge of a shape, ``width`` thick, inside it."""
    line = pathops.Path(shape.path)
    line.stroke(width * 2, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    line.convertConicsToQuads()
    flat = pathops.Path(fillType=pathops.FillType.WINDING)
    pen = flat.getPen(glyphSet=None)
    for verb, points in line.segments:
        if verb == "moveTo":
            pen.moveTo(points[0])
        elif verb == "lineTo":
            pen.lineTo(points[0])
        elif verb == "qCurveTo":
            for p in points:  # the pieces are short, so their hull is close enough
                pen.lineTo(p)
        elif verb == "closePath":
            pen.closePath()
    flat.simplify(fix_winding=True, keep_starting_points=False)
    return Shape(flat) & shape


def _ring(x: float, y: float, a: float, w: float, b: float | None = None) -> Shape:
    b = b or a
    return oval(x, y, a, b) - oval(x, y, a - w, b - w)


class Thing:
    """Something in the bag: layers of (shape, material, how much it holds back)."""

    def __init__(self) -> None:
        self.layers: list[tuple[Shape, str, float]] = []

    def add(self, shape: Shape, color: str, much: float, edge: float = 0, edge_much: float = .38) -> Thing:
        self.layers.append((shape, color, much))
        if edge:
            self.layers.append((rim(shape, edge), color, edge_much))
        return self

    @functools.cached_property
    def bounds(self) -> Box:
        b = [s.path.bounds for s, _, _ in self.layers]
        return min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b)


def _sneaker() -> Thing:
    t = Thing().add(drawn("M12 14C34 30 66 30 88 4C104 36 146 62 196 70C250 78 290 88 293 128H8C0 92 0 48 12 14Z", 10), CLOTH, .42, 5)
    t.add(drawn("M2 122H296C306 142 294 160 270 160H26C4 160 -4 140 2 122Z"), CLOTH, .5, 4, .45).add(drawn("M292 126C288 96 262 84 226 78C222 98 226 114 236 126Z"), CLOTH, .35)
    t.add(join(stroke([(98 + q * 19, 38 + q * 9.5), (80 + q * 22, 72 + q * 7)], 5) for q in range(6)), CLOTH, .6)
    return t.add(join(oval(a + q * b, c + q * d, 4.6, sides=10) for q in range(6) for a, b, c, d in ((98, 19, 38, 9.5), (80, 22, 72, 7))), METAL, .85)


def _umbrella(long: float = 520, h: float = 34) -> Thing:
    """A closed umbrella lying down, its tip to the left, exactly ``long``."""
    e = long - 96
    t = Thing().add(drawn(f"M34 -5C{e * .4} {-h * .7} {e * .8} {-h} {e} {-h * .9}C{e + 8} {-h * .3} {e + 8} {h * .3} {e} {h * .9}C{e * .8} {h} {e * .4} {h * .7} 34 5Z", 12), PLASTIC, .42, 4, .4)
    t.add(join(stroke([(40, s * 2.5), (e * .5, s * h * .52), (e - 8, s * h * .7)], 3, smooth=True) for s in (-1, 1)), METAL, .75).add(rect(e * .72, -h * .98, 16, h * 1.96), PLASTIC, .55)
    hook = stroke([(e + 30, 0), (long - 38, 0)], 15) | stroke([(long - 38, 0), (long - 20, 3), (long - 8.5, 16), (long - 7.5, 34), (long - 16, 50), (long - 32, 56), (long - 44, 48)], 15, smooth=True)
    return t.add(hook, CLOTH, .62, 3).add(stroke([(0, 0), (long - 40, 0)], 6.5), METAL, .9).add(rect(e - 26, -8, 22, 16, 4) | rect(e * .3, -7, 16, 14, 4), METAL, .8)


def _bottle(tall: float = 320) -> Thing:
    """A bottle 114 wide and exactly ``tall``, its foot on 0; ``tall`` at least 130."""
    top, neck = -tall, max(80, min(106, tall * .36))
    body = drawn(f"M26 {top + 58}C26 {top + 72} 0 {top + 74} 0 {top + neck}V-20Q0 0 20 0H94Q114 0 114 -20V{top + neck}C114 {top + 74} 88 {top + 72} 88 {top + 58}Z", 8)
    level = top + neck + (tall - neck) * .16
    t = Thing().add(body, PLASTIC, .32, 6, .5).add(drawn(f"M7 {level}C40 {level - 14} 76 {level + 14} 107 {level - 6}V-20Q107 -7 94 -7H20Q7 -7 7 -20Z", 8), CLOTH, .4)
    t.add(rect(20, top + 22, 74, 38, 7), METAL, .45, 4).add(drawn(f"M42 {top + 24}V{top + 14}Q42 {top} 57 {top}T72 {top + 14}V{top + 24}H62V{top + 16}Q62 {top + 10} 57 {top + 10}T52 {top + 16}V{top + 24}Z"), METAL, .7)
    marks = [rect(76, y, 24 if i % 2 else 32, 5, 2) for i, y in enumerate(range(-30, int(level) + 12, -24))]
    return t.add(join(marks), PLASTIC, .6) if marks else t


def _key(teeth: int = 3, long: float = 130) -> Shape:
    shaft = rect(24, -8, long - 30, 16, 3) | join(rect(long - 24 - q * 20, 2, 11, 14 + (q % 2) * 9, 2) for q in range(teeth))
    return (oval(0, 0, 31, 28) - rect(-20, -9, 16, 18, 7) | shaft) - rect(40, -2, long - 62, 3.5, 1)


def _keys() -> Thing:
    t = Thing().add(_ring(0, 0, 40, 6), METAL, .85)
    for (teeth, long), turn, color, much in (((3, 130), 18, METAL, .7), ((4, 118), 66, METAL, .62), ((2, 96), 116, CLOTH, .6)):
        t.add(_key(teeth, long).move(36, 0).turn(math.radians(turn)), color, much, 3, .6)
    return t


def _phones() -> Thing:
    t = Thing().add(drawn("M0 150C-14 30 60 0 120 0S254 30 240 150H222C232 48 176 20 120 20S8 48 18 150Z", 14), PLASTIC, .5, 3)
    t.add(stroke([(9, 146), (8, 96), (34, 40), (78, 15), (120, 10), (162, 15), (206, 40), (232, 96), (231, 146)], 4, smooth=True), METAL, .85)
    for x, s in ((8, 1), (232, -1)):
        t.add(rect(x - 26, 122, 52, 104, 24), PLASTIC, .42, 5).add(rect(x + s * 20 - 13, 132, 26, 84, 12), CLOTH, .5).add(_ring(x, 174, 19, 6, 34), METAL, .7).add(oval(x, 174, 7, 14), METAL, .85)
    return t


def _scissors() -> Thing:
    t = Thing()
    for s in (1, -1):
        blade = drawn("M-6 6L-10 -14L176 -4C190 -2 190 2 178 5Z" if s > 0 else "M-6 -6L-10 14L176 4C190 2 190 -2 178 -5Z").turn(math.radians(s * 13))
        grip = oval(-108, -s * 46, 50, 33, turn=math.radians(s * 20)) - oval(-108, -s * 46, 34, 18, turn=math.radians(s * 20))
        t.add(blade, METAL, .72, 3, .5).add(stroke([(4, 0), (-62, -s * 30)], 15), METAL, .55).add(grip | stroke([(-58, -s * 28), (-66, -s * 32)], 22), CLOTH, .62, 3)
    return t.add(oval(0, 0, 9) - oval(0, 0, 3.5), DARK, .9)


def _laptop() -> Thing:
    t = Thing().add(rect(0, 0, 460, 300, 18), PLASTIC, .24, 6, .42).add(join(rect(30 + c * 33.6, 26 + r * 25, 27, 19, 4) for r in range(5) for c in range(12)), PLASTIC, .42)
    t.add(rect(160, 160, 142, 82, 8), PLASTIC, .3).add(join(rect(26 + q * 70, 254, 62, 30, 4) for q in range(6)), METAL, .36).add(drawn("M20 150H150V240H90V210H20Z"), METAL, .26)
    t.add(rect(40, 166, 32, 32, 3) | rect(88, 164, 46, 38, 3), METAL, .5).add(_ring(380, 198, 40, 6), METAL, .6)
    return t.add(join(drawn("M380 198Q392 180 408 184L404 192Q392 190 382 200Z").turn(math.radians(60 * q), 380, 198) for q in range(6)), METAL, .5)


def _glasses() -> Thing:
    left = drawn("M0 10Q0 0 14 0H86Q100 0 98 14L92 46Q86 66 62 66H34Q12 66 6 46Z")
    right = drawn("M226 10Q226 0 212 0H140Q126 0 128 14L134 46Q140 66 164 66H192Q214 66 220 46Z")
    t = Thing().add(rim(left, 8) | rim(right, 8) | stroke([(98, 16), (113, 8), (128, 16)], 8, smooth=True), CLOTH, .85).add(left | right, PLASTIC, .16)
    t.add(stroke([(4, 10), (20, 84), (120, 94), (150, 84)], 6, smooth=True), CLOTH, .65).add(stroke([(222, 10), (206, 96), (110, 108), (80, 96)], 6, smooth=True), CLOTH, .65)
    return t.add(rect(-2, 5, 12, 8) | rect(216, 5, 12, 8), METAL, .9)


def _banana() -> Thing:
    t = Thing().add(drawn("M12 4L30 0C36 30 58 88 126 106C168 116 206 104 226 84L240 94C226 134 168 162 108 150C38 136 6 70 12 4Z", 10), CLOTH, .5, 5, .35)
    return t.add(stroke([(24, 24), (44, 86), (104, 130), (170, 134), (228, 98)], 4, smooth=True), CLOTH, .55).add(drawn("M10 6L14 -20H26L32 2Z"), CLOTH, .75)


def _camera() -> Thing:
    t = Thing().add(drawn("M0 36Q0 22 14 22H50L64 4H136L150 22H206Q220 22 220 36V146Q220 160 206 160H14Q0 160 0 146Z"), PLASTIC, .4, 6)
    t.add(_ring(100, 92, 56, 10), METAL, .7).add(_ring(100, 92, 38, 7), METAL, .6).add(oval(100, 92, 24), METAL, .55).add(oval(100, 92, 11), DARK, .8)
    return t.add(rect(12, 60, 30, 84, 5), METAL, .5).add(rect(168, 40, 38, 17, 3) | rect(172, 78, 30, 56, 3), METAL, .42).add(rect(172, 12, 30, 11, 3), METAL, .8)


def _notebook() -> Thing:
    t = Thing().add(rect(0, 0, 190, 260, 8), CLOTH, .2, 5, .32).add(join(stroke([(-10, 24 + q * 19.4), (18, 24 + q * 19.4)], 5.5) for q in range(12)), METAL, .8)
    return t.add(rect(58, 42, 96, 46, 3), CLOTH, .25)


def _bear() -> Thing:
    t = Thing()
    for x in (-44, 44):
        t.add(oval(x, -52, 24), CLOTH, .38, 5)
    t.add(oval(0, -14, 62, 54, 60), CLOTH, .38, 6).add(oval(0, 86, 64, 66, 60), CLOTH, .36, 6)
    for s in (-1, 1):
        t.add(oval(s * 70, 60, 22, 40, turn=math.radians(-34 * s)), CLOTH, .34, 5).add(oval(s * 46, 146, 32, 26), CLOTH, .36, 5)
    return t.add(oval(0, 6, 24, 18), CLOTH, .45).add(oval(-22, -22, 7, sides=16) | oval(22, -22, 7, sides=16), METAL, .95).add(oval(0, -2, 8, 6, 16), METAL, .8)


def _cap() -> Thing:
    return Thing().add(oval(0, 0, 32), METAL, .45, 5, .5).add(oval(0, 0, 17), METAL, .5).add(join(rect(-2.5, -32, 5, 9).turn(math.pi / 6 * q) for q in range(12)), METAL, .5)


_MAKE: dict[str, Callable[[], Thing]] = {
    "sneaker": _sneaker, "brolly": _umbrella, "bottle": _bottle, "keyring": _keys, "key": lambda: Thing().add(_key(), METAL, .8, 3, .6), "phones": _phones, "scissors": _scissors,
    "laptop": _laptop, "glasses": _glasses, "banana": _banana, "camera": _camera, "notebook": _notebook, "bear": _bear, "cap": _cap,
}
THINGS = tuple(_MAKE)
_SMALL = ("keyring", "glasses", "camera", "banana", "bottle", "scissors", "sneaker", "phones")


@functools.lru_cache(maxsize=64)
def thing(name: str, *size: float) -> Thing:
    if name not in _MAKE:
        raise ScannerError(f"没有「{name}」；可以用 {'、'.join(THINGS)}")
    return _MAKE[name](*size)


def show(paper, item: str | Thing, x: float, y: float, k: float = 1.0, turn: float = 0.0, *, plain: str | None = None) -> None:
    """A thing with its own (0, 0) on (x, y), ``turn`` in degrees; ``plain`` makes it a silhouette in one colour that hides what is
    under it."""
    item = thing(item) if isinstance(item, str) else item
    p = Turned(paper, x, y, k, math.radians(turn))
    if plain:
        put(p, join(s for s, _, _ in item.layers), plain)
        return
    for shape, color, much in item.layers:
        put(p, shape, veil(color, much))


def fit(paper, item: str | Thing, box: Box, *, plain: str | None = None) -> None:
    """A thing as large as it goes into ``box``, in its middle."""
    item = thing(item) if isinstance(item, str) else item
    x, y, w, h = box
    x0, y0, x1, y1 = item.bounds
    k = min(w / (x1 - x0), h / (y1 - y0))
    show(paper, item, x + w / 2 - (x0 + x1) / 2 * k, y + h / 2 - (y0 + y1) / 2 * k, k, plain=plain)


def bag(paper, x: float, y: float, w: float, h: float, *, closed: bool = False, plain: str | None = None, zip_at: float = 24) -> None:
    """A soft bag; as the scanner sees it, or ``closed`` as everybody else does."""
    r, s = min(h * .32, 80), min(w, h) / 420
    body = drawn(f"M{x + r} {y}H{x + w - r}Q{x + w} {y} {x + w} {y + r}V{y + h - r * .6}Q{x + w} {y + h} {x + w - r * .6} {y + h}H{x + r * .6}Q{x} {y + h} {x} {y + h - r * .6}V{y + r}Q{x} {y} {x + r} {y}Z", 8)
    if plain or closed:
        tone = plain or CLOTH
        put(paper, stroke([(x + w * .34, y + 6), (x + w * .37, y - h * .16), (x + w * .63, y - h * .16), (x + w * .66, y + 6)], max(5, 20 * s)), FAINT_DARK if plain else MACHINE)
        put(paper, body, tone)
        put(paper, rect(x + w * .08, y + h * .2, w * .84, max(3, 8 * s)) | rect(x + w * .7, y + h * .2, max(5, 14 * s), max(12, 44 * s), 3), FAINT_DARK if plain else MACHINE)
        if not plain:
            put(paper, body & rect(x, y + h * .56, w, h), "#D96A08")
        return
    put(paper, body, veil(CLOTH, .13))
    put(paper, rim(body, max(3, 9 * s)), veil(CLOTH, .3))
    if zip_at and w > 200:
        n = int((w - 2 * r) / 15.6)
        put(paper, join(rect(x + r + q * 15.6, y + zip_at * s + (q % 2) * 7, 8, 9, 1.5) for q in range(n)), veil(METAL, .62))


def corners(paper, x: float, y: float, w: float, h: float, *, long: float = 34, thick: float = 7, color: str = RED) -> None:
    """The four red corners round what has been found; the outside of the lines is the box."""
    a, b = thick / 2, long
    put(paper, join(stroke([(u + s * b, v), (u, v), (u, v + z * b)], thick) for u, s in ((x + a, 1), (x + w - a, -1)) for v, z in ((y + a, 1), (y + h - a, -1))), color)


def gate(paper, x: float, y: float, w: float, h: float) -> None:
    """The machine itself, with the flaps things go through."""
    put(paper, rect(x, y, w, h, 14), MACHINE)
    put(paper, rect(x + w * .1, y + h * .3, w * .8, h * .7), MACHINE_DARK)
    n = max(3, int(w / 26))
    put(paper, join(rect(x + w * .1 + w * .8 * i / n + 1.5, y + h * .3, w * .8 / n - 3, h * .7) for i in range(n)), "#4B618A")
    put(paper, oval(x + w * .5, y + h * .15, h * .05, sides=20), "#7CE0A8")


def roller(paper, x: float, y: float, w: float) -> None:
    put(paper, rect(x, y, w, 12, 6), MACHINE)
    put(paper, join(oval(x + 14 + i * 28, y + 24, 9, sides=18) for i in range(max(1, int((w - 10) // 28)))), FAINT_DARK)


def bottles(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A bottle for each number, exactly as high as the number is large; the one that matters is seen through, the rest are pale. Returns
    the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ScannerError("要 2–7 个大于 0 的数")
    step, most, foot, tall = w / len(values), max(values), y + h - 14, h - 16
    k = min(step * .56, 150, tall * min(values) / most / 1.16) / 114
    if step < 44 or k * 114 < 20:
        raise ScannerError("瓶子太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    out = []
    for i, v in enumerate(values, 1):
        mid, high = x + step * (i - .5), tall * v / most
        show(paper, thing("bottle", round(high / k, 3)), mid - 57 * k, foot, k, plain=None if focus in (None, i) else FAINT_DARK)
        out.append((mid, foot - high))
    put(paper, rect(x, foot, w, 10, 5), MACHINE)
    return out


def things(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` things in rows, as they lie on the tray; the first ``lit`` are seen through, the rest pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ScannerError("要 1–100 件，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 200, across)
    if wide < 34:
        raise ScannerError("东西太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        name = _SMALL[i % len(_SMALL)] if count <= 40 or wide > 90 else ("keyring", "camera", "banana")[i % 3]
        fit(sheet, name, (a - wide * .43, b - wide * .43, wide * .86, wide * .86), plain=None if i < lit else FAINT)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def belt(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """Bags on the belt, one for each step; the one at ``focus`` is inside the machine and can be seen through, the others are closed, and
    pale if it is not their turn yet. Returns the middle of each step and the top of its bag."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ScannerError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ScannerError("focus 是第几步，从 1 数起")
    step, now, out, foot = w / count, focus or count, [], y + h - 36
    wide = min(step * .86, (h - 40) * .9)
    if wide < 90:
        raise ScannerError("地方太小，看不清包里的东西；把 box 放大")
    high = wide * .86
    for i in range(1, count + 1):
        mid = x + step * (i - .5)
        a, b = mid - wide / 2, foot - high
        if i == now:
            put(paper, rect(mid - step * .48, foot - high * 1.24, step * .96, high * 1.24, 12), "#DDEFE6")
            bag(paper, a, b, wide, high)
            for name, u, v, s in (("notebook", .06, .22, .44), ("phones", .36, .24, .5), ("sneaker", .1, .56, .52), ("keyring", .72, .52, .3)):
                fit(paper, name, (a + wide * u, b + high * v, wide * s * .9, high * s * 1.1))
        else:
            bag(paper, a + wide * .08, b + high * .14, wide * .84, high * .86, closed=i < now, plain=FAINT if i > now else None)
        out.append((mid, foot - high * 1.24 if i == now else b))
    roller(paper, x, foot, w)
    return out


__all__ = ["CLOTH", "CLOTH_PALE", "FAINT", "FAINT_DARK", "GLASS", "INK", "MACHINE", "METAL", "PLASTIC", "Print", "RED", "ScannerError", "THINGS", "Thing", "WINE", "bag", "belt", "bottles", "corners", "fit", "gate", "join", "oval", "poly", "put", "rect", "rim", "roller", "show", "side_by_side", "stroke", "thing", "things", "veil"]
