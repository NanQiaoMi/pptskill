"""Fortune teller's cards, used for plans: a face with a sun, a moon, a star or a tower, and a blue back full of stars.

``face`` and ``back`` lay a card down, ``sun`` and ``moon`` are their big faces. ``risen`` compares numbers by how far a card has been
pulled up, ``dealt`` counts, and ``spread`` turns cards over one after the other.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

from cut_shapes import Shape, blob, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Move = Callable[[Shape], Shape]

NIGHT, DARK, CREAM, GOLD, GOLD_DARK, CORAL = "#171A45", "#0D0F2E", "#FFF1D0", "#F0BA45", "#DB9428", "#F0614B"
VIOLET, VIOLET_LIGHT, TEAL, WINE, DUST = "#3B3F8F", "#5A5FB4", "#4FB3A5", "#8F2A3A", "#4A4FA0"
KINDS = ("sun", "moon", "star", "tower")


class TarotError(ValueError):
    """The cards cannot be laid like this; the message says what to change."""


def star(x: float, y: float, r: float, points: int = 4, deep: float = .28, turn: float = 0) -> Shape:
    return poly([(x + (r if i % 2 == 0 else r * deep) * math.sin(math.pi * i / points + math.radians(turn)), y - (r if i % 2 == 0 else r * deep) * math.cos(math.pi * i / points + math.radians(turn))) for i in range(2 * points)])


def dust(paper, box: Box = (0, 0, 1280, 720), count: int = 60, seed: int = 2, color: str = DUST) -> None:
    """Small stars of the night."""
    q, (x, y, w, h) = random.Random(seed), box
    put(paper, join(star(q.uniform(x + 14, x + w - 14), q.uniform(y + 14, y + h - 14), q.choice((4, 6, 9, 13))) for _ in range(count)), color)


def _edge(w: float, h: float, inset: float, thick: float, r: float) -> list[Shape]:
    """A thin frame as four strips and four corners, without a hole."""
    a, b = w / 2 - inset, h / 2 - inset
    return [rect(-a, -b, 2 * a, thick), rect(-a, b - thick, 2 * a, thick), rect(-a, -b, thick, 2 * b), rect(a - thick, -b, thick, 2 * b), *(star(i * (a - thick), j * (b - thick), r * 1.5) for i in (-1, 1) for j in (-1, 1))]


def _place(x: float, y: float, turn: float) -> Move:
    a = math.radians(turn)
    return lambda s: (s.turn(a) if turn else s).move(x, y)


def back(paper, x: float, y: float, w: float, h: float, turn: float = 0, *, faint: bool = False) -> None:
    """A card face down, its middle on (x, y)."""
    f, r = _place(x, y, turn), w * .06
    put(paper, f(rect(-w / 2 - w * .012, -h / 2 - w * .012, w * 1.024, h + w * .024, r)), DARK)
    put(paper, f(rect(-w / 2, -h / 2, w, h, r)), VIOLET if not faint else "#2A2E6E")
    small, cut = w * .14, rect(-w * .4, -h / 2 + w * .1, w * .8, h - w * .2)
    marks = [star(i * small + (j % 2) * small / 2, j * small * .87, small * .3) for i in range(-3, 4) for j in range(-int(h / small / 1.6), int(h / small / 1.6) + 1)]
    put(paper, f(join([*(m & cut for m in marks), *_edge(w, h, w * .045, max(1.2, w * .012), w * .03)])), GOLD if not faint else VIOLET_LIGHT)


def _flame(r0: float, r1: float, w: float, turn: float) -> Shape:
    at = lambda k: -(r0 + (r1 - r0) * k)  # noqa: E731
    return blob([(-w * .5, -r0), (-w * .72, at(.4)), (w * .05, at(.75)), (-w * .1, -r1), (w * .35, at(.75)), (w * .15, at(.45)), (w * .5, -r0)], 4).turn(math.radians(turn))


def _ray(r0: float, r1: float, w: float, turn: float) -> Shape:
    return poly([(-w / 2, -r0), (0, -r1), (w / 2, -r0)]).turn(math.radians(turn))


def sun(paper, x: float, y: float, r: float, *, lit: int | None = None, turn: float = 0) -> None:
    """The sun with a face, ``r`` the disc. Given ``lit``, it has ten plain rays of which so many shine."""
    f, k = _place(x, y, turn), r / 88
    g = lambda s: f(Shape(s.path.transform(k, 0, 0, k, 0, 0)))  # noqa: E731
    if lit is None:
        put(paper, g(join(_ray(84, 182, 40, i * 30) for i in range(12))), GOLD)
        put(paper, g(join(_flame(84, 164, 34, i * 30 + 15) for i in range(12))), CORAL)
    else:
        rays = [_ray(104, 190, 54, i * 36) for i in range(10)]
        for shapes, color in ((rays[:lit], GOLD), (rays[lit:], VIOLET)):
            if shapes:
                put(paper, g(join(shapes)), color)
    put(paper, g(oval(0, 0, 96, sides=56)), NIGHT)
    put(paper, g(oval(0, 0, 88, sides=56)), GOLD)
    if r < 26:
        put(paper, g(join([oval(-30, -12, 11, sides=10), oval(30, -12, 11, sides=10), stroke([(-26, 26), (0, 38), (26, 26)], 11)])), NIGHT)
        return
    put(paper, g(oval(0, 0, 88, sides=56) & rect(0, -90, 90, 180)), GOLD_DARK)
    put(paper, g(join(blob([(s * 14, -14), (s * 32, -27), (s * 54, -14), (s * 33, -4)], 4) for s in (-1, 1))), CREAM)
    put(paper, g(join(oval(s * 52, 20, 13, sides=20) for s in (-1, 1))), CORAL)
    put(paper, g(join([*(oval(s * 33, -15, 9, sides=16) for s in (-1, 1)), *(stroke([(s * 10, -30), (s * 32, -44), (s * 58, -32)], 6, smooth=True) for s in (-1, 1)), stroke([(-3, -28), (-9, 14), (6, 17)], 5, smooth=True)])), NIGHT)
    put(paper, g(blob([(-25, 38), (-9, 33), (0, 37), (9, 33), (25, 38), (0, 54)], 4)), CORAL)
    put(paper, g(stroke([(-27, 38), (0, 42), (27, 38)], 3.5, smooth=True)), NIGHT)


def moon(paper, x: float, y: float, r: float, turn: float = 0) -> None:
    """A crescent in profile, looking to the left."""
    f, k = _place(x, y, turn), r / 100
    g = lambda s: f(Shape(s.path.transform(k, 0, 0, k, 0, 0)))  # noqa: E731
    inside = blob([(-62, -96), (-26, -66), (-16, -40), (-34, -24), (-50, -2), (-32, 8), (-38, 20), (-30, 30), (-38, 44), (-22, 62), (-58, 98), (-140, 60), (-150, -50)], 5)
    face = oval(0, 0, 100, sides=64) - inside
    put(paper, g(face), CREAM)
    put(paper, g(face - oval(-26, -6, 104, sides=64)), GOLD)
    put(paper, g(join([stroke([(-22, -30), (-8, -37), (8, -30)], 5, smooth=True), stroke([(-22, -16), (-8, -11), (6, -17)], 4, smooth=True)])), NIGHT)
    put(paper, g(oval(8, 12, 12, sides=20)), CORAL)


def tower(paper, x: float, foot: float, high: float, turn: float = 0) -> None:
    """A tower standing on ``foot`` with a light in every window."""
    f, k = _place(x, foot, turn), high / 200
    g = lambda s: f(Shape(s.path.transform(k, 0, 0, k, 0, 0)))  # noqa: E731
    body = poly([(-36, 0), (-29, -150), (29, -150), (36, 0)])
    top = rect(-40, -172, 80, 24) | join(rect(a, -192, 18, 24) for a in (-40, -9, 22))
    put(paper, g(body | top), CREAM)
    put(paper, g((body | top) & rect(6, -200, 50, 200)), GOLD_DARK)
    put(paper, g(join([rect(-9, -128, 18, 30, 9), rect(-9, -82, 18, 30, 9), rect(-13, -38, 26, 38, 11)])), CORAL)


def _ground(w: float, h: float, low: float) -> Shape:
    return blob([(-w * .7, low), (-w * .24, low - h * .07), (0, low - h * .012), (w * .26, low - h * .075), (w * .7, low), (w * .7, h), (-w * .7, h)], 5)


def face(paper, x: float, y: float, w: float, h: float, turn: float = 0, kind: str = "sun", *, plate: bool = True, lit: int | None = None, color: str = NIGHT) -> None:
    """A card face up, its middle on (x, y); ``plate`` keeps a gold strip at the foot for its name."""
    if kind not in KINDS:
        raise TarotError("牌面只能是 " + "、".join(KINDS))
    f, a = _place(x, y, turn), math.radians(turn)
    put(paper, f(rect(-w / 2 - w * .012, -h / 2 - w * .012, w * 1.024, h + w * .024, w * .06)), DARK)
    put(paper, f(rect(-w / 2, -h / 2, w, h, w * .06)), CREAM)
    put(paper, f(rect(-w * .45, -h / 2 + w * .05, w * .9, h - w * .1, w * .03)), color)
    room = rect(-w * .415, -h / 2 + w * .085, w * .83, h - w * .17)
    foot = h / 2 - (w * .21 if plate else w * .085)
    at = lambda u, v: (x + math.cos(a) * u - math.sin(a) * v, y + math.sin(a) * u + math.cos(a) * v)  # noqa: E731
    wide = h > w * 1.25
    if wide and lit is None:
        ground = _ground(w, h, foot - h * .1) & room & rect(-w, -h, 2 * w, h + foot)
        put(paper, f(ground), TEAL if kind in ("sun", "star") else VIOLET)
    mid = -h * (.1 if plate else .19 if lit is not None else .07) if wide else 0
    if kind == "sun":
        if wide and lit is None and w > 150:
            for i in (-1, 0, 1):
                put(paper, f(rect(i * w * .25 - w * .007, foot - h * .1, w * .014, h * .09)), CREAM)
                put(paper, f(join(oval(0, -w * .05, w * .024, w * .05, 14).turn(math.radians(q * 45)).move(i * w * .25, foot - h * .11) for q in range(8))), CREAM if i else CORAL)
                put(paper, f(oval(i * w * .25, foot - h * .11, w * .026, sides=16)), GOLD)
        sun(paper, *at(0, mid), w * (.235 if lit is None else .19), lit=lit, turn=turn)
    elif kind == "moon":
        put(paper, f(join(star(u * w, v * h, w * .055) for u, v in ((-.3, -.33), (.3, -.36), (-.31, -.02), (.32, .06)))), GOLD)
        moon(paper, *at(0, mid), w * .27, turn)
    elif kind == "star":
        put(paper, f(join(star(u * w, v * h, w * .06) for u, v in ((-.3, -.33), (.3, -.33), (-.3, .06), (.3, .06)))), CREAM)
        put(paper, f(star(0, mid, w * .33, 8, .42)), GOLD)
        put(paper, f(star(0, mid, w * .19, 8, .42, 22.5)), CORAL)
    else:
        put(paper, f(join(star(u * w, v * h, w * .055) for u, v in ((-.28, -.34), (.3, -.3), (-.31, -.05)))), GOLD)
        tower(paper, *at(0, foot - h * .07), h * .58, turn)
    if plate:
        put(paper, f(rect(-w * .415, foot, w * .83, w * .125)), GOLD)
    put(paper, f(join(_edge(w, h, w * .07, max(1.2, w * .009), w * .018))), GOLD)


def risen(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A card for each number, pulled up out of the table exactly as far as the number is large; the one that matters shows its face.
    Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise TarotError("要 2–7 个大于 0 的数")
    most, step, foot = max(values), w / len(values), y + h - 6
    wide, tall = min(step * .74, 176), h - 6
    if wide < 44 or tall * min(values) / most < 14:
        raise TarotError("牌太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        high, mid, sheet = tall * v / most, x + step * (i - .5), Print()
        inner, r = Trimmed(sheet, (x - 5, y - 5, w + 10, foot - y + 5)), wide * .06
        edge = max(3, wide * .05)
        put(inner, rect(mid - wide / 2, foot - high, wide, high + r * 3, r), CREAM if i == focus else GOLD)
        put(inner, rect(mid - wide / 2 + edge, foot - high + edge, wide - 2 * edge, high + r * 3, r * .6), WINE if i == focus else VIOLET)
        if i == focus and high > wide * .95:
            sun(inner, mid, foot - high + wide * .5, wide * .17)
        elif i != focus:
            small = wide * .19
            marks = [star(mid + a * small + (b % 2) * small / 2, foot - high + edge + small * (b + .75), small * .3) for a in range(-2, 3) for b in range(int((high - edge) / small) + 1) if abs(a * small + (b % 2) * small / 2) < wide * .36]
            if marks:
                put(inner, join(marks), GOLD)
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    put(paper, rect(x, foot, w, 6), GOLD_DARK)
    return out


def small(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A little card ``w`` wide and half as high again: the sun, or its back."""
    h = w * 1.44
    put(paper, rect(x - w / 2, y - h / 2, w, h, w * .1), CREAM if on else VIOLET_LIGHT)
    put(paper, rect(x - w * .42, y - h / 2 + w * .08, w * .84, h - w * .16, w * .06), WINE if on else VIOLET)
    if on:
        r = w * .17
        put(paper, join(_ray(r * .9, r * 2.05, r * .9, i * 45) for i in range(8)).move(x, y), GOLD)
        put(paper, oval(x, y, r, sides=18), CREAM)
    else:
        put(paper, star(x, y, w * .2), VIOLET_LIGHT)


def dealt(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` cards in rows; the first ``lit`` lie face up. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise TarotError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1.42, 190, across)
    if wide < 22:
        raise TarotError("牌太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        small(sheet, a, b, wide * .86, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def spread(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One card for every step: turned over as far as ``focus``, which lies a little higher, and face down after it. Returns the middle of
    each and the line they lie on."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise TarotError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise TarotError("focus 是第几步，从 1 数起")
    step, now = w / count, focus or count
    wide = min(step * .78, h * .9 / 1.5)
    high = wide * 1.5
    if wide < 46:
        raise TarotError("地方太小，看不清牌面；把 box 放大")
    sheets, out = [], []
    for i in range(1, count + 1):
        mid, sheet = x + step * (i - .5), Print()
        middle = y + h - high / 2 - wide * .02 - (h - high - wide * .04 if i == now else 0)
        if i <= now:
            face(sheet, mid, middle, wide, high, 0, ("moon", "tower", "sun", "star", "moon", "sun")[i - 1], plate=False, color=WINE if i == now else NIGHT)
        else:
            back(sheet, mid, middle, wide, high, 0, faint=True)
        sheets.append(sheet)
        out.append((mid, y + h))
    side_by_side(paper, sheets)
    return out


__all__ = ["CORAL", "CREAM", "DARK", "DUST", "GOLD", "GOLD_DARK", "KINDS", "NIGHT", "Print", "TEAL", "TarotError", "VIOLET", "VIOLET_LIGHT", "WINE", "back", "blob", "dealt", "dust", "face", "join", "moon", "oval", "poly", "put", "rect", "risen", "side_by_side", "small", "spread", "star", "stroke", "sun", "tower"]
