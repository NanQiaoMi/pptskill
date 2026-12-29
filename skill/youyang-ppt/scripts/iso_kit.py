#!/usr/bin/env python3
"""Build a real object from blocks, then draw it the way a manual does (M14 PR N5).

A block is ``(x, y, z, a, b, c)``: a corner and three sizes in any one unit. ``x`` runs to the lower
right of the page, ``y`` to the lower left, ``z`` up. ``texture_kit.py`` uses this module for
``{"material": "isometric", "parts": [...]}``; hand-drawn pages can import it for the same object on
every slide.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

Point = tuple[float, float]
Block = tuple[float, float, float, float, float, float]
Face = tuple[str, list[Point]]  # (style key, corners)
TOP, RIGHT, LEFT = 0, 1, 2
_COS = math.cos(math.pi / 6)
_EPS = 1e-6


def project(x: float, y: float, z: float, scale: float = 1.0, origin: Point = (0.0, 0.0)) -> Point:
    return origin[0] + (x - y) * _COS * scale, origin[1] + ((x + y) / 2 - z) * scale


def move(block: Block, by: Iterable[float]) -> Block:
    dx, dy, dz = by
    x, y, z, a, b, c = block
    return (x + dx, y + dy, z + dz, a, b, c)


def collide(one: Block, two: Block) -> bool:
    """True when two blocks share space, which no real object can do."""
    return all(one[i] + one[i + 3] > two[i] + 1e-3 and two[i] + two[i + 3] > one[i] + 1e-3 for i in range(3))


def outline(block: Block, scale: float = 1.0, origin: Point = (0.0, 0.0)) -> tuple[float, float, float, float]:
    """Left, top, right, bottom of the block on the page."""
    x, y, z, a, b, c = block
    points = [project(x + i * a, y + j * b, z + k * c, scale, origin) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def faces(block: Block, scale: float = 1.0, origin: Point = (0.0, 0.0)) -> list[list[Point]]:
    """The three visible faces: top, right, left."""
    x, y, z, a, b, c = block
    X, Y, Z = x + a, y + b, z + c
    corners = [
        [(x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)],
        [(X, y, z), (X, Y, z), (X, Y, Z), (X, y, Z)],
        [(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)],
    ]
    return [[project(*corner, scale, origin) for corner in face] for face in corners]


def _behind(one: Block, two: Block) -> bool:
    return any(one[i] + one[i + 3] <= two[i] + _EPS for i in range(3))


def paint_order(blocks: Mapping[str, Block]) -> list[str]:
    """Names from back to front. Blocks that are behind each other on two axes never meet on the page."""
    left, order = dict(blocks), []
    while left:
        free = [n for n, a in left.items() if not any(_behind(b, a) and not _behind(a, b) for m, b in left.items() if m != n)]
        # a ring of blocks has no free one: take the farthest
        name = free[0] if free else min(left, key=lambda n: sum(left[n][:3]) + sum(left[n][3:]) / 2)
        order.append(name)
        left.pop(name)
    return order


def _cover(one: list[Point], two: list[Point]) -> bool:
    """Do two convex faces share area? (separating axis; touching edges do not count)"""
    for shape in (one, two):
        for (px, py), (qx, qy) in zip(shape, shape[1:] + shape[:1]):
            nx, ny = qy - py, px - qx
            size = math.hypot(nx, ny)
            if size < 1e-9:
                continue
            a = [(x * nx + y * ny) / size for x, y in one]
            b = [(x * nx + y * ny) / size for x, y in two]
            if max(a) <= min(b) + 0.05 or max(b) <= min(a) + 0.05:
                return False
    return True


def merge(stack: Iterable[Face]) -> list[tuple[str, list[list[Point]]]]:
    """Fewer shapes, same picture: join faces of one style, keeping the order of every two faces that overlap.

    Faces that overlap each other never share a shape: the edge of the hidden one would show through.
    """
    items = list(stack)
    under = [{i for i in range(j) if _cover(items[i][1], items[j][1])} for j in range(len(items))]
    done: set[int] = set()
    layers: list[tuple[str, list[list[Point]]]] = []
    while len(done) < len(items):
        best: list[int] = []
        for style in dict.fromkeys(items[i][0] for i in range(len(items)) if i not in done):
            took: list[int] = []
            ready = set(done)
            for i, (name, _) in enumerate(items):  # what is under a face always comes earlier in the list
                if name == style and i not in ready and under[i] <= done:
                    took.append(i)
                    ready.add(i)
            if len(took) > len(best):
                best = took
        layers.append((items[best[0]][0], [items[i][1] for i in best]))
        done.update(best)
    return layers


def picture(
    blocks: Mapping[str, Block], tones: tuple[str, str, str], hot: Iterable[str] = (), hot_tones: tuple[str, str, str] | None = None,
    scale: float = 1.0, origin: Point = (0.0, 0.0),
) -> list[Face]:
    """Every visible face from back to front, ready for ``merge``. Tones are (top, right, left)."""
    chosen = set(hot)
    return [
        ((hot_tones or tones)[side] if name in chosen else tones[side], face)
        for name in paint_order(blocks)
        for side, face in enumerate(faces(blocks[name], scale, origin))
    ]


def crossing(one: list[Point], two: list[Point]) -> bool:
    """Do two leader lines cross?"""

    def side(p: Point, q: Point, r: Point) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return any(
        side(a, b, c) * side(a, b, d) < -1e-6 and side(c, d, a) * side(c, d, b) < -1e-6
        for a, b in zip(one, one[1:])
        for c, d in zip(two, two[1:])
    )


def leaders(anchors: list[Point], column: float, top: float, bottom: float, gap: float) -> list[list[Point]] | None:
    """One line from each anchor to a label column on the right, at least ``gap`` apart and never crossing."""
    if (len(anchors) - 1) * gap > bottom - top:
        return None
    order = sorted(range(len(anchors)), key=lambda i: anchors[i][1])
    for _ in range(len(anchors) ** 2 + 1):
        rows: list[float] = []
        for index in order:
            rows.append(max(anchors[index][1], top, rows[-1] + gap if rows else top))
        for i in range(len(rows) - 1, -1, -1):
            rows[i] = min(rows[i], bottom - gap * (len(rows) - 1 - i))
        lines = {i: [anchors[i], (column - 40, row), (column - 12, row)] for i, row in zip(order, rows)}
        clash = next((k for k in range(len(order) - 1) if crossing(lines[order[k]], lines[order[k + 1]])), None)
        if clash is None:
            break
        order[clash], order[clash + 1] = order[clash + 1], order[clash]
    found = [lines[i] for i in range(len(anchors))]
    return None if any(crossing(a, b) for n, a in enumerate(found) for b in found[n + 1:]) else found
