"""Till receipts: one line for each thing, and a total at the end.

``bill`` is the paper, ``dashes``, ``leaders`` and ``bars`` are what is printed on it. ``slips`` compares numbers by how long the receipt
is that comes out of the till, ``tickets`` counts, and ``printing`` gets one line longer with every step.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from cut_shapes import Shape, join, oval, poly, put, rect, stroke
from cyanotype_shapes import Print
from elevator_shapes import side_by_side
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from jigsaw_shapes import grid

Point = tuple[float, float]
Box = tuple[float, float, float, float]

GREEN, SHADE, MINT, WHITE, INK, RED, GOLD, GREY = "#006B47", "#004F34", "#CDEBDD", "#FFFEFA", "#141414", "#D21F26", "#FFDE59", "#A9A69E"
FAINT, FAINT_DARK, TILL, ROLL = "#2A8A66", "#0E7A55", "#0B3B2A", "#F7A3AE"


class ReceiptError(ValueError):
    """This receipt cannot be printed; the message says what to change."""


def _teeth(x0: float, x1: float, y: float, n: int, high: float) -> list[Point]:
    """A jagged cut from left to right along ``y``; its points stick out by ``high``, half of it to each side."""
    w = (x1 - x0) / n
    return [p for i in range(n) for p in ((x0 + i * w, y - high / 2), (x0 + (i + .5) * w, y + high / 2))] + [(x1, y - high / 2)]


def bill(paper, x0: float, x1: float, y0: float, y1: float, *, top: bool = False, foot: bool = False, wave: float = 2.0, lift: float = 1.0, color: str = WHITE, shade: str | None = SHADE, teeth: float = 9) -> Shape:
    """Receipt paper from (x0, y0) to (x1, y1), its long sides slightly wavy; ``top`` and ``foot`` say where it was torn off. The cut ends
    lie on ``y0`` and ``y1`` on average."""
    n = max(3, round((y1 - y0) / 31))
    side = lambda x, turn: [(x + wave * math.sin(i * .42 + turn), y0 + (y1 - y0) * i / n) for i in range(n + 1)]  # noqa: E731
    left, right, many = side(x0, .4), side(x1, 1.5), max(3, round((x1 - x0) / max(7, teeth * 1.7)))
    if top:
        left[0], right[0] = (left[0][0], y0 - teeth / 2), (right[0][0], y0 - teeth / 2)
    if foot:
        left[-1], right[-1] = (left[-1][0], y1 - teeth / 2), (right[-1][0], y1 - teeth / 2)
    ring = [*left, *(_teeth(left[-1][0], right[-1][0], y1, many, teeth)[1:-1] if foot else []), *right[::-1], *(_teeth(left[0][0], right[0][0], y0, many, teeth)[-2:0:-1] if top else [])]
    body = poly(ring)
    if shade:
        put(paper, body.move(9 * lift, 12 * lift) - body, shade)
    put(paper, body, color)
    return body


def dashes(x0: float, x1: float, y: float, *, on: float = 14, off: float = 9, high: float = 3) -> Shape:
    n = max(2, int((x1 - x0 + off) // (on + off)))
    gap = (x1 - x0 - n * on) / (n - 1)
    return join(rect(x0 + i * (on + gap), y, on, high) for i in range(n))


def leaders(x0: float, x1: float, y: float) -> Shape:
    """The dots between a name and its number."""
    return join(rect(x0 + i * 13, y, 4, 4) for i in range(max(1, int((x1 - x0) // 13))))


def bars(x0: float, x1: float, y: float, h: float, seed: int = 5, parts: int = 190) -> Shape:
    """A barcode exactly from ``x0`` to ``x1``."""
    q, out, unit, at = random.Random(seed), [], (x1 - x0) / parts, 0
    while at < parts - 6:
        w = q.choice((1, 1, 1, 2, 2, 3))
        out.append(rect(x0 + at * unit, y, w * unit, h))
        at += w + q.choice((1, 1, 2, 2, 3))
    return join([*out, rect(x1 - 2 * unit, y, 2 * unit, h)])


def zigzag(paper, x: float, y: float, w: float, fold: float, count: int, *, lean: float = 90) -> None:
    """A receipt so long that it lies folded, ``count`` folds above each other, with its printed lines."""
    for i in range(count):
        a, b = (0, lean) if i % 2 else (lean, 0)
        y0, y1 = y + i * fold, y + (i + 1) * fold
        put(paper, poly([(x + a, y0), (x + a + w, y0), (x + b + w, y1), (x + b, y1)]), "#E4DFD0" if i % 2 else WHITE)
        for k in range(1, 3):
            t = k / 3
            m, v = a + (b - a) * t, y0 + fold * t
            put(paper, rect(x + m + w * .09, v - 4, w * (.34 if (i + k) % 3 else .46), 8) | rect(x + m + w * .74, v - 4, w * .17, 8), GREY)


def slot(paper, x: float, y: float, w: float) -> None:
    """The mouth of the till, its upper lip on ``y``."""
    put(paper, rect(x, y, w, 16, 8), TILL)


def slips(paper, values: Sequence[float], box: Box, *, focus: int | None = None) -> list[Point]:
    """A receipt for each number coming up out of its till, exactly as long as the number is large; the total of the one that matters is
    red. Returns the middle of each and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) <= 0:
        raise ReceiptError("要 2–7 个大于 0 的数")
    step, most, foot, tall = w / len(values), max(values), y + h - 14, h - 20
    wide = min(step * .62, 190)
    if wide < 30 or tall * min(values) / most < 14:
        raise ReceiptError("小票太小，看不清；少放几个、把 box 放大，或者别把相差太多的数放在一起")
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        sheet, mid, high, on = Print(), x + step * (i - .5), tall * v / most, focus in (None, i)
        a, b, top = mid - wide / 2, mid + wide / 2, foot - high
        bill(sheet, a, b, top, foot + 4, top=True, wave=min(2.0, wide / 60), lift=.7 if on else 0, color=WHITE if on else FAINT, shade=SHADE if on else None, teeth=min(9, wide / 9))
        lines, gap = [], 26
        for k in range(int((high - 30) // gap)):
            at = top + 24 + k * gap
            lines.append(rect(a + wide * .12, at, wide * (.30 if k % 3 else .42), 7) | rect(b - wide * .30, at, wide * .18, 7))
        if lines:
            put(sheet, join(lines[1:] or lines), GREY if on else FAINT_DARK)
            if len(lines) > 1:
                put(sheet, rect(a + wide * .12, top + 22, wide * .76, 11), RED if on else FAINT_DARK)
        slot(sheet, mid - wide * .62, foot, wide * 1.24)
        sheets.append(sheet)
        out.append((mid, top))
    side_by_side(paper, sheets)
    return out


def ticket(paper, x: float, y: float, w: float, *, on: bool = True) -> None:
    """A small receipt inside a square of ``w`` round (x, y)."""
    a, b, top, foot = x - w * .33, x + w * .33, y - w * .41, y + w * .41
    bill(paper, a, b, top, foot, top=True, foot=True, wave=0, lift=w / 200 if on else 0, color=WHITE if on else FAINT, shade=SHADE if on else None, teeth=w * .07)
    if w > 40:
        put(paper, join(rect(a + w * .1, top + w * t, w * long, max(2, w * .05)) for t, long in ((.17, .46), (.31, .3), (.45, .38))), INK if on else FAINT_DARK)
    put(paper, rect(a + w * .1, top + w * .6, w * .46, max(3, w * .09)), RED if on else FAINT_DARK)


def tickets(paper, count: int, lit: int, box: Box, *, across: int | None = None) -> list[Point]:
    """``count`` small receipts in rows; the first ``lit`` are printed, the rest pale. Returns their middles."""
    if not 1 <= count <= 100 or not 0 <= lit <= count:
        raise ReceiptError("要 1–100 张，算数的不能比一共的多")
    spots, wide, _ = grid(count, box, 1, 190, across)
    if wide < 24:
        raise ReceiptError("小票太小，数不清；把 box 放大")
    sheets = []
    for i, (a, b) in enumerate(spots):
        sheet = Print()
        ticket(sheet, a, b, wide, on=i < lit)
        sheets.append(sheet)
    side_by_side(paper, sheets)
    return spots


def printing(paper, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """A receipt that comes out of the till, one line longer at every step; at ``focus`` freshly printed, before that pale, and behind it
    the till has not started. Returns the middle of each step and the top of its till."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ReceiptError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ReceiptError("focus 是第几步，从 1 数起")
    step, now, out = w / count, focus or count, []
    wide = min(step * .66, 230)
    line = (h - 46) / (count + .6)
    if wide < 40 or line < 20:
        raise ReceiptError("地方太小，看不出一行行变长；把 box 放大")
    for i in range(1, count + 1):
        mid, on = x + step * (i - .5), i == now
        a, b = mid - wide / 2, mid + wide / 2
        if i <= now:
            bill(paper, a, b, y + 10, y + 30 + line * (i + .3), foot=True, wave=1.6, lift=.7 if on else 0, color=WHITE if on else FAINT, shade=SHADE if on else None, teeth=8)
            for k in range(i):
                at, last = y + 24 + line * (k + .45), k == i - 1
                put(paper, rect(a + wide * .1, at, wide * (.34 if k % 2 else .44), min(16, line * .3)) | rect(b - wide * .3, at, wide * .2, min(16, line * .3)), (RED if last else INK) if on else FAINT_DARK)
        slot(paper, a - wide * .12, y, wide * 1.24)
        out.append((mid, y))
    return out


__all__ = ["FAINT", "FAINT_DARK", "GOLD", "GREEN", "GREY", "INK", "MINT", "Print", "RED", "ROLL", "ReceiptError", "SHADE", "TILL", "WHITE", "bars", "dashes", "join", "leaders", "oval", "poly", "printing", "put", "rect", "side_by_side", "bill", "slips", "slot", "stroke", "ticket", "tickets", "zigzag"]
