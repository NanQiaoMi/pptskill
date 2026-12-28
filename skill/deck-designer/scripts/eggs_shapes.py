"""Eggs that hatch when it is time: a whole one is an idea, a chick is one that came out.

``egg`` is whole, cracked or open, ``chick`` sits in its shell or walks, ``carton`` holds twelve. ``laid`` compares numbers by the
height of the eggs, ``brood`` counts those that hatched, and ``hatching`` goes on a little further at every step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from cut_shapes import Shape, drawn, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

YOLK, CREAM, INK, RED, TABLE, SHADE = "#FFD84F", "#FFF1BF", "#4A2408", "#A8180F", "#F0B72B", "#CC9013"
WHITE, TAN, BROWN, SCARLET = "#FFF9EC", "#F3C9A2", "#E5A777", "#E0452F"
DARK = {WHITE: "#DCCDB6", TAN: "#D49C6C", BROWN: "#BE7A49", SCARLET: "#AB2A1B"}
LIGHT = {WHITE: "#FFFFFF", TAN: "#FFE9D3", BROWN: "#F9CFAC", SCARLET: "#FF8F78"}
DOWN, DOWN_DARK, WING, BEAK, BEAK_LIGHT, EYE, CHEEK = "#FFE985", "#F5B81F", "#F59E1B", "#F0701C", "#FF9A3D", "#2A1B12", "#FF9F6B"
CARTON, CARTON_DARK, CARTON_LIGHT, CARTON_DEEP = "#9AA7BC", "#8E9BB0", "#B4BFD0", "#76849B"
STRAW, STRAW_DARK, STRAW_LIGHT = "#C98A3C", "#99611F", "#E8B566"
WIDE = .743  # how wide an egg is for its height


class EggsError(ValueError):
    """The eggs cannot lie like this; the message says what to change."""


def _outline(tall: float) -> Shape:
    """An egg standing on (0, 0)."""
    h, w = tall / 2, tall * WIDE / 2
    p = [(0, -h), (w * .62, -h), (w, -h * .1), (w, h * .28), (w, h * .78), (w * .56, h), (0, h), (-w * .56, h), (-w, h * .78), (-w, h * .28), (-w, -h * .1), (-w * .62, -h), (0, -h)]
    c = lambda q: f"{q[0]:.4f} {q[1] - h:.4f}"  # noqa: E731
    return drawn(f"M{c(p[0])}" + "".join(f"C{c(p[i])} {c(p[i + 1])} {c(p[i + 2])}" for i in (1, 4, 7, 10)) + "Z", 10)


def _teeth(wide: float, y: float, high: float, n: int = 7) -> list[Point]:
    """A broken edge, from left to right."""
    return [(-wide / 2 + wide * k / (n - 1), y + (-high if k % 2 else high) / 2) for k in range(n)]


def egg(paper, x: float, foot: float, tall: float, *, color: str = WHITE, turn: float = 0.0, crack: int = 0, shade: str | None = None) -> None:
    """An egg ``tall`` high standing on (x, foot). ``crack`` 1 is a first crack, 2 a hole with a beak in it."""
    if color not in DARK:
        raise EggsError("鸡蛋只有四种颜色：白、浅褐、褐、红")
    if shade:
        put(paper, oval(x + tall * .07, foot, tall * .36, tall * .055), shade)
    sheet, body = Turned(paper, x, foot, 1, turn), _outline(tall)
    put(sheet, body, color)
    put(sheet, body - body.move(-tall * .078, -tall * .064), DARK[color])
    put(sheet, oval(-tall * .15, -tall * .69, tall * .055, tall * .115, 20, .42), LIGHT[color])
    if crack:
        line = [(-.37, -.42), (-.25, -.5), (-.16, -.4), (-.05, -.53), (.06, -.42), (.15, -.52)] if crack == 1 else [(-.38, -.44), (-.27, -.52), (-.2, -.45)]
        put(sheet, stroke([(a * tall, b * tall) for a, b in line], tall * .018) & body, EYE)
        if crack == 2:
            hole = poly([(a * tall, b * tall) for a, b in ((-.2, -.45), (-.13, -.6), (-.03, -.55), (.06, -.64), (.13, -.54), (.24, -.5), (.17, -.4), (.2, -.31), (.07, -.33), (-.02, -.26), (-.09, -.35))])
            put(sheet, hole, EYE)
            put(sheet, hole & oval(.02 * tall, -.4 * tall, .17 * tall, .15 * tall), DOWN)
            put(sheet, poly([(-.06 * tall, -.48 * tall), (.13 * tall, -.45 * tall), (.0, -.34 * tall)]), BEAK)
            put(sheet, poly([(-.06 * tall, -.48 * tall), (.13 * tall, -.45 * tall), (.03 * tall, -.42 * tall)]), BEAK_LIGHT)


def half_shell(paper, x: float, foot: float, tall: float, *, upper: bool = False, color: str = WHITE, turn: float = 0.0) -> None:
    """Half of an egg that was ``tall`` high: the lower half stands on (x, foot), of the upper one the middle of its edge does."""
    sheet, whole = Turned(paper, x, foot, 1, turn), _outline(tall)
    edge = _teeth(tall * .82, -tall * .45, tall * .07)
    if upper:
        body = (whole & poly([(-tall, -2 * tall), (tall, -2 * tall), (tall, edge[-1][1]), *edge[::-1], (-tall, edge[0][1])])).move(0, tall * .45)
    else:
        body = whole & poly([(-tall, tall), (-tall, edge[0][1]), *edge, (tall, edge[-1][1]), (tall, tall)])
    put(sheet, body, color)
    put(sheet, body - body.move(-tall * .078, -tall * .04), DARK[color])


def chick(paper, x: float, foot: float, k: float = 1.0, *, shell: bool = True, hat: bool | None = None, color: str = WHITE) -> None:
    """A chick on (x, foot), about 280 high at ``k`` = 1: sitting in its shell, or without ``shell`` standing on its own feet."""
    hat = shell if hat is None else hat
    p, y = Turned(paper, x, foot, k), -126 if shell else -128
    if not shell:
        for s in (-1, 1):
            put(p, stroke([(s * 26, y + 90), (s * 28, -5)], 9), BEAK)
            for a in (-17, 0, 17):
                put(p, stroke([(s * 28, -5), (s * 28 + a, -4 if a else -3)], 8), BEAK)
    body = oval(0, y - 46, 66, 72, 48) | oval(0, y + 30, 72, 70, 48)
    for s in (-1, 1):
        put(p, oval(s * 72, y + 8, 22, 38, 28, s * -.42), WING)
    put(p, body, DOWN)
    put(p, body - body.move(-16, -6), DOWN_DARK)
    for s in (-1, 1):
        put(p, oval(s * 27, y - 52, 8.5, 10, 20), EYE)
        put(p, oval(s * 27 - 3, y - 56, 3, sides=10), "#FFFFFF")
        put(p, oval(s * 46, y - 32, 11, 7, 20), CHEEK)
    put(p, poly([(-14, y - 40), (14, y - 40), (0, y - 20)]), BEAK)
    put(p, poly([(-14, y - 40), (14, y - 40), (0, y - 34)]), BEAK_LIGHT)
    if hat:
        half_shell(p, 0, y - 84, 158, upper=True, color=color, turn=-.17)
    if shell:
        half_shell(p, 0, 0, 176, color=color)


def crumbs(paper, spots: Sequence[tuple[float, float, float]], *, shade: str = SHADE, color: str = WHITE) -> None:
    """Bits of shell on the table: where each lies and how it is turned."""
    for x, y, turn in spots:
        bit = poly([(-26, 4), (-12, -12), (2, -2), (16, -14), (28, 6), (4, 16)]).turn(turn).move(x, y)
        put(paper, bit.move(4, 7), shade)
        put(paper, bit, color)


def nest(paper, x: float, foot: float, wide: float) -> None:
    """A nest of straw; whatever is laid before it is drawn sits in it."""
    k = wide / 300
    p = Turned(paper, x, foot, k)
    body = drawn("M-150 -62Q-146 -78 -120 -72Q0 -44 120 -72Q146 -78 150 -62Q146 -4 96 0H-96Q-146 -4 -150 -62Z")
    put(p, body, STRAW)
    for a, b, c, d in ((-140, -50, -20, -30), (-120, -26, 10, -12), (-60, -46, 70, -24), (0, -30, 128, -44), (20, -10, 110, -26), (-90, -8, -10, -4)):
        put(p, stroke([(a, b), ((a + c) / 2, (b + d) / 2 + 7), (c, d)], 5, smooth=True), STRAW_LIGHT)
    for a, b, c, d in ((-150, -64, -170, -82), (148, -60, 172, -76), (-128, -38, 0, -42), (30, -46, 140, -58), (-60, -16, 60, -10), (-100, -68, -118, -88), (106, -66, 122, -86)):
        put(p, stroke([(a, b), ((a + c) / 2, (b + d) / 2 + 4), (c, d)], 5, smooth=True), STRAW_DARK)


def basket(paper, x: float, foot: float, wide: float, *, heap: bool = True) -> None:
    """A basket heaped with eggs."""
    k = wide / 400
    p = Turned(paper, x, foot, k)
    put(p, stroke([(-170, -150), (-150, -300), (0, -372), (150, -300), (170, -150)], 20, smooth=True), STRAW_DARK)
    if heap:
        for a, b, turn, color in ((-104, -120, -.5, TAN), (104, -122, .45, WHITE), (-34, -124, .2, BROWN), (38, -122, -.25, TAN), (-70, -176, .5, WHITE), (66, -178, -.4, BROWN), (0, -196, .08, TAN)):
            egg(p, a, b, 128, color=color, turn=turn)
    body = poly([(-190, -160), (190, -160), (150, 0), (-150, 0)])
    put(p, body, STRAW)
    for row in range(4):
        for col in range(-6, 7):
            put(p, rect(col * 34 - 13 + (17 if row % 2 else 0), -128 + row * 34, 24, 11, 5) & body, STRAW_LIGHT)
    put(p, body - poly([(-240, -170), (164, -170), (124, 4), (-240, 4)]), STRAW_DARK)
    put(p, rect(-204, -172, 408, 26, 12), STRAW_DARK)
    put(p, rect(-204, -172, 408, 12, 6), STRAW_LIGHT)


def carton(paper, x0: float, foot: float, front: Sequence[str | None], back: Sequence[str | None], *, pitch: float = 130.0, chick_at: int | None = None) -> None:
    """An open carton with two rows of eggs, its foot at ``foot``; ``None`` leaves a place free and ``chick_at`` puts a chick into
    that place of the front row (from 0)."""
    n = len(front)
    if not 2 <= n <= 6 or len(back) != n:
        raise EggsError("蛋盒前后两排一样多，每排 2–6 个")
    k = pitch / 130
    p, w = Turned(paper, x0, foot, k), n * 130
    mid = lambda i: 20 + 130 * (i + .5)  # noqa: E731
    lid = drawn(f"M14 -256L34 -360Q38 -378 58 -378H{w - 26}Q{w - 6} -378 {w - 2} -360L{w + 30} -156H2Z")
    put(p, lid, CARTON_DARK)
    put(p, lid & rect(0, -378, w + 60, 12), CARTON_LIGHT)
    for i in range(n):
        put(p, rect(34 + 127 * (i + .5) - 44, -348, 88, 100, 26), CARTON_DEEP)
    for i, color in enumerate(back):
        if color:
            egg(p, mid(i), -170, 140, color=color)
    wall = drawn("M-2 -116V-206" + "".join(f"Q{20 + 130 * i - 16} -230 {20 + 130 * i} -230Q{20 + 130 * i + 16} -230 {20 + 130 * i + 24} -200Q{mid(i)} -164 {130 * i + 126} -200" for i in range(n)) + f"Q{w + 4} -230 {w + 20} -230Q{w + 42} -226 {w + 42} -196V-116Z")
    put(p, wall, CARTON)
    for i, color in enumerate(front):
        if color and i != chick_at:
            egg(p, mid(i), -102, 140, color=color)
    if chick_at is not None:
        chick(p, mid(chick_at), -94, .98)
    face = drawn("M-12 -164" + "".join(f"Q{20 + 130 * i} -182 {42 + 130 * i} -160Q{mid(i)} -120 {128 + 130 * i} -160" for i in range(n)) + f"Q{w + 20} -182 {w + 52} -164L{w + 26} -14Q{w + 22} 0 {w + 6} 0H34Q18 0 14 -14Z")
    put(p, face, CARTON_LIGHT)
    put(p, face & rect(-20, -26, w + 90, 40), CARTON_DARK)
    for i in range(n):
        a = mid(i)
        put(p, drawn(f"M{a - 46} -110Q{a} -86 {a + 46} -110L{a + 34} -36Q{a} -22 {a - 34} -36Z"), CARTON)
        put(p, drawn(f"M{a + 20} -98Q{a + 36} -102 {a + 46} -110L{a + 34} -36Q{a + 26} -31 {a + 14} -29Z"), "#8390A8")


def side_by_side(paper, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def laid(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """An egg for each number, exactly as high as the number is large; all stand on the lower edge of ``box`` and the one that
    matters is red. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise EggsError("要 2–7 个大于 0 的数")
    most, step = max(values), w / len(values)
    tall = min(h - 10, (step - 10) / WIDE)
    if tall < 50 or tall * min(values) / most < 16:
        raise EggsError("鸡蛋太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out, foot = [], [], y + h - 8
    for i, v in enumerate(values, 1):
        sheet, mid = Print(), x + step * (i - .5)
        egg(sheet, mid, foot, tall * v / most, color=SCARLET if i == focus else TAN)
        sheets.append(sheet)
        out.append((mid, foot - tall * v / most))
    put(paper, rect(x, foot, w, 8, 4), STRAW)
    side_by_side(paper, sheets)
    return out


def brood(paper, count: int, hatched: int, box: Box, *, colors: tuple[str, str] = (TAN, WHITE), across: int | None = None) -> None:
    """``count`` eggs in rows; the first ``hatched`` are chicks by now. With ``hatched`` negative none is, and that many of them,
    from the first, are in the second colour."""
    x, y, w, h = box
    pale, out = max(0, -hatched), max(0, hatched)
    if not 1 <= count <= 100 or out > count or pale > count:
        raise EggsError("要 1–100 个，出来的不能比一共的多")
    one, across = max((min(w / n / .9, h / math.ceil(count / n) / 1.14, 210), n) for n in ([min(across, count)] if across else range(1, count + 1)))
    if one < 22:
        raise EggsError("鸡蛋太小，数不清；把 box 放大")
    rows, sheets = math.ceil(count / across), []
    x0, y0 = x + (w - across * one * .9) / 2, y + (h - rows * one * 1.14) / 2
    for i in range(count):
        row, col = divmod(i, across)
        sheet, mid, foot = Print(), x0 + one * .9 * (col + .5), y0 + one * 1.14 * (row + 1) - one * .07
        if i < out:
            chick(sheet, mid, foot, one / 250, shell=False)
        else:
            egg(sheet, mid, foot, one, color=colors[1] if i < pale else colors[0])
        sheets.append(sheet)
    side_by_side(paper, sheets)


def hatching(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A nest for each step: first a whole egg, then a crack, then a beak, at the last one the chick. After ``focus`` the nests are
    still empty."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise EggsError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise EggsError("focus 是第几步，从 1 数起")
    step = w / count
    k = min(step / 330, h / 330, 1.0)
    if k < .22:
        raise EggsError("地方太小，鸡蛋看不清；把 box 放大")
    foot, sheets, out = y + (h + 330 * k) / 2 - 4, [], []
    for i in range(1, count + 1):
        sheet, mid = Print(), x + step * (i - .5)
        if focus is None or i <= focus:
            stage = round((i - 1) / (count - 1) * 3)
            if stage == 3:
                chick(sheet, mid, foot - 24 * k, k, color=WHITE)
            else:
                egg(sheet, mid, foot - 24 * k, 272 * k, color=WHITE if i == focus else TAN, crack=stage)
        nest(sheet, mid, foot, 282 * k)
        sheets.append(sheet)
        out.append((mid, foot - 330 * k))
    side_by_side(paper, sheets)
    return out


__all__ = ["BROWN", "CREAM", "EggsError", "INK", "RED", "SCARLET", "SHADE", "TABLE", "TAN", "WHITE", "YOLK", "basket", "brood", "carton", "chick", "crumbs", "egg",
           "half_shell", "hatching", "laid", "nest", "side_by_side"]
