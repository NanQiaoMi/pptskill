"""M33: the toothpaste style: one cell is one share, and what is saved is rolled up from the end."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import toothpaste_shapes as tp
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from cyanotype_shapes import Print
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/toothpaste"
CASE = ROOT / "evals/m14/toothpaste/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/toothpaste.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _shapes(paper: Print, *colors: str) -> list:
    return [q for color, shapes in paper.layers if not colors or color in colors for q in shapes]


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("long, cells, rolled", [(420, 6, 4), (300, 0, 0), (90, 1, 8), (374, 11, 0)])
def test_a_tube_is_exactly_as_long_as_it_says(long: float, cells: int, rolled: int) -> None:
    paper = Print()
    tp.tube(paper, 300, 300, long, 200, cells=cells, rolled=rolled, paint=("#112233", "#445566"))
    x0, _, x1, _ = _bounds(_shapes(paper, "#112233"))
    assert (x0, x1) == pytest.approx((300, 300 + long), abs=0.2)
    a, _, b, _ = _bounds(_shapes(paper))
    assert (a, b) == pytest.approx((300 - tp.HEAD * 200, 300 + long + tp.tail(rolled) * 200), abs=0.5)


def test_a_standing_tube_says_how_high_it_is() -> None:
    paper = Print()
    top = tp.standing(paper, 600, 650, 160, 300, cells=5, rolled=3)
    _, y0, _, y1 = _bounds(_shapes(paper))
    assert (y0, y1) == pytest.approx((top, 650), abs=0.3)


@pytest.mark.parametrize("values, cell", [((8, 5, 4, 2), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_lengths_follow_the_numbers(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = tp.lengths(paper, values, (40, 100, 1200, 520), cell=cell)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621
    wides = []
    for _, mid in spots:
        xs = [x for s in _shapes(paper, tp.BLUE) for x, y in s if abs(y - mid) < 260 / len(values)]
        ends = [x for s in _shapes(paper, "#A9B3C4") for x, y in s if abs(y - mid) < 260 / len(values)]
        wides.append((max(xs), max(ends)))
    ends = [right for right, _ in spots]
    assert [e for _, e in wides] == pytest.approx(ends, abs=60)
    bodies = [b for b, _ in wides]
    a, b = values.index(max(values)), values.index(min(values))
    left = bodies[a] - (bodies[a] - bodies[b]) * values[a] / (values[a] - values[b])
    assert [(v - left) / (bodies[a] - left) for v in bodies] == pytest.approx([v / values[a] for v in values], abs=0.01)
    assert 40 < left < 145


def _apart(shapes, near: float = 20) -> int:
    """Pieces of one roll lie close together: how many rolls there are."""
    found: list[tuple[float, float]] = []
    for s in shapes:
        x, y = sum(a for a, _ in s) / len(s), sum(b for _, b in s) / len(s)
        if all(abs(x - a) > near or abs(y - b) > near for a, b in found):
            found.append((x, y))
    return len(found)


@pytest.mark.parametrize("count, full", [(46, 10), (1, 0), (100, 100), (9, 4), (10, 6)])
def test_one_tube_is_one_and_the_used_ones_are_rolled(count: int, full: int) -> None:
    paper = Print()
    tp.tray(paper, count, full, (100, 50, 640, 620))
    assert len(_shapes(paper, "#CDD5E0")) == count  # every tube has one shoulder in the shade
    assert _apart(_shapes(paper, "#F4F6FA"), 20 if count > 1 else 60) == count - full  # and only a roll has a round end
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, color: sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert count(CASE / "05_sync.svg", "#CDD5E0") == 46 and count(CASE / "05_sync.svg", tp.CHALK) == 10
    assert count(PAGES / "big-kpi.svg", "#CDD5E0") == 10


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_rolls_up_one_more_cell(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = tp.squeezing(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    tops = [top for _, top in spots]
    assert tops == sorted(tops) and len(set(tops)) == steps
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521


@pytest.mark.parametrize("draw", [
    lambda p: tp.lengths(p, (1,), (0, 0, 800, 600)), lambda p: tp.lengths(p, (0, 2), (0, 0, 800, 600)), lambda p: tp.lengths(p, (1, 2), (0, 0, 60, 600)), lambda p: tp.lengths(p, (1, 900), (0, 0, 800, 600)), lambda p: tp.lengths(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: tp.squeezing(p, 1, (0, 0, 800, 300)), lambda p: tp.squeezing(p, 7, (0, 0, 800, 300)), lambda p: tp.squeezing(p, 3, (0, 0, 800, 40)), lambda p: tp.squeezing(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: tp.tray(p, 0, 0, (0, 0, 800, 600)), lambda p: tp.tray(p, 101, 5, (0, 0, 800, 600)), lambda p: tp.tray(p, 5, 6, (0, 0, 800, 600)), lambda p: tp.tray(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(tp.ToothpasteError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="tuberow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "tubecount"}, {"material": "tubecount", "count": 0}, {"material": "tubecount", "count": 101}, {"material": "tubecount", "count": True}, {"material": "tubecount", "count": 5, "lit": 6}, {"material": "tubecount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "tuberow"}, {"material": "tuberow", "items": _items(3)}, {"material": "tuberow", "items": _items(2, 3), "focus": 3}, {"material": "tuberow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "tubesteps"}, {"material": "tubesteps", "items": ["甲"]}, {"material": "tubesteps", "items": ["甲", ""]}, {"material": "tubesteps", "items": ["甲", "乙"], "focus": 0}, {"material": "tubesteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "tubesteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_the_accent_stays_rare(page: Path) -> None:
    area = 0.0
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") in {"#A50F1B"}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.05 * 1280 * 720


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in ET.parse(PAGES / f"{name}.svg").getroot().findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "toothpaste", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_toothpaste_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, wall) >= 4.5 for c in (tp.INK, tp.WINE) for wall in (tp.TILE, tp.PALE, tp.SHELF, tp.GROUT, tp.LIGHT))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["降本复盘：十项开销压了四项", "明年怎么压成本", "把费用再省钱一点的办法", "Cost reduction plan: squeeze more out of what we have"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "toothpaste"


def test_does_not_push_others_aside() -> None:
    assert "toothpaste" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "toothpaste" not in _rank(**facts)[:5]
