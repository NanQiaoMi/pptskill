#!/usr/bin/env python3
"""Turn a column of one-character text boxes into one vertical text box (M14 PR N2).

A vertical title is drawn in SVG as one <text> with a <tspan> per character. The engine exports
every character as its own text box, so changing one word means editing five boxes. This step runs
on the exported file: characters that stand under each other at one size, one colour and one pitch
become a single box with PowerPoint's own vertical setting (``vert="eaVert"``).

    vertical_text.py deck.pptx        # rewrites the file, prints how many columns were joined
"""

from __future__ import annotations

import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
EMU = 9525  # per px
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
MIN_CHARS = 3  # two characters above each other may be two labels...
TITLE_PX = 48  # ...unless they are set as large as a title
EM_TOP, EM_TOP_PX = 0.138, 0.85  # engine's box top to the character's own square: share of the size + px
SLIDE = re.compile(r"ppt/slides/slide\d+\.xml")


@dataclass
class _Char:
    shape: etree._Element
    id: str
    text: str
    size: float  # px
    look: bytes  # run properties, byte for byte
    centre: float
    top: float


def _char(shape: etree._Element) -> _Char | None:
    """The shape as one centred CJK character, or None if it is anything else."""
    if shape.tag != f"{{{NS['p']}}}sp":
        return None
    runs = shape.findall(".//a:r", NS)
    box, name = shape.find("p:spPr/a:xfrm", NS), shape.find("p:nvSpPr/p:cNvPr", NS)
    if len(runs) != 1 or box is None or box.get("rot") or name is None:
        return None
    text, look, align = runs[0].findtext("a:t", "", NS), runs[0].find("a:rPr", NS), shape.find(".//a:pPr", NS)
    if not CJK.fullmatch(text) or look is None or not look.get("sz") or align is None or align.get("algn") != "ctr":
        return None
    off, ext = box.find("a:off", NS), box.find("a:ext", NS)
    return _Char(
        shape, name.get("id"), text, int(look.get("sz")) / 75, etree.tostring(look, with_tail=False),
        (int(off.get("x")) + int(ext.get("cx")) / 2) / EMU, int(off.get("y")) / EMU,
    )


def _columns(parent: etree._Element, animated: set[str]) -> list[list[_Char]]:
    columns: list[list[_Char]] = []
    run: list[_Char] = []

    def close() -> None:
        if len(run) >= MIN_CHARS or (len(run) == 2 and run[0].size >= TITLE_PX):
            columns.append(list(run))
        run.clear()

    for shape in parent:
        char = _char(shape)
        if char is None or char.id in animated:
            close()
            continue
        if run:
            last, pitch = run[-1], char.top - run[-1].top
            steady = len(run) < 2 or abs(pitch - (run[1].top - run[0].top)) <= 1.5
            if (
                char.look != last.look
                or abs(char.centre - last.centre) > 1
                or not 0.95 * char.size <= pitch <= 2 * char.size
                or not steady
            ):
                close()
        run.append(char)
    close()
    return columns


def _join(column: list[_Char]) -> None:
    first = column[0]
    size, count = first.size, len(column)
    pitch = (column[-1].top - first.top) / (count - 1)
    shape = first.shape
    box = shape.find("p:spPr/a:xfrm", NS)
    width = 1.2 * size
    box.find("a:off", NS).set("x", str(round((first.centre - width / 2) * EMU)))
    box.find("a:off", NS).set("y", str(round((first.top + EM_TOP * size + EM_TOP_PX) * EMU)))
    box.find("a:ext", NS).set("cx", str(round(width * EMU)))
    box.find("a:ext", NS).set("cy", str(round(pitch * count * EMU)))
    body = shape.find("p:txBody/a:bodyPr", NS)
    body.set("vert", "eaVert")
    body.set("anchor", "ctr")
    shape.find(".//a:pPr", NS).set("algn", "l")
    run = shape.find(".//a:r", NS)
    run.find("a:t", NS).text = "".join(c.text for c in column)
    # Characters advance by their own size; the rest of the pitch is letter spacing (1/100 pt).
    run.find("a:rPr", NS).set("spc", str(round((pitch - size) * 75)))
    for char in column[1:]:
        char.shape.getparent().remove(char.shape)


def join_slide(xml: bytes) -> tuple[bytes, int]:
    root = etree.fromstring(xml)
    animated = {t.get("spid") for t in root.iter(f"{{{NS['p']}}}spTgt")}
    columns = [c for parent in root.iter(f"{{{NS['p']}}}spTree", f"{{{NS['p']}}}grpSp") for c in _columns(parent, animated)]
    if not columns:
        return xml, 0
    for column in columns:
        _join(column)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True), len(columns)


def join_columns(pptx: Path) -> int:
    """Rewrite ``pptx`` in place when it has vertical columns; return how many were joined."""
    total = 0
    changed: dict[str, bytes] = {}
    with zipfile.ZipFile(pptx) as archive:
        for name in archive.namelist():
            if SLIDE.fullmatch(name):
                xml, count = join_slide(archive.read(name))
                if count:
                    changed[name] = xml
                    total += count
        if not changed:
            return 0
        scratch = pptx.with_suffix(".tmp")
        with zipfile.ZipFile(scratch, "w", zipfile.ZIP_DEFLATED) as out:
            for item in archive.infolist():
                out.writestr(item, changed.get(item.filename, None) or archive.read(item.filename))
    scratch.replace(pptx)
    return total


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"joined {join_columns(Path(sys.argv[1]))} vertical column(s)")
