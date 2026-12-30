"""A house cut open: every room is one thing, and a room is as large as its number.

Everything is flat polygons. ``Scene`` collects them and joins shapes of one colour that nothing lies between, so a
furnished room stays a handful of editable shapes. ``plan`` turns values into rooms whose areas keep the exact ratio.
``SCENES`` holds the furnished corners, drawn once at their natural size and placed at any scale.
"""

from __future__ import annotations

import argparse
import itertools
import math
import random
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree as ET

Point = tuple[float, float]
Box = tuple[float, float, float, float]  # x, y, w, h
PI = math.pi

INK, WALL, LIT, NIGHT, DUSK = "#262633", "#FFF6E3", "#FFD978", "#1F2B4D", "#33426F"
RED, YELLOW, BLUE, GREEN, PINK, NAVY, WOOD, SKIN, BROWN = "#D9573F", "#F0B541", "#5C8FB8", "#5E8C6A", "#EFB7A4", "#33436B", "#8A5A3C", "#E3A77F", "#7A4A2B"
BRICK, SCREEN, WHITE = "#B84532", "#9CC7DC", "#FFFFFF"
GROUNDS = ("#CFE3DE", "#F1D3BD", "#D6DAEA", "#E9E3CB", "#F2C4B3", "#DDE6D2", "#E4D3E0")  # rooms that step back
WARM = (LIT, "#FFE3A0", "#F9C98A", "#FFDFA0")  # rooms with the light on
SLEEP = ("#4A5A8C", "#6474A8", "#8A97C2", "#26345C")
MOST = 60  # rooms in one house


class HouseError(ValueError):
    """The house cannot be built like this; the message says what to change."""


def _n(v: float) -> str:
    return "0" if abs(v) < 0.05 else f"{v:.1f}".rstrip("0").rstrip(".")


def path(points: Sequence[Point]) -> str:
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z"


def area(points: Sequence[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) / 2


def curve(points: Sequence[Point], steps: int = 5, closed: bool = True) -> list[Point]:
    """A soft line through the points (Catmull-Rom), as short straight pieces."""
    m, out = len(points), []
    at = (lambda i: points[i % m]) if closed else (lambda i: points[max(0, min(m - 1, i))])
    for i in range(m if closed else m - 1):
        a, b, c, d = (at(i + j) for j in (-1, 0, 1, 2))
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t * t + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t**3) for z in (0, 1)))
    return out if closed else [*out, points[-1]]


# ---------------------------------------------------------------- one drawing


class Scene:
    """Flat shapes in drawing order; same-coloured neighbours that nothing lies between become one path."""

    def __init__(self) -> None:
        self.shapes: list[tuple[str, list[Point]]] = []
        self.flat: list[tuple[int, int]] = []  # runs of shapes that lie side by side, so none covers another

    @contextmanager
    def side_by_side(self) -> Iterator[None]:
        """What is drawn inside never overlaps, whatever the boxes around it say."""
        first = len(self.shapes)
        yield
        self.flat.append((first, len(self.shapes)))

    def fill(self, points: Sequence[Point], color: str) -> None:
        points = list(points)
        self.shapes.append((color, points if area(points) >= 0 else points[::-1]))

    def rect(self, x: float, y: float, w: float, h: float, color: str, r: float = 0) -> None:
        r = min(r, w / 2, h / 2)
        if r <= 0:
            return self.fill([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color)
        corners = ((x + w - r, y + r, -PI / 2), (x + w - r, y + h - r, 0.0), (x + r, y + h - r, PI / 2), (x + r, y + r, PI))
        self.fill([(cx + r * math.cos(a + PI * i / 12), cy + r * math.sin(a + PI * i / 12)) for cx, cy, a in corners for i in range(7)], color)

    def oval(self, x: float, y: float, a: float, b: float | None = None, color: str = INK, sides: int = 32) -> None:
        self.fill([(x + a * math.cos(2 * PI * i / sides), y + (b or a) * math.sin(2 * PI * i / sides)) for i in range(sides)], color)

    def line(self, points: Sequence[Point], color: str, width: float) -> None:
        for (x, y), (u, v) in zip(points, points[1:]):
            t, r = math.atan2(v - y, u - x), width / 2
            self.fill([(u + r * math.cos(t - PI / 2 + PI * i / 6), v + r * math.sin(t - PI / 2 + PI * i / 6)) for i in range(7)] + [(x + r * math.cos(t + PI / 2 + PI * i / 6), y + r * math.sin(t + PI / 2 + PI * i / 6)) for i in range(7)], color)

    def ring(self, x: float, y: float, r: float, width: float, color: str) -> None:
        circle = lambda q, way: [(x + q * math.cos(way * 2 * PI * i / 36), y + q * math.sin(way * 2 * PI * i / 36)) for i in range(37)]  # noqa: E731
        self.shapes.append((color, circle(r, 1) + circle(r - width, -1)))

    def place(self, other: Scene, x: float, y: float, k: float = 1.0) -> None:
        """Another drawing, scaled, with its origin at ``(x, y)``."""
        self.shapes += [(color, [(x + a * k, y + b * k) for a, b in points]) for color, points in other.shapes]

    def bounds(self) -> Box:
        xs, ys = [p[0] for _, q in self.shapes for p in q], [p[1] for _, q in self.shapes for p in q]
        return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)

    def meet(self, i: int, j: int) -> bool:
        """Whether two shapes whose boxes overlap really lie on each other; asked only to join more of one colour."""
        return True

    def paths(self) -> list[str]:
        def box(points: Sequence[Point]) -> tuple[float, float, float, float]:
            return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)

        def over(a: Sequence[float], b: Sequence[float]) -> bool:
            return a[0] < b[2] - 0.3 and b[0] < a[2] - 0.3 and a[1] < b[3] - 0.3 and b[1] < a[3] - 0.3

        boxes = [box(points) for _, points in self.shapes]
        sheet = {i: n for n, (first, last) in enumerate(self.flat) for i in range(first, last)}
        apart = lambda i, j: i in sheet and sheet[i] == sheet.get(j)  # noqa: E731
        waits = [{j for j in range(i) if self.shapes[j][0] != self.shapes[i][0] and over(boxes[i], boxes[j]) and not apart(i, j) and self.meet(i, j)} for i in range(len(boxes))]
        left, out = set(range(len(boxes))), []
        while left:  # the colour that can place most shapes now; a shape waits for everything it lies on
            ready: dict[str, list[int]] = {}
            for i in sorted(left):
                if not waits[i] & left:
                    ready.setdefault(self.shapes[i][0], []).append(i)
            color = max(ready, key=lambda c: (len(ready[c]), -ready[c][0]))
            out.append(f'<path d="{"".join(path(self.shapes[i][1]) for i in ready[color])}" fill="{color}"/>')
            left -= set(ready[color])
        return out


# ---------------------------------------------------------------- people and things (floor at ``b``)


def person(s: Scene, x: float, b: float, h: float, top: str, leg: str, *, hair: str = INK, skin: str = SKIN, arm: float = 0, sit: bool = False, flip: int = 1, bun: bool = False, stool: bool = False) -> None:
    """Someone ``h`` tall, facing right (``flip`` -1: left). ``arm`` 0 rests, 1 reaches. Skin and hair are the caller's choice."""
    k = h / 100
    at = lambda points: [(x + flip * u * k, b + v * k) for u, v in points]  # noqa: E731
    if stool:
        s.rect(x - 16 * k, b - 22 * k, 32 * k, 5 * k, WOOD, 2)
        s.rect(x - 12 * k, b - 18 * k, 4 * k, 18 * k, WOOD)
        s.rect(x + 8 * k, b - 18 * k, 4 * k, 18 * k, WOOD)
    if sit:
        s.fill(at([(-10, -36), (12, -36), (34, -35), (35, 0), (26, 0), (24, -22), (-10, -20)]), leg)
        s.fill(at([(26, -4), (35, -4), (42, 0), (26, 0)]), INK)
    else:
        s.fill(at([(-12, -46), (12, -46), (14, 0), (4, 0), (0, -36), (-5, 0), (-15, 0)]), leg)
        s.fill(at([(4, -4), (14, -4), (20, 0), (4, 0)]), INK)
        s.fill(at([(-15, -4), (-5, -4), (1, 0), (-15, 0)]), INK)
    if bun:
        s.oval(x - flip * 11 * k, b - 100 * k, 6 * k, None, hair)
    s.rect(x - 3.5 * k, b - 84 * k, 7 * k, 10 * k, skin)
    s.fill(curve(at([(-14, -44), (-14, -66), (-9, -79), (8, -79), (14, -66), (13, -44)])), top)
    s.line(at([(4, -70), (20 + 8 * arm, -56 - 14 * arm), (33 + 4 * arm, -58 - 20 * arm)]), top, 7.5 * k)
    s.oval(x + flip * (34 + 4 * arm) * k, b - (58 + 20.5 * arm) * k, 4.4 * k, None, skin)
    s.oval(x + flip * k, b - 91 * k, 10.5 * k, 11.5 * k, skin)
    s.fill(curve(at([(10, -97), (2, -105), (-9, -103), (-14, -93), (-12, -82), (-7, -83), (-5, -94)])), hair)


def lamp(s: Scene, x: float, y: float, drop: float, color: str, k: float = 1.0) -> None:
    """Hangs from the ceiling at ``y``."""
    s.rect(x - 1, y, 2, max(drop, 0.1), INK)
    s.fill([(x - 6 * k, y + drop), (x + 6 * k, y + drop), (x + 17 * k, y + drop + 15 * k), (x - 17 * k, y + drop + 15 * k)], color)
    s.oval(x, y + drop + 15.5 * k, 8 * k, 3.4 * k, "#FFFBE6")


def books(s: Scene, x: float, y: float, w: float, seed: int, high: float = 25) -> None:
    rnd, u = random.Random(seed), x + 3
    s.rect(x, y, w, 4, WOOD)
    while u < x + w - 11:
        wide, tall = rnd.choice((5, 7, 9)), rnd.uniform(0.62, 1) * high
        s.rect(u, y - tall, wide, tall, rnd.choice((RED, YELLOW, BLUE, GREEN, NAVY, PINK, WALL)))
        u += wide + 1.4


def plant(s: Scene, x: float, b: float, h: float, color: str = GREEN, pot: str = RED) -> None:
    for a in (-0.8, -0.38, 0.04, 0.44, 0.84):
        side = lambda t, e, a=a: (x + h * t * math.sin(a) + e * h * 0.17 * math.sin(PI * t) * math.cos(a), b - 13 - h * t * math.cos(a) + e * h * 0.17 * math.sin(PI * t) * math.sin(a))  # noqa: E731
        s.fill([(x, b - 13), *(side(t, -1) for t in (0.3, 0.5, 0.75)), (x + h * math.sin(a), b - 13 - h * math.cos(a)), *(side(t, 1) for t in (0.75, 0.5, 0.3))], color)
    s.fill([(x - h * 0.27, b - 16), (x + h * 0.27, b - 16), (x + h * 0.2, b), (x - h * 0.2, b)], pot)


def table(s: Scene, x: float, b: float, w: float, h: float) -> None:
    s.rect(x + 5, b - h, 4, h, WOOD)
    s.rect(x + w - 9, b - h, 4, h, WOOD)
    s.rect(x, b - h, w, 5, WOOD, 2)


def window(s: Scene, x: float, y: float, w: float, h: float, moon: bool = True) -> None:
    s.rect(x, y, w, h, WALL)
    s.rect(x + 3, y + 3, w - 6, h - 6, "#2C3B66")
    if moon:
        s.oval(x + w * 0.72, y + h * 0.32, 4, None, "#FFF3C4")
    s.rect(x + w / 2 - 1, y, 2, h, WALL)
    s.rect(x, y + h * 0.55, w, 2, WALL)


def cat(s: Scene, x: float, b: float, k: float = 1.0, color: str = INK) -> None:
    s.line([(x - 22 * k, b - 9 * k), (x - 32 * k, b - 14 * k), (x - 32 * k, b - 28 * k)], color, 5 * k)
    s.oval(x, b - 13 * k, 23 * k, 13 * k, color)
    s.oval(x + 20 * k, b - 25 * k, 10 * k, 9 * k, color)
    s.fill([(x + 12 * k, b - 29 * k), (x + 13 * k, b - 41 * k), (x + 20 * k, b - 33 * k)], color)
    s.fill([(x + 22 * k, b - 33 * k), (x + 28 * k, b - 41 * k), (x + 29 * k, b - 28 * k)], color)
    s.oval(x + 23 * k, b - 26 * k, 1.6 * k, 1.8 * k, YELLOW)


def sofa(s: Scene, x: float, b: float, w: float, color: str = BLUE, back: str = "#48759B") -> None:
    s.rect(x, b - 46, w, 34, back, 7)
    s.rect(x + 8, b - 26, w - 16, 16, color, 5)
    for u in (x - 4, x + w - 11):
        s.rect(u, b - 36, 15, 28, color, 6)
    for u in (x + 6, x + w - 12):
        s.rect(u, b - 9, 6, 9, INK)


def tub(s: Scene, x: float, b: float, w: float) -> None:
    for u, v, r in ((0.16, 40, 9), (0.28, 46, 12), (0.42, 43, 10), (0.54, 45, 8)):
        s.oval(x + w * u, b - v, r, None, WHITE)
    s.oval(x + w * 0.76, b - 54, 10, 11, SKIN)
    s.fill(curve([(x + w * 0.76 + u, b + v) for u, v in ((-11, -57), (-5, -67), (7, -66), (11, -55), (10, -46), (4, -58))]), INK)
    s.fill(curve([(x + 4, b - 36), (x + w - 4, b - 36), (x + w - 16, b - 8), (x + 16, b - 8)], 6), WHITE)
    s.rect(x - 2, b - 39, w + 4, 6, "#E4ECEB", 3)
    for u in (x + 18, x + w - 26):
        s.rect(u, b - 9, 8, 9, INK)


def stove(s: Scene, x: float, b: float, w: float, steam: bool = True) -> None:
    s.rect(x, b - 40, w, 40, RED)
    s.rect(x - 3, b - 44, w + 6, 6, WALL)
    doors = max(2, int(w // 52))
    wide = (w - 5) / doors
    for i in range(doors):
        s.rect(x + 5 + i * wide, b - 34, wide - 5, 28, "#BC4631")
        s.rect(x + 5 + i * wide + (wide - 5) / 2 - 5, b - 30, 10, 3, WALL)
    s.rect(x + 16, b - 60, 32, 16, NAVY, 3)
    s.rect(x + 8, b - 55, 10, 3, NAVY)
    s.oval(x + 32, b - 61, 18, 3, INK)
    if steam:
        for j in range(3):
            s.line(curve([(x + 23 + j * 9, b - 67), (x + 19 + j * 9, b - 75), (x + 26 + j * 9, b - 84)], 4, False), WHITE, 2.2)
        s.rect(x + w - 34, b - 60, 9, 16, GREEN, 2)
        s.rect(x + w - 20, b - 55, 11, 11, YELLOW, 2)


def bike(s: Scene, x: float, y: float, k: float = 1.0) -> None:
    for d in (0, 58):
        s.ring(x + d * k, y, 20 * k, 3 * k, INK)
        s.oval(x + d * k, y, 3 * k, None, INK)
    seat, head, crank, front = (x + 17 * k, y - 23 * k), (x + 48 * k, y - 23 * k), (x + 28 * k, y), (x + 58 * k, y)
    for line in ([(x, y), seat, head, crank, (x, y)], [seat, crank], [front, (x + 46 * k, y - 30 * k), (x + 54 * k, y - 33 * k)], [seat, (x + 14 * k, y - 29 * k)]):
        s.line(line, RED, 3.6 * k)
    s.rect(x + 7 * k, y - 32 * k, 15 * k, 4 * k, INK, 2)


def stairs(s: Scene, x: float, b: float, w: float, h: float, steps: int, color: str, way: int = 1) -> None:
    for i in range(steps):
        k = i if way > 0 else steps - 1 - i
        s.rect(x + w * i / steps, b - h * (k + 1) / steps, w / steps + 0.4, h * (k + 1) / steps, color)


def easel(s: Scene, x: float, b: float) -> None:
    s.line([(x, b), (x + 17, b - 80)], WOOD, 4)
    s.line([(x + 54, b), (x + 37, b - 80)], WOOD, 4)
    s.rect(x - 2, b - 74, 58, 48, WALL)
    s.rect(x + 3, b - 69, 48, 38, "#F6D8A8")
    s.fill([(x + 3, b - 31), (x + 18, b - 56), (x + 30, b - 42), (x + 40, b - 52), (x + 51, b - 31)], BLUE)
    s.oval(x + 42, b - 60, 4, None, RED)


def screen(s: Scene, x: float, b: float, w: float = 42, h: float = 28) -> None:
    """A lit screen on its foot, standing at ``b``."""
    s.rect(x + w / 2 - 3, b - 6, 6, 6, INK)
    s.rect(x, b - 6 - h, w, h, INK, 3)
    s.rect(x + 3, b - 3 - h, w - 6, h - 6, SCREEN)


def bed(s: Scene, x: float, b: float) -> None:
    """Someone asleep, in the blues of a dark room; 82 wide."""
    frame, cover, face, _ = SLEEP
    s.rect(x, b - 24, 5, 24, frame)
    s.rect(x, b - 14, 82, 8, frame)
    s.rect(x + 77, b - 14, 5, 14, frame)
    s.oval(x + 18, b - 20, 8, 7, face)
    s.fill(curve([(x + 26, b - 14), (x + 34, b - 26), (x + 56, b - 24), (x + 78, b - 14)]), cover)


def tree(s: Scene, x: float, b: float, k: float = 1.0, colors: Sequence[str] = ("#3F6E52", GREEN, "#7FA98A")) -> None:
    s.rect(x - 5 * k, b - 124 * k, 10 * k, 124 * k, WOOD)
    s.line([(x, b - 84 * k), (x + 22 * k, b - 112 * k)], WOOD, 5 * k)
    for dx, dy, r, c in ((-30, -130, 40, 0), (28, -138, 46, 1), (-4, -180, 44, 1), (20, -168, 24, 2), (-34, -142, 16, 2)):
        s.oval(x + dx * k, b + dy * k, r * k, r * 0.95 * k, colors[c], 44)


def shell(s: Scene, box: Box, wall: float = 12, color: str = WALL, roof: str = RED, chimney: float = 0.1) -> None:
    """The house around the rooms in ``box``: walls, eaves and a chimney at that share of the width (negative: none)."""
    x, y, w, h = box
    s.rect(x - wall, y - wall, w + 2 * wall, h + 2 * wall, color)
    s.fill([(x - wall - 16, y - wall + 1), (x + w + wall + 16, y - wall + 1), (x + w + wall, y - wall - 17), (x - wall, y - wall - 17)], roof)
    if chimney >= 0:
        s.rect(x + w * chimney, y - wall - 58, 32, 42, BRICK)
        s.rect(x + w * chimney - 5, y - wall - 64, 42, 8, color)


# ---------------------------------------------------------------- furnished corners, floor at 0, left edge at 0


def _sofa(s: Scene) -> None:
    sofa(s, 6, 0, 130)
    person(s, 48, -11, 82, RED, NAVY, sit=True)
    person(s, 96, -11, 82, WALL, GREEN, sit=True, bun=True, hair=BROWN)


def _cook(s: Scene) -> None:
    stove(s, 34, 0, 112)
    person(s, 14, 0, 88, YELLOW, NAVY, arm=1, bun=True)


def _bath(s: Scene) -> None:
    tub(s, 4, 0, 150)


def _desk(s: Scene) -> None:
    table(s, 26, 0, 84, 32)
    screen(s, 60, -32)
    person(s, 20, 0, 72, GREEN, NAVY, sit=True, stool=True)


def _read(s: Scene) -> None:
    books(s, 58, -58, 60, 5)
    table(s, 28, 0, 78, 34)
    s.fill([(58, -35), (68, -38), (78, -35), (78, -32), (58, -32)], WHITE)
    person(s, 22, 0, 76, GREEN, NAVY, sit=True, stool=True, bun=True, hair=BROWN)


def _dinner(s: Scene) -> None:
    table(s, 38, 0, 52, 34)
    s.rect(56, -41, 16, 7, WALL, 2)
    person(s, 20, 0, 74, RED, NAVY, sit=True, stool=True)
    person(s, 108, 0, 74, GREEN, NAVY, sit=True, stool=True, flip=-1)


def _cat(s: Scene) -> None:
    s.rect(2, -20, 66, 20, WOOD, 3)
    cat(s, 38, -20, 0.8)


def _paint(s: Scene) -> None:
    easel(s, 6, 0)
    person(s, 100, 0, 82, YELLOW, NAVY, arm=1, flip=-1)


def _repair(s: Scene) -> None:
    table(s, 0, 0, 112, 34)
    bike(s, 24, -54, 0.92)
    person(s, 160, 0, 80, NAVY, BLUE, arm=1, flip=-1)


def _meet(s: Scene) -> None:
    table(s, 34, 0, 92, 34)
    person(s, 16, 0, 74, YELLOW, NAVY, sit=True, stool=True)
    person(s, 144, 0, 74, RED, NAVY, sit=True, stool=True, flip=-1)
    person(s, 80, -2, 84, WALL, INK, arm=1)
    table(s, 34, 0, 92, 34)


def _tv(s: Scene) -> None:
    s.rect(66, -18, 44, 18, WOOD)
    screen(s, 62, -14, 52, 36)
    person(s, 20, 0, 74, YELLOW, NAVY, sit=True, stool=True)


def _plant(s: Scene) -> None:
    plant(s, 18, 0, 40)
    person(s, 72, 0, 82, BLUE, INK, arm=1, flip=-1)


def _store(s: Scene) -> None:
    for i, y in enumerate((36, 68)):
        s.rect(0, -y, 126, 4, WOOD)
        for j in range(5):
            s.rect(6 + j * 24, -y - 21, 17, 21, (YELLOW, RED, GREEN, BLUE, PINK, NAVY)[(j + i * 2) % 6], 3)
    s.rect(6, -24, 44, 24, YELLOW)
    s.rect(58, -19, 52, 19, "#C98F55")


def _sleep(s: Scene) -> None:
    bed(s, 0, 0)


Corner = tuple[float, float, Callable[[Scene], None]]
SCENES: dict[str, Corner] = {  # natural width, height
    "sofa": (142, 100, _sofa), "cook": (150, 94, _cook), "bath": (158, 72, _bath), "desk": (112, 80, _desk), "read": (120, 90, _read),
    "dinner": (128, 80, _dinner), "cat": (72, 54, _cat), "paint": (118, 88, _paint), "repair": (182, 92, _repair), "meet": (162, 92, _meet),
    "tv": (116, 80, _tv), "plant": (92, 88, _plant), "store": (126, 94, _store),
}
FLOOR = tuple(SCENES)


def furnish(s: Scene, name: str, x: float, b: float, k: float = 1.0) -> None:
    """One corner with its left edge at ``x``, standing on ``b``."""
    if name not in SCENES:
        raise HouseError(f"没有“{name}”这个场景；可选：{'、'.join(SCENES)}")
    corner = Scene()
    SCENES[name][2](corner)
    s.place(corner, x, b, k)


# ---------------------------------------------------------------- the floor plan


def rows_of(values: Sequence[float], box: Box, gap: float, shape: Sequence[int]) -> list[Box]:
    """Rooms row by row, ``shape`` rooms in each; areas keep the exact ratio although the walls take room."""
    x, y, w, h = box
    rows, start = [], 0
    for many in shape:
        rows.append(list(values[start:start + many]))
        start += many
    wide = [w - gap * (len(r) - 1) for r in rows]
    unit = (h - gap * (len(rows) - 1)) / sum(sum(r) / q for r, q in zip(rows, wide))
    out, top = [], y
    for r, q in zip(rows, wide):
        high, left = unit * sum(r) / q, x
        for v in r:
            out.append((left, top, q * v / sum(r), high))
            left += q * v / sum(r) + gap
        top += high + gap
    return out


def plan(values: Sequence[float], box: Box, gap: float = 10, shape: Sequence[int] | None = None) -> list[Box]:
    """Rooms for 2–8 values in reading order, as near to 5:3 as they get."""
    if not 2 <= len(values) <= 8 or any(v <= 0 for v in values):
        raise HouseError("房间要 2–8 间，每间的数都要大于 0")
    if shape is not None:
        if sum(shape) != len(values) or min(shape) < 1:
            raise HouseError("每层几间加起来要等于房间总数")
        return rows_of(values, box, gap, shape)
    best: tuple[float, list[Box]] | None = None
    for cuts in range(len(values)):
        for at in itertools.combinations(range(1, len(values)), cuts):
            edges = (0, *at, len(values))
            rooms = rows_of(values, box, gap, [b - a for a, b in zip(edges, edges[1:])])
            if min(min(w, h) for _, _, w, h in rooms) <= 0:
                continue
            worst = max(abs(math.log(w / h / 1.67)) for _, _, w, h in rooms)
            if best is None or worst < best[0] - 1e-9:
                best = (worst, rooms)
    if best is None:
        raise HouseError("框太小，墙就把房间占满了；放大 box")
    return best[1]


def grid(count: int, box: Box, columns: int, gap: float = 8) -> list[Box]:
    """Equal rooms, row by row from the top left."""
    if not 1 <= count <= MOST or columns < 1:
        raise HouseError(f"一栋楼画 1–{MOST} 户；再多就写明一格代表几户")
    x, y, w, h = box
    rows = math.ceil(count / columns)
    rw, rh = (w - gap * (columns - 1)) / columns, (h - gap * (rows - 1)) / rows
    return [(x + (i % columns) * (rw + gap), y + (i // columns) * (rh + gap), rw, rh) for i in range(count)]


def household(s: Scene, room: Box, lit: bool, kind: int) -> None:
    """One equal room: a corner with the light on, or someone asleep. Small rooms only keep their colour."""
    x, y, w, h = room
    if not lit:
        k = min((w - 8) / 90, (h - 6) / 54)
        if k >= 0.42:
            s.rect(x + w - 34 * k, y + 8 * k, 24 * k, 24 * k, SLEEP[3])
            s.oval(x + w - 18 * k, y + 16 * k, 3 * k, None, SLEEP[2])
            dark = Scene()
            bed(dark, 0, 0)
            s.place(dark, x + (w - 82 * k) / 2 - 2, y + h, k)
        return
    name = ("sofa", "read", "cook", "tv", "plant", "dinner", "paint", "desk", "meet")[kind % 9]
    wide, tall, _ = SCENES[name]
    k = min((w - 8) / wide, (h - 5) / tall)
    if k >= 0.34:
        furnish(s, name, x + (w - wide * k) / 2, y + h, k)


# ---------------------------------------------------------------- measuring


def rooms(svg: str) -> list[tuple[str, float, float | None, bool | None]]:
    """Every marked room: (group id, area, value it stands for, light on). Marks are ``data-value`` and ``data-lit``."""
    out = []
    for group in ET.fromstring(svg).iter():
        if not group.tag.endswith("}g") and group.tag != "g":
            continue
        for e in group:
            value, lit = e.get("data-value"), e.get("data-lit")
            if value is None and lit is None:
                continue
            points = [tuple(map(float, p)) for p in re.findall(r"(-?[\d.]+) (-?[\d.]+)", e.get("d") or "")]
            size = abs(area(points)) if points else float(e.get("width", 0)) * float(e.get("height", 0))
            out.append((group.get("id") or "", size, float(value) if value else None, lit == "1" if lit else None))
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="量剖面楼：每间房的面积是不是按数值画的，亮着几间")
    parser.add_argument("command", choices=["rooms"])
    parser.add_argument("svg", type=Path, nargs="+")
    args = parser.parse_args(argv)
    good = True
    for file in args.svg:
        found = rooms(file.read_text("utf-8"))
        sized, lights = [(g, a, v) for g, a, v, _ in found if v is not None], {}
        for group, _, _, lit in found:
            if lit is not None:
                lights.setdefault(group, []).append(lit)
        if not found:
            print(f"{file.name}: 没有标数值的房间")
        if sized:
            whole, total = sum(a for _, a, _ in sized), sum(v for _, _, v in sized)
            off = max(abs(a / whole - v / total) for _, a, v in sized)
            good &= off < 0.004
            print(f"{file.name}: {len(sized)} 间，面积和数值{'一致' if off < 0.004 else f'差了 {off:.1%}'}")
        for group, lit in lights.items():
            print(f"{file.name} {group}: {len(lit)} 户，亮着 {sum(lit)} 户")
    return 0 if good else 1


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    sys.exit(main())
