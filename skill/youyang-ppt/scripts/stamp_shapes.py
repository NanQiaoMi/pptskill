"""Letters and stamps: one stamp is one matter, a strip is as long as its number, a postmark says it is done.

``stamp`` cuts a perforated edge and prints one of ten small scenes inside it, ``postmark`` cancels it. ``sheet`` counts
stamps one by one, some cancelled, some torn out; ``strips`` compares numbers as lengths of a strip, torn off exactly
there; ``route`` leads a letter from stop to stop. Envelopes, a letter box and the striped airmail border make the rest.
Everything is a flat polygon cut to size here, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from cyanotype_shapes import Print, _ribbon, curve, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Put = Callable[[Sequence[Point], str], None]
PI, cos, sin = math.pi, math.cos, math.sin

KRAFT, PAPER, INK, RED = "#EADBBE", "#FBF4E3", "#1E3247", "#AE321D"
SHADOW, STAMP_RED, BLUE, GREEN, YELLOW, TEAL = "#CDBB97", "#C8412C", "#2B5F8C", "#3E7D68", "#E5AC3A", "#3F7F93"
SKY, PEACH, MINT, SAND, MIST = "#7FB0D0", "#F0A868", "#CFE0D2", "#F4E3B8", "#E9EEDD"
PAGE: Box = (0, 0, 1280, 720)


class StampError(ValueError):
    """The mail cannot be drawn like this; the message says what to change."""


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _oval(x: float, y: float, a: float, b: float = 0, turn: float = 0, sides: int = 30) -> list[Point]:
    b, c, s = b or a, cos(turn), sin(turn)
    return [(x + a * cos(t) * c - b * sin(t) * s, y + a * cos(t) * s + b * sin(t) * c) for t in (2 * PI * i / sides for i in range(sides))]


def crop(paper: Print, shapes: Sequence[Sequence[Point]], color: str, box: Box = PAGE) -> None:
    window = _rect(*box)
    for shape in shapes:
        paper.fill(overlap(list(shape), window), color)


def _placed(x: float, y: float, k: float, turn: float) -> Callable[[Sequence[Point]], list[Point]]:
    c, s = cos(turn) * k, sin(turn) * k
    return lambda shape: [(x + u * c - v * s, y + u * s + v * c) for u, v in shape]


# ---------------------------------------------------------------- the small scenes, 200 wide and 240 high


def _hills(put: Put, levels: Sequence[tuple[float, str, float]], swing: float = 14) -> None:
    for level, color, phase in levels:
        put([(0, 240), *((200 * k / 16, level + swing * sin(k * 0.5 + phase) - swing * 0.4 * abs(sin(k * 1.1 + phase))) for k in range(17)), (200, 240)], color)


def _flight(put: Put) -> None:
    put(_oval(136, 66, 34), "#F6D98A")
    _hills(put, ((150, "#7FB0B8", 0), (174, TEAL, 1.9), (198, "#24557A", 3.8), (220, INK, 5.0)), 18)
    put([(92, 110), (64, 62), (82, 60), (128, 98)], STAMP_RED)
    put(curve([(28, 122), (84, 104), (158, 80), (182, 77), (168, 94), (106, 122), (54, 136)], 6), PAPER)
    put([(106, 116), (120, 162), (136, 158), (138, 102)], STAMP_RED)
    put([(38, 122), (20, 96), (31, 93), (56, 116)], STAMP_RED)
    for k in range(4):
        put(_oval(106 + k * 15, 103 - k * 5.4, 3, sides=12), INK)


def _bird(put: Put) -> None:
    put(_oval(100, 108, 66), "#F3C9A6")
    put(curve([(40, 106), (74, 74), (108, 80), (126, 112), (168, 158), (106, 160), (68, 148)], 8), BLUE)
    put(curve([(74, 100), (110, 104), (134, 146), (90, 144)], 7), SKY)
    put(_oval(64, 92, 4.4, sides=14), PAPER)
    put([(41, 98), (22, 108), (43, 114)], YELLOW)
    put(_rect(0, 166, 200, 6), "#6B4A33")
    put(_oval(44, 180, 20, 8, 0.4), GREEN)
    put(_oval(134, 156, 18, 7, -0.5), GREEN)


def _lighthouse(put: Put) -> None:
    put([(90, 58), (0, 20), (0, 104)], "#F6E3A0")
    put([(90, 58), (200, 28), (200, 96)], "#F6E3A0")
    put([(70, 240), (80, 74), (102, 74), (114, 240)], PAPER)
    for i in range(3):
        put([(78.5 - i * 2.6, 100 + i * 44), (104 + i * 2.6, 100 + i * 44), (105.4 + i * 2.6, 122 + i * 44), (77 - i * 2.6, 122 + i * 44)], STAMP_RED)
    put(_rect(77, 48, 28, 26), YELLOW)
    put([(71, 50), (91, 28), (111, 50)], INK)
    put([(0, 240), *((200 * k / 16, 196 + 6 * sin(k * 1.2)) for k in range(17)), (200, 240)], "#1D5A6B")


def _flower(put: Put) -> None:
    put(_ribbon(curve([(100, 240), (95, 170), (100, 100)], 8, False), lambda u: 6), GREEN)
    put(_oval(74, 176, 29, 10, 0.5), GREEN)
    put(_oval(126, 158, 29, 10, -0.5), GREEN)
    for i in range(10):
        a = 2 * PI * i / 10
        put(_oval(100 + 33 * cos(a), 86 + 33 * sin(a), 24, 12, a, 20), STAMP_RED if i % 2 else "#E06A4E")
    put(_oval(100, 86, 16, sides=20), YELLOW)


def _sail(put: Put) -> None:
    put(_oval(60, 62, 24), "#F6D98A")
    put([(96, 40), (96, 160), (30, 160)], PAPER)
    put([(106, 62), (106, 160), (162, 160)], STAMP_RED)
    put(_rect(98, 30, 5, 142), INK)
    put([(24, 170), (176, 170), (152, 200), (48, 200)], INK)
    put([(0, 240), *((200 * k / 16, 192 + 6 * sin(k * 1.2)) for k in range(17)), (200, 240)], TEAL)
    put([(0, 240), *((200 * k / 16, 214 + 6 * sin(k * 1.2 + 2)) for k in range(17)), (200, 240)], "#24557A")


def _town(put: Put) -> None:
    for x, w, h, color in ((12, 44, 96, STAMP_RED), (60, 38, 140, YELLOW), (102, 46, 112, PAPER), (152, 38, 150, TEAL)):
        put(_rect(x, 210 - h, w, h), color)
        put([(x - 3, 210 - h), (x + w / 2, 186 - h), (x + w + 3, 210 - h)], INK)
        for r in range(int((h - 20) // 28)):
            for c in (0.22, 0.60):
                put(_rect(x + w * c, 224 - h + r * 28, w * 0.18, 13), INK if color != TEAL else "#F6D98A")
    put(_rect(0, 210, 200, 30), GREEN)


def _tree(put: Put) -> None:
    put(_oval(150, 54, 22), "#F6D98A")
    _hills(put, ((190, "#6FA886", 0.6), (214, GREEN, 2.6)), 8)
    put([(92, 214), (96, 130), (106, 130), (110, 214)], "#6B4A33")
    for u, v, r, color in ((74, 122, 34, GREEN), (128, 124, 32, GREEN), (100, 92, 42, "#4F9279"), (86, 80, 20, "#74B097")):
        put(_oval(u, v, r), color)


def _fish(put: Put) -> None:
    put(curve([(34, 118), (72, 78), (124, 80), (150, 112), (124, 146), (72, 152)], 8), PEACH)
    put([(142, 112), (182, 78), (174, 114), (182, 150)], STAMP_RED)
    put(curve([(76, 80), (98, 54), (122, 80)], 6), STAMP_RED)
    for x in (88, 108, 128):
        put(_ribbon(curve([(x, 88), (x + 8, 114), (x, 142)], 6, False), lambda u: 5), PAPER)
    put(_oval(60, 108, 6, sides=16), INK)
    for x, y, r in ((22, 82, 5), (30, 60, 7), (20, 36, 5)):
        put(_oval(x, y, r, sides=16), PAPER)


def _moon(put: Put) -> None:
    put(_oval(128, 72, 40), "#F6E3A0")
    put(_oval(112, 62, 34), INK)
    for x, y, r in ((36, 40, 4), (60, 92, 3), (30, 128, 3.4), (170, 140, 3), (84, 28, 3)):
        put([(x, y - r * 2.2), (x + r * 0.7, y - r * 0.7), (x + r * 2.2, y), (x + r * 0.7, y + r * 0.7), (x, y + r * 2.2), (x - r * 0.7, y + r * 0.7), (x - r * 2.2, y), (x - r * 0.7, y - r * 0.7)], PAPER)
    _hills(put, ((178, "#24557A", 0.4), (206, TEAL, 2.4)), 12)


def _train(put: Put) -> None:
    _hills(put, ((130, "#8FBFA8", 0.8), (158, "#6FA886", 2.9)), 14)
    put(_rect(0, 196, 200, 44), "#8A6A45")
    put(_rect(0, 190, 200, 6), INK)
    put(curve([(14, 128), (150, 128), (182, 150), (188, 180), (14, 180)], 3), STAMP_RED)
    put(_rect(14, 158, 172, 8), PAPER)
    for x in (28, 62, 96, 130):
        put(_rect(x, 136, 24, 17), INK)
    for x in (44, 78, 124, 158):
        put(_oval(x, 184, 9, sides=20), INK)


SCENES: dict[str, tuple[str, Callable[[Put], None]]] = {
    "flight": (PEACH, _flight), "bird": (MIST, _bird), "lighthouse": ("#2F6F8C", _lighthouse), "flower": (SAND, _flower), "sail": (MINT, _sail),
    "town": ("#F3C9A6", _town), "tree": (SKY, _tree), "fish": ("#2F6F8C", _fish), "moon": (INK, _moon), "train": (SAND, _train),
}


# ---------------------------------------------------------------- stamps


def perforated(x: float, y: float, w: float, h: float, *, step: float = 20) -> list[Point]:
    """A rectangle with half-round bites all along its edges, whole ones only."""
    across, down, out = max(3, round(w / step)), max(3, round(h / step)), []
    for ax, ay, bx, by, n in ((x, y, x + w, y, across), (x + w, y, x + w, y + h, down), (x + w, y + h, x, y + h, across), (x, y + h, x, y, down)):
        ux, uy = (bx - ax) / n, (by - ay) / n
        length = math.hypot(ux, uy)
        dx, dy, r = ux / length, uy / length, length * 0.31
        out.append((ax, ay))
        for i in range(n):
            mx, my = ax + ux * (i + 0.5), ay + uy * (i + 0.5)
            out += [(mx - dx * r * cos(a) - dy * r * sin(a), my - dy * r * cos(a) + dx * r * sin(a)) for a in (PI * j / 5 for j in range(6))]
    return out


def stamp(paper: Print, x: float, y: float, high: float, scene: str = "flight", *, turn: float = 0, shadow: str | None = SHADOW, ground: str | None = None, box: Box = PAGE) -> None:
    """A stamp around (x, y), ``high`` tall and 0.84 as wide, with one of the scenes printed in it."""
    if scene not in SCENES:
        raise StampError("没有这幅小画；可选：" + "、".join(SCENES))
    k = high / 286
    at, edge = _placed(x, y, k, turn), perforated(-120, -143, 240, 286)
    if shadow:
        crop(paper, [[(u + 9 * k, v + 12 * k) for u, v in at(edge)]], shadow, box)
    crop(paper, [at(edge)], PAPER, box)
    back, draw = SCENES[scene]
    window = _rect(0, 0, 200, 240)
    put = lambda shape, color: crop(paper, [at([(u - 100, v - 120) for u, v in overlap(list(shape), window)])], color, box)  # noqa: E731
    put(window, ground or back)
    draw(put)


def postmark(paper: Print, x: float, y: float, r: float, *, color: str = INK, turn: float = 0, tail: float = 2.6, box: Box = PAGE) -> None:
    """A round cancel with its wavy lines to the right, ``tail`` times the radius long."""
    at = _placed(x, y, r / 94, turn)
    put = lambda shape: crop(paper, [at(shape)], color, box)  # noqa: E731
    for q, wide in ((94, 4.8), (62, 3.2)):
        ring = _oval(0, 0, q, sides=60)
        put(_ribbon([*ring, ring[0]], lambda _: wide))  # noqa: B023
    for i in range(24):
        a, long = 2 * PI * i / 24, 84 if i % 2 else 79
        put(_ribbon([(72 * cos(a), 72 * sin(a)), (long * cos(a), long * sin(a))], lambda _: 3.6))
    if tail:
        for i in range(5):
            put(_ribbon([(97 + k * 10, -44 + i * 22 + 7 * sin(k * 0.72)) for k in range(int(tail * 9.4) + 1)], lambda _: 3.8))


def airmail(paper: Print, box: Box = (0, 0, 1280, 720), *, wide: float = 24, sides: str = "tb", colors: tuple[str, str] = (BLUE, STAMP_RED)) -> None:
    """The red and blue slanting stripes of an airmail envelope along the top and bottom (t, b) or left and right (l, r)."""
    x, y, w, h = box
    for side in sides:
        long = w if side in "tb" else h
        for i in range(-1, math.ceil(long / 56) + 1):
            a = i * 56
            quad = [(a, wide), (a + 13, 0), (a + 41, 0), (a + 28, wide)]
            strip = [(u, v) for u, v in overlap(quad, _rect(0, 0, long, wide))]
            place = {"t": lambda u, v: (x + u, y + v), "b": lambda u, v: (x + u, y + h - wide + v), "l": lambda u, v: (x + v, y + u), "r": lambda u, v: (x + w - wide + v, y + u)}[side]
            paper.fill([place(u, v) for u, v in strip], colors[i % 2])


def envelope(paper: Print, x: float, y: float, w: float, *, turn: float = 0, face: str = "front", scene: str | None = None, color: str = PAPER, shadow: str | None = SHADOW, seal: str = STAMP_RED, box: Box = PAGE) -> None:
    """An envelope around (x, y), 0.62 as high as wide: its ``front`` with address lines, its closed ``back`` with a seal, or ``open``."""
    k, at = w / 400, _placed(x, y, w / 400, turn)
    put = lambda shape, tone: crop(paper, [at(shape)], tone, box)  # noqa: E731
    if shadow:
        crop(paper, [[(u + 10 * k, v + 13 * k) for u, v in at(_rect(-200, -124, 400, 248))]], shadow, box)
    dim, line = mix(color, INK, 0.09), mix(color, INK, 0.20)
    if face == "open":
        put([(-200, -124), (0, -262), (200, -124)], line)
        put(_rect(-200, -124, 400, 248), line)
        put(_rect(-168, -196, 336, 250), "#FFFFFF" if color != "#FFFFFF" else MIST)
        for i in range(4):
            put(_rect(-136, -166 + i * 30, (272, 272, 230, 160)[i], 7), mix(SKY, "#FFFFFF", 0.35))
        put([(-200, -124), (0, 14), (-200, 124)], dim)
        put([(200, -124), (0, 14), (200, 124)], dim)
        put([(-200, 124), (0, -6), (200, 124)], color)
        return
    put(_rect(-200, -124, 400, 248), color)
    if face == "back":
        put([(-200, 124), (0, -10), (200, 124)], dim)
        put([(-200, -124), (200, -124), (0, 34)], line)
        put([(-200, -124), (200, -124), (0, 26)], color)
        put([(p[0], p[1] + 20) for p in _oval(0, 0, 31, sides=26)], mix(seal, INK, 0.3))
        put([(p[0], p[1] + 16) for p in _oval(0, 0, 31, sides=26)], seal)
        put([(p[0], p[1] + 16) for p in _oval(0, 0, 20, sides=24)], mix(seal, "#FFFFFF", 0.18))
        return
    for i, long in enumerate((190, 190, 130)):
        put(_rect(-150, 6 + i * 32, long, 7), mix(BLUE, color, 0.35))
    if scene:
        px, py = at([(138, -58)])[0]
        stamp(paper, px, py, 108 * k, scene, turn=turn, shadow=None, box=box)


def letterbox(paper: Print, x: float, y: float, high: float, *, color: str = STAMP_RED, letter: bool = True) -> None:
    """A pillar box standing on (x, y), with a letter on its way in."""
    k = high / 460
    put = lambda shape, tone: paper.fill([(x + u * k, y + v * k) for u, v in shape], tone)  # noqa: E731
    dark, deep = mix(color, INK, 0.28), mix(color, INK, 0.5)
    put(_rect(-104, -34, 208, 34), deep)
    put(_rect(-90, -372, 180, 338), color)
    put(_rect(36, -372, 54, 338), dark)
    put(_rect(-78, -372, 14, 338), mix(color, "#FFFFFF", 0.22))
    put(curve([(-90, -392), (-60, -436), (0, -454), (60, -436), (90, -392)], 8, False), color)
    put([(20, -392), *curve([(28, -450), (60, -436), (90, -392)], 8, False)], dark)
    put(_rect(-108, -396, 216, 26), dark)
    put(_rect(-108, -396, 216, 7), mix(color, "#FFFFFF", 0.22))
    put(_rect(-66, -334, 132, 20), INK)
    if letter:
        put([(-52, -324), (52, -324), (66, -400), (-38, -400)], PAPER)
        put([(-38, -400), (66, -400), (10, -356)], mix(PAPER, INK, 0.14))
    put(_rect(-52, -284, 104, 92), PAPER)
    for i in range(3):
        put(_rect(-36, -264 + i * 22, (72, 72, 44)[i], 7), mix(BLUE, PAPER, 0.35))
    put(_oval(0, -120, 10, sides=18), deep)


# ---------------------------------------------------------------- the numbers


def sheet(paper: Print, count: int, box: Box, *, done: Sequence[int] = (), gone: Sequence[int] = (), ground: str = KRAFT, across: int = 0) -> list[Box]:
    """A sheet of ``count`` stamps from the top left: those in ``done`` are cancelled, those in ``gone`` are torn out."""
    if not 1 <= count <= 100:
        raise StampError("一版最多 100 枚，再多就数不清了")
    if any(not 1 <= i <= count for i in (*done, *gone)):
        raise StampError("盖戳和撕掉的邮票要从 1 数起，不能超过总数")
    x, y, w, h = box
    across = across or min(range(1, count + 1), key=lambda n: abs(math.log((w / n) / (h / math.ceil(count / n)) / 0.86)) + (count % n != 0) * 0.25)
    rows = math.ceil(count / across)
    high = min(h / rows, w / across / 0.86)
    wide = high * 0.86
    if wide < 24:
        raise StampError("地方太小，一枚邮票看不清；放大一些，或者少放几枚")
    left, top = x + (w - wide * across) / 2, y + (h - high * rows) / 2
    spots = [(left + wide * (i % across), top + high * (i // across), wide, high) for i in range(count)]
    kept = [i for i in range(1, count + 1) if i not in gone]
    for i in kept:
        paper.rect(*spots[i - 1], PAPER)
    names, layers = list(SCENES), {}
    simple = {"flight": ("#7FB0B8", TEAL), "bird": (BLUE, GREEN), "lighthouse": (PAPER, STAMP_RED), "flower": (STAMP_RED, GREEN), "sail": (PAPER, TEAL), "town": (STAMP_RED, INK), "tree": (GREEN, "#6B4A33"), "fish": (PEACH, STAMP_RED), "moon": ("#F6E3A0", TEAL), "train": (STAMP_RED, INK)}
    for i in kept:
        u, v, a, b = spots[i - 1]
        name = names[(i * 3 + (i - 1) // across) % len(names)]
        ix, iy, iw, ih = u + a * 0.13, v + b * 0.12, a * 0.74, b * 0.76
        big, small = simple[name]
        layers.setdefault((0, SCENES[name][0]), []).append(_rect(ix, iy, iw, ih))
        layers.setdefault((1, small), []).append([(ix, iy + ih), (ix, iy + ih * 0.74), (ix + iw * 0.35, iy + ih * 0.62), (ix + iw * 0.7, iy + ih * 0.76), (ix + iw, iy + ih * 0.66), (ix + iw, iy + ih)])
        layers.setdefault((2, big), []).append(_oval(ix + iw * 0.5, iy + ih * 0.42, iw * 0.25, sides=16))
    for (_, color), shapes in sorted(layers.items()):
        for shape in shapes:
            paper.fill(shape, color)
    hole = max(1.1, wide * 0.034)
    seen = set()
    for i in kept:  # the holes between stamps show the ground through
        u, v, a, b = spots[i - 1]
        n, m = 7, 8
        for px, py in [(u + a * (k + 0.5) / n, e) for k in range(n) for e in (v, v + b)] + [(e, v + b * (k + 0.5) / m) for k in range(m) for e in (u, u + a)]:
            if (key := (round(px, 1), round(py, 1))) not in seen:
                seen.add(key)
                crop(paper, [_oval(px, py, hole, sides=6)], ground, box)
    for i in done:
        if i not in gone:
            u, v, a, b = spots[i - 1]
            r = a * 0.33
            ring = _oval(u + a * 0.60, v + b * 0.62, r, sides=18)
            paper.fill(_ribbon([*ring, ring[0]], lambda _: max(1.8, a * 0.055)), INK)  # noqa: B023
            for k in (-0.4, 0, 0.4):
                paper.fill(_ribbon([(u + a * 0.60 - r * 0.9, v + b * 0.62 + k * r), (u + a * 0.60 + r * 0.9, v + b * 0.62 + k * r)], lambda _: max(1.4, a * 0.04)), INK)  # noqa: B023
    return spots


def strips(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, ground: str = KRAFT) -> list[Point]:
    """Strips of stamps standing side by side, each torn off exactly at its number; returns the top of each."""
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise StampError("要 2–7 条，数都要大于 0")
    if min(values) < max(values) * 0.06:
        raise StampError("最短的不到最长的百分之六，看不出是邮票；换一种画法")
    x, y, w, h = box
    step = w / len(values)
    wide = min(step * 0.62, 118.0)
    if wide < 44 or h < 160:
        raise StampError("地方太小；一条至少 72 宽，整张图至少 160 高")
    high, foot, out, names = wide * 1.19, y + h, [], ("sail", "flower", "bird", "tree", "town", "fish", "flight")
    for i, v in enumerate(values, 1):
        mid, long = x + step * (i - 0.5), h * v / max(values)
        window = _rect(mid - wide / 2, foot - long, wide, long)
        put = lambda shape, tone, window=window: paper.fill(overlap(list(shape), window), tone)  # noqa: E731
        paper.fill([(u + 7, v_) for u, v_ in window], mix(ground, INK, 0.16))
        put(window, STAMP_RED if i == focus else PAPER)
        back, draw = SCENES[names[(i - 1) % len(names)] if i != focus else "flight"]
        for n in range(math.ceil(long / high)):
            top, k = foot - high * (n + 1), wide / 240
            inner = _rect(0, 0, 200, 240)
            place = lambda shape, tone, top=top, k=k, mid=mid, inner=inner, put=put: put([(mid + (u - 100) * k, top + high * 0.08 + v_ * k) for u, v_ in overlap(list(shape), inner)], tone)  # noqa: E731
            place(inner, back)
            draw(place)
        side = max(4, round(long / (wide / 11)))
        for e in (mid - wide / 2, mid + wide / 2):
            for n in range(side):
                paper.fill(overlap(_oval(e, foot - (n + 0.5) * wide / 11, wide * 0.028, sides=8), _rect(x - 20, foot - long, w + 40, long)), ground)
        out.append((mid, foot - long))
    return out


def route(paper: Print, stops: int, box: Box, *, focus: int | None = None, color: str = BLUE) -> list[Point]:
    """The way of a letter: a dashed line swinging from postmark to postmark; returns the middle of each."""
    if not 2 <= stops <= 6:
        raise StampError("一封信走 2–6 站")
    x, y, w, h = box
    step = w / stops
    r = min(step * 0.27, h * 0.34, 70.0)
    if r < 26:
        raise StampError("地方太小，邮戳看不清；放大一些，或者少几站")
    spots = [(x + step * (i + 0.5), y + (r + 6 if i % 2 else h - r - 6)) for i in range(stops)]
    for (ax, ay), (bx, by) in zip(spots, spots[1:]):
        line = curve([(ax, ay), (ax + (bx - ax) * 0.30, ay + (by - ay) * 0.10), (ax + (bx - ax) * 0.70, by - (by - ay) * 0.10), (bx, by)], 14, False)
        walked, last = 0.0, line[0]
        for p in line[1:]:
            pieces = 4
            for k in range(pieces):
                a = (last[0] + (p[0] - last[0]) * k / pieces, last[1] + (p[1] - last[1]) * k / pieces)
                b = (last[0] + (p[0] - last[0]) * (k + 1) / pieces, last[1] + (p[1] - last[1]) * (k + 1) / pieces)
                if walked % 24 < 14 and min(math.dist(b, s) for s in spots) > r + 9 and a != b:
                    paper.fill(_ribbon([a, b], lambda _: 4), color)
                walked += math.dist(a, b)
            last = p
    for i, (px, py) in enumerate(spots, 1):
        paper.fill(_oval(px, py, r, sides=48), PAPER)
        postmark(paper, px, py, r, color=RED if i == focus else INK, tail=0)
    return spots
