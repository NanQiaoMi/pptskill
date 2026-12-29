"""A grand piano on a rose floor: one key is one, a red key is one that sounds, and a string is as long as its number.

``grand`` is the whole instrument from above, its strings in view. ``keyboard`` is a run of keys, any of them pressed.
``strings`` compares numbers by the length of felted strings, ``octaves`` counts keys in rows of seven, ``melody`` puts the
steps on a staff. ``sheet``, ``stool``, ``metronome``, ``fork``, ``hand`` and ``note`` make the rest. Everything is a flat
polygon, so nothing needs a gradient, a filter or a clip path.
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

ROSE, BLUSH, SHADE, EBONY, IVORY, ACCENT = "#EFC6B7", "#F8E3DA", "#CF9A8A", "#17161A", "#FAF3E4", "#A32518"
RED, FELT, GOLD, WIRE, GROOVE, SHINE = "#D8402B", "#8E2A22", "#D9A84A", "#8A6420", "#B9AD9C", "#46434B"
PAGE: Box = (0, 0, 1280, 720)
BLACK_AFTER = (0, 1, 3, 4, 5)  # of the seven white keys from C, those with a black one to their right


class PianoError(ValueError):
    """The piano cannot play this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, sides: int = 60, turn: float = 0.0) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def _put(shape: Sequence[Point], x: float, y: float, k: float = 1.0, turn: float = 0.0) -> list[Point]:
    return [(x + (u * cos(turn) - v * sin(turn)) * k, y + (u * sin(turn) + v * cos(turn)) * k) for u, v in shape]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _inset(ring: Sequence[Point], by: float) -> list[Point]:
    ring = [p for i, p in enumerate(ring) if math.dist(p, ring[i - 1]) > 0.8]
    out = []
    for i, b in enumerate(ring):
        a, c, normals = ring[i - 1], ring[(i + 1) % len(ring)], []
        for p, q in ((a, b), (b, c)):
            long = math.dist(p, q)
            normals.append((-(q[1] - p[1]) / long, (q[0] - p[0]) / long))
        k = max(0.35, 1 + normals[0][0] * normals[1][0] + normals[0][1] * normals[1][1])
        out.append((b[0] + (normals[0][0] + normals[1][0]) * by / k, b[1] + (normals[0][1] + normals[1][1]) * by / k))
    return out


# ---------------------------------------------------------------- the instrument


def keyboard(paper: Print, box: Box, count: int, *, pressed: Sequence[int] = (), upright: bool = True, tone: str = RED, first: int = 0) -> list[Box]:
    """``count`` white keys side by side (standing, or lying one above another), the pressed ones red; returns their places."""
    if not 1 <= count <= 60:
        raise PianoError("一排放 1–60 个白键")
    if any(not 1 <= n <= count for n in pressed):
        raise PianoError("按下的键要在这一排里，从 1 数起")
    x, y, w, h = box
    step = (w if upright else h) / count
    line = max(1.4, step * 0.05)
    flat = lambda a, b, c, d: _rect(x + a, y + b, c, d) if upright else _rect(x + b, y + a, d, c)  # noqa: E731
    deep = h if upright else w
    paper.fill(_rect(x, y, w, h), IVORY)
    lip = 0.0 if upright else deep  # the player sits below a standing keyboard and to the left of a lying one
    for n in pressed:
        paper.fill(flat((n - 1) * step, 0, step, deep), tone)
        paper.fill(flat((n - 1) * step, deep * 0.94 if upright else 0, step, deep * 0.06), mix(tone, EBONY, 0.30))
    for i in range(1, count):
        paper.fill(flat(i * step - line / 2, 0, line, deep), GROOVE)
    for i in range(count - 1):
        if (i + first) % 7 in BLACK_AFTER:
            a, long = (i + 1) * step - step * 0.31, deep * 0.62
            b = 0.0 if upright else lip - long
            paper.fill(flat(a, b, step * 0.62, long), EBONY)
            if step > 13:
                paper.fill(flat(a + step * 0.12, b + long * 0.06, step * 0.12, long * 0.80), SHINE)
    return [(x + i * step, y, step, h) if upright else (x, y + i * step, w, step) for i in range(count)]


def grand(paper: Print, x: float, y: float, k: float = 1.0, *, keys: int = 21, pressed: Sequence[int] = (13,), floor: str = SHADE, wires: int = 30) -> None:
    """The grand piano from above, its keyboard to the left; (x, y) is its top left corner, 696 wide and 504 high at size 1."""
    outline = [(120, 0), *curve([(540, 0), (624, 16), (680, 70), (696, 140), (670, 204), (620, 250), (570, 296), (540, 356), (516, 432), (470, 488), (400, 504)], 10, False), (120, 504)]
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    paper.fill(put([(u + 30, v + 34) for u, v in outline]), floor)
    paper.fill(put(_rect(26, 34, 130, 504)), floor)
    paper.fill(put(outline), EBONY)
    rim = [(max(u, 162), v) for u, v in _inset(outline, 17)]
    plate = [(max(u, 176), v) for u, v in _inset(outline, 31)]
    paper.fill(put(rim), FELT)
    paper.fill(put(plate), GOLD)
    for i in range(wires):
        v = 48 + i * 408 / (wires - 1)
        crossing = []
        for (a, b), (c, d) in zip(plate, [*plate[1:], plate[0]]):
            if (b > v) != (d > v):
                crossing.append(a + (v - b) * (c - a) / (d - b))
        end = max(crossing, default=0) - 18
        if end > 230:
            paper.fill(put(_rect(206, v, end - 206, 2.6 if i < wires / 3 else 1.8)), WIRE if i % 5 else "#6B4A14")
    for a, b in (((220, 54), (570, 140)), ((220, 204), (610, 166)), ((220, 334), (478, 324))):
        paper.fill(put(_ribbon([a, b], lambda _: 17)), mix(GOLD, "#FFFFFF", 0.18))
        paper.fill(put(_ribbon([(a[0], a[1] + 7), (b[0], b[1] + 7)], lambda _: 3)), "#A87C2C")
    for u, v in ((390, 96), (490, 120), (370, 189), (510, 176), (330, 330)):
        paper.fill(put(_oval(u, v, 11, sides=24)), FELT)
    paper.fill(put(_rect(0, 0, 150, 504)), EBONY)
    keyboard(paper, (x + 6 * k, y + 12 * k, 120 * k, 480 * k), keys, pressed=pressed, upright=False)


def stool(paper: Print, x: float, y: float, k: float = 1.0, *, floor: str = SHADE) -> None:
    """The bench from above, 64 wide and 150 high."""
    for u, v, w, h, tone in ((16, 16, 64, 150, floor), (0, 0, 64, 150, EBONY), (8, 8, 48, 134, FELT)):
        paper.rect(x + u * k, y + v * k, w * k, h * k, tone)
    for u in (20, 44):
        for v in (34, 75, 116):
            paper.fill(_oval(x + u * k, y + v * k, 3.6 * k, sides=14), "#5E1A15")


# ---------------------------------------------------------------- paper and small things


def note(paper: Print, x: float, y: float, k: float = 1.0, *, color: str = EBONY, tail: bool = True, up: bool = True) -> None:
    """One note, its head at (x, y) and 30 wide at size 1."""
    paper.fill(_put(_oval(0, 0, 15, 11, 26, -0.35), x, y, k), color)
    way = -1 if up else 1
    paper.rect(x + (10.6 if up else -14) * k, y + (-74 if up else 2) * k, 3.6 * k, 72 * k, color)
    if tail:
        stem = (12, way * 74)
        paper.fill(_put(curve([stem, (stem[0] + 4, stem[1] - way * 18), (stem[0] + 24, stem[1] - way * 34), (stem[0] + 18, stem[1] - way * 52), (stem[0] + 17, stem[1] - way * 38), (stem[0], stem[1] - way * 24)], 5), x, y, k), color)


def sheet(paper: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, floor: str | None = SHADE, blank: bool = False) -> None:
    """A page of music, its middle at (x, y), 104 wide and 140 high."""
    if floor:
        paper.fill(_put(_rect(-43, -59, 104, 140), x, y, k, turn), floor)
    paper.fill(_put(_rect(-52, -70, 104, 140), x, y, k, turn), IVORY)
    for s in range(4):
        for row in range(5):
            paper.fill(_put(_rect(-40, -54 + s * 31 + row * 4, 80, 1), x, y, k, turn), "#8F8576")
        for m in range(0 if blank else 4):
            paper.fill(_put(_oval(-30 + m * 20, -48 + s * 31 + ((m * 3 + s) % 4) * 3, 4, 3.2, 14), x, y, k, turn), EBONY)


def metronome(paper: Print, x: float, y: float, k: float = 1.0, *, swing: float = 0.30) -> None:
    """A wooden metronome standing on y, 150 wide and 230 high, its arm leaning by ``swing``."""
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    paper.fill(put([(-76, -14), (76, -14), (34, -222), (-34, -222)]), "#A3542F")
    paper.fill(put([(24, -14), (76, -14), (34, -222), (14, -222)]), "#7E3D20")
    paper.fill(put([(-46, -58), (46, -58), (22, -204), (-22, -204)]), IVORY)
    for i in range(6):
        half = 13 if i % 2 else 8
        paper.fill(put(_rect(-half, -82 - i * 20, half * 2, 2.4)), GROOVE)
    foot, top = (0, -62), (sin(swing) * 176, -62 - cos(swing) * 176)
    paper.fill(put(_ribbon([foot, top], lambda _: 5)), EBONY)
    m = (foot[0] + (top[0] - foot[0]) * 0.62, foot[1] + (top[1] - foot[1]) * 0.62)
    c, s = cos(swing), sin(swing)
    paper.fill(put([(m[0] + u * c - v * s, m[1] + u * s + v * c) for u, v in ((-15, -13), (15, -13), (11, 13), (-11, 13))]), RED)
    paper.fill(put(_rect(-84, -16, 168, 16)), "#5E2C16")


def fork(paper: Print, x: float, y: float, k: float = 1.0, *, color: str = "#7C848C") -> None:
    """A tuning fork standing with its stem on y, 64 wide and 220 high, two rings of sound beside it."""
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    bend = [(-25 * cos(PI * i / 20), -96 + 25 * sin(PI * i / 20)) for i in range(21)]
    paper.fill(put(_ribbon([(-25, -220), *bend, (25, -220)], lambda _: 13)), color)
    paper.fill(put(_rect(-6, -76, 12, 66)), color)
    paper.fill(put(_oval(0, -10, 10, sides=24)), color)
    for way in (-1, 1):
        for r in (54, 74):
            paper.fill(put(_ribbon([(way * r * cos(-0.5 + i / 16), -176 + r * sin(-0.5 + i / 16)) for i in range(17)], lambda _: 4)), RED)


def hand(paper: Print, x: float, y: float, k: float = 1.0, *, sleeve: str = EBONY, skin: str = "#E6B48F") -> None:
    """A right hand from above with one finger out, its fingertip at (x, y), the arm coming from below; about 170 wide."""
    put = lambda shape: [(x + u * k, y + v * k) for u, v in shape]  # noqa: E731
    dark = mix(skin, "#7A3A1E", 0.24)
    paper.fill(put([(-14, 250), (120, 250), (146, 460), (-34, 460)]), sleeve)
    paper.fill(put(_rect(-18, 238, 142, 22)), IVORY)
    for tip, root, wide in (((44, 40), (46, 130), 30), ((80, 56), (76, 136), 28), ((110, 86), (102, 150), 25)):
        paper.fill(put(_ribbon([tip, root], lambda _, w=wide: w)), dark)
        paper.fill(put(_oval(tip[0], tip[1], wide / 2, sides=22)), dark)
    paper.fill(put(curve([(-12, 130), (20, 106), (80, 112), (116, 140), (112, 200), (100, 244), (4, 244), (-10, 196)], 7)), skin)
    paper.fill(put(curve([(-58, 128), (-46, 118), (-14, 158), (8, 178), (2, 214), (-22, 190), (-46, 154)], 6)), skin)
    paper.fill(put(_ribbon([(0, 14), (10, 128)], lambda _: 31)), skin)
    paper.fill(put(_oval(0, 14, 15.5, sides=24)), skin)
    paper.fill(put(_oval(0, 8, 9, 7, 20)), mix(skin, "#FFFFFF", 0.42))


# ---------------------------------------------------------------- the numbers


def strings(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """Standing strings on a gold plate, each exactly as long as its number, a hammer at every top; returns the tops."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PianoError("要 2–7 根琴弦，数都要大于 0")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.60, 116.0)
    if wide < 30:
        raise PianoError("地方太小，琴弦看不清；放大一些，或者少放几根")
    if h * min(values) / max(values) < 26:
        raise PianoError("最短的一根太短，看不出是琴弦；换一种画法")
    out = []
    for i, v in enumerate(values, 1):
        long, mid, here = h * v / max(values), x + step * (i - 0.5), focus is None or i == focus
        top = y + h - long
        paper.rect(mid - wide / 2, top, wide, long, EBONY)
        paper.rect(mid - wide / 2 + 5, top + 5, wide - 10, long - 10, GOLD if here else mix(GOLD, ROSE, 0.55))
        for j in range(5):
            u = mid - wide / 2 + wide * (j + 1) / 6
            paper.rect(u - 1.3, top + 5, 2.6, long - 10, "#6B4A14" if here else WIRE)
        felt = min(18.0, long * 0.3)
        paper.rect(mid - wide / 2, top, wide, felt, RED if here else FELT)
        paper.rect(mid - wide / 2 - 5, y + h - 8, wide + 10, 8, EBONY)
        out.append((mid, top))
    return out


def places(count: int, box: Box, *, across: int = 0) -> tuple[list[Box], int]:
    if not 1 <= count <= 100:
        raise PianoError("琴键最多 100 个，再多就数不清了")
    x, y, w, h = box
    choices = [n for n in (7, 14, 21, 28) if n <= count] or [count]
    across = across or min(choices, key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 0.36)))
    rows = math.ceil(count / across)
    wide, high = min(w / across, h / rows * 0.62, 110.0), min(h / rows, 420.0)
    high = min(high, wide * 5.2)
    if wide < 16 or high < 44:
        raise PianoError("地方太小，一个琴键看不清；放大一些，或者少放几个")
    left, top, gap = x + (w - wide * across) / 2, y + (h - high * rows) / 2, high * 0.10
    return [(left + wide * (i % across), top + high * (i // across) + gap / 2, wide, high - gap) for i in range(count)], across


def octaves(paper: Print, count: int, sounding: int, box: Box, *, across: int = 0, last: bool = False) -> list[Box]:
    """One white key is one, in rows of whole octaves; the first ``sounding`` (or the last) are red."""
    if not 0 <= sounding <= count:
        raise PianoError("按下的不能比总数多")
    spots, across = places(count, box, across=across)
    for start in range(0, count, across):
        row = spots[start : start + across]
        a, b, w, h = row[0]
        rim = min(6.0, h * 0.05)
        down = [i - start + 1 for i in range(start, start + len(row)) if (i >= count - sounding if last else i < sounding)]
        paper.rect(a, b - rim, w * len(row), h + rim * 1.6, EBONY)
        keyboard(paper, (a, b, w * len(row), h), len(row), pressed=down, first=start % 7)
    return spots


def melody(paper: Print, steps: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The steps as notes climbing a staff, the one that matters red and larger; returns where each one stands."""
    if not 2 <= steps <= 6:
        raise PianoError("一行谱上放 2–6 个音")
    x, y, w, h = box
    step = w / steps
    if h < 150 or step < 70:
        raise PianoError("地方太小，五线谱看不清；放大一些，或者少放几个音")
    gap = min(34.0, (h - 96) / 5.2)
    low, k, out = y + h - 26, gap / 24, []
    for i in range(5):
        paper.rect(x, low - i * gap - 1.5, w, 3, mix(EBONY, ROSE, 0.30))
    for u in (x, x + w - 4):
        paper.rect(u, low - 4 * gap - 1.5, 4, 4 * gap + 3, EBONY)
    for i in range(1, steps + 1):
        mid, at = x + step * (i - 0.5), low - gap * (0.5 + 2.2 * (i - 1) / max(1, steps - 1))
        note(paper, mid - 8 * k, at, k * (1.16 if i == focus else 1.0), color=RED if i == focus else EBONY, tail=i % 2 == 0)
        out.append((mid, at))
    return out
