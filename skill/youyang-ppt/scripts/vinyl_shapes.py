"""Records: one ring is one song, the needle stands exactly as far in as the share that has been played, one sleeve is one.

``record`` is the black disc with its rings and label, ``ring`` colours one song, ``played`` colours the share that is done and
returns where the needle belongs, ``tonearm`` reaches there. ``stacks`` piles records as high as a number, ``crate`` counts
sleeves, ``sleeve`` draws one of ten covers. Wide bands of the seventies turn the corner behind them. Everything is a flat
polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

CREAM, PAPER, BROWN, RUST, ORANGE, YELLOW, TEAL = "#F2DFBC", "#FBF1DA", "#4A231A", "#C4432B", "#E5782F", "#F0B23F", "#2A6864"
RED, WAX, GROOVE, SHINE, GLOSS, DEEP, METAL, WOOD = "#A93620", "#231A1B", "#33282A", "#43373A", "#5C4E50", "#171011", "#EDE3CC", "#8A4A22"
BANDS = (BROWN, RUST, ORANGE, YELLOW)
PAGE: Box = (0, 0, 1280, 720)
OUTER, INNER = 0.956, 0.42  # where the songs begin and end, as shares of the radius
START = -PI / 2


class VinylError(ValueError):
    """The records cannot be drawn like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60) -> list[Point]:
    b = b or a
    return [(x + a * cos(2 * PI * i / sides), y + b * sin(2 * PI * i / sides)) for i in range(sides)]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _turn(shape: Sequence[Point], x: float, y: float, k: float, a: float) -> list[Point]:
    c, s = cos(a) * k, sin(a) * k
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in shape]


def _wedge(x: float, y: float, inner: float, outer: float, a: float, b: float) -> list[Point]:
    n = max(4, int(abs(b - a) * 20))
    turn = [a + (b - a) * i / n for i in range(n + 1)]
    return [(x + outer * cos(t), y + outer * sin(t)) for t in turn] + [(x + inner * cos(t), y + inner * sin(t)) for t in reversed(turn)]


# ---------------------------------------------------------------- the bands behind


def bands(paper: Print, x: float, y: float, reach: float, wide: float = 52, *, colors: Sequence[str] = BANDS, box: Box = PAGE, flip: bool = False) -> None:
    """Stripes that come in from the left, turn under (x, y) and leave at the top; ``flip`` sends them down instead."""
    f, (left, top, w, h) = -1 if flip else 1, box
    end = top + h if flip else top
    for i, color in enumerate(colors):
        out, inner = reach - i * wide, reach - (i + 1) * wide
        if inner < 0:
            raise VinylError("彩带太宽，拐不过弯；把 reach 放大，或者少画几条")
        arc = lambda r: [(x + r * cos(a), y + f * r * sin(a)) for a in (PI / 2 - PI / 2 * k / 30 for k in range(31))]  # noqa: E731
        crop(paper, [[(left, y + f * out), *arc(out), (x + out, end), (x + inner, end), *arc(inner)[::-1], (left, y + f * inner)]], color, box)


def rainbow(paper: Print, x: float, y: float, reach: float, wide: float = 40, *, colors: Sequence[str] = BANDS, box: Box = PAGE) -> None:
    for i, color in enumerate(colors):
        crop(paper, [_wedge(x, y, reach - (i + 1) * wide, reach - i * wide, -PI, 0)], color, box)


# ---------------------------------------------------------------- the record


def label(paper: Print, x: float, y: float, r: float, *, colors: Sequence[str] = (RUST, ORANGE, YELLOW, RUST, CREAM)) -> None:
    for share, color in zip((1, 0.93, 0.74, 0.55, 0.36), colors):
        paper.fill(_oval(x, y, r * share, sides=60 if r > 24 else 20), color)
    paper.fill(_oval(x, y, max(2.4, r * 0.075), sides=12), WAX)


def record(paper: Print, x: float, y: float, r: float, *, tracks: int = 0, shine: bool = True, shadow: str | None = "#2A130E", colors: Sequence[str] = (RUST, ORANGE, YELLOW, RUST, CREAM)) -> None:
    """A black record; ``tracks`` songs leave a wide dark gap between them."""
    fine = 110 if r > 200 else 60 if r > 60 else 26
    if shadow:
        paper.fill(_oval(x + r * 0.038, y + r * 0.05, r, sides=fine), shadow)
    paper.fill(_oval(x, y, r, sides=fine), WAX)
    lines = 16 if r > 200 else 10 if r > 90 else 4
    step = (OUTER - INNER) * r / lines
    for k in range(lines):
        paper.fill(_oval(x, y, OUTER * r - k * step, sides=fine), GROOVE if k % 2 == 0 else WAX)
    if shine:
        for a in (-0.92, -0.92 + PI):
            for wide, color in ((0.30, SHINE), (0.13, GLOSS)):
                paper.fill(_wedge(x, y, 0.38 * r, OUTER * r, a - wide, a + wide), color)
    for k in range(1, tracks):
        circle = _oval(x, y, (OUTER - (OUTER - INNER) * k / tracks) * r, sides=100)
        paper.fill(_ribbon([*circle, circle[0]], lambda _: max(2.4, r * 0.011)), DEEP)
    label(paper, x, y, r * 0.38, colors=colors)


def track(r: float, tracks: int, at: float) -> float:
    """How far from the middle song ``at`` is played: 1 is the start of the first, 1.5 the middle of it."""
    if not 1 <= at <= tracks + 1:
        raise VinylError("第几首要从 1 数起，不能超过总数")
    return (OUTER - (OUTER - INNER) * (at - 1) / tracks) * r


def ring(paper: Print, x: float, y: float, r: float, tracks: int, song: int, color: str = YELLOW) -> float:
    """Colour one song; returns the radius of its middle."""
    if not 1 <= song <= tracks:
        raise VinylError("第几首要从 1 数起，不能超过总数")
    out, inner = track(r, tracks, song) - max(1.6, r * 0.010), track(r, tracks, song + 1) + max(1.6, r * 0.010)
    paper.fill(_wedge(x, y, inner, out, 0, PI), color)
    paper.fill(_wedge(x, y, inner, out, PI, 2 * PI), color)
    return (out + inner) / 2


def played(paper: Print, x: float, y: float, r: float, share: float, color: str = YELLOW) -> Point:
    """Colour the share of the songs that is done, by width from the rim inwards; returns where the needle stands, at the right."""
    if not 0 <= share <= 1:
        raise VinylError("放了多少要在 0 和 1 之间")
    out, inner = OUTER * r, (OUTER - (OUTER - INNER) * share) * r
    if share > 0:
        for a in (0, PI):
            paper.fill(_wedge(x, y, inner, out, a, a + PI), color)
        lines = max(1, round(share * 10))
        for k in range(1, lines):
            circle = _oval(x, y, out - (out - inner) * k / lines, sides=100)
            paper.fill(_ribbon([*circle, circle[0]], lambda _: max(1.2, r * 0.005)), mix(color, WAX, 0.32))
        label(paper, x, y, r * 0.38)
    return x + inner * cos(0.62), y + inner * sin(0.62)


def tonearm(paper: Print, base: Point, tip: Point, k: float = 1.0, *, main: str = TEAL) -> None:
    """The arm on its round base, its needle exactly at ``tip``."""
    (px, py), (tx, ty) = base, tip
    gap = math.hypot(tx - px, ty - py)
    if gap < 90 * k:
        raise VinylError("唱臂的底座离唱针太近，挪远一些")
    a = math.atan2(ty - py, tx - px)
    paper.fill(_oval(px + 6 * k, py + 9 * k, 56 * k), WOOD)
    for r, color in ((56, "#D9C7A2"), (40, main), (17, CREAM)):
        paper.fill(_oval(px, py, r * k), color)
    head = a + 0.42
    joint = (tx - 66 * k * cos(head), ty - 66 * k * sin(head))
    side = (-sin(a) * gap * 0.10, cos(a) * gap * 0.10)
    arm = curve([(px - 52 * k * cos(a), py - 52 * k * sin(a)), (px, py), (px + (joint[0] - px) * 0.55 - side[0], py + (joint[1] - py) * 0.55 - side[1]), joint], 14, False)
    shell = [(-6, -17), (56, -20), (66, 0), (56, 20), (-6, 17)]
    paper.fill(_ribbon([(u + 9 * k, v + 12 * k) for u, v in arm], lambda _: 11 * k), DEEP)
    paper.fill([(u + 8 * k, v + 10 * k) for u, v in _turn(shell, *joint, k, head)], DEEP)
    paper.fill(_ribbon(arm, lambda _: 11 * k), METAL)
    paper.fill(_ribbon([(u - 2.4 * k, v) for u, v in arm], lambda _: 3 * k), "#FFFFFF")
    paper.fill(_turn(shell, *joint, k, head), main)
    paper.fill(_turn([(-6, 3), (60, 6), (56, 20), (-6, 17)], *joint, k, head), mix(main, DEEP, 0.3))
    paper.fill(_turn(_rect(-86, -20, 40, 40), px, py, k, a), main)


# ---------------------------------------------------------------- sleeves

COVERS = ("sun", "bands", "dots", "wave", "arch", "half", "flower", "steps", "cross", "moon")
_PAIRS = ((ORANGE, YELLOW, BROWN), (CREAM, RUST, ORANGE), (TEAL, CREAM, YELLOW), (YELLOW, TEAL, RUST), (RUST, YELLOW, CREAM), (BROWN, ORANGE, CREAM), (PAPER, TEAL, RUST), (TEAL, ORANGE, CREAM), (YELLOW, RUST, BROWN), (BROWN, YELLOW, TEAL))


def _art(name: str) -> list[tuple[int, list[Point]]]:
    """The cover picture in a unit square: which of the pair's colours, and the shape."""
    if name == "sun":
        return [(1, _oval(0.5, 0.52, 0.30, sides=36)), (2, _rect(0, 0.62, 1, 0.38)), (1, _rect(0.26, 0.70, 0.48, 0.04)), (1, _rect(0.34, 0.80, 0.32, 0.04))]
    if name == "bands":
        return [(1 if i % 2 else 2, [(0, 0.30 + i * 0.16), (0.30 + i * 0.16, 0), (0.46 + i * 0.16, 0), (0, 0.46 + i * 0.16)]) for i in range(4)]
    if name == "dots":
        return [(1 if (r + c) % 2 else 2, _oval(0.2 + c * 0.3, 0.2 + r * 0.3, 0.11, sides=20)) for r in range(3) for c in range(3)]
    if name == "wave":
        wave = lambda level: [(u / 20, level + 0.07 * sin(u / 20 * 2 * PI)) for u in range(21)]  # noqa: E731
        return [(1, [*wave(0.42), *reversed(wave(0.58))]), (2, [*wave(0.68), (1, 1), (0, 1)])]
    if name == "arch":
        return [(i % 2 + 1, _wedge(0.5, 0.82, 0.44 - (i + 1) * 0.13, 0.44 - i * 0.13, -PI, 0)) for i in range(3)]
    if name == "half":
        return [(1, _wedge(0.5, 0.5, 0, 0.36, PI / 2, 3 * PI / 2)), (2, _wedge(0.5, 0.5, 0, 0.36, -PI / 2, PI / 2))]
    if name == "flower":
        return [*((1, _oval(0.5 + 0.21 * cos(2 * PI * i / 6), 0.5 + 0.21 * sin(2 * PI * i / 6), 0.13, sides=20)) for i in range(6)), (2, _oval(0.5, 0.5, 0.12, sides=20))]
    if name == "steps":
        return [(i % 2 + 1, _rect(i * 0.25, 0.75 - i * 0.2, 0.25, 0.25 + i * 0.2)) for i in range(4)]
    if name == "cross":
        return [(1, _rect(0.5, 0, 0.5, 0.5)), (1, _rect(0, 0.5, 0.5, 0.5)), (2, _oval(0.5, 0.5, 0.2, sides=28))]
    if name == "moon":
        return [(1, _oval(0.52, 0.46, 0.27, sides=36)), (0, _oval(0.64, 0.40, 0.24, sides=36)), (2, _rect(0, 0.84, 1, 0.16))]
    raise VinylError("唱片封套可选：" + "、".join(COVERS))


def sleeve(paper: Print, x: float, y: float, side: float, cover: str = "sun", *, turn: float = 0.0, out: float = 0.0, shadow: str | None = "#D8C193") -> None:
    """A square sleeve, its middle at (x, y); ``out`` lets that share of its record stick out at the right."""
    base = _PAIRS[COVERS.index(cover)] if cover in COVERS else ()
    art = _art(cover)
    at = lambda shape: _turn([((u - 0.5) * side, (v - 0.5) * side) for u, v in shape], x, y, 1, turn)  # noqa: E731
    if out:
        px, py = x + side * out * cos(turn), y + side * out * sin(turn)
        record(paper, px, py, side * 0.47, shadow=shadow)
    if shadow:
        paper.fill([(u + side * 0.03, v + side * 0.04) for u, v in at(_rect(0, 0, 1, 1))], shadow)
    paper.fill(at(_rect(0, 0, 1, 1)), base[0])
    for tone, shape in art:
        paper.fill(at(shape), base[tone])


# ---------------------------------------------------------------- the numbers


def places(count: int, box: Box, *, across: int = 0) -> list[Box]:
    """Squares for ``count`` sleeves from the top left."""
    if not 1 <= count <= 100:
        raise VinylError("唱片最多 100 张，再多就数不清了")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)))) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    cell = min(w / across, h / rows)
    side = cell * 0.88
    if side < 24:
        raise VinylError("地方太小，一张唱片看不清；放大一些，或者少放几张")
    left, top = x + (w - cell * across + cell - side) / 2, y + (h - cell * rows + cell - side) / 2
    return [(left + cell * (i % across), top + cell * (i // across), side, side) for i in range(count)]


def crate(paper: Print, count: int, box: Box, *, lit: int | None = None, across: int = 0, ground: str = CREAM) -> list[Box]:
    """One sleeve is one: the first ``lit`` keep their covers, of the others only an empty square is left."""
    lit = count if lit is None else lit
    if not 0 <= lit <= count:
        raise VinylError("有封面的不能比总数多")
    spots, layers = places(count, box, across=across), {}
    for i, (x, y, side, _) in enumerate(spots):
        put = lambda shape, x=x, y=y, side=side: [(x + u * side, y + v * side) for u, v in shape]  # noqa: E731
        if i < lit:
            name = COVERS[(i * 3 + i // 10) % 10]
            base = _PAIRS[COVERS.index(name)]
            layers.setdefault((0, base[0]), []).append(put(_rect(0, 0, 1, 1)))
            for n, (tone, shape) in enumerate(_art(name)):
                layers.setdefault((1 + min(n, 1) if name in ("sun", "moon") else 1 + (tone == 2), base[tone]), []).append(put(shape))
        else:
            layers.setdefault((0, mix(ground, BROWN, 0.16)), []).append(put(_rect(0, 0, 1, 1)))
            layers.setdefault((1, mix(ground, "#FFFFFF", 0.25)), []).append(put(_rect(0.07, 0.07, 0.86, 0.86)))
    for (_, color), shapes in sorted(layers.items(), key=lambda entry: entry[0]):  # sleeves never touch, so one colour goes down for all
        for shape in shapes:
            paper.fill(shape, color)
    return spots


def stacks(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Piles of records, each exactly as high as its number; returns the middle of every top."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise VinylError("要 2–7 摞唱片，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.74, 190.0)
    if wide < 44:
        raise VinylError("地方太小，一摞唱片看不清；放大一些，或者少放几摞")
    if min(values) / max(values) * h < 8:
        raise VinylError("最矮的一摞太矮，看不出是唱片；换一种画法")
    spots, disc = [], 15.0
    for i, v in enumerate(values, 1):
        high, mid = h * v / max(values), x + step * (i - 0.5)
        n = max(1, round(high / disc))
        thick = high / n
        for k in range(n):
            top = y + h - (k + 1) * thick
            shift = 3.2 * sin(k * 2.1 + i)
            body = _rect(mid - wide / 2 + shift, top, wide, thick)
            tone = (BANDS[k % 4] if i == focus else (WAX, GROOVE)[k % 2])
            paper.fill(body, tone)
            paper.fill(_rect(mid - wide / 2 + shift, top, wide, max(1.6, thick * 0.16)), mix(tone, "#FFFFFF", 0.22))
            paper.fill(_rect(mid - wide * 0.17 + shift, top + thick * 0.26, wide * 0.34, thick * 0.5), CREAM if i == focus else (ORANGE, YELLOW, TEAL)[(k + i) % 3])
        spots.append((mid, y + h - high))
    return spots


def songs(paper: Print, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """Half a record from above, one ring for every step from the rim inwards; returns the right end of each ring's leader."""
    if not 2 <= count <= 6:
        raise VinylError("一面放 2–6 首")
    x, y, w, h = box
    r = min(h / 2, w * 0.46)
    if r < 90:
        raise VinylError("地方太小，一圈一圈看不清；放大一些，或者少放几首")
    cx, cy = x + r, y + h / 2
    record(paper, cx, cy, r, tracks=count, shine=False, shadow=None)
    tones = (TEAL, RUST, YELLOW, ORANGE, "#7FA99B", CREAM)
    out = []
    for i in range(1, count + 1):
        middle = ring(paper, cx, cy, r, count, i, tones[i - 1] if focus is None else (YELLOW if i == focus else ("#5A4A4B", "#6E5D5C")[i % 2]))
        level = cy - r * 0.80 + r * 1.60 * (i - 0.5) / count
        a = -0.62 + 1.24 * (i - 0.5) / count
        start = (cx + middle * cos(a), cy + middle * sin(a))
        bend = cx + r + 18
        paper.fill(_ribbon([start, (bend, level), (cx + r + 44, level)], lambda _: 2.6), BROWN if i != focus else RED)
        paper.fill(_oval(*start, 6.5, sides=18), PAPER)
        out.append((cx + r + 56, level))
    return out
