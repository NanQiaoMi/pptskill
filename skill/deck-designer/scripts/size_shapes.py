#!/usr/bin/env python3
"""Words as big as their numbers: the plain arithmetic behind the ``size_*`` materials of texture_kit.

One rule: two values compare as their font sizes compare. Nothing is drawn as an outline; every word stays live text,
so the sizes also have to respect the frame the export engine puts around a line of text: it reaches
``FRAME_UP`` × size above the baseline and ``FRAME_DOWN`` × size below it and may not leave the page.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Sequence

Box = tuple[float, float, float, float]
Measure = Callable[[str], float]  # width of a text at size 1

PAGE_H = 720.0
FRAME_UP, FRAME_DOWN = 0.85, 0.35  # the engine's text frame, in font sizes
FRAME_ROOM = 1.06  # and its frames are this much wider than the words
INK_UP, INK_DOWN = 0.86, 0.10  # what a heavy Chinese character really covers
DIGIT_UP = 0.74  # figures and capitals stand on the baseline
SMALLEST = 28.0
LARGEST = PAGE_H / (FRAME_UP + FRAME_DOWN)  # 600 px: a taller line cannot stay on the page
CLOSEST = 1.1  # values nearer than this look the same as type
WAYS = ("row", "lead", "stairs")


class SizeError(ValueError):
    """The words cannot be set this way; the message says what to change."""


@dataclass(frozen=True)
class Word:
    item: int
    text: str
    x: float
    y: float  # baseline
    size: float


@dataclass(frozen=True)
class Placed:
    word: Word
    note: Word | None


def ink(text: str) -> tuple[float, float]:
    """Ink above and below the baseline, in font sizes."""
    if any(ord(c) > 0x2E7F for c in text):
        return INK_UP, INK_DOWN
    return DIGIT_UP, 0.2 if any(c in "gjpqy,;" for c in text) else 0.0


def check(values: Sequence[float]) -> None:
    """Sizes only tell values apart that differ by a tenth or more."""
    if not 2 <= len(values) <= 6:
        raise SizeError("要比的词有 2–6 个")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 for v in values):
        raise SizeError("每个词的 value 要是大于 0 的数字")
    ranked = sorted(set(values))
    for low, high in zip(ranked, ranked[1:]):
        if high / low < CLOSEST:
            raise SizeError(f"{low:g} 和 {high:g} 差不到一成，字号看不出差别；请改用条形图，或直接写出数字")


def _laid(scale: float, values: Sequence[float], texts: Sequence[str], notes: Sequence[str], box: Box, note: float, gap: float, measure: Measure, way: str) -> tuple[list[Placed], float, float]:
    """The words at ``scale`` px per unit, and the right and lower end of their frames."""
    left, top = box[0], box[1]
    sizes = [v * scale for v in values]
    inks = [ink(text) for text in texts]
    up = [size * share[0] for size, share in zip(sizes, inks)]
    out: list[Placed] = []
    right = low = 0.0
    x = left
    y = top + max(max(up) if way == "row" else up[0], FRAME_UP * (max(sizes) if way == "row" else sizes[0]))
    for i, (size, text, label) in enumerate(zip(sizes, texts, notes)):
        if i and (way == "stairs" or (way == "lead" and i == 1)):
            y += sizes[i - 1] * inks[i - 1][1] + (gap + max(up[1:]) if way == "lead" else up[i])
            x = left if way == "lead" else x
        word = Word(i, text, x, y, size)
        end = x + size * measure(text)
        level = y - up[i] / 2 + note * 0.35 if way == "stairs" else y  # on a stair the next word needs the room at the foot
        tag = Word(i, label, end + note * 0.6, level, note) if label else None
        after = tag.x + note * measure(label) if tag else end
        frame = max(x + size * measure(text) * FRAME_ROOM, tag.x + note * measure(label) * FRAME_ROOM if tag else 0)
        out.append(Placed(word, tag))
        right, low = max(right, frame), max(low, y + FRAME_DOWN * size)
        x = end if way == "stairs" else after + gap
    return out, right, low


def lay(values: Sequence[float], texts: Sequence[str], notes: Sequence[str], box: Box, measure: Measure, *, way: str = "row", note: float = 36, gap: float = 28, scale: float | None = None) -> tuple[float, list[Placed]]:
    """Set every word at ``value × scale`` px, as large as the box allows. Returns the scale and the words.

    ``row``: one baseline. ``lead``: the first word on a line of its own, the others below it.
    ``stairs``: each word starts where the one before it ends, one step down; its note stands at mid height.
    """
    check(values)
    if way not in WAYS:
        raise SizeError(f"way 要是 {'、'.join(WAYS)} 之一")

    def fits(k: float) -> bool:
        placed, right, low = _laid(k, values, texts, notes, box, note, gap, measure, way)
        return right <= box[0] + box[2] + 1e-6 and low <= box[1] + box[3] + 1e-6 and all(
            p.word.size <= LARGEST for p in placed
        )

    if scale is None:
        small, large = 0.0, LARGEST / max(values)
        if fits(large):
            small = large
        for _ in range(50):
            middle = (small + large) / 2
            small, large = (middle, large) if fits(middle) else (small, middle)
        scale = small
    elif not fits(scale):
        raise SizeError(f"scale {scale:g} 放不下；调小 scale，或把 box 放大")
    if min(values) * scale < SMALLEST - 0.05:
        raise SizeError(f"最小的字只有 {min(values) * scale:.0f}px，低于 {SMALLEST:g}px 看不清；把最小的几项合并，或换一种排法、放大 box")
    placed = _laid(scale, values, texts, notes, box, note, gap, measure, way)[0]
    row = placed if way == "row" else placed[1:] if way == "lead" else []
    if len(row) > 1:  # one line of words runs from edge to edge
        last = row[-1].note or row[-1].word
        slack = max(0.0, box[0] + box[2] - last.x - last.size * measure(last.text) * FRAME_ROOM) / (len(row) - 1)
        row = [Placed(replace(p.word, x=p.word.x + i * slack), replace(p.note, x=p.note.x + i * slack) if p.note else None) for i, p in enumerate(row)]
    return scale, [*placed[: len(placed) - len(row)], *row] if row else placed


def wall(rows: Sequence[str], box: Box, measure: Measure, *, lead: str = "", gap: float = 16) -> list[Word]:
    """Rows of words set to one common width, so each row's size follows from its length.

    ``lead`` stands in front of all rows, exactly as tall as they are together. Item 0 is the lead (or the first row).
    """
    if not (2 if not lead else 1) <= len(rows) <= 5 or not all(r.strip() for r in rows):
        raise SizeError("rows 要有 2–5 行（有 lead 时 1–5 行），不能有空行")
    tall_one = INK_UP + INK_DOWN
    slope = sum(tall_one / measure(r) for r in rows)  # height of the rows for every px of their width
    gaps = gap * (len(rows) - 1)
    front = measure(lead) / tall_one if lead else 0.0
    side = gap if lead else 0.0

    def frame(wide: float) -> tuple[float, float]:
        tall = wide * slope + gaps
        last = tall / tall_one if lead else wide / measure(rows[-1])  # the frame of the lowest line reaches below its ink
        return front * tall + side + wide * FRAME_ROOM, tall + (FRAME_DOWN - INK_DOWN) * last

    small, large = 0.0, box[2]
    for _ in range(50):
        wide = (small + large) / 2
        right, low = frame(wide)
        small, large = (wide, large) if right <= box[2] and low <= box[3] else (small, wide)
    wide = small
    if wide < 1:
        raise SizeError("box 太小，放不下这几行")
    tall = wide * slope + gaps
    left, top = box[0], box[1]
    out: list[Word] = []
    if lead:
        size = tall / tall_one
        out.append(Word(0, lead, left, top + INK_UP * size, size))
        left += front * tall + side
    y = top
    for row in rows:
        size = wide / measure(row)
        out.append(Word(len(out), row, left, y + INK_UP * size, size))
        y += tall_one * size + gap
    if min(w.size for w in out) < SMALLEST - 0.05:
        raise SizeError(f"最长的一行只有 {min(w.size for w in out):.0f}px，低于 {SMALLEST:g}px；把它拆成两行或删短")
    return out
