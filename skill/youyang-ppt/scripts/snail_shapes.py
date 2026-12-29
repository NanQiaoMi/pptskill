"""A snail on a branch: slow, and always on its way; the shining trail behind it is how far it has come.

``snail`` creeps along with its nose exactly where it is told, ``branch`` is the road with its marks. ``climbs`` compares numbers by how
high each snail has climbed, ``snails`` counts, and ``crawling`` puts the snail at one of the steps along the branch.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

from cut_shapes import Shape, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

LILAC, PALE, INK, WINE, MOON = "#C8B4F3", "#E4DAFB", "#2E1A4A", "#8F0F31", "#FFF0C9"
SKIN, SKIN_DARK, MOUTH, CHEEK, WHITE = "#FFD9A0", "#E3A865", "#8E4A2A", "#FF9C8A", "#FFFFFF"
SHELL, SWIRL, MAUVE, MAUVE_SWIRL = "#E5533D", "#FFC64D", "#9C86CF", "#C3B2EA"
WOOD, WOOD_DARK, TRAIL, LEAF, LEAF_DARK, LEAF_LIGHT, FLAG = "#8A5A3B", "#63391F", "#F9F5FF", "#56B878", "#3E9B5F", "#A4DDB5", "#E5383B"
SIDES = {SHELL: (SWIRL, "#AE2F22", "#FFB0A0"), MAUVE: (MAUVE_SWIRL, "#7A64AE", "#D9CDF3")}
LONG = 352.0  # from the tip of its tail to its nose


class SnailError(ValueError):
    """The snail cannot do this; the message says what to change."""


@functools.lru_cache(maxsize=4)
def _coil(fine: int) -> Shape:
    """The line on the shell: its two edges, and a round end inside and outside."""
    at = lambda t: (6 + 106 * (1 - t / 46) * math.cos(t * .36 + .5), 4 + 106 * (1 - t / 46) * math.sin(t * .36 + .5))  # noqa: E731
    outer, inner = [], []
    for i in range(fine + 1):
        t = 41 * i / fine
        (x, y), (u, v) = at(t), at(t + .01)
        long = math.dist((x, y), (u, v))
        a, b = (v - y) / long * 9.5, (x - u) / long * 9.5
        outer.append((x + a, y + b))
        inner.append((x - a, y - b))
    return poly([*outer, *reversed(inner)]) | oval(*at(0), 9.5, sides=20) | oval(*at(41), 9.5, sides=20)


def shell(paper, x: float, y: float, k: float = 1.0, *, color: str = SHELL) -> None:
    """The shell, 252 across at ``k`` = 1, its middle on (x, y)."""
    if color not in SIDES:
        raise SnailError("壳只有橘红和灰紫两种颜色")
    p, (swirl, dark, light) = Turned(paper, x, y, k), SIDES[color]
    whole = oval(0, 0, 126, sides=60 if k > .3 else 30)
    put(p, whole, color)
    put(p, whole - whole.move(-12, -14), dark)
    put(p, _coil(120 if k > .4 else 72 if k > .3 else 48), swirl)
    put(p, oval(-62, -78, 24, 11, 18, math.radians(-40)), light)


def snail(paper, x: float, foot: float, k: float = 1.0, *, turn: float = 0.0, flip: bool = False, color: str = SHELL, plain: str | None = None) -> None:
    """A snail with its nose exactly on ``x`` and its foot on ``foot``, 352 long and 272 high at ``k`` = 1; it looks to the right. With
    ``turn`` it goes round its nose."""
    p = Turned(paper, x, foot, k, turn, flip)
    body = drawn("M-352 0Q-282 -30 -222 -58H-122Q-96 -70 -86 -128Q-76 -172 -36 -170Q4 -164 0 -120Q-6 -60 -34 -16Q-44 0 -70 0Z", 8 if k > .3 else 4)
    horns = [((-50, -150), (-66, -236)), ((-24, -150), (-12, -240))]
    if plain:
        whole = body | oval(-186, -146, 126, sides=50)
        for a, b in horns:
            whole = whole | stroke([a, b], 11) | oval(*b, 14, sides=18)
        put(p, whole, plain)
        return
    for i, (a, b) in enumerate(horns):
        put(p, stroke([a, ((a[0] + b[0]) / 2 + 2, (a[1] + b[1]) / 2), b], 11, smooth=True, fine=4), SKIN if i else SKIN_DARK)
        put(p, oval(*b, 14, sides=22 if k > .3 else 12), WHITE)
        put(p, oval(b[0] + 3, b[1], 7, sides=14 if k > .3 else 8), INK)
    put(p, body, SKIN)
    put(p, body - body.move(-7, -10), SKIN_DARK)
    put(p, oval(-28, -104, 12, 8, 16), CHEEK)
    put(p, stroke([(-24, -84), (-14, -82), (-5, -90)], 5, smooth=True, fine=3), MOUTH)
    shell(p, -186, -146, 1, color=color)
    put(p, stroke([(-66, -70), (-102, -26), (-202, -16), (-266, -44)], 12, smooth=True), SIDES[color][1])


def leaf(paper, x: float, y: float, long: float, turn: float, *, color: str = LEAF) -> None:
    """A leaf whose stalk is at (x, y); ``turn`` in degrees."""
    p = Turned(paper, x, y, long / 100, math.radians(turn))
    whole = drawn("M0 0Q40 -42 100 0Q40 42 0 0Z", 8)
    put(p, whole, color)
    put(p, whole & rect(0, 0, 100, 60), LEAF_DARK if color == LEAF else mix(color, INK, .25))
    put(p, stroke([(5, 0), (84, 0)], 2.6), LEAF_LIGHT)


def branch(paper, x0: float, x1: float, y: float, thick: float = 30, *, upto: float | None = None, start: float | None = None) -> None:
    """A branch with its upper side on ``y``; the part from ``start`` to ``upto`` shines."""
    line = [(x0 + (x1 - x0) * i / 24, y + thick + thick * .16 * math.sin(i * 1.1)) for i in range(25)]
    whole = poly([(x0, y), (x1, y), *reversed(line)])
    put(paper, whole, WOOD)
    put(paper, whole - whole.move(0, -thick * .36), WOOD_DARK)
    if upto is not None:
        put(paper, stroke([(x0 + 12 if start is None else start, y + thick * .2), (upto, y + thick * .2)], thick * .28), TRAIL)


def marks(paper, x0: float, per: float, count: int, y: float, every: int = 4) -> list[Point]:
    """``count`` + 1 marks under a branch, a longer one at ``every``; returns where the longer ones end."""
    out = []
    for i in range(count + 1):
        long = 26 if i % every == 0 else 16
        put(paper, rect(x0 + per * i - 2.5, y, 5, long, 2), INK)
        if i % every == 0:
            out.append((x0 + per * i, y + long))
    return out


def goal(paper, x: float, foot: float, k: float = 1.0) -> None:
    put(paper, rect(x - 4 * k, foot - 110 * k, 8 * k, 110 * k, 3 * k), INK)
    put(paper, poly([(x + 4 * k, foot - 108 * k), (x + 72 * k, foot - 84 * k), (x + 4 * k, foot - 60 * k)]), FLAG)


def climbs(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A stalk for each number, exactly as high as the number is large, with a snail that has climbed to its top; the shell of the one
    at ``focus`` is red. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise SnailError("要 2–7 个大于 0 的数")
    most, step, foot, tall = max(values), w / len(values), y + h - 10, h - 10
    k = min(step * .74 / 300, tall * min(values) / most / (LONG + 14), .72)
    if k < .13:
        raise SnailError("蜗牛太小，看不清；少放几只、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), tall * v / most
        thick, on = max(10, 30 * k), focus in (None, i)
        side = mid + 118 * k
        stalk = rect(side, foot - high, thick, high, thick * .3)
        put(sheet, stalk, LEAF_DARK)
        put(sheet, stalk & rect(side + thick * .62, foot - high, thick * .38, high), LEAF)
        put(sheet, rect(side, foot - high + LONG * k * .6, thick * .34, max(1, high - LONG * k * .6)), TRAIL)
        leaf(sheet, side + thick * .8, foot - high * .42, min(110 * k + 24, high * .5, (step / 2 - 118 * k - thick * .8) * 1.1), -32)
        snail(sheet, side, foot - high, k, turn=math.radians(-90), flip=False, color=SHELL if on else MAUVE)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 10, 4), WOOD_DARK)
    return out


def snails(paper, count: int, lit: int, box: Box, *, colors: tuple[str | None, str | None] = (SHELL, None), across: int | None = None) -> list[Point]:
    """``count`` small snails in rows, the first ``lit`` with the first shell, the rest with the second; None has gone into its shell.
    Returns where they stand."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise SnailError("要 1–100 只，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, .84, 190, across)
    if wide < 26:
        raise SnailError("蜗牛太小，数不清；把 box 放大")
    k, sheets = wide * .88 / LONG, []
    for i, (a, b) in enumerate(spots):
        sheet, color = Print(), colors[0] if i < lit else colors[1]
        if color:
            snail(sheet, a + LONG * k / 2, b + 130 * k, k, color=color)
        else:
            shell(sheet, a - 10 * k, b + 4 * k, k, color=MAUVE)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return [(a, b + 130 * k) for a, b in spots]


def crawling(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One branch with a post for each step and a flag at the last; the snail has come to the one at ``focus``, and its trail shines as
    far as that. Returns the middle of each step and the top of its post."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise SnailError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise SnailError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    k = min(step * .92 / LONG, (h - 60) / 272)
    if k < .22:
        raise SnailError("地方太小，蜗牛看不清；把 box 放大")
    foot, out = y + (h + 272 * k) / 2 - 24, []
    spots = [x + step * (i - .5) for i in range(1, count + 1)]
    nose = spots[now - 1] + LONG * k / 2
    branch(paper, x, x + w, foot, 30, upto=nose - LONG * k * .8)
    for i, mid in enumerate(spots, 1):
        if i < now:
            leaf(paper, mid, foot + 3, 92 * k + 30, -68)
            leaf(paper, mid, foot + 3, 74 * k + 24, -122)
        elif i > now:
            if i == count:
                goal(paper, mid, foot, max(.8, 1.6 * k))
            else:
                put(paper, rect(mid - 4, foot - 60 * k - 20, 8, 60 * k + 20, 3), INK)
        put(paper, oval(mid, foot + 15, 9, sides=18), WHITE if i <= now else MAUVE)
        out.append((mid, foot - 272 * k if i == now else foot - 100 * k))
    snail(paper, nose, foot + 3, k)
    return out


__all__ = ["FLAG", "INK", "LEAF", "LILAC", "MAUVE", "MOON", "PALE", "SHELL", "SnailError", "WHITE", "WINE", "branch", "climbs", "crawling", "goal", "leaf", "marks", "shell", "side_by_side", "snails"]
