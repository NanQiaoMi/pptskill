"""A laboratory bench: the liquid stands exactly as high as its number, one test tube is one, pipes join one step to the next.

``vessel`` is every piece of glass in the set: a conical flask, a round one, a beaker, a bottle, a measuring cylinder and a
test tube, each empty or filled to a level. ``levels`` compares numbers by how high the liquid stands, ``rack`` counts,
``chain`` joins the steps with bent pipes. ``layers`` pours several liquids on top of one another and ``bubbles`` can be
counted. The glass is two flat outlines, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

MINT, TILE, GLASS, EDGE, INK, BENCH = "#E3EFE9", "#D3E4DD", "#F6FBF8", "#A9C9C2", "#16324A", "#2B4C66"
CORAL, AMBER, TEAL, VIOLET, STEEL, WOOD, ACCENT = "#EE6A50", "#F2B33D", "#2F9C95", "#6C5BA8", "#54707F", "#B98352", "#B23420"
STALE = "#A9BBC2"
PAGE: Box = (0, 0, 1280, 720)
KINDS = {"cone": (208, 260), "ball": (184, 308), "beaker": (168, 190), "bottle": (120, 236), "cylinder": (112, 262), "tube": (40, 172)}


class FlaskError(ValueError):
    """The glass cannot be filled like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def tiles(paper: Print, foot: float = 604, *, step: float = 80, color: str = TILE, box: Box = PAGE) -> None:
    """The tiled wall behind the bench."""
    x, y, w, h = box
    for i in range(int(w / step) + 1):
        paper.rect(x + i * step, y, 1.6, foot - y, color)
    for j in range(int((foot - y) / step) + 1):
        if y + 44 + j * step < foot:
            paper.rect(x, y + 44 + j * step, w, 1.6, color)


def bench(paper: Print, foot: float = 604, *, color: str = INK, top: str = BENCH, box: Box = PAGE) -> None:
    x, y, w, h = box
    paper.rect(x, foot, w, y + h - foot, color)
    paper.rect(x, foot, w, 10, top)


# ---------------------------------------------------------------- glass


def _outline(kind: str) -> tuple[list[Point], list[Point]]:
    """Outside and inside of one piece of glass at size 1, standing on 0 with its middle at 0."""
    if kind == "cone":
        return ([(-24, -250), (24, -250), (24, -168), (104, -22), (100, -4), (86, 0), (-86, 0), (-100, -4), (-104, -22), (-24, -168)],
                [(-17, -250), (17, -250), (17, -166), (94, -22), (84, -8), (-84, -8), (-94, -22), (-17, -166)])
    if kind == "ball":
        def ring(r: float, w: float) -> list[Point]:
            a = math.asin(w / r)
            return [(-w, -300), (w, -300), *[(r * sin(a + (2 * PI - 2 * a) * i / 70), -92 - r * cos(a + (2 * PI - 2 * a) * i / 70)) for i in range(71)]]
        return ring(92, 24), ring(84, 16)
    if kind == "beaker":
        return ([(-74, -182), (74, -182), (74, -12), (64, 0), (-64, 0), (-74, -12)], [(-66, -182), (66, -182), (66, -14), (59, -8), (-59, -8), (-66, -14)])
    if kind == "bottle":
        return ([(-20, -228), (20, -228), (20, -176), (54, -140), (60, -124), (60, -10), (52, 0), (-52, 0), (-60, -10), (-60, -124), (-54, -140), (-20, -176)],
                [(-13, -228), (13, -228), (13, -173), (47, -136), (52, -122), (52, -12), (47, -8), (-47, -8), (-52, -12), (-52, -122), (-47, -136), (-13, -173)])
    if kind == "tube":
        def cup(w: float, deep: float) -> list[Point]:
            return [(-w, -164), (w, -164), *[(w * cos(PI * i / 24), deep - w + w * sin(PI * i / 24)) for i in range(25)]]
        return cup(15, 0), cup(10.5, -4.5)
    if kind == "cylinder":
        return [(-42, -254), (42, -254), (42, 0), (-42, 0)], [(-35, -254), (35, -254), (35, -8), (-35, -8)]
    raise FlaskError("玻璃瓶可选：" + "、".join(KINDS))


def _pour(paper: Print, inside: list[Point], level: float, low: float, color: str, *, shine: float = 9.0) -> None:
    """Liquid between two heights, light along the top and darker down the right side."""
    left, right = min(u for u, _ in inside), max(u for u, _ in inside)
    if low - level < 0.5:
        return
    paper.fill(overlap(inside, _rect(left - 5, level, right - left + 10, low - level)), color)
    paper.fill(overlap(inside, _rect((left + right) / 2 + (right - left) * 0.24, level, right - left, low - level)), mix(color, INK, 0.16))
    paper.fill(overlap(inside, _rect(left - 5, level, right - left + 10, min(shine, low - level))), mix(color, "#FFFFFF", 0.42))


def vessel(paper: Print, kind: str, x: float, y: float, k: float = 1.0, *, full: float = 0.0, color: str = CORAL, marks: bool = True, glass: str = GLASS, edge: str = EDGE) -> list[Point]:
    """One piece of glass standing on y, filled to the share ``full`` of its height; returns the inside."""
    if not 0 <= full <= 1:
        raise FlaskError("装多满要在 0 和 1 之间")
    outside, inside = _outline(kind)
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    paper.fill(put(outside), edge)
    room = put(inside)
    paper.fill(room, glass)
    low, high = max(v for _, v in room), min(v for _, v in room)
    _pour(paper, room, low - (low - high) * full, low, color, shine=max(2.0, 9 * k))
    top = min(v for _, v in outside)
    lip = {"cone": 31, "ball": 31, "beaker": 82, "bottle": 27, "cylinder": 50, "tube": 20}[kind]
    paper.fill(put(_rect(-lip, top - 10, lip * 2, 13)), edge)
    if kind == "cylinder":
        paper.fill(put(_rect(-56, -8, 112, 9)), edge)
    if marks and kind in {"cone", "beaker", "cylinder"}:
        for j in range(5 if kind != "cylinder" else 9):
            v = -34 - j * (22 if kind != "beaker" else 26)
            u = {"cone": -(94 - (-v - 22) * 0.535), "beaker": -66, "cylinder": -35}[kind]
            paper.fill(put(_rect(u + 10, v, 20 if j % 2 else 12, 2.6)), mix(edge, "#FFFFFF", 0.35))
    return room


def bubbles(paper: Print, count: int, room: Sequence[Point], level: float, *, color: str, size: tuple[float, float] = (4.0, 10.0), seed: int = 3) -> list[tuple[float, float, float]]:
    """Round bubbles inside the liquid, none touching another or the glass."""
    left, right, low = min(u for u, _ in room), max(u for u, _ in room), max(v for _, v in room)
    q, out = random.Random(seed), []

    def clear(x: float, y: float, r: float) -> bool:
        ring = list(room)
        for (a, b), (c, d) in zip(ring, [*ring[1:], ring[0]]):
            long = math.hypot(c - a, d - b) or 1.0
            s = max(0.0, min(1.0, ((x - a) * (c - a) + (y - b) * (d - b)) / long ** 2))
            if math.hypot(x - a - s * (c - a), y - b - s * (d - b)) < r + 4:
                return False
        inside = sum((b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a for (a, b), (c, d) in zip(ring, [*ring[1:], ring[0]])) % 2
        return bool(inside) and all(math.hypot(x - a, y - b) > r + c + max(1.5, r * 0.18) for a, b, c in out)

    for _ in range(count * 900):
        if len(out) == count:
            break
        r = q.uniform(*size)
        x, y = q.uniform(left, right), q.uniform(level + r + 10, low)
        if clear(x, y, r):
            out.append((x, y, r))
    if len(out) < count:
        raise FlaskError("气泡放不下；瓶子画大一些，或者气泡画小一点")
    for x, y, r in out:
        paper.fill(_oval(x, y, r, sides=26), color)
    return out


def layers(paper: Print, x: float, y: float, w: float, h: float, parts: Sequence[float], colors: Sequence[str]) -> list[float]:
    """A tall straight glass with liquids lying on top of one another, the first on top; returns the middle height of each."""
    if not 1 <= len(parts) <= 7 or min(parts) <= 0:
        raise FlaskError("一瓶里放 1–7 层，每层都要大于 0")
    side = 9.0
    paper.fill(_rect(x, y - 46, w, h + 46 + side), EDGE)
    paper.fill(_rect(x + side, y - 46, w - 2 * side, h + 46), GLASS)
    paper.fill(_rect(x - 12, y - 58, w + 24, 14), EDGE)
    paper.fill(_rect(x - 18, y + h + side - 2, w + 36, 13), EDGE)
    at, out, inside = y, [], _rect(x + side, y - 46, w - 2 * side, h + 46)
    for i, part in enumerate(parts):
        high = h * part / sum(parts)
        _pour(paper, inside, at, at + high, colors[i % len(colors)], shine=7)
        out.append(at + high / 2)
        at += high
    return out


# ---------------------------------------------------------------- what stands around them


def pipe(paper: Print, points: Sequence[Point], *, inside: str | None = None, wide: float = 18, bend: float = 26) -> None:
    """A glass pipe with round corners; ``inside`` colours what runs through it."""
    path = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        r = min(bend, math.dist(a, b) / 2, math.dist(b, c) / 2)
        start = tuple(b[i] + (a[i] - b[i]) * r / (math.dist(a, b) or 1) for i in (0, 1))
        end = tuple(b[i] + (c[i] - b[i]) * r / (math.dist(b, c) or 1) for i in (0, 1))
        path += [tuple((1 - s) ** 2 * start[i] + 2 * s * (1 - s) * b[i] + s * s * end[i] for i in (0, 1)) for s in (n / 8 for n in range(9))]
    path.append(points[-1])
    paper.fill(_ribbon(path, lambda _: wide), EDGE)
    paper.fill(_ribbon(path, lambda _: wide * 0.5), mix(inside, "#FFFFFF", 0.30) if inside else GLASS)


def burner(paper: Print, x: float, y: float, k: float = 1.0, *, lit: bool = True) -> None:
    put = lambda shape, color: paper.fill([(x + u * k, y + v * k) for u, v in shape], color)  # noqa: E731
    put(_rect(-28, -44, 56, 34), STEEL)
    put(_rect(-42, -12, 84, 12), "#3B5666")
    if lit:
        put(curve([(0, -96), (20, -70), (16, -44), (-16, -44), (-20, -70)], 7), AMBER)
        put(curve([(0, -74), (9, -58), (6, -44), (-6, -44), (-9, -58)], 6), "#FFF3CF")


def stand(paper: Print, x: float, y: float, high: float, reach: float, at: float) -> None:
    """An iron stand on y; its arm reaches ``reach`` (negative to the left) at height ``at``."""
    paper.rect(x - 4.5, y - high, 9, high, STEEL)
    paper.rect(x - 84, y - 12, 168, 12, "#3B5666")
    paper.rect(min(x, x + reach), at, abs(reach), 8, STEEL)
    paper.rect(x + reach - 26, at - 6, 52, 20, "#3B5666")


# ---------------------------------------------------------------- the numbers


def levels(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, head: float = 60) -> list[tuple[float, float, float]]:
    """Equal measuring glasses, in each the liquid exactly as high as its number; returns middle, liquid top and inner width."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise FlaskError("要 2–7 个量杯，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.80, 200.0)
    room = h - head - 22
    if wide < 52 or room < 90:
        raise FlaskError("地方太小，量杯看不清；放大一些，或者少放几个")
    if room * min(values) / max(values) < 6:
        raise FlaskError("最低的液面太低，看不出来；换一种画法")
    foot, side, out = y + h - 13, 8.0, []
    for i, v in enumerate(values, 1):
        mid = x + step * (i - 0.5)
        paper.fill(_rect(mid - wide / 2, y + 6, wide, h - 14), EDGE)
        inside = _rect(mid - wide / 2 + side, y + 6, wide - 2 * side, h - 19)
        paper.fill(inside, GLASS)
        level = foot - room * v / max(values)
        _pour(paper, inside, level, foot, CORAL if i == focus else (TEAL, "#5B8FA8")[i % 2] if focus else TEAL)
        paper.fill(_rect(mid - wide / 2 - 8, y, wide + 16, 12), EDGE)
        paper.fill(_rect(mid - wide / 2 - 12, y + h - 10, wide + 24, 10), EDGE)
        for j in range(1, 10):
            at = foot - room * j / 10
            paper.rect(mid - wide / 2 + side + 6, at, 22 if j == 5 else 13, 2.4, mix(EDGE, "#FFFFFF", 0.35))
        out.append((mid, level, wide - 2 * side))
    return out


def places(count: int, box: Box, *, across: int = 0) -> tuple[list[Point], float, int]:
    if not 1 <= count <= 100:
        raise FlaskError("试管最多 100 支，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 0.62)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    k = min(w / across / 50, h / rows / 196, 1.6)
    if k < 0.24:
        raise FlaskError("地方太小，一支试管看不清；放大一些，或者少放几支")
    return [(x + w / across * (i % across + 0.5), y + h / rows * (i // across + 1) - 14 * k) for i in range(count)], k, across


def rack(paper: Print, count: int, filled: int, box: Box, *, across: int = 0, colors: Sequence[str] = (CORAL,), left: str | None = None) -> list[Point]:
    """One test tube is one, on wooden racks; the first ``filled`` hold something, the others are empty (or hold ``left``)."""
    if not 0 <= filled <= count:
        raise FlaskError("装了的不能比总数多")
    spots, k, across = places(count, box, across=across)
    for row in range(math.ceil(count / across)):
        line = spots[row * across : (row + 1) * across]
        full = spots[: across] if len(spots) >= across else line
        a, b, y = full[0][0] - 24 * k, full[-1][0] + 24 * k, line[0][1]
        paper.rect(a, y - 4 * k, b - a, 16 * k, WOOD)
        paper.rect(a, y - 88 * k, b - a, 10 * k, mix(WOOD, INK, 0.12))
        for u in (a, b - 8 * k):
            paper.rect(u, y - 96 * k, 8 * k, 108 * k, mix(WOOD, INK, 0.25))
    drawn: dict[tuple[int, str], list] = {}
    for i, (x, y) in enumerate(spots):
        one = Print()
        vessel(one, "tube", x, y, k, full=0.62 if i < filled else 0.62 if left else 0.0, color=colors[i % len(colors)] if i < filled else left or CORAL, marks=False)
        for n, (color, shapes) in enumerate(one.layers):
            drawn.setdefault((n, color), []).extend(shapes)
    for (_, color), shapes in sorted(drawn.items(), key=lambda entry: entry[0]):  # tubes never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def chain(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """Flasks joined by bent pipes, filled as far as ``focus``; returns where each one stands."""
    if not 2 <= steps <= 6:
        raise FlaskError("一条管路上放 2–6 个瓶子")
    x, y, w, h = box
    step = w / steps
    k = min(step * 0.74 / 208, (h - 12) / 330, 1.25)
    if k < 0.36:
        raise FlaskError("地方太小，瓶子看不清；放大一些，或者少放几个")
    foot, tones, out = y + h, (TEAL, AMBER, VIOLET, "#5B8FA8", CORAL, TEAL), []
    neck = foot - 250 * k
    for i in range(steps - 1):
        a, b, top = x + step * (i + 0.5), x + step * (i + 1.5), neck - 62 * k
        gone = focus is None or i + 1 < focus
        pipe(paper, [(a + 7 * k, neck + 30 * k), (a + 7 * k, top), (b - 7 * k, top), (b - 7 * k, neck + 50 * k)], inside=tones[i] if gone else None, wide=13 * k, bend=26 * k)
    for i in range(steps):
        mid = x + step * (i + 0.5)
        here = i + 1 == focus
        vessel(paper, "cone", mid, foot, k, full=0.42 if focus is None or i < focus else 0.0, color=CORAL if here else tones[i] if tones[i] != CORAL or focus is None else TEAL)
        out.append((mid, foot))
    return out
