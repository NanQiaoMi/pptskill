"""Real mazes: every one can be walked, there is one way through, and the red line is that way.

``Maze`` is a square one, ``Ring`` a round one with its goal in the middle. ``blocks`` compares numbers by how high a maze stands,
``knots`` counts small ones, and ``walking`` gets further through the same maze with every step.
"""

from __future__ import annotations

import functools
import math
import random
from collections import deque
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Cell = tuple[int, int]
Links = dict[Cell, set[Cell]]

YELLOW, WALL, RED, WINE, WHITE, STRAW = "#FFCB05", "#17130F", "#E5241F", "#A00F0A", "#FFFDF4", "#FFE58A"
FAINT, FAINT_DARK = "#EDB800", "#C99A00"


class MazeError(ValueError):
    """There is no such maze; the message says what to change."""


def way(links: Links, start: Cell, goal: Cell) -> list[Cell]:
    """The way from one cell to the other."""
    came, line = {start: start}, deque([start])
    while line:
        at = line.popleft()
        for b in sorted(links[at]):
            if b not in came:
                came[b] = at
                line.append(b)
    if goal not in came:
        raise MazeError("这两格之间走不通")
    out = [goal]
    while out[-1] != start:
        out.append(came[out[-1]])
    return out[::-1]


class Maze:
    """``wide`` by ``high`` cells, in at the bottom of column ``into`` and out at the top of column ``out``."""

    def __init__(self, wide: int, high: int, seed: int = 1, into: int = 0, out: int | None = None) -> None:
        q = random.Random(seed)
        self.wide, self.high, self.start, self.goal = wide, high, (into, high - 1), (wide - 1 if out is None else out, 0)
        first = (q.randrange(wide), q.randrange(high))
        self.links: Links = {first: set()}
        stack = [first]
        while stack:
            x, y = stack[-1]
            free = [(a, b) for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if 0 <= a < wide and 0 <= b < high and (a, b) not in self.links]
            if not free:
                stack.pop()
                continue
            d = q.choice(free)
            self.links[stack[-1]].add(d)
            self.links[d] = {stack[-1]}
            stack.append(d)

    def open(self, a: Cell, b: Cell) -> None:
        """Take the wall between two neighbours away."""
        self.links[a].add(b)
        self.links[b].add(a)

    def way(self) -> list[Cell]:
        return way(self.links, self.start, self.goal)

    def walls(self, x: float, y: float, cw: float, ch: float, thick: float, *, doors: bool = True) -> Shape:
        """What still stands, the top left corner at (x, y), a cell ``cw`` by ``ch``."""
        out: list[tuple[float, float, float, float]] = []
        for j in range(self.high + 1):
            run = None
            for i in range(self.wide + 1):
                shut = i < self.wide and (not (doors and (i, j) == self.goal) if j == 0 else not (doors and (i, j - 1) == self.start) if j == self.high else (i, j) not in self.links[(i, j - 1)])
                if shut and run is None:
                    run = i
                if not shut and run is not None:
                    out.append((x + run * cw, y + j * ch, x + i * cw, y + j * ch))
                    run = None
        for i in range(self.wide + 1):
            run = None
            for j in range(self.high + 1):
                shut = j < self.high and (i in (0, self.wide) or (i, j) not in self.links[(i - 1, j)])
                if shut and run is None:
                    run = j
                if not shut and run is not None:
                    out.append((x + i * cw, y + run * ch, x + i * cw, y + j * ch))
                    run = None
        t = thick / 2
        return join(rect(a - t, b - t, c - a + thick, d - b + thick) for a, b, c, d in out)

    def line(self, x: float, y: float, cw: float, ch: float, cells: Sequence[Cell] | None = None, *, enter: bool = True, leave: bool = True) -> list[Point]:
        """The middle of the cells of the way, from outside the lower door to outside the upper one."""
        cells = self.way() if cells is None else cells
        out = [(x + (i + .5) * cw, y + (j + .5) * ch) for i, j in cells]
        if enter:
            out.insert(0, (out[0][0], out[0][1] + ch * .5))
        if leave and cells[-1] == self.goal:
            out.append((out[-1][0], out[-1][1] - ch * .5))
        return out


@functools.lru_cache(maxsize=64)
def with_steps(wide: int, high: int, steps: int) -> Maze:
    """A maze in which the way through is exactly ``steps`` cells long."""
    if steps < high or steps > wide * high * .8 + 2:
        raise MazeError("这么大的迷宫，走不出这个步数")
    for seed in range(40000):
        q = random.Random(seed)
        into = q.randrange(wide)
        fits = [k for k in range(wide) if (high - 1 + abs(k - into) + 1 - steps) % 2 == 0]
        if fits:
            maze = Maze(wide, high, seed, into, q.choice(fits))
            if len(maze.way()) == steps:
                return maze
    raise MazeError("找不到正好这么多步的迷宫，换个步数或大小")


class Ring:
    """A round maze: ``rings`` rings of cells around an empty middle, which is the goal."""

    def __init__(self, x: float, y: float, hole: float, gap: float, rings: int, seed: int, into: int, page: Box = (0, 0, 1280, 720)) -> None:
        self.x, self.y, self.hole, self.gap = x, y, hole, gap
        self.n = [36]
        for r in range(1, rings):
            self.n.append(self.n[-1] * (2 if math.tau * (hole + gap * r) / self.n[-1] > 66 else 1))
        q, self.goal = random.Random(seed), (0, into)
        first = (0, q.randrange(self.n[0]))
        self.links: Links = {first: set()}
        self.page = page
        for ok, stack in ((self.inside, [first]), (lambda c: True, None)):
            stack = list(self.links) if stack is None else stack
            while stack:
                free = [d for d in self._next(stack[-1]) if d not in self.links and ok(d)]
                if not free:
                    stack.pop()
                    continue
                d = q.choice(free)
                self.links[stack[-1]].add(d)
                self.links[d] = {stack[-1]}
                stack.append(d)

    def at(self, r: float, angle: float) -> Point:
        far = self.hole + self.gap * r
        return self.x + far * math.cos(angle), self.y + far * math.sin(angle)

    def angle(self, c: Cell, f: float = .5) -> float:
        return math.tau * (c[1] + f) / self.n[c[0]]

    def inside(self, c: Cell, margin: float = 20) -> bool:
        (x, y), (a, b, w, h) = self.at(c[0] + .5, self.angle(c)), self.page
        return a + margin < x < a + w - margin and b + margin < y < b + h - margin

    def _next(self, c: Cell) -> list[Cell]:
        r, i = c
        out = [(r, (i + 1) % self.n[r]), (r, (i - 1) % self.n[r])]
        if r:
            out.append((r - 1, i * self.n[r - 1] // self.n[r]))
        if r < len(self.n) - 1:
            k = self.n[r + 1] // self.n[r]
            out += [(r + 1, i * k + j) for j in range(k)]
        return out

    def bars(self, thick: float) -> list[Shape]:
        """Every piece of wall by itself: an arc, or a short one between two rings."""
        parts = []
        arc = lambda r, a, b: [self.at(r, a + (b - a) * k / m) for m in (max(2, int(abs(b - a) * (self.hole + self.gap * r) / 12)),) for k in range(m + 1)]  # noqa: E731
        x, y, w, h = self.page
        seen = lambda line: any(x - 30 < a < x + w + 30 and y - 30 < b < y + h + 30 for a, b in line)  # noqa: E731
        for r, n in enumerate(self.n):
            run = None
            for i in range(n + 1):
                c = (r, i % n)
                shut = i < n and (c != self.goal if r == 0 else (r - 1, c[1] * self.n[r - 1] // n) not in self.links[c])
                if shut and run is None:
                    run = i
                if not shut and run is not None:
                    parts.append(arc(r, math.tau * run / n, math.tau * i / n))
                    run = None
            for i in range(n):
                if (r, (i + 1) % n) not in self.links[(r, i)]:
                    a = math.tau * (i + 1) / n
                    parts.append([self.at(r, a), self.at(r + 1, a)])
        return [stroke(p, thick) for p in parts if seen(p)]

    def walls(self, thick: float) -> Shape:
        return join(self.bars(thick))

    def line(self, cells: Sequence[Cell]) -> list[Point]:
        """The way along the middle of the rings, ending inside."""
        r, now = cells[0][0], self.angle(cells[0])
        out = [self.at(r + .5, now)]

        def go(r: int, to: float) -> None:
            nonlocal now
            to = now + math.remainder(to - now, math.tau)
            m = max(1, int(abs(to - now) * (self.hole + self.gap * r) / 12))
            out.extend(self.at(r + .5, now + (to - now) * k / m) for k in range(1, m + 1))
            now = to

        for c, d in zip(cells, cells[1:]):
            if c[0] != d[0]:
                go(c[0], self.angle(max(c, d)))
                out.append(self.at(d[0] + .5, now))
        go(cells[-1][0], self.angle(cells[-1]))
        return [*out, self.at(-.9, now)]


def turns(line: Sequence[Point], sharp: float = .6) -> int:
    """How many corners a line has."""
    way_ = [math.atan2(d - b, c - a) for (a, b), (c, d) in zip(line, line[1:]) if math.dist((a, b), (c, d)) > .01]
    return sum(abs(math.remainder(b - a, math.tau)) > sharp for a, b in zip(way_, way_[1:]))


def arrow(line: Sequence[Point], width: float) -> Shape:
    """A thick line that ends in a point."""
    (a, b), (x, y) = line[-2], line[-1]
    turn, r = math.atan2(y - b, x - a), width * 1.5
    return join([stroke(line, width), poly([(x, y - r), (x + r * 1.1, y), (x, y + r)]).turn(turn, x, y)])


def blocks(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A maze for each number, exactly as high as the number is large; the one that matters is walked through in red. Returns the
    middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise MazeError("要 2–7 个大于 0 的数")
    step, most, foot, spots, sheets = w / len(values), max(values), y + h - 6, [], []
    c = min(step * .7 / 5, h / 9)
    if c < 9 or (foot - y) * min(values) / most < c * .8:
        raise MazeError("迷宫太矮或太窄，走不进去；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, value in enumerate(values):
        mid, high, on, sheet = x + step * (i + .5), (foot - y) * value / most, focus is None or i + 1 == focus, Print()
        rows = max(1, round(high / c))
        maze, thick, left, top = Maze(5, rows, 7 + i, 0, 4), c * .17, mid - 2.5 * c, foot - high
        ch = (high - thick / 2) / rows
        sheet.rect(left, top + thick / 2, 5 * c, high - thick / 2, WHITE if on else FAINT)
        if on:
            put(sheet, stroke(maze.line(left, top + thick / 2, c, ch), c * .34, round_ends=False), RED)
        put(sheet, maze.walls(left, top + thick / 2, c, ch, thick) & rect(x, top, w, foot + 6 - top), WALL if on else FAINT_DARK)
        spots.append((mid, top))
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def knot(paper, x: float, y: float, w: float, seed: int = 0, *, on: bool = True) -> None:
    """A small maze in a place ``w`` wide: walked through, or nobody has found the way yet."""
    c, maze = w * .19, Maze(4, 4, 3 + seed % 6)
    left, top = x - 2 * c, y - 2 * c
    paper.rect(left, top, 4 * c, 4 * c, WHITE if on else FAINT)
    if on:
        put(paper, stroke(maze.line(left, top, c, c), c * .4, round_ends=False), RED)
    put(paper, maze.walls(left, top, c, c, c * .2), WALL if on else FAINT_DARK)


def knots(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small mazes in rows; the first ``lit`` have been solved, the rest have not. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise MazeError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 210, across)
    if wide < 16:
        raise MazeError("迷宫太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheets.append(Print())
        knot(sheets[-1], a, b, wide, i, on=i < lit)
    side_by_side(paper, sheets)
    return spots


def walking(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same maze at every step, the red line further in each time; at ``focus`` it comes out at the top, after that nobody has been
    in yet. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise MazeError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise MazeError("focus 是第几步，从 1 数起")
    step, now, maze, spots = w / count, focus or count, with_steps(6, 6, 20), []
    c = min(step * .88 / 6, h / 7.4)
    if c < 12:
        raise MazeError("地方太小，看不清走到哪；把 box 放大")
    top, cells = y + h - 6.2 * c, maze.way()
    for i in range(count):
        mid = x + step * (i + .5)
        left, on = mid - 3 * c, i < now
        paper.rect(left, top, 6 * c, 6 * c, WHITE if i == now - 1 else STRAW if on else FAINT)
        if on:
            done = i == now - 1
            line = maze.line(left, top, c, c, cells if done else cells[: max(2, round(len(cells) * (.2 + .5 * i / max(1, now - 1))))])
            put(paper, arrow([*line, (line[-1][0], line[-1][1] - c * .35)], c * .36) if done else stroke(line, c * .36), RED)
            if not done:
                put(paper, oval(*line[-1], c * .36, sides=24), RED)
        put(paper, maze.walls(left, top, c, c, c * .16), WALL if on else FAINT_DARK)
        spots.append((mid, top))
    return spots


__all__ = ["FAINT", "FAINT_DARK", "Maze", "MazeError", "Print", "RED", "Ring", "STRAW", "Trimmed", "WALL", "WHITE", "WINE", "YELLOW", "arrow", "blocks", "join", "knot", "knots", "oval", "poly", "put", "rect", "side_by_side", "stroke", "turns", "walking", "way", "with_steps"]
