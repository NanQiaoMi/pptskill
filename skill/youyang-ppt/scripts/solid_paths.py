#!/usr/bin/env python3
"""Join shapes that overlap inside one SVG path, so PowerPoint does not punch holes in them.

A browser fills a path by the nonzero rule: two pieces of one path that overlap stay solid.
PowerPoint only knows the even-odd rule and leaves the overlap empty. ``engine.py export`` runs the
pages through here in a temporary copy; the pages in ``svg_output/`` are never touched. A path that
asks for ``fill-rule="evenodd"`` wants its holes and is left alone, and so is one without overlaps.
"""

from __future__ import annotations

import copy
import re
import shutil
from collections.abc import Iterator
from itertools import chain
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import numpy as np

SVG_NS = "http://www.w3.org/2000/svg"
MIN_LOST_AREA = 1.0  # px2 PowerPoint would leave empty; less cannot be seen
MIN_PIECE_AREA = 0.02  # px2; thinner leftovers of a union are rounding noise
CHORDS = 12  # straight pieces per curve when two outlines are compared
SCAN_LINES = (40, 240)  # fewest and most lines a shape is compared on
_SKIP = shutil.ignore_patterns("exports", "backup", "snapshots", "preview", "validation", "live_preview", ".*")
_UNDRAWN = {"defs", "pattern", "marker", "symbol", "mask", "metadata"}


def _local(tag: object) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _own(element: ET.Element, name: str) -> str | None:
    match = re.search(rf"(?:^|;)\s*{name}\s*:\s*([^;]+)", element.get("style", ""))
    return match.group(1).strip() if match else element.get(name)


def _candidates(path, pathops) -> Iterator[Any]:
    """Unions to try, cheapest first. The library sometimes fails, or returns a wrong shape."""
    options = {"fix_winding": True, "keep_starting_points": False}
    solid_rule = pathops.FillType.WINDING
    for scale in (1, 64, 7.3):  # another scale moves the rounding that trips it
        try:
            yield pathops.simplify(path.transform(scale, 0, 0, scale, 0, 0), **options).transform(1 / scale, 0, 0, 1 / scale, 0, 0)
        except pathops.PathOpsError:
            pass
    joined = pathops.Path()
    try:
        for contour in path.contours:
            joined = pathops.op(joined, pathops.Path(contour, fillType=solid_rule), pathops.PathOp.UNION, **options)
        yield joined
    except pathops.PathOpsError:
        pass


def _edges(path) -> np.ndarray:
    """Straight edges (x0, y0, x1, y1) of the outline; curves become short chords."""
    rows: list[tuple[float, float, float, float]] = []
    start = here = (0.0, 0.0)

    def to(point: tuple[float, float]) -> None:
        nonlocal here
        rows.append((*here, *point))
        here = point

    for kind, points in path.segments:
        if kind == "moveTo":
            if here != start:
                to(start)
            start = here = points[0]
        elif kind == "lineTo":
            to(points[0])
        elif kind == "curveTo":
            p0, (p1, p2, p3) = here, points
            for t in (i / CHORDS for i in range(1, CHORDS + 1)):
                u = 1 - t
                w = (u**3, 3 * u * u * t, 3 * u * t * t, t**3)
                to(tuple(w[0] * p0[k] + w[1] * p1[k] + w[2] * p2[k] + w[3] * p3[k] for k in (0, 1)))
        elif kind == "qCurveTo":
            offs, end = list(points[:-1]), points[-1]
            for i, off in enumerate(offs):
                p0 = here
                on = end if i == len(offs) - 1 else tuple((off[k] + offs[i + 1][k]) / 2 for k in (0, 1))
                for t in (j / CHORDS for j in range(1, CHORDS + 1)):
                    u = 1 - t
                    to(tuple(u * u * p0[k] + 2 * u * t * off[k] + t * t * on[k] for k in (0, 1)))
        elif here != start:  # closePath
            to(start)
    if here != start:
        to(start)
    return np.array(rows, dtype=float).reshape(-1, 4)


def _straight(edges: np.ndarray, pathops):
    """The outline drawn with short chords: crossing curves are what the library gets wrong."""
    path = pathops.Path(fillType=pathops.FillType.WINDING)
    pen = path.getPen(glyphSet=None)
    here = None
    for x0, y0, x1, y1 in edges.tolist():
        if (x0, y0) != here:
            if here is not None:
                pen.closePath()
            pen.moveTo((x0, y0))
        pen.lineTo((x1, y1))
        here = (x1, y1)
    if here is not None:
        pen.closePath()
    return path


def _mismatch(browser: np.ndarray, office: np.ndarray) -> float:
    """Area (px2) that a nonzero fill of the first outline and an even-odd fill of the second disagree on.

    Measured along scan lines, so it does not depend on the library that joined them.
    """
    if not len(browser):
        return 0.0
    ys = browser[:, [1, 3]]
    top, bottom = float(ys.min()), float(ys.max())
    if len(office):
        top, bottom = min(top, float(office[:, [1, 3]].min())), max(bottom, float(office[:, [1, 3]].max()))
    if bottom - top < 1e-6:
        return 0.0
    count = int(min(SCAN_LINES[1], max(SCAN_LINES[0], bottom - top)))
    step = (bottom - top) / count
    edges = np.vstack([browser, office]) if len(office) else browser
    second = np.arange(len(edges)) >= len(browser)
    x0, y0, x1, y1 = edges.T
    total = 0.0
    for y in top + step * (np.arange(count) + 0.4142):
        hit = np.flatnonzero((y0 <= y) != (y1 <= y))
        if not len(hit):
            continue
        xs = x0[hit] + (y - y0[hit]) / (y1[hit] - y0[hit]) * (x1[hit] - x0[hit])
        order = np.argsort(xs, kind="stable")
        xs, hit = xs[order], hit[order]
        turns = np.where(y1[hit] > y0[hit], 1, -1)
        wound = np.cumsum(np.where(second[hit], 0, turns)) != 0
        odd = np.cumsum(second[hit]) % 2 == 1
        total += float(np.sum(np.diff(xs) * (wound != odd)[:-1]))
    return total * step


def _write(path) -> str:
    from fontTools.pens.svgPathPen import SVGPathPen  # noqa: PLC0415 - only needed when a path changes

    pen = SVGPathPen(None, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for contour in path.contours:
        if abs(contour.area) >= MIN_PIECE_AREA:
            contour.draw(pen)
    return pen.getCommands()


def solid(d: str) -> str | None:
    """The same drawing without overlaps; None when PowerPoint already fills it as a browser does."""
    if len(re.findall(r"[A-Za-z]", d)) < 4:
        return None
    import pathops  # noqa: PLC0415 - comes with the engine
    from fontTools.svgLib.path import parse_path  # noqa: PLC0415

    def read(commands: str):
        path = pathops.Path(fillType=pathops.FillType.WINDING)
        parse_path(commands, path.getPen(glyphSet=None))
        return path

    path = read(d)
    drawn = _edges(path)
    if _mismatch(drawn, drawn) <= MIN_LOST_AREA:
        return None
    allowed = MIN_LOST_AREA + 0.005 * float(np.hypot(drawn[:, 2] - drawn[:, 0], drawn[:, 3] - drawn[:, 1]).sum())
    for candidate in chain(_candidates(path, pathops), _candidates(_straight(drawn, pathops), pathops)):
        text = _write(candidate)
        if text and _mismatch(drawn, _edges(read(text))) <= allowed:
            return text
    raise ValueError("overlapping pieces could not be joined")


def _visit(element: ET.Element, fill: str, rule: str, stroke: str, problems: list[str]) -> int:
    changed = 0
    for child in list(element):
        tag = _local(child.tag)
        if tag in _UNDRAWN:
            if tag == "defs":  # clip shapes follow the same rule on the way to PowerPoint
                for clip in (e for e in child.iter() if _local(e.tag) == "clipPath"):
                    changed += _visit(clip, "black", _own(clip, "clip-rule") or "nonzero", "none", problems)
            continue
        own_fill, own_stroke = _own(child, "fill") or fill, _own(child, "stroke") or stroke
        own_rule = _own(child, "clip-rule" if _local(element.tag) == "clipPath" else "fill-rule") or rule
        if tag != "path":
            changed += _visit(child, own_fill, own_rule, own_stroke, problems)
            continue
        if own_fill == "none" or own_rule == "evenodd":
            continue
        try:
            joined = solid(child.get("d", ""))
        except Exception as exc:  # noqa: BLE001 - a path the library cannot read is exported as before
            problems.append(f"{child.get('id') or child.get('d', '')[:32]}: {exc}")
            continue
        if joined is None:
            continue
        changed += 1
        if own_stroke != "none":
            # The outline still runs around every piece: draw it on its own, over the joined fill.
            outline = copy.deepcopy(child)
            for name in ("id", "filter", "style"):
                outline.attrib.pop(name, None)
            for name in ("stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "opacity", "stroke-opacity"):
                if _own(child, name) is not None:
                    outline.set(name, _own(child, name))
            outline.set("fill", "none")
            outline.set("stroke", own_stroke)
            outline.tail, child.tail = child.tail, None
            element.insert(list(element).index(child) + 1, outline)
            child.set("stroke", "none")
            if "style" in child.attrib:
                child.set("style", re.sub(r"(^|;)\s*stroke\s*:[^;]*", r"\1", child.get("style")))
        child.set("d", joined)
    return changed


def solid_page(svg: str) -> tuple[str, int, list[str]]:
    """The page with its overlapping shapes joined, how many paths changed, and what could not be."""
    for prefix, uri in re.findall(r'xmlns:?(\w*)="([^"]+)"', svg):
        if not re.fullmatch(r"ns\d+", prefix):
            ET.register_namespace(prefix, uri)
    root = ET.fromstring(svg)
    problems: list[str] = []
    changed = _visit(root, _own(root, "fill") or "black", _own(root, "fill-rule") or "nonzero", _own(root, "stroke") or "none", problems)
    return (ET.tostring(root, encoding="unicode") if changed else svg), changed, problems


def solid_pages(deck: Path) -> tuple[dict[str, str], dict[str, int], list[str]]:
    """Changed pages by file name, paths joined on each, and warnings."""
    pages, counts, warnings = {}, {}, []
    for page in sorted((Path(deck) / "svg_output").glob("*.svg")):
        try:
            text, count, problems = solid_page(page.read_text(encoding="utf-8"))
        except (ET.ParseError, ImportError) as exc:
            warnings.append(f"{page.name}: overlapping shapes not checked ({exc})")
            continue
        warnings.extend(f"{page.name}: {problem}" for problem in problems)
        if count:
            pages[page.name], counts[page.stem] = text, count
    return pages, counts, warnings


def stage(deck: Path, target: Path, pages: dict[str, str]) -> None:
    """Copy the deck to ``target`` with ``pages`` in place of its own."""
    shutil.copytree(deck, target, ignore=_SKIP)
    (target / "exports").mkdir()
    overlay(target, pages)


def overlay(deck: Path, pages: dict[str, str]) -> None:
    for name, text in pages.items():
        (deck / "svg_output" / name).write_text(text, encoding="utf-8")


def bring_back(staged: Path, deck: Path) -> None:
    """Move what the engine wrote beside the copy into the deck; the backup keeps the deck's own pages."""
    (deck / "exports").mkdir(exist_ok=True)
    for file in sorted((staged / "exports").iterdir()):
        shutil.move(str(file), str(deck / "exports" / file.name))
    (deck / "validation").mkdir(exist_ok=True)
    for receipt in (staged / "validation").glob("*.report.json"):
        shutil.move(str(receipt), str(deck / "validation" / receipt.name))
    for backup in sorted((staged / "backup").glob("*")) if (staged / "backup").is_dir() else ():
        for page in (backup / "svg_output").glob("*.svg"):
            shutil.copy2(deck / "svg_output" / page.name, page)
        (deck / "backup").mkdir(exist_ok=True)
        shutil.move(str(backup), str(deck / "backup" / backup.name))
