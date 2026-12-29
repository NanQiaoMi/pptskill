"""A tower of wooden blocks, three to a layer: what is taken out leaves a hole in it and lies beside it.

``tower`` draws one, ``block`` one that lies about. ``towers`` compares numbers by how high the towers are, ``standing`` counts
what is still in the tower and what is out, ``pulls`` takes one more out for each step and ``heap`` counts with single blocks.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence

from cut_shapes import flatten, poly, put, stroke
from cyanotype_shapes import Print, _oval, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Slot = tuple[int, int]

WIDE, HIGH = 84.0, 37.0  # one block at full size: how wide and how thick; it is three times as long as it is wide
LONG = 3 * WIDE
U, V = (0.90, 0.36), (-0.80, 0.40)  # one step to the right and one to the left on the page
HALF = LONG / 2 * (U[0] - V[0])  # half as wide as a tower looks
BACK = LONG * (U[1] + V[1])  # how far its top reaches up the page
RED, DEEP, SHADE, CREAM, YELLOW, INK = "#B72E1E", "#8A1E11", "#68130A", "#FFF4DC", "#FFE14D", "#4A120A"
WOOD = (("#F6D9A2", "#E0B271", "#B98345"), ("#F1CD8F", "#D8A562", "#AE783C"))
GOLD = (("#FFE98A", "#FFCF3A", "#D9971A"), ("#FFE272", "#F7C22C", "#CB8A14"))
STAIN = (("#F58A6C", "#E0573C", "#A93220"), ("#F58A6C", "#D94F35", "#9F2C1C"))
EASY = ((1, 1), (1, 0), (0, 2), (1, 2), (0, 1), (0, 0))  # which one of a layer goes, in turn


class BlocksError(ValueError):
    """The tower cannot stand like this; the message says what to change."""


def _at(u: float, v: float, z: float) -> Point:
    """(0, 0, 0) is the corner nearest to us, on the table."""
    return (u - LONG) * U[0] + (v - LONG) * V[0], (u - LONG) * U[1] + (v - LONG) * V[1] - z


def wood_face(wood: tuple[str, str, str], right: bool) -> str:
    """The grain is the same on every block of one kind, so that it goes down together."""
    return next(kind for kind in (WOOD, GOLD, STAIN) if wood in kind)[0][2 if right else 1]


def _box(paper, u: float, v: float, z: float, du: float, dv: float, dz: float, wood: tuple[str, str, str], fine: bool) -> None:
    top, left, right = wood
    paper.fill([_at(u, v, z + dz), _at(u + du, v, z + dz), _at(u + du, v + dv, z + dz), _at(u, v + dv, z + dz)], top)
    paper.fill([_at(u, v + dv, z), _at(u + du, v + dv, z), _at(u + du, v + dv, z + dz), _at(u, v + dv, z + dz)], left)
    paper.fill([_at(u + du, v, z), _at(u + du, v + dv, z), _at(u + du, v + dv, z + dz), _at(u + du, v, z + dz)], right)
    if not fine or dz < HIGH * 0.6:
        return
    ring = [(0.32 * math.cos(math.pi * i / 9), 0.5 + 0.29 * math.sin(math.pi * i / 9)) for i in range(19)]
    if du > dv:
        side, end, a, b = left, right, lambda t, q: _at(u + du * t, v + dv, z + dz * q), lambda t, q: _at(u + du, v + dv * (0.5 + t), z + dz * q)
    else:
        side, end, a, b = right, left, lambda t, q: _at(u + du, v + dv * t, z + dz * q), lambda t, q: _at(u + du * (0.5 + t), v + dv, z + dz * q)
    for t0, t1, q in ((0.08, 0.58, 0.34), (0.38, 0.92, 0.68)):
        put(paper, stroke([a(t0, q), a(t1, q)], 1.7, round_ends=False), mix(wood_face(wood, side == right), "#5A2E10", 0.24))
    put(paper, stroke([b(*p) for p in ring], 1.7, round_ends=False), mix(wood_face(wood, end == right), "#5A2E10", 0.24))


def shade(paper, x: float, foot: float, k: float, layers: int, color: str = SHADE) -> None:
    """What a tower throws on the table to its right."""
    a, b, c, reach = _at(0, LONG, 0), _at(LONG, LONG, 0), _at(LONG, 0, 0), 60 + layers * 13
    Turned(paper, x, foot, k).fill([(a[0] - 5, a[1]), (b[0], b[1] + 6), (c[0] + reach, c[1] + 34), (c[0] + reach, c[1] - 22), (c[0], c[1] - 20)], color)


def tower(paper, x: float, foot: float, k: float = 1.0, *, layers: int = 12, out: Collection[Slot] = (), push: Slot | None = None, last: int = 3, top: float = 1.0, wood=WOOD, fine: bool = True, shadow: str | None = SHADE) -> int:
    """A tower whose nearest corner stands on (x, foot): ``out`` are the holes as (layer, which), ``push`` is pulled half way,
    the highest layer has ``last`` blocks and is ``top`` of a full one thick. Returns how many blocks are in it."""
    sheet, count = Turned(paper, x, foot, k), 0
    if shadow:
        shade(paper, x, foot, k, layers, shadow)
    for z in range(layers):
        slip, thick = (0, 2, -2, 1, 3, 0, -3, 2)[z % 8], HIGH * (top if z == layers - 1 else 1)
        for i in range(3 if z < layers - 1 else last):
            if (z, i) in out:
                continue
            count += 1
            along = 118 if (z, i) == push else (0, 3, -2)[(z + i) % 3]
            place = (along + slip, i * WIDE + 1, z * HIGH, LONG, WIDE - 2) if z % 2 == 0 else (i * WIDE + 1 + slip, along, z * HIGH, WIDE - 2, LONG)
            _box(sheet, *place, max(1.0, thick - 1), wood[(z + i * 2) % len(wood) if i != 1 else (z + 1) % len(wood)], fine)
    return count


def block(paper, x: float, y: float, k: float = 1.0, *, cross: bool = False, wood=WOOD[0], shadow: str | None = SHADE, fine: bool = True) -> None:
    """One block lying on the table with its nearest corner on (x, y); ``cross`` turns it the other way."""
    sheet = Turned(paper, x, y, k)
    du, dv = (WIDE, LONG) if cross else (LONG, WIDE)
    u, v = LONG - du, LONG - dv
    if shadow:
        sheet.fill([_at(u - 4, LONG + 4, 0), _at(LONG, LONG + 4, 0), _at(LONG + 18, LONG - 8, 0), _at(LONG + 18, v, 0), _at(LONG, v, 0)], shadow)
    _box(sheet, u, v, 0, du, dv, HIGH, wood, fine)


def loose(paper, count: int, x: float, foot: float, k: float = 1.0, *, wood=WOOD, shadow: str | None = SHADE, fine: bool = True) -> None:
    """``count`` blocks laid two and two across each other, the nearest corner of the heap on (x, foot)."""
    for i in range(count):
        z, side = divmod(i, 2)
        gap = (LONG - WIDE) * 0.62 * (1 - side)
        if z % 2 == 0:
            dx, dy = gap * V[0], gap * V[1]
        else:
            dx, dy = gap * U[0], gap * U[1]
        block(paper, x - dx * k, foot - (dy + z * HIGH) * k, k, cross=z % 2 == 1, wood=wood[i % len(wood)], shadow=shadow if z == 0 else None, fine=fine)


def table(paper, y: float, color: str = DEEP) -> None:
    paper.rect(0, y, 1280, 720 - y, color)


def holes(layers: int, count: int) -> list[Slot]:
    """Where ``count`` blocks can be missing and the tower still stands: one from a layer first, never from the highest."""
    first = [(z, EASY[z % len(EASY)][1]) for z in range(1, layers - 1)]
    order = sorted(first, key=lambda s: (s[0] * 5 % 7, s[0]))
    second = [(z, 2 - i) for z, i in order if i != 1]  # the middle one is enough to stand on
    if count > len(order) + len(second):
        raise BlocksError("抽掉这么多，塔就倒了：少抽几根，或者把塔加高")
    return (order + second)[:count]


# ---------------------------------------------------------------- numbers


def side_by_side(paper: Print, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def towers(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None, shadow: str | None = SHADE, flat: bool = True) -> list[Point]:
    """A tower for each number; its front edge is exactly as high as the number, one layer is ``cell`` and the highest layer is
    thinner if something is left over. Returns the middle of each tower and its highest point."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise BlocksError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    if cell is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        cell = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 12)
    if most / cell > 20:
        raise BlocksError("层数太多，数不清；让一层代表更多（cell 调大）")
    k = min(step * 0.90 / (2 * HALF), h / (most / cell * HIGH + BACK + 6))
    if k < 0.12:
        raise BlocksError("塔太小，看不清；少放几座，或者把 box 放大")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        page, mid = Print(), x + step * (i - 0.5)
        layers = math.ceil(v / cell - 1e-9)
        corner = mid - (U[0] + V[0]) * LONG / 2 * -k
        tower(page, corner, y + h - 4, k, layers=layers, top=v / cell - (layers - 1), wood=GOLD if i == focus else WOOD, fine=k > 0.55, shadow=None)
        if shadow:
            shade(paper, corner, y + h - 4, k, layers, shadow)
        if flat:
            flatten(page)
        sheets.append(page)
        out.append((mid, y + h - 4 - (v / cell * HIGH + BACK) * k))
    side_by_side(paper, sheets)
    return out


def standing(paper: Print, count: int, left: int, box: Box, *, shadow: str | None = SHADE, flat: bool = True) -> None:
    """One tower built of ``count`` blocks, ``left`` of them still in it; the others lie beside it."""
    x, y, w, h = box
    if not 3 <= count <= 54 or not 0 <= left <= count:
        raise BlocksError("一共 3–54 根，剩下的不能比一共的多")
    layers, off, start = math.ceil(count / 3), count - left, len(paper.layers)
    out = holes(layers, off)
    k = min(h / (layers * HIGH + BACK + 8), w * (0.40 if off else 0.8) / (2 * HALF), 1.1)
    if k < 0.2:
        raise BlocksError("塔太小，数不清；把 box 放大")
    mid, foot = x + w * (0.70 if off else 0.5), y + h - 6
    if off:
        heaps = math.ceil(off / 8)
        q = min(k, w * 0.46 / heaps / (2 * HALF + 20))
        for i in range(heaps):
            loose(paper, min(8, off - i * 8), x + w * 0.46 * (i + 0.5) / heaps, foot, q, shadow=shadow, fine=q > 0.55)
    tower(paper, mid, foot, k, layers=layers, out=out, last=count - 3 * (layers - 1), fine=k > 0.55, shadow=shadow)
    if flat:
        flatten(paper, start)


def pulls(paper: Print, count: int, box: Box, *, focus: int | None = None, layers: int = 9, flat: bool = True) -> list[Point]:
    """One tower for each step, and at every step one block more is out of it and lies in front; those after ``focus`` are whole."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise BlocksError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise BlocksError("focus 是第几步，从 1 数起")
    layers, cell, done = max(layers, count + 2), w / count, focus or count
    k = min(cell * 0.70 / (2 * HALF), h * 0.92 / (layers * HIGH + BACK))
    if k < 0.12:
        raise BlocksError("地方太小，塔看不清；把 box 放大")
    sheets, spots = [], []
    for i in range(1, count + 1):
        page, off = Print(), i if i <= done else 0
        mid, foot = x + cell * (i - 0.5) + cell * 0.13, y + h - 5
        tower(page, mid, foot, k, layers=layers, out=holes(layers, off), wood=GOLD if i == focus else WOOD, fine=k > 0.55, shadow=None)
        if off:
            loose(page, off, x + cell * (i - 0.5) - cell * 0.35, foot, k * 0.42, wood=GOLD if i == focus else WOOD, shadow=None, fine=False)
        if flat:
            flatten(page)
        sheets.append(page)
        spots.append((x + cell * (i - 0.5), foot - (layers * HIGH + BACK) * k))
    side_by_side(paper, sheets)
    return spots


def heap(paper: Print, count: int, box: Box, *, first: int = 0, wood=WOOD[0], stained=STAIN[0]) -> int:
    """``count`` blocks seen from their ends, piled up; the ``first`` of them, from the bottom, are plain and the others stained."""
    x, y, w, h = box
    if not 1 <= count <= 78 or not 0 <= first <= count:
        raise BlocksError("要 1–78 根，素色的不能比一共的多")
    base = next(n for n in range(1, 13) if n * (n + 1) // 2 >= count)
    rows, rest = [], count
    while rest:
        rows.append(min(base - len(rows), rest))
        rest -= rows[-1]
    a = min((w - 14) / base, (h - 14) / len(rows) / 0.62, 90)
    if a < 22:
        raise BlocksError("木块太小，数不清；把 box 放大")
    b, d, drawn = a * 0.62, a * 0.14, 0
    middle, floor = x + (w - d) / 2, y + h
    for r, n in enumerate(rows):
        for i in range(n):
            left, top = middle + (i - n / 2) * a + 1, floor - (r + 1) * b + 1
            up, front, side = wood if drawn < first else stained
            paper.fill([(left, top), (left + d, top - d), (left + a - 2 + d, top - d), (left + a - 2, top)], up)
            paper.fill([(left + a - 2, top), (left + a - 2 + d, top - d), (left + a - 2 + d, top + b - 2 - d), (left + a - 2, top + b - 2)], side)
            paper.rect(left, top, a - 2, b - 2, front)
            put(paper, poly(_oval(left + a / 2 - 1, top + b / 2 - 1, a * 0.27, b * 0.27, 20)) - poly(_oval(left + a / 2 - 1, top + b / 2 - 1, a * 0.27 - 2, b * 0.27 - 2, 20)), side)
            drawn += 1
    return drawn
