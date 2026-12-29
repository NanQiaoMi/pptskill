"""Hand-bent neon at night: glass tubes that glow, and glass tubes with no current in them.

A lit length is the number. ``gauge`` lights a straight tube as far as its value goes and leaves the rest grey;
``nightline`` runs one tube through several spells of time, bending it into a shape for each; in ``signs`` one small
sign is one. Everything is flat: a glow is a few pale outlines on top of each other, and how bright each brick is
follows from how far it is from the tubes.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
from cyanotype_shapes import Print, _ribbon
from garden_shapes import tidy
from house_shapes import curve, path
from surge_shapes import mix
from texture_kit import overlap

Point = tuple[float, float]
Line = list[Point]
Box = tuple[float, float, float, float]
PI, cos, sin = math.pi, math.cos, math.sin

NIGHT, CREAM, FOG = "#0C1517", "#FFF1DC", "#D9E3DD"
RED, YELLOW, MINT, WARM = "#FF4B3A", "#FFBE3D", "#6FE0BE", "#FFE7C8"  # the only four gases
EDGES = {RED: "#D1392D", YELLOW: "#C8932E", MINT: "#53B197", WARM: "#CCB596"}
GLASS, GLASS_IN, SHEEN = "#5C7073", "#26363A", "#A9BCBB"  # no current, at night
CLEAR, CLEAR_IN = "#C2D2D1", "#5B7378"  # the same where the grey part has to be read
DAWN, DAY_GLASS, DAY_IN, DAY_INK = "#DDE3E0", "#66767A", "#F6F8F4", "#1C2A2D"
SOCKET, METAL, CABLE, CABLE_LIGHT, IRON = "#10191B", "#9DADAB", "#04080A", "#33454A", "#1A2528"
STREET = "#0A1315"
GLOW = ((64, 0.026), (50, 0.036), (38, 0.050), (28, 0.068), (19, 0.105))  # how wide, how strong


class NeonError(ValueError):
    """The sign cannot be bent like this; the message says what to change."""


# ---------------------------------------------------------------- lines


def length(line: Sequence[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def cut(line: Sequence[Point], start: float, stop: float) -> Line:
    """The part of a line between two distances along it, exact at both ends."""
    out: Line = []
    run = 0.0
    for a, b in zip(line, line[1:]):
        step = math.dist(a, b)
        if step < 1e-9:
            continue
        at = lambda v: (a[0] + (b[0] - a[0]) * v / step, a[1] + (b[1] - a[1]) * v / step)  # noqa: B023, E731
        if run + step >= start and run <= stop:
            if not out:
                out.append(at(max(0.0, start - run)))
            out.append(at(min(step, stop - run)))
        run += step
    return out


def along(line: Sequence[Point], distance: float) -> tuple[Point, float]:
    """The point this far along a line, and which way the line runs there."""
    piece = cut(line, max(0.0, distance - 0.5), distance + 0.5)
    (a, b), (c, d) = piece[0], piece[-1]
    return ((a + c) / 2, (b + d) / 2), math.atan2(d - b, c - a)


def bend(points: Sequence[Sequence[float]], r: float, steps: int = 6) -> Line:
    """Glass cannot be folded, only bent: every corner becomes round. A point may bring its own radius as a third number."""
    out: Line = [(points[0][0], points[0][1])]
    for a, b, c in zip(points, points[1:], points[2:]):
        before, after = math.dist(a[:2], b[:2]), math.dist(b[:2], c[:2])
        k = min(b[2] if len(b) > 2 else r, before / 2, after / 2)
        p = (b[0] + (a[0] - b[0]) * k / before, b[1] + (a[1] - b[1]) * k / before)
        q = (b[0] + (c[0] - b[0]) * k / after, b[1] + (c[1] - b[1]) * k / after)
        out += [((1 - t) ** 2 * p[0] + 2 * t * (1 - t) * b[0] + t * t * q[0], (1 - t) ** 2 * p[1] + 2 * t * (1 - t) * b[1] + t * t * q[1]) for t in (i / steps for i in range(steps + 1))]
    return [*out, (points[-1][0], points[-1][1])]


def arc(x: float, y: float, a: float, b: float, start: float, stop: float, steps: int = 32) -> Line:
    return [(x + a * cos(start + (stop - start) * i / steps), y + b * sin(start + (stop - start) * i / steps)) for i in range(steps + 1)]


def _oval(x: float, y: float, a: float, b: float | None = None, sides: int = 20) -> Line:
    return arc(x, y, a, b or a, 0, 2 * PI, sides)[:-1]


def _rect(x: float, y: float, w: float, h: float) -> Line:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _thin(line: Line, slack: float) -> Line:
    """Fewer points; none moves by more than ``slack``."""
    if len(line) < 3:
        return line
    (a, b), (c, d) = line[0], line[-1]
    long = math.hypot(c - a, d - b)
    far = [abs((c - a) * (y - b) - (d - b) * (x - a)) / long if long > 1e-9 else math.hypot(x - a, y - b) for x, y in line]
    i = max(range(len(line)), key=far.__getitem__)
    return _thin(line[: i + 1], slack)[:-1] + _thin(line[i:], slack) if far[i] > slack else [line[0], line[-1]]


def strips(line: Sequence[Point], width: float, *, round_ends: bool = True, slack: float = 0.15) -> list[Line]:
    """A line made as thick as a tube, as a few pieces that all turn the same way, so together they cover like one.

    Where the line bends harder than the tube is wide a strip would fold over itself: it is cut there and a disc closes the gap.
    """
    h = width / 2
    line = [p for i, p in enumerate(line) if not i or math.dist(p, line[i - 1]) > 1e-6]
    if len(line) < 2:
        raise NeonError("一根灯管至少要有两个点")
    if len(line) > 3:  # a closed line has the same point at both ends, so it is thinned in halves
        half = len(line) // 2
        line = _thin(line[: half + 1], slack)[:-1] + _thin(line[half:], slack)
    n, sides = len(line) - 1, max(6 if h < 9 else 8, min(16, int(h * 0.3) + 6))
    way = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(line, line[1:])]
    long = [math.dist(a, b) for a, b in zip(line, line[1:])]
    turn = [0.0, *((way[i] - way[i - 1] + PI) % (2 * PI) - PI for i in range(1, n)), 0.0]
    inside = [h * math.tan(min(1.5, abs(v) / 2)) for v in turn]
    apart = [abs(v) > 0.8 for v in turn]
    for i in range(n):
        if inside[i] * (not apart[i]) + inside[i + 1] * (not apart[i + 1]) > long[i] * 0.98:
            apart[i if inside[i] > inside[i + 1] else i + 1] = True
        if inside[i] * (not apart[i]) + inside[i + 1] * (not apart[i + 1]) > long[i] * 0.98:
            apart[i] = apart[i + 1] = True
    apart[0] = apart[n] = True
    out, first = [], 0
    for last in range(1, n + 1):
        if not apart[last]:
            continue
        left, right = [], []
        for i in range(first, last + 1):
            t = way[first] if i == first else way[last - 1] if i == last else way[i - 1] + turn[i] / 2
            k = h if i in (first, last) else h / cos(turn[i] / 2)
            left.append((line[i][0] - k * sin(t), line[i][1] + k * cos(t)))
            right.append((line[i][0] + k * sin(t), line[i][1] - k * cos(t)))
        out.append(right + left[::-1])
        first = last
        if last < n:
            out.append(_oval(*line[last], h, sides=sides))
    return out + [_oval(*line[0], h, sides=sides + 4), _oval(*line[-1], h, sides=sides + 4)] if round_ends else out


# ---------------------------------------------------------------- a sign


class Lit(Print):
    """Flat shapes and, between them, glows: pale see-through outlines."""

    def __init__(self) -> None:
        super().__init__()
        self.veils: dict[int, tuple[str, float, list[Line]]] = {}

    def veil(self, shapes: list[Line], color: str, strength: float) -> None:
        self.veils[len(self.layers)] = (color, strength, shapes)
        self.layers.append((color, shapes))
        self.layers.append((NIGHT, []))  # the next shape starts a layer of its own

    def paths(self) -> list[str]:
        out = []
        for i, (color, shapes) in enumerate(self.layers):
            if i in self.veils:
                d = "".join("M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in q) + "Z" for q in shapes)
                out.append(f'<path d="{d}" fill="{color}" fill-opacity="{self.veils[i][1]:g}"/>')
            elif shapes:
                out.append(f'<path d="{"".join(path(q) for q in shapes)}" fill="{color}"/>')
        return out


@dataclass
class Sign:
    """Tubes, clips, joints and wires, put on the wall in the right order by ``hang``."""

    glow: float = 1.0
    day: bool = False
    cord: tuple[float, str, str] = (3.6, CABLE, CABLE_LIGHT)  # how thick, its colour, the light on it
    tubes: list[tuple[Line, str, float]] = field(default_factory=list)  # with current
    grey: list[tuple[Line, float]] = field(default_factory=list)  # without
    _parts: list[tuple] = field(default_factory=list)
    _wires: list[Line] = field(default_factory=list)

    def lit(self, line: Sequence[Point], color: str, width: float = 9) -> None:
        if color not in EDGES:
            raise NeonError("灯管只有红、黄、青、暖白四种颜色")
        if self.day:
            self.dark(line, width)
            return
        self.tubes.append((list(line), color, width))
        self._parts.append(("lit", list(line), width, color))

    def dim(self, line: Sequence[Point], color: str, width: float = 5) -> None:
        """A thin tube that steps back: no glow, for detail that is not the number."""
        self._parts.append(("dark" if self.day else "dim", list(line), width, None if self.day else color))

    def dark(self, line: Sequence[Point], width: float = 9, *, clear: bool = False) -> None:
        self.grey.append((list(line), width))
        self._parts.append(("dark", list(line), width, "clear" if clear else None))

    def clip(self, line: Sequence[Point], distance: float, width: float = 9) -> None:
        self._parts.append(("clip", along(line, distance), width, None))

    def end(self, line: Sequence[Point], *, head: bool = False, width: float = 9, reach: float = 13, wire: Sequence[Point] = ()) -> None:
        """The end of a tube: painted black, a metal cap, a rubber sleeve; the wire comes out of the sleeve."""
        (a, b), (x, y) = (line[1], line[0]) if head else (line[-2], line[-1])
        t = math.atan2(y - b, x - a)
        self._parts.append(("end", ((x, y), t), width, reach))
        if wire:
            out = (x + (reach + 9) * cos(t), y + (reach + 9) * sin(t))
            self.wire([out, (out[0] + 12 * cos(t), out[1] + 12 * sin(t)), *wire])

    def joint(self, x: float, y: float, turn: float = 0.0, width: float = 10, *, slim: bool = False) -> None:
        """Where two tubes meet: ``slim`` is a single ring, exactly on the point."""
        self._parts.append(("ring" if slim else "joint", ((x, y), turn), width, None))

    def wire(self, points: Sequence[Point]) -> None:
        self._wires.append(curve(points, 8, False) if len(points) > 2 else list(points))

    # ------------------------------------------------------------ drawing

    def hang(self, paper: Lit) -> None:
        for color in dict.fromkeys(c for _, c, _ in self.tubes):
            for wide, strong in GLOW:
                wide *= self.glow
                shapes = [q for line, c, _ in self.tubes if c == color for q in strips(line, wide, slack=max(0.8, wide * 0.035))]
                paper.veil(shapes, color, strong)
        front = Print()
        for line in self._wires:
            for q in strips(line, self.cord[0], slack=0.3):
                front.fill(q, "#5F6E6E" if self.day else self.cord[1])
        for line in self._wires if not self.day else ():
            for q in strips([(x - self.cord[0] * 0.22, y - self.cord[0] * 0.28) for x, y in line], self.cord[0] * 0.28, round_ends=False, slack=0.3):
                front.fill(q, self.cord[2])
        for part in self._parts:
            self._draw(front, *part)
        tidy(front)
        paper.layers += front.layers

    def _draw(self, paper: Print, kind: str, what, wide: float, extra) -> None:
        def tube(line: Sequence[Point], width: float, color: str, *, ends: bool = True) -> None:
            for q in strips(line, width, round_ends=ends, slack=0.15 if width > 6 else 0.28):
                paper.fill(q, color)

        if kind == "lit":
            for k, color in ((1, EDGES[extra]), (0.76, extra), (0.36, mix(extra, "#FFFFFF", 0.82))):
                tube(what, wide * k, color)
        elif kind == "dim":
            tube(what, wide, mix(extra, "#1A1210", 0.42))
            tube(what, wide * 0.45, mix(extra, "#1A1210", 0.12))
        elif kind == "dark":
            rim, body, light = (DAY_GLASS, DAY_IN, "#FFFFFF") if self.day else (CLEAR, CLEAR_IN, SHEEN) if extra else (GLASS, GLASS_IN, SHEEN)
            tube(what, wide, rim)
            tube(what, wide - 2.6, body)
            if not self.day:
                tube([(x - wide * 0.17, y - wide * 0.17) for x, y in what], 1.5, light)
        else:
            (x, y), t = what
            at = lambda u, v: (x + u * cos(t) - v * sin(t), y + u * sin(t) + v * cos(t))  # noqa: E731
            block = lambda a, b, h, color: paper.fill([at(a, -h / 2), at(b, -h / 2), at(b, h / 2), at(a, h / 2)], color)  # noqa: E731
            if kind == "clip":
                h = wide + 14
                block(-3.4, 3.4, h, "#1B282B" if not self.day else "#6F7C7C")
                block(-2.4, 2.4, h - 2, "#87999A" if not self.day else "#AAB6B4")
            elif kind == "ring":
                block(-4, 4, wide + 5, "#A3B3B1")
                block(-2.4, 2.4, wide + 2, "#182326")
            elif kind == "joint":
                block(-9, 9, wide + 3, "#182326")
                for a in (-10, 7):
                    block(a, a + 3, wide + 5, "#A3B3B1")
            else:
                block(0, extra, wide - 0.6, "#2B393C")
                block(0, extra, wide - 3.4, "#0E1719")
                block(extra - 4, extra + 1, wide + 2, METAL)
                block(extra + 1, extra + 10, wide + 1, SOCKET)


# ---------------------------------------------------------------- walls and streets


def _linear(color: str) -> list[float]:
    return [(int(color[i : i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]


def wall(paper: Print, sign: Sign, box: Box = (0, 0, 1280, 720), *, kind: str = "brick", gain: float = 0.19, seed: int = 3) -> None:
    """Bricks or tiles, each as bright as the tubes near it make it. By day they are simply pale."""
    if kind not in ("brick", "tile"):
        raise NeonError("墙只有 brick 砖和 tile 瓷砖两种")
    q, (x0, y0, w, h) = random.Random(seed), box
    wide, high, gap, own = (66, 22, 2.4, (0.50, 0.33, 0.28)) if kind == "brick" else (32, 32, 1.8, (0.42, 0.42, 0.40))
    spots = [(*p, *_linear(c)) for line, c, _ in sign.tubes for p in (along(line, d)[0] for d in range(3, max(4, int(length(line))), 6))]
    lamps = np.array(spots or [(0, 0, 0, 0, 0)], float)
    out: dict[str, list[Line]] = {}
    for row in range(int(h / high) + 1):
        for column in range(-1, int(w / wide) + 2):
            x, y = x0 + column * wide + (wide / 2 if row % 2 and kind == "brick" else 0), y0 + row * high
            piece = overlap(_rect(x + gap / 2, y + gap / 2, wide - gap, high - gap), _rect(*box))
            if len(piece) < 3:
                continue
            k = q.uniform(0.86, 1.12)
            if sign.day:
                color = ("#CDD5D1", "#C3CCC8", "#BAC4C0")[min(2, int((k - 0.86) / 0.087))]
            else:
                near = (lamps[:, 0] - x - wide / 2) ** 2 + (lamps[:, 1] - y - high / 2) ** 2
                light = np.maximum(0, ((44 * 44 * 6 / (near + 44 * 44) ** 1.5)[:, None] * lamps[:, 2:]).sum(0) * gain - 0.022)
                tone = 1 - np.exp(-(light * own + (0.0062, 0.0105, 0.0122)) * k)
                red, green, blue = (min(255, round(v ** (1 / 2.2) * 255 / 9) * 9) for v in tone)
                blue = min(blue, green) if red > green else blue  # rounding must not turn a dim red brick purple
                color = ("#141E20", "#172224")[k > 0.99] if light.sum() < 0.006 else f"#{red:02X}{green:02X}{blue:02X}"
            out.setdefault(color, []).append(piece)
    for color, pieces in sorted(out.items()):
        paper.layers.append((color, pieces))


def street(paper: Print, sign: Sign, foot: float, *, press: float = 0.30, seed: int = 5) -> None:
    """The wet ground in front of the wall. Every streak lies straight below the piece of tube it comes from."""
    if sign.day:
        paper.rect(0, foot, 1280, 720 - foot, "#B4BFBC")
        paper.rect(0, foot - 7, 1280, 7, "#9BA8A5")
        return
    paper.rect(0, foot, 1280, 720 - foot, STREET)
    paper.rect(0, foot - 7, 1280, 7, "#1D2A2C")
    paper.rect(0, foot - 7, 1280, 1.6, "#3C4C4D")
    q, cells = random.Random(seed), {}
    for line, color, _ in sign.tubes:
        for x, y in (along(line, d)[0] for d in range(3, max(4, int(length(line))), 6)):
            low = foot + 4 + (foot - y) * press
            if low < 718:
                cells.setdefault((int(low / 3.4), int(x / 15), color), []).append(x)
    out: dict[tuple[str, int], list[Line]] = {}
    for (row, _, color), xs in sorted(cells.items()):
        y, depth = row * 3.4 + 1.7 + q.uniform(-1, 1), (row * 3.4 - foot) / (720 - foot)
        if q.random() < 0.05 + 0.22 * depth:
            continue
        x, half = sum(xs) / len(xs) + q.gauss(0, 1.5 + 9 * depth), q.uniform(10, 19) * (1 + 1.5 * depth)
        out.setdefault((color, max(0, min(3, int((1 - depth) * 2.6 + q.random() * 1.4)))), []).append(_oval(x, y, half, q.uniform(0.9, 1.7), 8))
    for (color, k), shapes in sorted(out.items()):
        paper.layers.append((mix(STREET, color, (0.26, 0.42, 0.62, 0.86)[k]), shapes))


def rail(paper: Print, x0: float, x1: float, y: float, day: bool = False) -> None:
    """The iron bar the clips are screwed to."""
    body, light, low = ("#8E9B99", "#B9C4C1", "#76827F") if day else (IRON, "#46585B", "#070C0E")
    paper.rect(x0, y, x1 - x0, 11, body)
    paper.rect(x0, y, x1 - x0, 2, light)
    paper.rect(x0, y + 9, x1 - x0, 2, low)


def transformer(paper: Print, x: float, y: float, w: float = 46, h: float = 96, *, on: bool = True, day: bool = False) -> None:
    body, light, dark = ("#93A09D", "#BAC5C2", "#6F7B79") if day else ("#223033", "#52676A", "#0B1214")
    paper.rect(x, y, w, h, body)
    paper.rect(x, y, w, 4, light)
    for i in range(5):
        paper.rect(x + 9, y + h * 0.42 + i * 8, w - 23, 3, dark)
    paper.rect(x + 8, y + 12, w * 0.42, 12, "#8E8A6C")
    paper.rect(x + 13 + w * 0.42, y + 14, 6, 8, RED if on else dark)


def cat(paper: Print, x: float, y: float, size: float = 1.0, *, asleep: bool = False, light: str = "#E8705A", coat: str = "#0A0F11") -> None:
    """A plastic stool with a cat on it, seen from behind; (x, y) is between the feet of the stool."""
    m = lambda line, dx=0.0, dy=0.0: [(x + (a + dx) * size, y + (b - 84 + dy) * size) for a, b in line]  # noqa: E731
    for leg in ([(-15, 6), (-9, 6), (-15, 74), (-21, 74)], [(9, 6), (15, 6), (21, 74), (15, 74)]):
        paper.fill(m(leg), "#43171A" if light != DAWN else "#8A3B36")
    red, shine = ("#7E2A2A", "#D9634F") if light != DAWN else ("#B4493F", "#CF6A5D")
    for part in ([(-31, 6), (-23, 6), (-34, 84), (-42, 84)], [(23, 6), (31, 6), (42, 84), (34, 84)], [(-35, 46), (35, 46), (36, 53), (-36, 53)], [(-36, 0), (36, 0), (39, 12), (-39, 12)]):
        paper.fill(m(part), red)
    paper.fill(m([(-36, 0), (36, 0), (36.6, 3), (-36.6, 3)]), shine)
    if asleep:  # curled up, chin on its paws, tail around
        body = curve([(-44, 1), (-46, -14), (-34, -30), (-8, -38), (18, -32), (32, -14), (34, 1)], 8)
        head = curve([(-52, 0), (-56, -14), (-46, -25), (-32, -25), (-22, -14), (-24, 0)], 7)
        ears = [[(-54, -16), (-54, -33), (-43, -25)], [(-35, -25), (-25, -33), (-24, -16)]]
        shapes = [body, head, *ears, _ribbon(curve([(30, -6), (44, 0), (42, 14), (36, 26)], 8, False), lambda u: 9 - 3 * u)]
    else:
        body = curve([(-25, 2), (-31, -20), (-24, -46), (-12, -64), (12, -64), (24, -46), (31, -20), (25, 2)], 7)
        ears = [[(-19, -78), (-18, -104), (-4, -89)], [(19, -78), (18, -104), (4, -89)]]
        shapes = [body, _oval(0, -74, 20, 17, 32), *ears, _ribbon(curve([(20, -4), (40, 2), (46, 26), (37, 44), (44, 58)], 8, False), lambda u: 9 - 3 * u)]
    if light != DAWN:
        for q in shapes:
            paper.fill(m(q, 2.6, -1), light)
    for q in shapes:
        paper.fill(m(q), coat)


# ---------------------------------------------------------------- what a tube can be bent into


def _mirror(half: Line, middle: float) -> Line:
    return half + [(2 * middle - x, y) for x, y in half[::-1]][1:]


def _bulb() -> Line:
    screw = bend([(0, 0), (34, 0, 6), (34, -10, 4), (28, -15, 4), (34, -20, 4), (28, -25, 4), (34, -30, 5), (34, -34)], 5)
    glass = curve([(34, -34), (20, -60), (4, -90), (12, -126), (50, -144), (88, -126), (96, -90), (80, -60), (66, -34)], 8, False)
    return screw + glass[1:] + [(100 - x, y) for x, y in screw[::-1]][1:]


def _pot() -> Line:
    foot = bend([(0, 0), (78, 0, 6), (78, -15, 6), (66, -18, 6)], 6) + curve([(62, -19), (34, -34), (20, -62), (18, -84)], 7, False)
    ear = bend([(18, -88), (-6, -88, 10), (-6, -112, 10), (16, -112, 6), (16, -128, 6), (28, -128, 6)], 7)
    lid = curve([(32, -130), (52, -158), (90, -174), (112, -177)], 7, False) + bend([(114, -178), (118, -184, 6), (106, -194, 8), (108, -210, 10), (126, -212)], 7)
    return _mirror(foot + ear + lid, 126)


def _skewers(count: int = 3) -> Line:
    out: list[Sequence[float]] = [(0, 0)]
    for i in range(count):
        x, y, side = 30 + i * 84, -54.0, [(24 + i * 84, 0, 8)]
        for high, wide in ((40, 25), (26, 21), (40, 25)):
            side += [(x - 6, y, 4), (x - wide, y, 10), (x - wide, y - high, 10), (x - 6, y - high, 4)]
            y -= high + 13
        out += [*side, (x - 5, y - 18, 6), (x + 5, y - 18, 6), *((2 * x - a, b, r) for a, b, r in side[::-1])]
    return bend([*out, (60 + 84 * (count - 1), 0)], 8)


def _bowl() -> Line:
    foot = bend([(0, 0), (74, 0, 6), (74, -18, 6), (66, -22, 6)], 6) + curve([(62, -24), (26, -52), (4, -92), (0, -118)], 7, False)
    rim = bend([(0, -122), (0, -130, 6), (24, -130, 8)], 6)
    noodles = curve([(30, -134), (44, -158), (66, -162), (84, -142)], 6, False) + curve([(88, -142), (104, -170), (130, -172), (148, -150)], 6, False)
    sticks = bend([(152, -150), (262, -246, 7), (272, -233, 7), (188, -134, 8), (236, -130, 6), (236, -122)], 6)
    return foot + rim + noodles + sticks + curve([(236, -118), (232, -92), (210, -52), (174, -24)], 7, False) + bend([(170, -22), (162, -18, 6), (162, 0, 6), (236, 0)], 6)


def _cat() -> Line:
    back = curve([(0, 0), (2, -26), (20, -58), (52, -80), (90, -84), (118, -74)], 8, False)
    ears = bend([(123, -73), (126, -104, 5), (143, -93, 10), (160, -93, 10), (177, -104, 5), (180, -76)], 7)
    return back + ears + curve([(181, -72), (182, -54), (170, -42), (160, -38), (162, -22), (176, -10), (178, 0)], 7, False)


def _cup() -> Line:
    side = bend([(0, 0), (30, 0, 6), (14, -104, 5), (6, -104, 5), (6, -118, 5), (52, -118, 6)], 6)
    straw = bend([(52, -118), (66, -176, 8), (100, -188, 5), (103, -178, 5), (78, -168, 8), (66, -118, 6)], 6)
    return side + straw[1:] + bend([(66, -118), (114, -118, 5), (114, -104, 5), (106, -104, 5), (90, 0, 6), (120, 0)], 6)


def _hill() -> Line:
    return bend([(0, 0), (30, 0, 14), (30, -110, 40), (110, -110, 40), (110, 0, 14), (140, 0)], 14)


SHAPES = {"bulb": _bulb, "pot": _pot, "skewers": _skewers, "bowl": _bowl, "cat": _cat, "cup": _cup, "hill": _hill}


def fish() -> Line:
    """One closed tube from the root of the tail: back, mouth, belly, then around the tail. About 2 wide and 1 high."""
    body = curve([(0.62, 0), (0.40, -0.26), (0, -0.42), (-0.48, -0.36), (-0.82, -0.14), (-0.94, 0), (-0.82, 0.14), (-0.48, 0.36), (0, 0.42), (0.40, 0.26), (0.62, 0)], 8, False)
    return [*body[:-1], *bend([(0.62, 0), (0.98, -0.36, 0.05), (0.88, 0, 0.05), (0.98, 0.36, 0.05), (0.62, 0)], 0.05, 4)]


def shape(name: str) -> Line:
    if name not in SHAPES:
        raise NeonError(f"灯管弯不出 {name}；可用：{'、'.join(SHAPES)}")
    return SHAPES[name]()


# ---------------------------------------------------------------- measured signs


def gauge(sign: Sign, start: Point, stop: Point, value: float, cap: float, color: str, width: float = 14) -> Point:
    """A straight tube from 0 to ``cap``: lit up to ``value``, grey from there. Gives where the light ends."""
    if cap <= 0 or not 0 <= value <= cap:
        raise NeonError("亮的长度要在 0 和整根灯管之间")
    whole = math.dist(start, stop)
    line, u = [start, stop], whole * value / cap
    spot = (start[0] + (stop[0] - start[0]) * value / cap, start[1] + (stop[1] - start[1]) * value / cap)
    if u > 0.5:
        sign.lit(cut(line, 0, u), color, width)
    if whole - u > width / 2 + 0.5:  # its round end is hidden under the ring
        sign.dark(cut(line, u + (width / 2 if u > 0.5 else 0), whole), width, clear=True)
        if u > 0.5:
            sign.joint(*spot, math.atan2(stop[1] - start[1], stop[0] - start[0]), width, slim=True)
    return spot


STUB, SEAM = 30.0, 7.0  # straight glass on both sides of a shape; what a joint hides on each side


def nightline(sign: Sign, spells: Sequence[tuple[float, str, str | None]], x: float, y: float, wide: float, high: float, width: float = 10) -> tuple[float, list[float]]:
    """One tube along ``y``, one stretch per spell (how long, shape, colour or None for no current).

    Equal lengths of glass are equal times; every shape is as large as its spell makes it. Gives how much glass one
    unit of time takes, and where each stretch begins, with the end of the last one.
    """
    if not 2 <= len(spells) <= 6 or min(s[0] for s in spells) <= 0:
        raise NeonError("要 2–6 段时间，每段都要大于 0")
    lines = [shape(name) for _, name, _ in spells]
    longs = [length(q) for q in lines]
    size = lambda k, i: (k * spells[i][0] - 2 * STUB) / longs[i]  # noqa: E731
    span = lambda k: sum((q[-1][0] - q[0][0]) * size(k, i) + 2 * STUB for i, q in enumerate(lines))  # noqa: E731
    tall = lambda k: max(-min(p[1] for p in q) * size(k, i) for i, q in enumerate(lines))  # noqa: E731
    low, top = 0.0, 1e7
    for _ in range(80):
        k = (low + top) / 2
        low, top = (k, top) if span(k) <= wide and tall(k) <= high else (low, k)
    if min(size(low, i) for i in range(len(spells))) < 0.24:
        raise NeonError("最短的一段太短，弯不出形；合并掉太短的，或者把图放宽")
    starts = [x + (wide - span(low)) / 2]
    for i, (time, _, color) in enumerate(spells):
        s, left = size(low, i), starts[-1]
        line = [(left, y), *((left + STUB + a * s, y + b * s) for a, b in lines[i])]
        line.append((line[-1][0] + STUB, y))
        glass = cut(line, SEAM, length(line) - SEAM)
        if color:
            sign.lit(glass, color, width)
        else:
            sign.dark(glass, width)
        sign.clip(line, 22, width)
        sign.clip(line, length(line) - 22, width)
        starts.append(line[-1][0])
    for at in starts[1:-1]:
        sign.joint(at, y, 0, width)
    return low, starts


def icons() -> dict[str, Line]:
    """Small signs, each one closed or open line in a square from -1 to 1."""
    noodles = curve([(-0.62, -0.10), (-0.44, -0.42), (-0.22, -0.16), (0, -0.52), (0.22, -0.16), (0.44, -0.42), (0.62, -0.10)], 5, False)
    bowl = [*arc(0, 0, 0.90, 0.78, 0.04, PI * 0.36, 7), (0.30, 0.90), (-0.30, 0.90), *arc(0, 0, 0.90, 0.78, PI * 0.64, PI - 0.04, 7), (-0.90, -0.08), *noodles, (0.90, -0.08), (0.90, 0.03)]
    star = [(0.92 * k * sin(PI * i / 5), -0.92 * k * cos(PI * i / 5) + 0.06) for i, k in ((i, 1 if i % 2 == 0 else 0.45) for i in range(11))]
    moon = arc(0.05, 0, 0.84, 0.84, PI * 0.30, PI * 1.70, 20) + arc(0.42, 0, 0.72, 0.68, PI * 1.62, PI * 0.38, 16)
    mug = bend([(0.36, -0.34), (0.90, -0.34, 0.26), (0.90, 0.40, 0.26), (0.36, 0.40), (0.36, 0.86, 0.16), (-0.70, 0.86, 0.16), (-0.70, -0.60, 0.05), (-0.62, -0.92, 0.2), (-0.17, -0.72, 0.1), (0.28, -0.92, 0.2), (0.36, -0.60, 0.05), (0.36, 0.40)], 0.1, 4)
    pop = bend([(-0.13, 0.50), (-0.52, 0.50, 0.1), (-0.52, -0.94, 0.5), (0.52, -0.94, 0.5), (0.52, 0.50, 0.1), (0.13, 0.50), (0.13, 0.96, 0.12), (-0.13, 0.96, 0.12), (-0.13, 0.44)], 0.1, 5)
    return {"bowl": bowl, "fish": [(x, y * 1.1) for x, y in fish()], "mug": mug, "star": star, "moon": moon, "pop": pop}


def signs(sign: Sign, count: int, done: int, box: Box, columns: int, width: float = 5) -> list[Point]:
    """One small sign is one; the last ``count - done`` have no current. Gives their middles."""
    x, y, w, h = box
    rows = math.ceil(count / columns)
    cell = min(w / columns, h / rows)
    if not 0 <= done <= count or cell < 24:
        raise NeonError("招牌太小或块数不对；一块至少 24px，亮的不能比总数多")
    small, colors = list(icons().values()), (RED, MINT, YELLOW, WARM)
    left, top, r = x + (w - cell * columns) / 2, y + (h - cell * rows) / 2, cell * 0.39
    spots = [(left + cell * (i % columns + 0.5), top + cell * (i // columns + 0.5)) for i in range(count)]
    for i, (a, b) in enumerate(spots):
        line = [(a + r * u, b + r * v) for u, v in small[(i % columns + 2 * (i // columns)) % len(small)]]
        if i < done:
            sign.lit(line, colors[(i % columns + i // columns * 3) % 4 if i % 5 else 0], width)
        else:
            sign.dark(line, width)
    return spots


# ---------------------------------------------------------------- the noodle bar


def noodle_sign(sign: Sign, x: float, y: float, size: float = 1.0, *, share: float | None = None, wide: float = 634, high: float = 520) -> list[Line]:
    """A bowl of noodles held up by chopsticks, (x, y) in the middle of the bowl's rim. With ``share`` it hangs in a
    frame of four tubes of one length; one tube is a quarter. Gives the four."""
    at = lambda line: [(x + a * size, y + b * size) for a, b in line]  # noqa: E731
    k = lambda v: v * size  # noqa: E731
    frame: list[Line] = []
    if share is not None:
        if share not in (0, 0.25, 0.5, 0.75, 1):
            raise NeonError("外框是四根一样长的灯管，亮的份额只能是 0、1/4、1/2、3/4 或 1")
        a, b, r, top = wide / 2, high / 2, 46, -46
        mid = lambda line: [(u + 3, v + top) for u, v in line]  # noqa: E731
        ring = mid([(0, -b), *arc(a - r, r - b, r, r, -PI / 2, 0, 10), (a, 0), *arc(a - r, b - r, r, r, 0, PI / 2, 10), (0, b), *arc(r - a, b - r, r, r, PI / 2, PI, 10), (-a, 0), *arc(r - a, r - b, r, r, PI, PI * 1.5, 10), (0, -b)])
        whole = length(ring)
        for i in range(4):
            line = at(cut(ring, whole * i / 4 + 26, whole * (i + 1) / 4 - 26))
            frame.append(line)
            if i < round(share * 4):
                sign.lit(line, RED, k(10))
            else:
                sign.dark(line, k(10))
            for head in (True, False):
                sign.end(line, head=head, width=k(10), reach=k(13))
            for u in (0.14, 0.5, 0.86):
                sign.clip(line, length(line) * u, k(10))
    row = lambda a, b, step=1: arc(-6, 22, a, b, PI + 0.20, 2 * PI - 0.20, 44)[::step]  # noqa: E731
    nest = [*row(196, 74), *row(172, 56, -1), *row(148, 38)]
    sign.lit(at(curve([*nest[::4], nest[-1], (152, 26)], 4, False)), YELLOW, k(8))
    ex, ey = -112, -50
    sign.lit(at(curve([(ex - 50, ey + 26), (ex - 46, ey - 4), (ex - 22, ey - 30), (ex + 12, ey - 32), (ex + 42, ey - 12), (ex + 52, ey + 20)], 8, False)), WARM, k(8))
    sign.lit(at(arc(ex + 2, ey + 6, 19, 16, PI * 0.75, PI * 2.6, 22)), YELLOW, k(6))
    stick = lambda u: -196 - (u - 30) * 0.36  # noqa: E731
    lip = lambda u: 40 * math.sqrt(1 - (u / 230) ** 2) - 5  # noqa: E731
    for i in (0, 1):
        a, b = 38 + i * 62, 69 + i * 62
        ya, yb, m = stick(a) - 4, stick(b) - 4, 53.5 + i * 62
        side = lambda u, top, way: [(u + 6 * sin(j / 7 * 2 * PI) * way, lip(u) + (top + 30 - lip(u)) * j / 7) for j in range(8)]  # noqa: E731
        sign.lit(at(curve([*side(a, ya, 1)[:-1], (a, ya + 26), (a + 3, ya + 4), (m - 2, ya - 10), (b - 3, yb + 2), (b, yb + 26), *side(b, yb, 1)[-2::-1]], 6, False)), YELLOW, k(8))
    sign.lit(at(arc(0, 0, 230, 40, PI - 0.03, 0.03, 44)), RED, k(11))
    half = curve([(-234, 16), (-224, 66), (-190, 118), (-140, 152), (-88, 167), (-40, 169)], 9, False)
    sign.lit(at(_mirror(half, 0)), RED, k(11))
    base = at([(-76, 190), (76, 190)])
    sign.lit(base, RED, k(11))
    for head in (True, False):
        sign.end(base, head=head, width=k(10), reach=k(9))
    for i in range(6):
        u = (i - 2.5) / 2.5
        a, b = u * 138, 92 - u * u * 15
        sign.lit(at(bend([(a - 18, b + 17), (a - 18, b - 17), (a + 18, b - 17), (a + 18, b + 9), (a - 4, b + 9), (a - 4, b - 4), (a + 7, b - 4)], 5, 4)), YELLOW, k(5.5))
    for drop, start, stop in ((2, 8, 364), (-28, 2, 338)):
        line = at([(start, stick(start) + drop), (stop, stick(stop) + drop)])
        sign.lit(line, MINT, k(10))
        for head in (True, False):
            sign.end(line, head=head, width=k(10), reach=k(9))
        sign.clip(line, length(line) * 0.62, k(10))
    for u, high_, foot in ((-232, 118, -84), (-182, 150, -102), (-132, 118, -116)):
        sign.lit(at([(u + 13 * sin(j / 24 * 2 * PI), foot - high_ * j / 24) for j in range(25)]), MINT, k(7))
    return frame


# ---------------------------------------------------------------- close up


def closeup(paper: Lit, line: Sequence[Point], width: float, color: str = RED) -> None:
    """A tube seen from very near; the page may cut it off."""
    for i in range(14):
        k = 1 + 3.4 * ((14 - i) / 14) ** 1.6
        paper.veil(strips(line, width * k, slack=2), color, 0.022 + 0.0022 * i)
    white = lambda v: mix(color, "#FFFFFF", v)  # noqa: E731
    for k, tone in ((1, mix(color, "#2A0B08", 0.45)), (0.93, EDGES[color]), (0.84, color), (0.60, white(0.28)), (0.44, white(0.55)), (0.30, white(0.84))):
        for q in strips(line, width * k, slack=0.4):
            paper.fill(q, tone)


def electrode(paper: Print, x: float, y: float, width: float) -> float:
    """The end of a tube from very near, running to the right from (x, y): black paint, clear glass with the metal
    cup in it, the pinched end, two leads twisted into a cable. Gives where the cable begins."""
    w, block = width, lambda a, b, h, color, up=0.0: paper.rect(x + a, y + up - h / 2, b - a, h, color)
    block(0, 1.15 * w, w, "#070B0C")  # blocked out
    block(0, 1.15 * w, w * 0.10, "#26363A", -w * 0.33)
    glass = [(x + 1.15 * w, y - w / 2), (x + 2.75 * w, y - w / 2), *arc(x + 2.75 * w, y, w * 0.36, w / 2, -PI / 2, PI / 2, 14), (x + 1.15 * w, y + w / 2)]
    paper.fill(glass, "#4E6266")
    paper.fill([(a, y + (b - y) * 0.90) for a, b in glass], "#1D2C30")
    block(1.42 * w, 2.42 * w, w * 0.62, "#7F8F8E")  # the cup
    block(1.42 * w, 2.42 * w, w * 0.16, "#C9D3D0", -w * 0.13)
    block(1.42 * w, 2.42 * w, w * 0.12, "#4C5C5E", w * 0.25)
    block(1.42 * w, 1.50 * w, w * 0.70, "#A9B6B4")
    block(2.42 * w, 3.06 * w, w * 0.07, "#B9C4C1", -w * 0.13)
    block(2.42 * w, 3.06 * w, w * 0.07, "#8E9C9B", w * 0.13)
    block(1.22 * w, 2.70 * w, w * 0.05, "#B7C8C7", -w * 0.37)  # light on the glass
    block(3.02 * w, 3.46 * w, w * 0.44, "#3A4D51")  # pinched flat
    block(3.02 * w, 3.46 * w, w * 0.06, "#8FA3A3", -w * 0.17)
    for s in (1, -1):  # the leads, twisted
        for q in strips([(x + (3.46 + u * 0.9) * w, y + s * w * 0.10 * cos(u * 4 * PI)) for u in (i / 24 for i in range(25))], w * 0.055, slack=0.4):
            paper.fill(q, "#C08A4E" if s > 0 else "#8C6236")
    block(4.30 * w, 5.00 * w, w * 0.40, "#0A1012")
    block(4.30 * w, 5.00 * w, w * 0.07, "#3C5054", -w * 0.11)
    return x + 5.0 * w


def standoff(paper: Print, x: float, y: float, width: float) -> None:
    """The clip that holds a tube off the wall, from very near: a strap over the glass, a screw on each side."""
    w = width
    paper.rect(x - w * 0.19, y - w * 0.86, w * 0.38, w * 1.72, "#0B1214")
    paper.rect(x - w * 0.16, y - w * 0.83, w * 0.32, w * 1.66, "#7D8F90")
    paper.rect(x - w * 0.16, y - w * 0.83, w * 0.07, w * 1.66, "#B9C6C4")
    paper.rect(x + w * 0.10, y - w * 0.83, w * 0.06, w * 1.66, "#4E6062")
    for s in (-1, 1):
        paper.fill(_oval(x, y + s * w * 0.68, w * 0.10), "#2A393C")
        paper.rect(x - w * 0.07, y + s * w * 0.68 - w * 0.015, w * 0.14, w * 0.03, "#93A5A5")
