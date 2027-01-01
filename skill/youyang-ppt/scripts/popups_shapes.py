"""An old computer screen: every window is one thing that wants something from you.

``window`` is one of them, ``button``, ``progress``, ``pointer`` and ``alarm`` are what goes with it, ``trail`` is the same window
bouncing down the screen. ``stacks`` compares numbers by how high the windows pile up, ``windows`` counts, ``loading`` fills the bar step by step.
"""

from __future__ import annotations

from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

DESK, FACE, LIGHT, DARK, INK, BLUE, RED, YELLOW, WHITE = "#00716A", "#D6D3CE", "#FFFFFF", "#77736D", "#14120F", "#1733B8", "#D9301A", "#FFF27A", "#FFFFFF"
PALE, PALE_BAR, PALE_DARK, GOLD = "#2C8A83", "#15605A", "#0B5F59", "#FFD02E"


class PopupError(ValueError):
    """This window cannot be opened; the message says what to change."""


def cross(x: float, y: float, w: float, thick: float) -> Shape:
    return stroke([(x, y), (x + w, y + w)], thick, round_ends=False) | stroke([(x + w, y), (x, y + w)], thick, round_ends=False)


def window(paper, x: float, y: float, w: float, h: float, bar: str = BLUE, *, high: float = 26, on: bool = True, face: str | None = None, shut: bool = True) -> None:
    """A window exactly from (x, y) to (x + w, y + h), its frame included; ``high`` is the height of its title bar."""
    e = max(1.0, min(2.5, h / 40))
    put(paper, rect(x, y, w, h), INK if on else PALE_DARK)
    put(paper, rect(x + e, y + e, w - 2 * e, h - 2 * e), face or (FACE if on else PALE))
    if on and h > 24:
        put(paper, rect(x + e, y + e, w - 2 * e, e * 1.2) | rect(x + e, y + e, e * 1.2, h - 2 * e), LIGHT)
    m = e * 2 + (3 if high >= 18 else 1)
    high = min(high, h - 2 * m)
    if high < 2:
        return
    put(paper, rect(x + m, y + m, w - 2 * m, high), bar if on else PALE_BAR)
    if shut and high >= 14:
        c = high - 6
        put(paper, rect(x + w - m - 3 - c, y + m + 3, c, c), FACE if on else PALE)
        put(paper, cross(x + w - m - 3 - c * .74, y + m + 3 + c * .26, c * .48, c * .15), INK if on else PALE_DARK)


def button(paper, x: float, y: float, w: float, h: float, color: str = FACE) -> None:
    put(paper, rect(x, y, w, h), INK)
    put(paper, rect(x + 2, y + 2, w - 4, h - 4), color)
    put(paper, rect(x + 2, y + h - 6, w - 4, 4) | rect(x + w - 6, y + 2, 4, h - 4), DARK)
    put(paper, rect(x + 2, y + 2, w - 8, 3) | rect(x + 2, y + 2, 3, h - 8), LIGHT)


def progress(paper, x: float, y: float, w: float, h: float, share: float, *, blocks: int = 10, on: bool = True) -> None:
    """A bar of ``blocks`` blocks, ``share`` of them filled."""
    put(paper, rect(x, y, w, h), DARK if on else PALE_DARK)
    put(paper, rect(x + 3, y + 3, w - 6, h - 6), WHITE if on else PALE)
    step, full = (w - 12) / blocks, round(blocks * share)
    if full:
        put(paper, join(rect(x + 6 + i * step + 1.5, y + 7, step - 3, h - 14) for i in range(full)), BLUE if on else PALE_DARK)


def pointer(paper, x: float, y: float, k: float = 1.0, *, shade: str | None = None) -> None:
    """The arrow; its tip is on (x, y), at ``k`` = 1 it is 100 high."""
    out = [(0, 0), (0, 82), (19, 64), (33, 98), (49, 91), (35, 59), (62, 59)]
    body = poly([(x + a * k, y + b * k) for a, b in out])
    if shade:
        put(paper, body.move(9 * k, 10 * k) - body, shade)
    put(paper, body, INK)
    put(paper, poly([(x + a * k, y + b * k) for a, b in ((5, 12), (5, 70), (20.5, 55.5), (35.5, 91), (42, 88), (27, 53.5), (49, 53.5))]), WHITE)


def alarm(paper, x: float, y: float, r: float) -> None:
    """The yellow triangle with its exclamation mark, ``r`` from its middle to its tip."""
    tip = lambda k: [(x, y - r * k), (x + r * .98 * k, y + r * .74 * k), (x - r * .98 * k, y + r * .74 * k)]  # noqa: E731
    put(paper, stroke([*tip(.9), tip(.9)[0]], r * .2) | poly(tip(.9)), INK)
    put(paper, stroke([*tip(.84), tip(.84)[0]], r * .1) | poly(tip(.84)), GOLD)
    put(paper, poly([(x - r * .12, y - r * .42), (x + r * .12, y - r * .42), (x + r * .06, y + r * .24), (x - r * .06, y + r * .24)]) | oval(x, y + r * .46, r * .11), INK)


def trail(count: int, x: float, y: float, step: float = 35, pull: float = 9.0, floor: float = 470, spring: float = .86) -> list[Point]:
    """Where a window is while it falls in from (x, y) and bounces to the left."""
    out, fall = [], 0.0
    for _ in range(count):
        out.append((x, y))
        x, fall = x - step, fall + pull
        y += fall
        if y > floor:
            y, fall = floor, -fall * spring
    return out


def pile(paper, x: float, top: float, foot: float, w: float, count: int, bar: str = BLUE) -> None:
    """What can be seen of ``count`` windows behind the one in front: their title bars from ``top`` down to ``foot``."""
    if not count:
        return
    high = (foot - top) / count
    put(paper, rect(x, top, w, foot - top + 2), INK)
    put(paper, join(rect(x + 2, top + i * high + 2, w - 4, high - 2) for i in range(count)), FACE)
    put(paper, join(rect(x + 6, top + i * high + 5, w - 12, high - 7) for i in range(count)), bar)


def stacks(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A pile of windows for each number, exactly as high as the number is large. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise PopupError("要 2–7 个大于 0 的数")
    step, most, foot, out, sheets = w / len(values), max(values), y + h, [], []
    wide = min(step * .76, 210)
    if wide < 34 or h * min(values) / most < 10:
        raise PopupError("窗口太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    for i, v in enumerate(values, 1):
        sheet, mid, high = Print(), x + step * (i - .5), h * v / most
        front = min(high, wide * .5)
        behind = round((high - front) / 17)
        if not behind:  # no room for another title bar: the front window takes the rest, so that the height still is the number
            front = high
        pile(sheet, mid - wide / 2, foot - high, foot - front, wide, behind, RED if i == focus else BLUE)
        window(sheet, mid - wide / 2, foot - front, wide, front, RED if i == focus else BLUE, high=min(20, wide * .13))
        sheets.append(sheet)
        out.append((mid, foot - high))
    side_by_side(paper, sheets)
    return out


def mini(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small window inside a square of ``w`` round (x, y)."""
    a, b, wide, high = x - w * .43, y - w * .35, w * .86, w * .70
    window(paper, a, b, wide, high, high=w * .15, on=on, shut=w > 90)
    if w > 40:
        put(paper, rect(a + wide * .14, b + high * .46, wide * .58, w * .055) | rect(a + wide * .14, b + high * .64, wide * .38, w * .055), DARK if on else PALE_BAR)


def windows(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small windows in rows; the first ``lit`` are open, the rest dimmed. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise PopupError("要 1–100 个，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise PopupError("窗口太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        mini(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def loading(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """The same window once for every step, its bar a little fuller each time; bright at ``focus``, dimmed before and after it. Returns
    the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise PopupError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise PopupError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    wide = min(step * .88, h * 1.12, 300)
    high = wide * .86
    if wide < 70:
        raise PopupError("地方太小，看不清进度条；把 box 放大")
    for i in range(1, count + 1):
        mid, top, on = x + step * (i - .5), y + (h - high) / 2, i == now
        window(paper, mid - wide / 2, top, wide, high, high=wide * .1, on=on)
        progress(paper, mid - wide * .41, top + high * .52, wide * .82, wide * .15, i / count if i <= now else 0, blocks=count * 2, on=on)
        put(paper, rect(mid - wide * .41, top + high * .34, wide * .46, wide * .035), DARK if on else PALE_BAR)
        out.append((mid, top))
    return out


__all__ = ["BLUE", "DARK", "DESK", "FACE", "GOLD", "INK", "LIGHT", "PALE", "PALE_BAR", "PALE_DARK", "PopupError", "Print", "RED", "Shape", "WHITE", "YELLOW", "alarm", "button", "cross", "join", "loading", "mini", "oval", "pile", "pointer", "poly", "progress", "put", "rect", "side_by_side", "stacks", "stroke", "trail", "window", "windows"]
