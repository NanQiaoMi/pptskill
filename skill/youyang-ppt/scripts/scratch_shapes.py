"""Scratch paper: black wax over nine bright colours, and a stick that scratches the colours free.

Every ``scrape`` is one thin stroke; ``reveal`` gives the strokes the colour of the band that lies under them. ``lion``, ``fish`` and
``burst`` are pictures made only of strokes. ``piles`` compares numbers by how high the scratches are stacked, ``rubs`` counts, and
``opening`` scratches the same round window a little further at every step.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

WAX, WHITE, WAX_LIGHT, WAX_MID, GREY = "#121014", "#FFFFFF", "#2B2633", "#4A4356", "#7C748A"
RAINBOW = ("#FF3D5A", "#FF7A2E", "#FFBE33", "#B8E03A", "#2ED08A", "#25C3E0", "#4A7DFF", "#A65BFF", "#FF5BC0")


class ScratchError(ValueError):
    """This cannot be scratched; the message says what to change."""


def scrape(a: Point, b: Point, width: float, bend: float = 0, thin: float = .25) -> Shape:
    """One stroke from ``a`` to ``b``, thickest near its start, bent sideways by ``bend``."""
    (x, y), (u, v) = a, b
    long = math.hypot(u - x, v - y) or 1
    nx, ny, left, right = -(v - y) / long, (u - x) / long, [], []
    for i in range(6):
        t = i / 5
        off = bend * math.sin(math.pi * t)
        half = width / 2 * (thin + (1 - thin) * max(0, math.sin(math.pi * min(1, t * 1.05 + .06))) ** .6)
        px, py = x + (u - x) * t + nx * off, y + (v - y) * t + ny * off
        left.append((px + nx * half, py + ny * half))
        right.append((px - nx * half, py - ny * half))
    return poly([*left, *right[::-1]])


def reveal(paper, shapes: Iterable[Shape], x0: float = 0, x1: float = 1280, *, tilt: float = .35, colors: Sequence[str] = RAINBOW) -> None:
    """The strokes in the colours underneath: slanting bands from ``x0`` to ``x1``."""
    whole, n = join(shapes), len(colors)
    wide, lean = (x1 - x0) / n, tilt * 360
    for i, color in enumerate(colors):
        left, right = x0 + i * wide if i else -4000, x0 + (i + 1) * wide if i < n - 1 else 5000
        put(paper, whole & poly([(left - lean, 0), (right - lean, 0), (right + lean, 720), (left + lean, 720)]), color)


def lion(x: float, y: float, k: float = 1, *, seed: int = 11, keep: Shape | None = None) -> tuple[list[Shape], Shape]:
    """A lion's head: the strokes of its mane, and its face in one piece. Strokes that would touch ``keep`` are left out."""
    q, mane = random.Random(seed), []
    for ring, (r0, r1, n, w) in enumerate(((150, 232, 64, 7), (205, 312, 84, 8), (282, 400, 100, 9), (372, 492, 104, 9))):
        for i in range(n):
            g, turn = 2 * math.pi * (i + q.uniform(-.3, .3) + ring * .5) / n, q.uniform(-.1, .13)
            near, far, bend = r0 * q.uniform(.96, 1.06), r1 * q.uniform(.86, 1.08), q.uniform(-16, 16)
            s = scrape((x + k * near * math.cos(g), y + k * near * math.sin(g) * 1.05), (x + k * far * math.cos(g + turn), y + k * far * math.sin(g + turn) * 1.05), w * k, bend * k)
            if keep is None or not (s & keep).rings():
                mane.append(s)
    parts = []
    for m in (-1, 1):
        at = lambda u, v: (m * u, v - 350)  # noqa: B023, E731
        parts += [stroke([at(26, 262), at(58, 240), at(98, 252)], 13, smooth=True), blob([at(30, 296), at(58, 276), at(92, 288), at(62, 308)]) - oval(*at(60, 291), 11, sides=20), stroke([at(30, 270), at(26, 330), at(40, 372)], 7, smooth=True), stroke([at(0, 424), at(22, 450), at(58, 446), at(76, 420)], 9, smooth=True)]
        parts += [stroke([at(44 + j * 6, 404 + j * 13), at(132 + j * 5, 384 + j * 24)], 4) for j in range(4)]
        parts += [scrape(at(106, 300 + j * 18), at(138 - j * 3, 306 + j * 20), 6, 4) for j in range(5)] + [scrape(at(8 + j * 13, 214 - j * 2), at(13 + j * 17, 172 + j * 4), 6, 3) for j in range(5)]
        parts.append(oval(*at(122, 204), 46, sides=40) - oval(*at(122, 204), 35, sides=40) - oval(0, -20, 150, 176, sides=48))
    parts += [poly([(-38, 24), (38, 24), (14, 54), (0, 62), (-14, 54)]), stroke([(0, 58), (0, 78)], 8)] + [scrape((-34 + j * 11, 120), (-28 + j * 9, 170 - abs(j - 3) * 6), 6, 2) for j in range(7)]
    return mane, Shape(join(parts).path.transform(k, 0, 0, k, x, y))


def fish(x: float, y: float, k: float = 1, *, seed: int = 4) -> tuple[list[Shape], Shape]:
    """A fish swimming to the left, about 900 long at ``k`` 1: the strokes of its scales and fins, and its eye and mouth."""
    q, out = random.Random(seed), []
    half = lambda u: 190 * max(0, math.sin(math.pi * min(1, (u + 330) / 640) ** .8)) ** .7  # noqa: E731
    for row in range(-7, 8):
        for col in range(18):
            u = -190 + col * 29 + (row % 2) * 14
            v = row * 27
            if u > 270 or abs(v) > half(u) - 10:
                continue
            out.append(stroke([(u + 8, v - 12), (u - 7 + q.uniform(-2, 2), v), (u + 8, v + 12)], 7, smooth=True, fine=3))
    edge = [(-330 + i * 16, half(-330 + i * 16)) for i in range(40)]
    for s in (-1, 1):
        out += [scrape((a[0], s * a[1]), (b[0] + 5, s * b[1]), 8, 2) for a, b in zip(edge[1:], edge[3::2] and edge[2:])][::2]
        for i in range(20):
            u = -110 + i * 15
            out.append(scrape((u, s * (half(u) + 8)), (u + 64 + q.uniform(-8, 8), s * (half(u) + (70 + 46 * math.sin(i / 19 * math.pi)) * (1 if s < 0 else .66))), 6, q.uniform(-7, 7)))
        for i in range(19):
            out.append(scrape((296 + q.uniform(-5, 5), s * (4 + i * 1.5)), (520 - i * 4 + q.uniform(-14, 14), s * (14 + i * 11)), 7, s * q.uniform(6, 22)))
    for i in range(9):
        out.append(scrape((-178 + i * 2, 20 + i * 7), (-70 + i * 3, 40 + i * 13), 6, 6))
    gill = stroke([(-196, -112), (-166, -40), (-172, 50), (-204, 116)], 9, smooth=True)
    look = (oval(-244, -34, 27, sides=28) - oval(-240, -34, 15, sides=20)) | stroke([(-322, 26), (-290, 34), (-268, 24)], 8, smooth=True)
    put_ = lambda s: Shape(s.path.transform(k, 0, 0, k, x, y))  # noqa: E731
    return [put_(s) for s in out], put_(gill | look)


def burst(x: float, y: float, r: float, *, n: int = 60, seed: int = 7, hole: float = .12) -> list[Shape]:
    """A firework: strokes flying out from (x, y), and a drop at the end of every second one."""
    q, out = random.Random(seed), []
    for i in range(n):
        g, long = 2 * math.pi * (i + q.uniform(-.25, .25)) / n, r * (1 if i % 2 else .68) * q.uniform(.88, 1)
        out.append(scrape((x + hole * r * math.cos(g), y + hole * r * math.sin(g)), (x + long * .9 * math.cos(g), y + long * .9 * math.sin(g)), max(3.5, r * .024), q.uniform(-.02, .02) * r))
        if i % 2:
            out.append(oval(x + long * math.cos(g), y + long * math.sin(g), max(2.5, r * .018), sides=8))
    return out


def piles(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Scratches stacked for each number, exactly as high as the number is large; the one that matters shows all the colours, the others
    one each. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ScratchError("要 2–7 个大于 0 的数")
    most, step, q = max(values), w / len(values), random.Random(5)
    wide, sheets, out = min(step * .68, 190), [], []
    if wide < 40 or h * min(values) / most < 10:
        raise ScratchError("刮痕太少，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values, 1):
        high, mid, sheet = h * v / most, x + step * (i - .5), Print()
        rows = max(1, round(high / 14))
        each, shapes = high / rows, []
        for r in range(rows):
            at, slip = y + h - each * (r + .5), q.uniform(-.04, .04) * wide
            thick = each * (.78 if 0 < r < rows - 1 else 1)
            if rows > 1 and r in (0, rows - 1):  # the first and the last touch the edge exactly
                thick = each * .78
                at += (each - thick) / 2 * (1 if r == 0 else -1)
            shapes.append(scrape((mid - wide * .46 + slip, at), (mid + wide * .46 + slip, at), thick, 0, .5))
        if i == focus:
            reveal(sheet, shapes, mid - wide * .75, mid + wide * .75, tilt=.12)
        else:
            put(sheet, join(shapes), RAINBOW[(4, 5, 6, 7, 8, 0, 1)[i - 1]] if focus is None else GREY)
        sheets.append(sheet)
        out.append((mid, y + h - high))
    side_by_side(paper, sheets)
    return out


def rub(paper, x: float, y: float, w: float, *, on: bool = True, seed: int = 0, color: str | None = None) -> None:
    """A round patch ``w`` across scratched free with a few strokes; what does not count is only a faint ring of them."""
    q, r, n, shapes = random.Random(seed), w * .42, 7, []
    for i in range(n):
        v = -r + 2 * r * (i + .5) / n
        half = math.sqrt(max(0, r * r - v * v)) * q.uniform(.9, 1.04)
        shapes.append(scrape((x - half, y + v + w * .02), (x + half, y + v - w * .02), 2 * r / n * .82, 0, .5))
    put(paper, join(shapes), (color or RAINBOW[seed % 9]) if on else WAX_MID)


def rubs(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` patches in rows; the first ``lit`` are scratched through to the colour, the rest only dulled. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ScratchError("要 1–100 个，算数的不能比一共的多")
    spots, wide, n = grid(count, box, 1, 170, across)
    if wide < 24:
        raise ScratchError("刮痕太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        rub(sheet, a, b, wide, on=i < lit, seed=i % n + i // n)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def opening(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A round window at every step, scratched free from the top a little further each time; in colour at ``focus``, grey before it, only
    an outline after it. Returns the middle of each and the lower edge."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ScratchError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ScratchError("focus 是第几步，从 1 数起")
    step, now, out, sheets = w / count, focus or count, [], []
    r = min(step * .42, h * .48)
    if r < 30:
        raise ScratchError("地方太小，看不清刮了多少；把 box 放大")
    for i in range(1, count + 1):
        mid, middle, sheet, n = x + step * (i - .5), y + h / 2, Print(), 18
        ring = (oval(mid, middle, r, sides=56) - oval(mid, middle, r - max(2.5, r * .025), sides=56))
        put(sheet, ring, WHITE if i == now else WAX_MID)
        if i <= now:
            rows = max(1, round(n * i / count))
            shapes, q = [], random.Random(i)
            for k in range(rows):
                v = -r * .9 + 1.8 * r * (k + .5) / n
                half = math.sqrt(r * r * .84 - v * v) * q.uniform(.93, 1)
                shapes.append(scrape((mid - half, middle + v + r * .02), (mid + half, middle + v - r * .02), 1.8 * r / n * .84, 0, .5))
            if i == now:
                reveal(sheet, shapes, mid - r, mid + r, tilt=.1)
            else:
                put(sheet, join(shapes), GREY)
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    return out


__all__ = ["GREY", "Print", "RAINBOW", "ScratchError", "WAX", "WAX_LIGHT", "WAX_MID", "WHITE", "blob", "burst", "fish", "join", "lion", "opening", "oval", "piles", "poly", "put", "rect", "reveal", "rub", "rubs", "scrape", "side_by_side", "stroke"]
