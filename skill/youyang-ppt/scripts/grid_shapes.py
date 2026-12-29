#!/usr/bin/env python3
"""Blocks on one large grid (M18): a square, a quarter disc and a right triangle, one block to a cell.

    grid_shapes.py count <deck>          # how many blocks of each colour every page really has

A picture is written the way it looks, one character for one cell::

    ◜◝·      ■ a full cell; ◜◝◞◟ a quarter disc, round at that corner;
    ■■◤      ◤◥◣◢ a right triangle, square at that corner; · or a space: an empty cell

One cell is one share: ``cells_for`` turns a value into whole cells and refuses to round in silence.
Pure functions, no drawing library; ``texture_kit`` (``tiles``, ``assemble``) puts the paths on the page.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from xml.etree import ElementTree as ET

W, H = 1280.0, 720.0
QUARTERS, TRIANGLES, EMPTY = "◜◝◞◟", "◤◥◢◣", "· ."
_CORNER = {glyph: corner for family in (QUARTERS, TRIANGLES) for corner, glyph in enumerate(family)}  # clockwise from top left


class GridError(ValueError):
    pass


@dataclass(frozen=True)
class Block:
    col: int
    row: int
    glyph: str = "■"
    mark: str = "a"  # which colour: a and b are plain, f is the focus

    @property
    def kind(self) -> str:
        return "square" if self.glyph == "■" else "quarter" if self.glyph in QUARTERS else "triangle"


def _n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".") if round(value, 2) % 1 else f"{value:.0f}"


def read(rows: Sequence[str], marks: Sequence[str] | None = None) -> list[Block]:
    """The blocks of a drawn picture; ``marks`` gives every cell its colour letter, in the same layout."""
    if not rows or not all(isinstance(r, str) for r in rows):
        raise GridError("画面要写成几行字，一个字一格，例如 [\"◜◝\", \"■◤\"]")
    out = []
    for r, line in enumerate(rows):
        for c, glyph in enumerate(line):
            if glyph in EMPTY:
                continue
            if glyph != "■" and glyph not in _CORNER:
                raise GridError(f"第 {r + 1} 行的「{glyph}」不是积木；只能用 ■、{QUARTERS}、{TRIANGLES}，空格写 ·")
            mark = "a"
            if marks is not None:
                mark = marks[r][c] if r < len(marks) and c < len(marks[r]) else ""
                if mark not in ("a", "b", "f"):
                    raise GridError(f"第 {r + 1} 行第 {c + 1} 格有积木却没写颜色；颜色只有 a、b、f 三种")
            out.append(Block(c, r, glyph, mark))
    if not out:
        raise GridError("画面里一块积木也没有")
    return out


def size(blocks: Iterable[Block]) -> tuple[int, int]:
    """Columns and rows from the first cell of the picture."""
    blocks = list(blocks)
    return max(b.col for b in blocks) + 1, max(b.row for b in blocks) + 1


def outline(block: Block, x: float, y: float, cell: float, gap: float = 3.0) -> str:
    """One block as a closed path; ``gap`` is the paper left on each side, so that blocks can be counted.

    A block that runs over the edge of the page stops there. Only a square can lose more than a tenth.
    """
    left, top = x + block.col * cell + gap, y + block.row * cell + gap
    x0, y0 = max(0.0, left), max(0.0, top)
    x1, y1 = min(W, left + cell - 2 * gap), min(H, top + cell - 2 * gap)
    whole = cell - 2 * gap
    if whole <= 0 or x1 <= x0 or y1 <= y0:
        raise GridError("积木整块落在页面外，或者格子比缝还小")
    if block.glyph == "■":
        return f"M{_n(x0)} {_n(y0)}H{_n(x1)}V{_n(y1)}H{_n(x0)}Z"
    if min(x1 - x0, y1 - y0) < 0.9 * whole:
        raise GridError("圆角块和三角块不能被页边切掉一成以上，会走样；挪进来，或者换成方块")
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    at = [f"{_n(px)} {_n(py)}" for px, py in (corners[(_CORNER[block.glyph] + i) % 4] for i in range(4))]
    if block.kind == "triangle":  # the long side keeps its half of the gap as well: two triangles can share a cell
        cut = gap * math.sqrt(2)
        (ax, ay), *ends = [corners[(_CORNER[block.glyph] + i) % 4] for i in (0, 1, 3)]
        far = [(px - math.copysign(cut, px - ax) if px != ax else px, py - math.copysign(cut, py - ay) if py != ay else py) for px, py in ends]
        return f"M{at[0]}" + "".join(f"L{_n(px)} {_n(py)}" for px, py in far) + "Z"
    # the arc as one curve (off by less than 0.03%), so that every number in the path is a point inside the cell
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = (corners[(_CORNER[block.glyph] + i) % 4] for i in range(4))
    pull = 0.5523
    one, two = (dx + (ax - dx) * pull, dy + (ay - dy) * pull), (bx + (ax - bx) * pull, by + (ay - by) * pull)
    return f"M{at[2]}L{at[3]}C{_n(one[0])} {_n(one[1])} {_n(two[0])} {_n(two[1])} {at[1]}Z"


def tile(col: int, row: int, x: float, y: float, cell: float, color: str, gap: float = 3.0, wide: int = 1) -> str:
    """A square that carries words, as a ``<rect>``: ``deck_lint`` then knows what the words stand on. ``wide`` joins cells."""
    outline(Block(col, row), x, y, cell, gap)  # refuses what lies off the page
    x0, x1 = max(0.0, x + col * cell + gap), min(W, x + (col + wide) * cell - gap)
    y0, y1 = max(0.0, y + row * cell + gap), min(H, y + (row + 1) * cell - gap)
    return f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(x1 - x0)}" height="{_n(y1 - y0)}" fill="{color}"/>'


def paths(blocks: Iterable[Block], x: float, y: float, cell: float, gap: float = 3.0) -> dict[str, str]:
    """One path for each colour, so that a page of blocks stays a few shapes. Squares under words are drawn by ``tile``."""
    out: dict[str, str] = {}
    for block in blocks:
        out[block.mark] = out.get(block.mark, "") + outline(block, x, y, cell, gap)
    return out


# ---------------------------------------------------------------- one cell is one share


def cells_for(value: float, per: float = 1, about: bool = False) -> int:
    """Whole cells for a value. What does not come out even is an error, unless the page says "about"."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise GridError(f"数值 {value!r} 要是不小于 0 的数字")
    if isinstance(per, bool) or not isinstance(per, (int, float)) or not math.isfinite(per) or per <= 0:
        raise GridError("一格代表多少（per）要是大于 0 的数字")
    cells = value / per
    if abs(cells - round(cells)) <= 1e-6 * max(1.0, cells):
        return round(cells)
    if not about:
        raise GridError(f"{value:g} 按一格 {per:g} 分不成整格（{cells:.2f} 格）；换一个能除尽的 per，或者写 about: true，图例会注明四舍五入")
    if round(cells) < 1:
        raise GridError(f"{value:g} 按一格 {per:g} 连一格都不到，画不出来；把 per 调小")
    return round(cells)


def stack(count: int, wide: int) -> list[Block]:
    """``count`` squares piled up from the bottom, ``wide`` to a row; only the top row may be short."""
    if count < 1 or wide < 1:
        raise GridError("一堆至少要有一格")
    rows = math.ceil(count / wide)
    return [Block(i % wide, rows - 1 - i // wide) for i in range(count)]


def loosen(blocks: Sequence[Block], cols: int, rows: int) -> list[Block]:
    """The same blocks taken apart: no two of them share a side. Nothing is added, lost or recoloured."""
    spots = [(c, r) for r in range(rows) for c in range(cols) if (c + r) % 2 == 0]
    if len(spots) < len(blocks):
        raise GridError(f"{cols}×{rows} 的格子最多散放 {len(spots)} 块，这里有 {len(blocks)} 块；格子调小一些")
    step = len(spots) / len(blocks)
    order = sorted(range(len(blocks)), key=lambda i: (i * 7 % len(blocks), i)) if math.gcd(7, len(blocks)) == 1 else list(range(len(blocks)))
    return [replace(blocks[i], col=spots[int(k * step)][0], row=spots[int(k * step)][1]) for k, i in enumerate(order)]


def inventory(blocks: Iterable[Block]) -> Counter[tuple[str, str]]:
    """How many of each shape and colour, whichever way they are turned: equal for two pages built from the same blocks."""
    return Counter((b.kind, b.mark) for b in blocks)


# ---------------------------------------------------------------- the only thing that is drawn: a face


def eye(cx: float, cy: float, cell: float, look: tuple[float, float] = (1, 0), round_: bool = False) -> tuple[str, str]:
    """An eye in the middle of a block: the dark shape and the light in it."""
    k = cell / 144
    dot = lambda x, y, r: f"M{_n(x - r)} {_n(y)}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z"  # noqa: E731
    if round_:
        return dot(cx, cy, 36 * k), dot(cx + 13 * k * look[0], cy + 13 * k * look[1], 12 * k)
    at = lambda x, y: f"{_n(cx + x * k)} {_n(cy + y * k)}"  # noqa: E731
    return f"M{at(-50, 4)}Q{at(0, -54)} {at(50, 4)}Q{at(0, 42)} {at(-50, 4)}Z", dot(cx + 14 * k * look[0], cy + (-5 + 6 * look[1]) * k, 11 * k)


def mouth(cx: float, cy: float, cell: float, open_: bool = False) -> str:
    """A gap in the shape of a mouth: a half disc when open, a shallow bow when closed."""
    k = cell / 144
    if open_:
        return f"M{_n(cx - 36 * k)} {_n(cy - 20 * k)}H{_n(cx + 36 * k)}A{_n(36 * k)} {_n(36 * k)} 0 0 1 {_n(cx - 36 * k)} {_n(cy - 20 * k)}Z"
    return f"M{_n(cx - 44 * k)} {_n(cy - 12 * k)}Q{_n(cx)} {_n(cy + 10 * k)} {_n(cx + 44 * k)} {_n(cy - 12 * k)}Q{_n(cx)} {_n(cy + 40 * k)} {_n(cx - 44 * k)} {_n(cy - 12 * k)}Z"


# ---------------------------------------------------------------- counting what a page really shows


def tally(svg: str) -> dict[str, dict[str, int]]:
    """Blocks of each colour in every group with blocks: {group id: {fill: count}}. A joined tile is one; eyes and mouths do not count."""
    out: dict[str, dict[str, int]] = {}
    for group in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}g"):
        found: dict[str, int] = {}
        for path in group.findall("{http://www.w3.org/2000/svg}path"):
            parts = re.findall(r"M[^MZ]*Z", path.get("d") or "")
            blocks = [p for p in parts if re.fullmatch(r"M[^A-Z]*(H[^A-Z]*V[^A-Z]*H[^A-Z]*|L[^A-Z]*L[^A-Z]*|L[^A-Z]*C[^A-Z]*)Z", p)]
            if blocks:
                fill = str(path.get("fill"))
                found[fill] = found.get(fill, 0) + len(blocks)
        for rect in group.findall("{http://www.w3.org/2000/svg}rect"):
            found[str(rect.get("fill"))] = found.get(str(rect.get("fill")), 0) + 1
        if found:
            out[str(group.get("id"))] = found
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("count", help="Blocks of each colour on every page").add_argument("deck", type=Path)
    args = parser.parse_args(argv)
    pages = sorted((args.deck / "svg_output").glob("*.svg"))
    if not pages:
        print(f"error: {args.deck}/svg_output 里没有页面", file=sys.stderr)
        return 2
    for page in pages:
        groups = tally(page.read_text(encoding="utf-8"))
        words = "；".join(f"{name} " + "、".join(f"{fill} {count} 块" for fill, count in fills.items()) + f"，共 {sum(fills.values())} 块" for name, fills in groups.items())
        print(f"{page.stem}: {words or '没有积木'}")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
