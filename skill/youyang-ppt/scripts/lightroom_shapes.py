"""An empty room with a hole in the wall: the light that comes in colours everything.

Light is laid down in many flat steps, one inside the other, so there are no gradients. ``wall`` is lit from one point, ``window`` is
the hole with the sky in it, ``room`` a whole room seen from its corner. ``doors`` compares numbers, ``panes`` counts and ``opening``
raises a blind step by step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect
from cyanotype_shapes import Print, mix
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PEACH, ROSE, INK, WINE, RIM = "#FFC9AE", "#FFE7D9", "#4B0A2C", "#9C0F3C", "#FFF6E0"
SHUT, SHUT_DARK, RECESS = "#F2A090", "#E08279", "#8C1F52"
WARM = ((0, "#3A0722"), (.18, "#6B1540"), (.38, "#B93A68"), (.55, "#E7687A"), (.7, "#FA9388"), (.85, "#FFB698"), (1, "#FFDCC0"))
SKY = ((0, "#A9E4EC"), (.55, "#D3F3EC"), (1, "#FFF7DC"))
DUSK = ((0, "#2B3C7E"), (.5, "#A06AA0"), (1, "#FFB08A"))


class LightroomError(ValueError):
    """The room cannot be lit like this; the message says what to change."""


def tone(light: float, ramp: Sequence[tuple[float, str]] = WARM) -> str:
    """The colour of a wall with so much light on it, from 0 (night) to 1."""
    light = min(1.0, max(0.0, light))
    for (a, low), (b, high) in zip(ramp, ramp[1:]):
        if light <= b:
            return mix(low, high, (light - a) / (b - a))
    return ramp[-1][1]


def wall(paper, box: Box, x: float, y: float, light: float, *, fall: float = .3, reach: float | None = None, wide: float = 1.25, steps: int = 18) -> None:
    """A wall with ``light`` on it around (x, y), darker by ``fall`` at ``reach`` and beyond."""
    cut, reach = Trimmed(paper, box), reach or max(box[2], box[3]) * .8
    paper.rect(*box, tone(light - fall))
    for i in range(1, steps + 1):
        r = reach * (1 - (i - .5) / steps)
        cut.fill([(x + r * wide * math.cos(a), y + r * math.sin(a)) for a in (2 * math.pi * k / 72 for k in range(72))], tone(light - fall * (1 - i / steps) ** 1.15))


def sky(paper, box: Box, ramp: Sequence[tuple[float, str]] = SKY, steps: int = 14) -> None:
    x, y, w, h = box
    steps = max(3, min(steps, int(h / 5)))
    for i in range(steps):
        paper.rect(x, y + h * i / steps, w, h * (steps - i) / steps, tone(i / (steps - 1), ramp))


def window(paper, x: float, y: float, w: float, h: float, *, rim: float = 4, ramp: Sequence[tuple[float, str]] = SKY) -> None:
    """A hole in the wall, (x, y) its top left corner."""
    paper.rect(x - rim, y - rim, w + 2 * rim, h + 2 * rim, RIM)
    sky(paper, (x, y, w, h), ramp)


def person(x: float, foot: float, high: float) -> Shape:
    """Somebody seen from behind, standing at (x, foot)."""
    k = high / 100
    body = [(-13, -77), (0, -84), (13, -77), (16, -36), (10, -33), (9, 0), (1.5, 0), (0, -34), (-1.5, 0), (-9, 0), (-10, -33), (-16, -36)]
    return join([oval(x, foot - 92 * k, 7.6 * k, 8.4 * k, sides=24), poly([(x + a * k, foot + b * k) for a, b in body])])


def beam(paper, x: float, foot: float, wide: float, end: float, lean: float, spread: float, color: str) -> None:
    """The patch of light that falls on the floor from an opening ``wide`` across, down to ``end``."""
    paper.fill([(x - wide / 2, foot), (x + wide / 2, foot), (x + wide / 2 * spread + lean, end), (x - wide / 2 * spread + lean, end)], color)


def room(paper, left: float, top: float, foot: float, x: float, y: float, light: float = .97, *, box: Box = (0, 0, 1280, 720), fall: float = .4, reach: float = 860) -> None:
    """A room seen from its left corner, lit from (x, y): the back wall begins at ``left`` and stands between ``top`` and ``foot``."""
    a, b, w, h = box
    wall(paper, (left, top, a + w - left, foot - top), x, y, light, fall=fall, reach=reach, steps=24)
    wall(paper, (a, foot, w, b + h - foot), x, foot - 20, light - .1, fall=fall + .04, reach=reach * .9, wide=1, steps=20)
    n = 12
    for i in range(n):
        k = i / n
        paper.fill([(a + left * k, b + top * k), (left, top), (left, foot), (a + left * k, b + h - (b + h - foot) * k)], tone(light - fall - .16 + .16 * k))
    for i in range(n // 2):
        k = i / (n // 2)
        paper.fill([(a + left * k, b + top * k), (a + w, b + top * k), (a + w, top), (left, top)], tone(light - fall - .18 + .1 * k))


def pane(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small window in the middle of a place ``w`` wide: open to the sky, or shut."""
    a, b = w * .64, w * .76
    if on:
        window(paper, x - a / 2, y - b / 2, a, b, rim=max(1.5, w * .04))
    else:
        paper.rect(x - a / 2, y - b / 2, a, b, SHUT)
        paper.rect(x - a / 2, y - b / 2, a, b * .16, SHUT_DARK)


def doors(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A doorway for each number, exactly as high as the number is large; daylight comes through the one that matters, the others are
    shut. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise LightroomError("要 2–7 个大于 0 的数")
    step, most, foot, spots, sheets = w / len(values), max(values), y + h - 38, [], []
    wide = min(step * .62, 170)
    if wide < 24 or (foot - y) * min(values) / most < 12:
        raise LightroomError("门太矮或太窄，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, value in enumerate(values):
        mid, top, sheet = x + step * (i + .5), foot - (foot - y - 4) * value / most, Print()
        if focus is None or i + 1 == focus:
            beam(sheet, mid, foot, wide, y + h, 0, min(1.5, step / wide), RIM)
            sheet.rect(mid - wide / 2, top, wide, foot - top, RIM)
            sky(sheet, (mid - wide / 2 + 5, top + 5, wide - 10, foot - top - 5))
        else:
            sheet.rect(mid - wide / 2, top, wide, foot - top, SHUT)
            sheet.rect(mid + wide * .3, (top + foot) / 2 - 3, 8, 6, SHUT_DARK)
        spots.append((mid, top))
        sheets.append(sheet)
    paper.rect(x, foot - 2, w, 4, INK)
    side_by_side(paper, sheets)
    return spots


def panes(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` windows in rows; the sky is in the first ``lit``, the rest are shut. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise LightroomError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 16:
        raise LightroomError("窗太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheets.append(Print())
        pane(sheets[-1], a, b, wide, on=i < lit)
    side_by_side(paper, sheets)
    return spots


def opening(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same window at every step, its blind raised higher each time; open at ``focus``, still shut after it. Returns the middle of
    each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise LightroomError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise LightroomError("focus 是第几步，从 1 数起")
    step, now, spots = w / count, focus or count, []
    wide = min(step * .72, h * .74)
    high = min(h - 16, wide * 1.3)
    if wide < 60:
        raise LightroomError("地方太小，看不出开了多少；把 box 放大")
    top = y + (h - high) / 2
    for i in range(count):
        mid, open_ = x + step * (i + .5), (i + 1) / now if i < now else 0
        a, b = mid - wide / 2, top
        if i == now - 1:
            wall(paper, (max(x, mid - step * .49), y, step * .98, h), mid, y + h / 2, 1, fall=.22, reach=step * .62, wide=1, steps=9)
        if open_:
            window(paper, a, b, wide, high)
            if open_ < 1:
                paper.rect(a, b, wide, high * (1 - open_), RECESS)
                paper.rect(a, b + high * (1 - open_) - 7, wide, 7, INK)
        else:
            paper.rect(a, b, wide, high, SHUT)
            paper.rect(a, b + high - 7, wide, 7, SHUT_DARK)
        spots.append((mid, b))
    return spots


__all__ = ["DUSK", "INK", "LightroomError", "PEACH", "Print", "RECESS", "RIM", "ROSE", "SHUT", "SHUT_DARK", "SKY", "WARM", "WINE", "beam", "blob", "doors", "opening", "oval", "pane", "panes", "person", "poly", "put", "rect", "room", "side_by_side", "sky", "tone", "wall", "window"]
